"""Deterministic 3D time-dependent cardiac dipole ECG synthesis engine.

Synthesizes atrial depolarization (P), ventricular depolarization (QRS with
separate septal, apical/main LV, and basal terminal vectors), and ventricular
repolarization (smooth ST segment + asymmetric T wave) in 3D cardiac dipole
space, then projects onto 9 physical body-surface electrodes and derives all
12 standard leads via Einthoven, Goldberger, and Wilson Central Terminal laws.
"""

from __future__ import annotations

import math

import numpy as np

from .leads import derive_12_lead_from_electrodes, project_dipole_to_electrodes
from .models import (
    BeatLandmarks,
    BoundaryAlignmentReport,
    SimulationConfig,
    SimulationResult,
)
from .qt import check_cycle_feasibility, compute_qt_from_qtc_ms


def beta_pulse(u: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    """Compactly supported C1/C2-smooth asymmetric Beta pulse normalized to peak 1.0."""
    out = np.zeros_like(u, dtype=np.float64)
    mask = (u > 0.0) & (u < 1.0)
    if not np.any(mask):
        return out
    um = u[mask]
    u0 = alpha / (alpha + beta)
    log_norm = alpha * math.log(u0) + beta * math.log(1.0 - u0)
    out[mask] = np.exp(alpha * np.log(um) + beta * np.log(1.0 - um) - log_norm)
    return out


def smootherstep(u: np.ndarray) -> np.ndarray:
    """Quintic C2-smooth step on [0, 1] with zero first and second derivatives at endpoints."""
    uc = np.clip(u, 0.0, 1.0)
    return uc * uc * uc * (uc * (uc * 6.0 - 15.0) + 10.0)


def _dipole_vector(angle_deg: float, frontal_amp: float, z_amp: float) -> np.ndarray:
    rad = math.radians(angle_deg)
    return np.array(
        [frontal_amp * math.cos(rad), frontal_amp * math.sin(rad), z_amp],
        dtype=np.float64,
    )


def _optimal_phase_offset_s(
    rr_s: float,
    active_cycle_s: float,
    duration_s: float = 10.0,
    column_duration_s: float = 2.5,
) -> tuple[float, bool]:
    """Choose a single global starting phase offset (without distorting beat timing)
    so internal 2.5-second column joins fall cleanly inside the flat TP baseline.
    """
    tp_s = rr_s - active_cycle_s
    n_cols = max(1, int(round(duration_s / column_duration_s)))
    internal_joins = [column_duration_s * k for k in range(1, n_cols)]
    all_bounds = [column_duration_s * k for k in range(0, n_cols + 1)]

    beats_per_col = column_duration_s / rr_s
    if abs(beats_per_col - round(beats_per_col)) < 1e-6:
        return 0.5 * tp_s, True

    grid_n = max(400, int(round(rr_s / 0.0005)))
    candidates = np.linspace(0.0, rr_s, grid_n, endpoint=False)

    best_offset = 0.5 * tp_s
    best_score = (-1e9, -1e9)

    for phi in candidates:
        int_margins = []
        for tb in internal_joins:
            tau = (tb - phi) % rr_s
            margin = min(tau - active_cycle_s, rr_s - tau) if tau >= active_cycle_s else -min(active_cycle_s - tau, tau)
            int_margins.append(margin)

        outer_margins = []
        for tb in (all_bounds[0], all_bounds[-1]):
            tau = (tb - phi) % rr_s
            margin = min(tau - active_cycle_s, rr_s - tau) if tau >= active_cycle_s else -min(active_cycle_s - tau, tau)
            outer_margins.append(margin)

        score = (min(int_margins) if int_margins else 0.0, sum(outer_margins))
        if score > best_score:
            best_score = score
            best_offset = float(phi)

    return best_offset, False


def _evaluate_beat_dipole(
    tau: np.ndarray,
    cfg: SimulationConfig,
    pr_s: float,
    p_dur_s: float,
    qrs_dur_s: float,
    qt_s: float,
    amp_scale: float,
) -> tuple[np.ndarray, dict[str, float]]:
    """Evaluate 3D cardiac dipole D(tau) = D_P + D_QRS + D_ST_T for a single beat."""
    dipole = np.zeros((tau.size, 3), dtype=np.float64)
    adv = cfg.advanced

    p_on = 0.0
    p_off = p_dur_s
    qrs_on = pr_s
    qrs_off = pr_s + qrs_dur_s
    t_off = qrs_on + qt_s
    jt_s = qt_s - qrs_dur_s
    t_on = qrs_off + adv.t_onset_fraction_of_jt * jt_s

    axis_delta_deg = cfg.electrical_axis_deg - cfg.preset_reference_axis_deg

    # 1. Atrial Depolarization (P wave)
    if cfg.p_components:
        for comp in cfg.p_components:
            c_start = p_on + comp.start_frac * p_dur_s
            c_end = p_on + comp.end_frac * p_dur_s
            u = (tau - c_start) / (c_end - c_start)
            env = beta_pulse(u, comp.alpha, comp.beta)
            vec = _dipole_vector(
                comp.frontal_angle_deg + (adv.p_axis_deg - 55.0),
                comp.frontal_amplitude_mv * (adv.p_amplitude_mv / 0.16),
                comp.z_amplitude_mv * (adv.p_amplitude_mv / 0.16),
            )
            dipole += env[:, None] * (vec * amp_scale)
    else:
        u_p = (tau - p_on) / p_dur_s
        env_p = beta_pulse(u_p, 2.6, 2.2)
        vec_p = _dipole_vector(adv.p_axis_deg, adv.p_amplitude_mv, 0.05)
        dipole += env_p[:, None] * (vec_p * amp_scale)

    # 2. Ventricular Depolarization (QRS complex)
    if cfg.qrs_components:
        for comp in cfg.qrs_components:
            c_start = qrs_on + comp.start_frac * qrs_dur_s
            c_end = qrs_on + comp.end_frac * qrs_dur_s
            angle = comp.frontal_angle_deg + (axis_delta_deg if comp.rotates_with_axis else 0.0)
            f_amp = comp.frontal_amplitude_mv * adv.qrs_amplitude_scale
            z_amp = comp.z_amplitude_mv * adv.qrs_amplitude_scale

            if comp.name == "terminal_main":
                angle = adv.terminal_vector_angle_deg + (
                    axis_delta_deg if comp.rotates_with_axis else 0.0
                )
                f_amp = adv.terminal_vector_amplitude_mv * adv.qrs_amplitude_scale
                z_amp = adv.terminal_z_amplitude_mv * adv.qrs_amplitude_scale

            u = (tau - c_start) / max(1e-6, c_end - c_start)
            env = beta_pulse(u, comp.alpha, comp.beta)
            vec = _dipole_vector(angle, f_amp, z_amp)
            dipole += env[:, None] * (vec * amp_scale)
    else:
        u_q = (tau - qrs_on) / (0.28 * qrs_dur_s)
        dipole += beta_pulse(u_q, 2.2, 2.2)[:, None] * _dipole_vector(
            cfg.electrical_axis_deg + 145.0, 0.14 * adv.qrs_amplitude_scale, 0.18
        )
        u_r = (tau - (qrs_on + 0.14 * qrs_dur_s)) / (0.64 * qrs_dur_s)
        dipole += beta_pulse(u_r, 2.2, 2.2)[:, None] * _dipole_vector(
            cfg.electrical_axis_deg, 1.25 * adv.qrs_amplitude_scale, -0.70
        )
        u_s = (tau - (qrs_on + 0.58 * qrs_dur_s)) / (0.42 * qrs_dur_s)
        dipole += beta_pulse(u_s, 2.0, 2.2)[:, None] * _dipole_vector(
            adv.terminal_vector_angle_deg,
            adv.terminal_vector_amplitude_mv * adv.qrs_amplitude_scale,
            adv.terminal_z_amplitude_mv,
        )

    # 3. Ventricular Repolarization (ST segment + asymmetric T wave)
    if abs(adv.st_displacement_mv) > 1e-6 or abs(adv.st_z_mv) > 1e-6:
        st_rise_start = qrs_off - 0.12 * qrs_dur_s
        st_peak_end = t_on + 0.45 * (t_off - t_on)
        rise = smootherstep((tau - st_rise_start) / max(1e-6, qrs_off - st_rise_start))
        fall = 1.0 - smootherstep((tau - st_peak_end) / max(1e-6, t_off - st_peak_end))
        st_env = np.where((tau > st_rise_start) & (tau < t_off), rise * fall, 0.0)
        st_vec = _dipole_vector(adv.st_axis_deg, adv.st_displacement_mv, adv.st_z_mv)
        dipole += st_env[:, None] * (st_vec * amp_scale)

    u_t = (tau - t_on) / max(1e-6, t_off - t_on)
    env_t = beta_pulse(u_t, adv.t_asymmetry_alpha, adv.t_asymmetry_beta)
    t_angle = adv.t_axis_deg + 0.35 * axis_delta_deg
    t_vec = _dipole_vector(t_angle, adv.t_amplitude_mv, adv.t_z_amplitude_mv)
    dipole += env_t[:, None] * (t_vec * amp_scale)

    t_peak_frac = adv.t_asymmetry_alpha / (adv.t_asymmetry_alpha + adv.t_asymmetry_beta)
    landmarks = {
        "p_onset": p_on,
        "p_peak": p_on + 0.54 * p_dur_s,
        "p_offset": p_off,
        "qrs_onset": qrs_on,
        "qrs_offset": qrs_off,
        "t_onset": t_on,
        "t_peak": t_on + t_peak_frac * (t_off - t_on),
        "t_offset": t_off,
    }
    return dipole, landmarks


def _compute_boundary_report(
    time_s: np.ndarray,
    leads_mv: dict[str, np.ndarray],
    rr_s: float,
    phase_offset_s: float,
    active_cycle_s: float,
    duration_s: float,
    column_duration_s: float = 2.5,
) -> BoundaryAlignmentReport:
    n_cols = max(1, int(round(duration_s / column_duration_s)))
    boundaries = [round(column_duration_s * k, 6) for k in range(0, n_cols + 1)]
    internal_joins = boundaries[1:-1]

    all_leads_mat = np.vstack([leads_mv[k] for k in leads_mv])
    rms_signal = np.sqrt(np.mean(all_leads_mat * all_leads_mat, axis=0))

    details = []
    internal_rms = []
    outer_rms = []
    iso_tol_mv = 0.015

    for idx, tb in enumerate(boundaries):
        sample_idx = int(min(time_s.size - 1, max(0, round(tb * (time_s.size / duration_s)))))
        rms_val = float(rms_signal[sample_idx])
        tau = float((tb - phase_offset_s) % rr_s)
        is_iso = (tau >= active_cycle_s - 1e-4) or (rms_val <= iso_tol_mv)
        kind = "outer_edge" if idx in (0, len(boundaries) - 1) else "internal_column_join"
        if kind == "internal_column_join":
            internal_rms.append(rms_val)
        else:
            outer_rms.append(rms_val)
        details.append(
            {
                "time_s": tb,
                "kind": kind,
                "cycle_phase_ms": round(tau * 1000.0, 2),
                "isoelectric": bool(is_iso),
                "spatial_rms_mv": round(rms_val, 6),
            }
        )

    beats_per_col = column_duration_s / rr_s
    exact_whole = abs(beats_per_col - round(beats_per_col)) < 1e-6
    internal_all_iso = all(d["isoelectric"] for d in details if d["kind"] == "internal_column_join")
    outer_all_iso = all(d["isoelectric"] for d in details if d["kind"] == "outer_edge")

    if exact_whole and internal_all_iso and outer_all_iso:
        policy_note = (
            f"Exact commensurate rhythm ({beats_per_col:.3f} complete beats per {column_duration_s:.1f}s column); "
            f"all internal column joins and outer edges are centered in the isoelectric TP baseline "
            f"with zero time distortion."
        )
    elif internal_all_iso:
        policy_note = (
            f"Non-commensurate rhythm ({beats_per_col:.3f} beats per {column_duration_s:.1f}s column); "
            f"global phase offset ({phase_offset_s*1000:.1f} ms) places all internal column joins "
            f"(2.5s, 5.0s, 7.5s) in the isoelectric TP baseline without distorting beat timing, while "
            f"outer 0s/10s margins reflect fixed 10.0s recording geometry."
        )
    else:
        policy_note = (
            f"Fixed {column_duration_s:.1f}s column geometry conflicts with RR={rr_s*1000:.1f} ms "
            f"and active P-T duration={active_cycle_s*1000:.1f} ms. Global phase offset "
            f"({phase_offset_s*1000:.1f} ms) minimizes boundary energy without rescaling or "
            f"distorting any cardiac cycle; chronological rhythm-strip sync is preserved."
        )

    return BoundaryAlignmentReport(
        column_duration_s=column_duration_s,
        boundaries_s=boundaries,
        internal_joins_s=internal_joins,
        phase_offset_s=round(phase_offset_s, 6),
        beats_per_column_exact=round(beats_per_col, 6),
        exact_whole_beats_per_column=exact_whole,
        internal_joins_all_isoelectric=internal_all_iso,
        outer_edges_all_isoelectric=outer_all_iso,
        max_internal_join_rms_mv=round(max(internal_rms) if internal_rms else 0.0, 6),
        max_outer_edge_rms_mv=round(max(outer_rms) if outer_rms else 0.0, 6),
        boundary_details=details,
        policy_note=policy_note,
    )


def simulate_ecg(config: SimulationConfig) -> SimulationResult:
    """Run deterministic 12-lead ECG synthesis from a validated SimulationConfig."""
    fs = int(config.sampling_rate_hz)
    n_samples = int(round(config.duration_s * fs))
    time_s = np.arange(n_samples, dtype=np.float64) / float(fs)

    rr_nom_s = 60.0 / config.heart_rate_bpm
    pr_s = config.pr_interval_ms / 1000.0
    p_dur_s = config.advanced.p_duration_ms / 1000.0
    qrs_dur_s = config.qrs_duration_ms / 1000.0
    qt_nom_ms = compute_qt_from_qtc_ms(config.qtc_ms, rr_nom_s, config.qt_correction)
    qt_nom_s = qt_nom_ms / 1000.0

    cycle_budget_ms = check_cycle_feasibility(
        heart_rate_bpm=config.heart_rate_bpm,
        pr_interval_ms=config.pr_interval_ms,
        p_duration_ms=config.advanced.p_duration_ms,
        qrs_duration_ms=config.qrs_duration_ms,
        qt_ms=qt_nom_ms,
    )
    active_cycle_s = cycle_budget_ms["active_cycle_ms"] / 1000.0

    phase_offset_s, _ = _optimal_phase_offset_s(
        rr_s=rr_nom_s,
        active_cycle_s=active_cycle_s,
        duration_s=config.duration_s,
        column_duration_s=2.5,
    )

    rng = np.random.default_rng(config.seed)
    dipole_mv = np.zeros((n_samples, 3), dtype=np.float64)
    ground_truth_beats: list[BeatLandmarks] = []

    beat_start = phase_offset_s - rr_nom_s
    beat_idx = 0
    while beat_start < config.duration_s + rr_nom_s:
        if config.advanced.variability_enabled and config.advanced.rr_variability_ms > 0.0:
            jitter_s = float(rng.normal(0.0, config.advanced.rr_variability_ms / 1000.0))
            jitter_s = max(-0.04 * rr_nom_s, min(0.04 * rr_nom_s, jitter_s))
            rr_this = max(active_cycle_s + 0.015, rr_nom_s + jitter_s)
        else:
            rr_this = rr_nom_s

        if config.advanced.variability_enabled and config.advanced.respiratory_amp_mod > 0.0:
            amp_scale = 1.0 + config.advanced.respiratory_amp_mod * math.sin(
                2.0 * math.pi * 0.25 * max(0.0, beat_start)
            )
        else:
            amp_scale = 1.0

        qt_this_s = compute_qt_from_qtc_ms(config.qtc_ms, rr_this, config.qt_correction) / 1000.0
        qt_this_s = min(qt_this_s, rr_this - pr_s - 0.012)

        win_start = beat_start
        win_end = beat_start + pr_s + qt_this_s
        i0 = max(0, int(math.floor(win_start * fs)))
        i1 = min(n_samples, int(math.ceil(win_end * fs)) + 1)

        if i1 > i0:
            tau = time_s[i0:i1] - beat_start
            beat_dip, lm = _evaluate_beat_dipole(
                tau=tau,
                cfg=config,
                pr_s=pr_s,
                p_dur_s=p_dur_s,
                qrs_dur_s=qrs_dur_s,
                qt_s=qt_this_s,
                amp_scale=amp_scale,
            )
            dipole_mv[i0:i1] += beat_dip

            qrs_on_abs = beat_start + lm["qrs_onset"]
            qrs_off_abs = beat_start + lm["qrs_offset"]
            if qrs_on_abs >= 0.0 and qrs_off_abs <= config.duration_s:
                ground_truth_beats.append(
                    BeatLandmarks(
                        beat_index=beat_idx,
                        cycle_start_s=round(beat_start, 6),
                        p_onset_s=round(beat_start + lm["p_onset"], 6),
                        p_peak_s=round(beat_start + lm["p_peak"], 6),
                        p_offset_s=round(beat_start + lm["p_offset"], 6),
                        qrs_onset_s=round(qrs_on_abs, 6),
                        qrs_offset_s=round(qrs_off_abs, 6),
                        t_onset_s=round(beat_start + lm["t_onset"], 6),
                        t_peak_s=round(beat_start + lm["t_peak"], 6),
                        t_offset_s=round(beat_start + lm["t_offset"], 6),
                        rr_s=round(rr_this, 6),
                    )
                )
                beat_idx += 1

        beat_start += rr_this

    electrodes_mv = project_dipole_to_electrodes(dipole_mv)

    if config.advanced.variability_enabled and config.advanced.noise_rms_mv > 0.0:
        for ename in electrodes_mv:
            electrodes_mv[ename] = electrodes_mv[ename] + rng.normal(
                0.0, config.advanced.noise_rms_mv, size=n_samples
            )

    leads_mv = derive_12_lead_from_electrodes(electrodes_mv)

    boundary_report = _compute_boundary_report(
        time_s=time_s,
        leads_mv=leads_mv,
        rr_s=rr_nom_s,
        phase_offset_s=phase_offset_s,
        active_cycle_s=active_cycle_s,
        duration_s=config.duration_s,
        column_duration_s=2.5,
    )

    return SimulationResult(
        config=config,
        time_s=time_s,
        dipole_mv=dipole_mv,
        electrodes_mv=electrodes_mv,
        leads_mv=leads_mv,
        ground_truth_beats=ground_truth_beats,
        boundary_alignment=boundary_report,
        cycle_budget_ms=cycle_budget_ms,
    )
