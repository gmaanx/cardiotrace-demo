"""Independent signal-derived ECG measurement engine (Demo Edition).

CRITICAL SCIENTIFIC INVARIANT:
This module receives ONLY raw sampled timestamps (`time_s`) and 12-lead voltages
(`leads_mv`). It NEVER inspects generator target parameters or ground-truth
landmarks to compute measured results.
"""

from __future__ import annotations

import math
from typing import Any

import numpy as np
from scipy.signal import find_peaks

from cardiotrace import LEAD_ORDER
from cardiotrace.core.leads import verify_lead_identities
from cardiotrace.core.qt import compute_qtc_bazett_ms, compute_qtc_fridericia_ms


def _moving_average(x: np.ndarray, win_samples: int) -> np.ndarray:
    w = max(1, int(win_samples))
    if w == 1 or x.size < w:
        return x.copy()
    kernel = np.ones(w, dtype=np.float64) / float(w)
    return np.convolve(x, kernel, mode="same")


def _check_numerical_and_sync(
    time_s: np.ndarray,
    leads_mv: dict[str, np.ndarray],
) -> dict[str, Any]:
    """Validate finiteness, uniform synchronized sampling, continuity, and clipping."""
    missing_leads = [l for l in LEAD_ORDER if l not in leads_mv]
    if missing_leads:
        return {
            "ok": False,
            "missing_leads": missing_leads,
            "has_nan_or_inf": True,
            "sampling_rate_hz": None,
            "synchronized": False,
            "continuous": False,
            "clipping_detected": False,
            "error": f"Missing required leads: {missing_leads}",
        }

    t = np.asarray(time_s, dtype=np.float64)
    lengths = {l: int(np.asarray(leads_mv[l]).size) for l in LEAD_ORDER}
    synchronized = (t.ndim == 1) and all(n == t.size for n in lengths.values()) and (t.size >= 100)

    has_nan_inf = bool(not np.all(np.isfinite(t)))
    for l in LEAD_ORDER:
        arr = np.asarray(leads_mv[l], dtype=np.float64)
        if not np.all(np.isfinite(arr)):
            has_nan_inf = True

    if not synchronized or has_nan_inf:
        return {
            "ok": False,
            "missing_leads": [],
            "has_nan_or_inf": has_nan_inf,
            "sampling_rate_hz": None,
            "synchronized": synchronized,
            "continuous": False,
            "clipping_detected": False,
            "error": "Non-finite samples or mismatched lead lengths detected.",
        }

    dt = np.diff(t)
    monotonic = bool(np.all(dt > 0.0))
    dt_med = float(np.median(dt)) if dt.size > 0 else 0.0
    dt_max_jitter = float(np.max(np.abs(dt - dt_med))) if dt.size > 0 else 0.0
    fs = (1.0 / dt_med) if dt_med > 0.0 else 0.0
    uniform_timebase = monotonic and (dt_max_jitter <= max(1e-6, 0.01 * dt_med))

    max_step_mv = 0.0
    max_dv_dt_mv_s = 0.0
    max_abs_mv = 0.0
    clipping_leads: list[str] = []

    for l in LEAD_ORDER:
        v = np.asarray(leads_mv[l], dtype=np.float64)
        max_abs_mv = max(max_abs_mv, float(np.max(np.abs(v))))
        diffs = np.abs(np.diff(v))
        lead_max_step = float(np.max(diffs)) if diffs.size else 0.0
        max_step_mv = max(max_step_mv, lead_max_step)
        max_dv_dt_mv_s = max(max_dv_dt_mv_s, lead_max_step * fs)

        v_max = float(np.max(v))
        v_min = float(np.min(v))
        for rail in (v_max, v_min):
            if abs(rail) > 0.25:
                at_rail = np.abs(v - rail) < 1e-6
                if np.sum(at_rail) >= 8:
                    padded = np.concatenate(([False], at_rail, [False]))
                    starts = np.flatnonzero(padded[1:] & ~padded[:-1])
                    ends = np.flatnonzero(~padded[1:] & padded[:-1])
                    if starts.size and int(np.max(ends - starts)) >= 8:
                        clipping_leads.append(l)
                        break
        if float(np.max(np.abs(v))) > 2.3 and l not in clipping_leads:
            clipping_leads.append(l)

    continuous = bool(max_step_mv < 0.25 and max_dv_dt_mv_s < 350.0)
    clipping_detected = len(clipping_leads) > 0

    return {
        "ok": bool(synchronized and uniform_timebase and not has_nan_inf and continuous and not clipping_detected),
        "missing_leads": [],
        "has_nan_or_inf": has_nan_inf,
        "sampling_rate_hz": round(fs, 3),
        "sample_count": int(t.size),
        "duration_s": round(float(t[-1] - t[0] + dt_med), 6),
        "dt_max_jitter_s": dt_max_jitter,
        "synchronized": bool(synchronized and uniform_timebase),
        "continuous": continuous,
        "max_step_mv": round(max_step_mv, 6),
        "max_dv_dt_mv_s": round(max_dv_dt_mv_s, 3),
        "max_abs_voltage_mv": round(max_abs_mv, 6),
        "clipping_detected": clipping_detected,
        "clipping_leads": clipping_leads,
    }


def _estimate_noise_floor(spatial_rms: np.ndarray) -> float:
    return max(0.0, float(np.percentile(spatial_rms, 15.0)))


def _delineate_beats(
    time_s: np.ndarray,
    leads_mv: dict[str, np.ndarray],
    fs: float,
) -> dict[str, Any]:
    """Independently detect beats and delineate P, QRS, ST-T, axis, and precordial R/S."""
    n = time_s.size
    mat = np.vstack([np.asarray(leads_mv[l], dtype=np.float64) for l in LEAD_ORDER])

    spatial_rms = np.sqrt(np.mean(mat * mat, axis=0))
    dmat = np.gradient(mat, 1.0 / fs, axis=1)
    spatial_vel = np.sqrt(np.mean(dmat * dmat, axis=0))

    energy = _moving_average(spatial_vel * spatial_vel, max(5, int(round(0.045 * fs))))
    peak_energy = float(np.max(energy))
    if peak_energy < 1e-4:
        return {"beats": [], "rr_intervals_s": [], "error": "Signal amplitude too low for beat detection."}

    min_dist = max(1, int(round(0.26 * fs)))
    peaks, _ = find_peaks(energy, height=0.22 * peak_energy, distance=min_dist)
    if peaks.size < 2:
        return {"beats": [], "rr_intervals_s": [], "error": "Fewer than 2 cardiac cycles detected."}

    anchors: list[int] = []
    half_win = int(round(0.075 * fs))
    for p in peaks:
        lo = max(0, int(p) - half_win)
        hi = min(n, int(p) + half_win + 1)
        anchors.append(lo + int(np.argmax(spatial_rms[lo:hi])))

    clean_anchors: list[int] = []
    for a in anchors:
        if not clean_anchors or (a - clean_anchors[-1]) >= min_dist:
            clean_anchors.append(a)

    if len(clean_anchors) < 2:
        return {"beats": [], "rr_intervals_s": [], "error": "Insufficient distinct beats detected."}

    rr_intervals_s = np.diff(time_s[clean_anchors])
    rr_med_s = float(np.median(rr_intervals_s))

    noise_rms = _estimate_noise_floor(spatial_rms)
    vel_floor = float(np.percentile(spatial_vel, 15.0))
    rms_thresh = max(0.0045, 3.0 * noise_rms)
    vel_thresh = max(0.18, 3.5 * vel_floor)

    lead_i = np.asarray(leads_mv["I"], dtype=np.float64)
    lead_ii = np.asarray(leads_mv["II"], dtype=np.float64)
    lead_avf = np.asarray(leads_mv["aVF"], dtype=np.float64)

    beats: list[dict[str, Any]] = []

    for b_idx, anchor in enumerate(clean_anchors):
        t_anchor = float(time_s[anchor])
        if t_anchor < 0.22 * rr_med_s or (time_s[-1] - t_anchor) < 0.55 * rr_med_s:
            continue

        # A. Global multi-lead QRS onset & offset
        search_back = int(round(min(0.16, 0.28 * rr_med_s) * fs))
        search_fwd = int(round(min(0.20, 0.40 * rr_med_s) * fs))
        lo_q = max(0, anchor - search_back)
        hi_q = min(n - 1, anchor + search_fwd)

        local_vel = spatial_vel[lo_q : hi_q + 1]
        local_rms = spatial_rms[lo_q : hi_q + 1]
        q_vel_peak = float(np.max(local_vel))
        q_rms_peak = float(np.max(local_rms))

        core_mask = local_vel >= max(vel_thresh * 1.8, 0.16 * q_vel_peak)
        if not np.any(core_mask):
            continue
        core_indices = np.flatnonzero(core_mask)
        first_core = lo_q + int(core_indices[0])
        last_core = lo_q + int(core_indices[-1])

        qrs_on = first_core
        on_vel_thr = max(vel_thresh, 0.025 * q_vel_peak)
        on_rms_thr = max(rms_thresh, 0.012 * q_rms_peak)
        for idx in range(first_core, lo_q, -1):
            if spatial_vel[idx] <= on_vel_thr and spatial_rms[idx] <= on_rms_thr:
                qrs_on = idx
                break
            if idx < first_core - 3 and spatial_vel[idx] <= 0.015 * q_vel_peak and spatial_rms[idx] <= 0.03 * q_rms_peak:
                qrs_on = idx
                break

        qrs_off = last_core
        off_vel_thr = max(vel_thresh, 0.035 * q_vel_peak)
        sustain_n = max(3, int(round(0.006 * fs)))
        for idx in range(last_core, hi_q - sustain_n):
            if float(np.max(spatial_vel[idx : idx + sustain_n])) <= off_vel_thr:
                qrs_off = idx
                break
        else:
            end_fb = min(hi_q, last_core + int(round(0.05 * fs)))
            if end_fb > last_core:
                qrs_off = last_core + int(np.argmin(spatial_vel[last_core : end_fb + 1]))

        qrs_dur_ms = float((time_s[qrs_off] - time_s[qrs_on]) * 1000.0)

        # B. Local quiet baseline
        tp_lo = max(0, qrs_on - int(round(min(0.36, 0.55 * rr_med_s) * fs)))
        tp_hi = max(tp_lo + 1, qrs_on - int(round(0.010 * fs)))
        quiet_idx = tp_lo + int(np.argmin(spatial_rms[tp_lo:tp_hi]))
        b_lo = max(0, quiet_idx - 3)
        b_hi = min(n, quiet_idx + 4)
        base_i = float(np.median(lead_i[b_lo:b_hi]))
        base_ii = float(np.median(lead_ii[b_lo:b_hi]))
        base_avf = float(np.median(lead_avf[b_lo:b_hi]))

        # C. Lead II P-wave detection & PR interval
        p_win_hi = max(1, qrs_on - int(round(0.012 * fs)))
        p_win_lo = max(0, qrs_on - int(round(min(0.28, 0.36 * rr_med_s) * fs)))
        p_onset_s = None
        p_peak_s = None
        p_ii_peak_mv = 0.0
        p_ii_upright = False
        pr_ms = None

        if p_win_hi > p_win_lo + int(round(0.03 * fs)):
            p_seg_ii = lead_ii[p_win_lo:p_win_hi] - base_ii
            p_seg_rms = spatial_rms[p_win_lo:p_win_hi]
            p_sm_ii = _moving_average(p_seg_ii, max(3, int(round(0.008 * fs))))
            p_max_rel = int(np.argmax(p_sm_ii))
            p_max_val = float(p_sm_ii[p_max_rel])
            p_min_val = float(np.min(p_sm_ii))
            p_peak_idx = p_win_lo + p_max_rel
            p_ii_peak_mv = p_max_val
            p_ii_upright = bool(p_max_val >= 0.03 and p_max_val > abs(p_min_val) * 1.2)
            p_peak_s = float(time_s[p_peak_idx])

            p_thr_ii = max(0.005, 0.04 * max(abs(p_max_val), 0.05))
            p_thr_rms = max(rms_thresh, 0.06 * float(np.max(p_seg_rms)))
            p_on_idx = p_win_lo
            for idx in range(p_peak_idx, p_win_lo, -1):
                if abs(lead_ii[idx] - base_ii) <= p_thr_ii and spatial_rms[idx] <= p_thr_rms:
                    p_on_idx = idx
                    break
            else:
                p_on_idx = p_win_lo + int(np.argmin(p_seg_rms[: max(1, p_max_rel)]))

            p_onset_s = float(time_s[p_on_idx])
            pr_ms = float((time_s[qrs_on] - p_onset_s) * 1000.0)

        # D. Lead II R-peak & Frontal QRS Electrical Axis (area-weighted Lead I & scaled aVF)
        q_ii = lead_ii[qrs_on : qrs_off + 1] - base_ii
        ii_r_rel = int(np.argmax(q_ii))
        ii_r_peak_mv = float(q_ii[ii_r_rel])
        ii_r_peak_time_s = float(time_s[qrs_on + ii_r_rel])

        q_i_net = float(np.sum(lead_i[qrs_on : qrs_off + 1] - base_i))
        q_avf_net = float(np.sum(lead_avf[qrs_on : qrs_off + 1] - base_avf)) * (2.0 / math.sqrt(3.0))
        frontal_axis_deg = float(math.degrees(math.atan2(q_avf_net, q_i_net)))

        # E. T-wave offset & QT interval
        t_search_lo = min(n - 2, qrs_off + int(round(0.020 * fs)))
        next_limit = qrs_on + int(round(0.82 * rr_med_s * fs))
        if b_idx + 1 < len(clean_anchors):
            next_limit = min(next_limit, clean_anchors[b_idx + 1] - int(round(0.11 * fs)))
        t_search_hi = min(n - 1, max(t_search_lo + 10, next_limit))

        t_seg_rms = _moving_average(spatial_rms[t_search_lo : t_search_hi + 1], max(3, int(round(0.010 * fs))))
        t_peak_rel = int(np.argmax(t_seg_rms))
        t_peak_idx = t_search_lo + t_peak_rel
        t_peak_rms = float(t_seg_rms[t_peak_rel])

        t_end_thr = max(0.0055, 3.0 * noise_rms, 0.025 * t_peak_rms)
        t_off_idx = t_search_hi
        for idx in range(t_peak_idx, t_search_hi + 1):
            if spatial_rms[idx] <= t_end_thr and spatial_vel[idx] <= max(0.22, 2.5 * vel_floor):
                t_off_idx = idx
                break
        else:
            if t_search_hi > t_peak_idx:
                t_off_idx = t_peak_idx + int(np.argmin(spatial_rms[t_peak_idx : t_search_hi + 1]))

        qt_ms = float((time_s[t_off_idx] - time_s[qrs_on]) * 1000.0)

        down_end_rel = max(t_peak_rel + 1, t_off_idx - t_search_lo)
        down_seg = t_seg_rms[t_peak_rel : down_end_rel + 1]
        qt_tangent_ms = qt_ms
        if down_seg.size >= 8:
            d_down = np.gradient(down_seg, 1.0 / fs)
            steep_rel = int(np.argmin(d_down))
            slope_min = float(d_down[steep_rel])
            if slope_min < -0.1:
                y_steep = float(down_seg[steep_rel])
                dt_to_zero = (y_steep - noise_rms) / (-slope_min)
                t_tan_s = float(time_s[t_peak_idx + steep_rel]) + dt_to_zero
                qt_tangent_ms = float((t_tan_s - time_s[qrs_on]) * 1000.0)

        # F. Precordial R/S amplitudes for V1..V6
        precordial_rs: dict[str, dict[str, float]] = {}
        for pl in ("V1", "V2", "V3", "V4", "V5", "V6"):
            p_base = float(np.median(leads_mv[pl][b_lo:b_hi]))
            p_qrs = leads_mv[pl][qrs_on : qrs_off + 1] - p_base
            r_rel = int(np.argmax(p_qrs))
            r_v = float(max(0.0, p_qrs[r_rel]))
            s_v = float(abs(min(0.0, np.min(p_qrs))))
            precordial_rs[pl] = {
                "r_mv": round(r_v, 4),
                "s_mv": round(s_v, 4),
                "r_to_s": round(r_v / max(s_v, 1e-4), 3),
                "r_peak_time_s": float(time_s[qrs_on + r_rel]),
            }

        beats.append(
            {
                "beat_index": len(beats),
                "anchor_s": float(time_s[anchor]),
                "p_onset_s": p_onset_s,
                "p_peak_s": p_peak_s,
                "p_ii_peak_mv": p_ii_peak_mv,
                "p_ii_upright": p_ii_upright,
                "pr_ms": pr_ms,
                "qrs_onset_s": float(time_s[qrs_on]),
                "qrs_offset_s": float(time_s[qrs_off]),
                "qrs_duration_ms": qrs_dur_ms,
                "ii_r_peak_mv": ii_r_peak_mv,
                "ii_r_peak_time_s": ii_r_peak_time_s,
                "frontal_qrs_axis_deg": frontal_axis_deg,
                "t_peak_s": float(time_s[t_peak_idx]),
                "t_offset_s": float(time_s[t_off_idx]),
                "qt_ms": qt_ms,
                "qt_tangent_ms": qt_tangent_ms,
                "precordial_rs": precordial_rs,
            }
        )

    return {
        "beats": beats,
        "rr_intervals_s": [float(x) for x in rr_intervals_s],
        "anchor_times_s": [float(time_s[a]) for a in clean_anchors],
        "noise_floor_rms_mv": noise_rms,
    }


def measure_signals_independently(
    time_s: np.ndarray,
    leads_mv: dict[str, np.ndarray],
) -> dict[str, Any]:
    """Run complete independent signal-derived analysis on (time_s, leads_mv)."""
    integrity = _check_numerical_and_sync(time_s, leads_mv)
    if not integrity["synchronized"] or integrity["has_nan_or_inf"]:
        return {
            "integrity": integrity,
            "lead_identities": None,
            "summary": {},
            "beats": [],
            "annotated_evidence": {},
            "algorithms": {},
        }

    fs = float(integrity["sampling_rate_hz"])
    identities = verify_lead_identities(leads_mv)
    delin = _delineate_beats(time_s, leads_mv, fs)
    beats = delin.get("beats", [])
    rr_list = delin.get("rr_intervals_s", [])

    if not beats or not rr_list:
        return {
            "integrity": integrity,
            "lead_identities": identities,
            "summary": {},
            "beats": [],
            "annotated_evidence": {},
            "error": delin.get("error", "No analyzable interior beats found."),
            "algorithms": {},
        }

    rr_med_s = float(np.median(rr_list))
    rr_std_ms = float(np.std(rr_list) * 1000.0)
    hr_bpm = 60.0 / rr_med_s

    pr_vals = [b["pr_ms"] for b in beats if b["pr_ms"] is not None]
    qrs_vals = [b["qrs_duration_ms"] for b in beats]
    qt_vals = [b["qt_ms"] for b in beats]
    qt_tan_vals = [b["qt_tangent_ms"] for b in beats]
    p_ii_vals = [b["p_ii_peak_mv"] for b in beats]
    p_upright_frac = sum(1 for b in beats if b["p_ii_upright"]) / float(len(beats))
    axis_vals = [b["frontal_qrs_axis_deg"] for b in beats]
    ii_r_vals = [b["ii_r_peak_mv"] for b in beats]

    qt_med_ms = float(np.median(qt_vals))
    qtc_bazett_ms = compute_qtc_bazett_ms(qt_med_ms, rr_med_s)
    qtc_fridericia_ms = compute_qtc_fridericia_ms(qt_med_ms, rr_med_s)

    precordial_summary: dict[str, dict[str, float]] = {}
    for pl in ("V1", "V2", "V3", "V4", "V5", "V6"):
        precordial_summary[pl] = {
            "r_mv": round(float(np.median([b["precordial_rs"][pl]["r_mv"] for b in beats])), 4),
            "s_mv": round(float(np.median([b["precordial_rs"][pl]["s_mv"] for b in beats])), 4),
            "r_to_s": round(float(np.median([b["precordial_rs"][pl]["r_to_s"] for b in beats])), 3),
        }

    rhythm_beat = next((b for b in beats if 2.6 <= b["qrs_onset_s"] <= 4.3), beats[min(len(beats) - 1, 2)])
    lead_ii_beat = next((b for b in beats if 0.5 <= b["qrs_onset_s"] <= 2.1), beats[0])
    v1_beat = next((b for b in beats if 5.05 <= b["qrs_onset_s"] <= 6.4), beats[min(len(beats) - 1, len(beats) // 2)])
    v5_beat = next((b for b in beats if 7.55 <= b["qrs_onset_s"] <= 8.4), beats[-1])

    anchors = delin.get("anchor_times_s", [])
    rr_pair = None
    for idx in range(len(anchors) - 1):
        if anchors[idx] >= 5.2 and anchors[idx + 1] <= 8.5:
            rr_pair = [anchors[idx], anchors[idx + 1]]
            break
    if rr_pair is None and len(anchors) >= 2:
        rr_pair = [anchors[0], anchors[1]]

    summary = {
        "analyzed_beat_count": len(beats),
        "heart_rate_bpm": round(hr_bpm, 3),
        "rr_interval_ms": round(rr_med_s * 1000.0, 3),
        "rr_std_ms": round(rr_std_ms, 3),
        "p_polarity_lead_ii": "upright" if p_upright_frac >= 0.95 else "non-upright",
        "p_ii_peak_mv": round(float(np.median(p_ii_vals)), 4),
        "p_to_qrs_association_ratio": round(p_upright_frac, 4),
        "pr_interval_ms": round(float(np.median(pr_vals)), 3) if pr_vals else None,
        "qrs_duration_ms": round(float(np.median(qrs_vals)), 3),
        "qrs_duration_std_ms": round(float(np.std(qrs_vals)), 3),
        "lead_ii_r_mv": round(float(np.median(ii_r_vals)), 4),
        "frontal_qrs_axis_deg": round(float(np.median(axis_vals)), 2),
        "qt_interval_ms": round(qt_med_ms, 3),
        "qt_tangent_reference_ms": round(float(np.median(qt_tan_vals)), 3),
        "qtc_bazett_ms": round(qtc_bazett_ms, 3),
        "qtc_fridericia_ms": round(qtc_fridericia_ms, 3),
        "precordial_r_progression": precordial_summary,
    }

    annotated_evidence = {
        "rhythm_beat": {
            "p_onset_s": rhythm_beat["p_onset_s"],
            "qrs_onset_s": rhythm_beat["qrs_onset_s"],
            "qrs_offset_s": rhythm_beat["qrs_offset_s"],
            "t_offset_s": rhythm_beat["t_offset_s"],
        },
        "rr_pair": rr_pair,
        "lead_ii_beat": {
            "r_peak_time_s": lead_ii_beat["ii_r_peak_time_s"],
            "r_peak_mv": lead_ii_beat["ii_r_peak_mv"],
            "p_peak_time_s": lead_ii_beat["p_peak_s"],
            "p_peak_mv": lead_ii_beat["p_ii_peak_mv"],
        },
        "v1_beat": v1_beat["precordial_rs"]["V1"],
        "v5_beat": v5_beat["precordial_rs"]["V5"],
    }

    algorithms = {
        "beat_detection_and_rr": {
            "method": "Multi-lead 12-channel spatial derivative energy (45 ms moving average) peak detection with 260 ms refractory period and spatial-RMS anchor refinement.",
            "limitations": "Assumes regular or mildly variable sinus rhythm; polymorphic arrhythmias or severe noise require dedicated beat classifiers.",
        },
        "p_wave_and_pr": {
            "method": "Pre-QRS window search in Lead II referenced to local quietest baseline; P onset located by backward walk to spatial-RMS and Lead II baseline return.",
            "limitations": "At very high heart rates where T and P waves approach fusion, automated P-onset separation requires human review.",
        },
        "qrs_onset_offset_duration": {
            "method": "Global 12-lead spatial RMS voltage and spatial velocity (dV/dt) core identification; backward walk from first active depolarization lobe to onset and forward walk from last active lobe to sustained low-velocity J-point.",
            "limitations": "Smoothly tapered wave edges can introduce +/-2 to 4 ms threshold sensitivity; marked ST elevation or noise can shift J-point localization.",
        },
        "frontal_qrs_axis": {
            "method": "Net area-weighted frontal vector angle atan2(2/sqrt(3) * sum(aVF), sum(I)) computed across independently delineated QRS complexes.",
            "limitations": "Reflects net frontal-plane QRS integral; biphasic or low-voltage complexes increase angular uncertainty.",
        },
        "precordial_r_progression": {
            "method": "Independent peak positive R and peak negative S amplitude extraction per precordial lead (V1-V6) inside delineated [QRS_on, QRS_off].",
            "limitations": "Quantitative R/S ratios verify progression trend but do not replace visual assessment of transition morphology.",
        },
        "qt_and_qtc": {
            "method": "Global 12-lead spatial-RMS T-wave peak detection followed by forward walk to baseline return (primary) alongside Lepeschkin steepest-descent tangent intersection (reference). Computes both Bazett (QT/sqrt(RR)) and Fridericia (QT/RR^(1/3)) explicitly.",
            "limitations": "T-wave offset is sensitive to low-amplitude tail thresholds; Bazett overcorrects at high heart rates relative to Fridericia.",
        },
        "limb_lead_residuals": {
            "method": "Sample-wise maximum absolute deviation for Einthoven (II - I - III) and Goldberger (aVR + (I+II)/2, aVL - (I-III)/2, aVF - (II+III)/2, aVR+aVL+aVF).",
            "limitations": "Proves strict mathematical algebraic consistency of limb leads; does NOT prove physiological or clinical accuracy.",
        },
    }

    return {
        "integrity": integrity,
        "lead_identities": identities,
        "summary": summary,
        "beats": beats,
        "annotated_evidence": annotated_evidence,
        "algorithms": algorithms,
    }
