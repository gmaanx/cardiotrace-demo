"""Validation orchestrator producing PASS / FAIL / HUMAN REVIEW REQUIRED assessments."""

from __future__ import annotations

from pathlib import Path
from typing import Any, Literal

import numpy as np

from cardiotrace.core.models import SimulationConfig, SimulationResult
from cardiotrace.core.qt import compute_qt_from_qtc_ms
from cardiotrace.patterns import default_registry
from cardiotrace.renderer.geometry import DEFAULT_PAGE_GEOMETRY, EcgPageGeometry
from .image_audit import audit_ecg_png_independently
from .signal_metrics import measure_signals_independently

ValidationStatus = Literal["PASS", "FAIL", "HUMAN REVIEW REQUIRED"]


def _metric_row(
    name: str,
    target: Any,
    measured: Any,
    unit: str,
    tolerance: str,
    method: str,
    status: ValidationStatus,
    evidence: str = "",
) -> dict[str, Any]:
    return {
        "name": name,
        "target": target,
        "measured": measured,
        "unit": unit,
        "tolerance": tolerance,
        "method": method,
        "status": status,
        "evidence": evidence,
    }


def validate_waveforms_and_exports(
    time_s: np.ndarray,
    leads_mv: dict[str, np.ndarray],
    config: SimulationConfig | None = None,
    clean_png_path: Path | None = None,
    boundary_alignment: dict[str, Any] | None = None,
    geometry: EcgPageGeometry = DEFAULT_PAGE_GEOMETRY,
) -> dict[str, Any]:
    """Run fully independent signal + image validation and build structured results.

    `config` is used ONLY to obtain reference target values for pass/fail comparison,
    never to compute measured results.
    """
    sig = measure_signals_independently(time_s, leads_mv)
    integrity = sig["integrity"]
    identities = sig.get("lead_identities") or {}
    summary = sig.get("summary") or {}
    algos = sig.get("algorithms") or {}

    pattern_id = config.pattern_id if config is not None else "custom"
    qt_method = config.qt_correction if config is not None else "bazett"

    hr_target = config.heart_rate_bpm if config is not None else None
    pr_target = config.pr_interval_ms if config is not None else None
    qrs_target = config.qrs_duration_ms if config is not None else None
    qtc_target = config.qtc_ms if config is not None else None

    hr_tol = 1.0
    pr_tol = 10.0
    qrs_tol = 8.0
    qtc_tol = 12.0

    metrics: dict[str, dict[str, Any]] = {}

    metrics["numerical_stability"] = _metric_row(
        name="Numerical Stability (No NaN/Inf)",
        target="0 NaN/Inf values",
        measured="finite" if not integrity.get("has_nan_or_inf", True) else "non-finite",
        unit="boolean",
        tolerance="exact",
        method="numpy.isfinite scan over time_s and all 12 leads",
        status="PASS" if not integrity.get("has_nan_or_inf", True) else "FAIL",
        evidence=f"sample_count={integrity.get('sample_count')}, sampling_rate_hz={integrity.get('sampling_rate_hz')}",
    )
    metrics["lead_synchronization"] = _metric_row(
        name="12-Lead Timebase Synchronization",
        target="Identical length & uniform dt",
        measured=bool(integrity.get("synchronized", False)),
        unit="boolean",
        tolerance="dt jitter <= 1%",
        method="Monotonic uniform time-step & equal-length verification across all 12 leads",
        status="PASS" if integrity.get("synchronized", False) else "FAIL",
        evidence=f"dt_max_jitter_s={integrity.get('dt_max_jitter_s')}",
    )
    metrics["signal_continuity"] = _metric_row(
        name="Signal Continuity (No Step Discontinuities)",
        target="max_step < 0.25 mV & max |dV/dt| < 350 mV/s",
        measured=integrity.get("max_dv_dt_mv_s"),
        unit="mV/s",
        tolerance="< 350 mV/s",
        method="Sample-to-sample first-difference continuity check across all 12 leads",
        status="PASS" if integrity.get("continuous", False) else "FAIL",
        evidence=f"max_step_mv={integrity.get('max_step_mv')}",
    )
    metrics["signal_clipping"] = _metric_row(
        name="Waveform Clipping Check",
        target="No rail saturation or lane overflow (> 2.3 mV)",
        measured="none" if not integrity.get("clipping_detected", True) else f"clipped: {integrity.get('clipping_leads')}",
        unit="mV",
        tolerance="<= 2.3 mV, < 8 flat rail samples",
        method="Flat-rail run-length & lane amplitude ceiling scan across all 12 leads",
        status="PASS" if not integrity.get("clipping_detected", True) else "FAIL",
        evidence=f"max_abs_voltage_mv={integrity.get('max_abs_voltage_mv')}",
    )

    eint_res = identities.get("einthoven_max_residual_mv")
    aug_res = identities.get("augmented_max_residual_mv")
    metrics["einthoven_residual"] = _metric_row(
        name="Einthoven Law Residual (II - I - III)",
        target="< 1e-9",
        measured=eint_res,
        unit="mV",
        tolerance="< 1e-9 mV",
        method=algos.get("limb_lead_residuals", {}).get("method", "max |II - (I + III)|"),
        status="PASS" if (eint_res is not None and eint_res < 1e-9) else "FAIL",
        evidence="Proves algebraic limb-lead consistency only; does not prove physiological accuracy.",
    )
    metrics["augmented_lead_residuals"] = _metric_row(
        name="Goldberger Augmented Lead Residuals",
        target="< 1e-9",
        measured=aug_res,
        unit="mV",
        tolerance="< 1e-9 mV",
        method="max(|aVR+(I+II)/2|, |aVL-(I-III)/2|, |aVF-(II+III)/2|, |aVR+aVL+aVF|)",
        status="PASS" if (aug_res is not None and aug_res < 1e-9) else "FAIL",
        evidence=(
            f"aVR={identities.get('avr_max_residual_mv')}, "
            f"aVL={identities.get('avl_max_residual_mv')}, "
            f"aVF={identities.get('avf_max_residual_mv')}, "
            f"sum={identities.get('augmented_sum_max_residual_mv')}"
        ),
    )

    def _within(val: float | None, tgt: float | None, tol: float) -> ValidationStatus:
        if val is None:
            return "FAIL"
        if tgt is None:
            return "PASS"
        return "PASS" if abs(val - tgt) <= tol else "FAIL"

    hr_meas = summary.get("heart_rate_bpm")
    rr_meas = summary.get("rr_interval_ms")
    metrics["heart_rate_bpm"] = _metric_row(
        name="Heart Rate",
        target=hr_target,
        measured=hr_meas,
        unit="bpm",
        tolerance=f"+/- {hr_tol:.1f} bpm",
        method=algos.get("beat_detection_and_rr", {}).get("method", ""),
        status=_within(hr_meas, hr_target, hr_tol),
        evidence=f"Detected {summary.get('analyzed_beat_count', 0)} interior beats; RR={rr_meas} ms (std={summary.get('rr_std_ms')} ms).",
    )
    metrics["rr_interval_ms"] = _metric_row(
        name="RR Interval",
        target=round(60_000.0 / hr_target, 2) if hr_target else None,
        measured=rr_meas,
        unit="ms",
        tolerance="+/- 10 ms",
        method="Median interval between consecutive multi-lead spatial-RMS QRS anchors",
        status=_within(rr_meas, (60_000.0 / hr_target) if hr_target else None, 10.0),
        evidence=f"rr_std_ms={summary.get('rr_std_ms')}",
    )

    p_pol = summary.get("p_polarity_lead_ii")
    p_assoc = summary.get("p_to_qrs_association_ratio")
    metrics["p_wave_lead_ii"] = _metric_row(
        name="Lead II P-Wave Polarity & 1:1 Association",
        target="upright before every QRS (ratio >= 0.95)",
        measured=f"{p_pol} ({p_assoc*100:.0f}% associated, peak {summary.get('p_ii_peak_mv')} mV)"
        if p_assoc is not None
        else "undetected",
        unit="mV / ratio",
        tolerance="upright, >= 95% 1:1 association",
        method=algos.get("p_wave_and_pr", {}).get("method", ""),
        status="PASS" if (p_pol == "upright" and (p_assoc or 0.0) >= 0.95) else "FAIL",
        evidence=f"median_p_ii_peak_mv={summary.get('p_ii_peak_mv')}",
    )

    pr_meas = summary.get("pr_interval_ms")
    metrics["pr_interval_ms"] = _metric_row(
        name="PR Interval",
        target=pr_target,
        measured=pr_meas,
        unit="ms",
        tolerance=f"+/- {pr_tol:.0f} ms",
        method=algos.get("p_wave_and_pr", {}).get("method", ""),
        status=_within(pr_meas, pr_target, pr_tol),
        evidence="Measured from independent Lead II / spatial-RMS P onset to multi-lead QRS onset.",
    )

    qrs_meas = summary.get("qrs_duration_ms")
    metrics["qrs_duration_ms"] = _metric_row(
        name="QRS Duration",
        target=qrs_target,
        measured=qrs_meas,
        unit="ms",
        tolerance=f"+/- {qrs_tol:.0f} ms",
        method=algos.get("qrs_onset_offset_duration", {}).get("method", ""),
        status=_within(qrs_meas, qrs_target, qrs_tol),
        evidence=f"std={summary.get('qrs_duration_std_ms')} ms; Lead II R peak={summary.get('lead_ii_r_mv')} mV.",
    )

    axis_meas = summary.get("frontal_qrs_axis_deg")
    axis_tgt = config.electrical_axis_deg if config is not None else None
    metrics["frontal_qrs_axis_deg"] = _metric_row(
        name="Frontal QRS Electrical Axis",
        target=axis_tgt,
        measured=axis_meas,
        unit="deg",
        tolerance="+/- 15 deg",
        method=algos.get("frontal_qrs_axis", {}).get("method", ""),
        status=_within(axis_meas, axis_tgt, 15.0),
        evidence="Computed strictly from net QRS integrals in Lead I and scaled Lead aVF.",
    )

    qt_meas = summary.get("qt_interval_ms")
    qtcb_meas = summary.get("qtc_bazett_ms")
    qtcf_meas = summary.get("qtc_fridericia_ms")
    expected_qt_ms = (
        round(compute_qt_from_qtc_ms(qtc_target, 60.0 / hr_target, qt_method), 2)
        if (qtc_target and hr_target)
        else None
    )

    metrics["qt_interval_ms"] = _metric_row(
        name="Physical QT Interval (Uncorrected)",
        target=expected_qt_ms,
        measured=qt_meas,
        unit="ms",
        tolerance=f"+/- {qtc_tol:.0f} ms",
        method=algos.get("qt_and_qtc", {}).get("method", ""),
        status=_within(qt_meas, expected_qt_ms, qtc_tol),
        evidence=f"Lepeschkin tangent-intersection reference QT={summary.get('qt_tangent_reference_ms')} ms.",
    )
    metrics["qtc_bazett_ms"] = _metric_row(
        name="QTc (Bazett: QT / sqrt(RR))",
        target=qtc_target if qt_method == "bazett" else "informational (Fridericia selected)",
        measured=qtcb_meas,
        unit="ms",
        tolerance=f"+/- {qtc_tol:.0f} ms" if qt_method == "bazett" else "informational",
        method="Bazett correction computed from independently measured QT and RR",
        status=_within(qtcb_meas, qtc_target, qtc_tol) if qt_method == "bazett" else ("PASS" if qtcb_meas else "FAIL"),
        evidence=f"Selected preset correction method: {qt_method}.",
    )
    metrics["qtc_fridericia_ms"] = _metric_row(
        name="QTc (Fridericia: QT / RR^(1/3))",
        target=qtc_target if qt_method == "fridericia" else "informational (Bazett selected)",
        measured=qtcf_meas,
        unit="ms",
        tolerance=f"+/- {qtc_tol:.0f} ms" if qt_method == "fridericia" else "informational",
        method="Fridericia cube-root correction computed from independently measured QT and RR",
        status=_within(qtcf_meas, qtc_target, qtc_tol) if qt_method == "fridericia" else ("PASS" if qtcf_meas else "FAIL"),
        evidence=f"Selected preset correction method: {qt_method}.",
    )

    prec = summary.get("precordial_r_progression", {})
    v1_rs = prec.get("V1", {}).get("r_to_s", 9.9)
    v5_rs = prec.get("V5", {}).get("r_to_s", 0.0)
    v6_r = prec.get("V6", {}).get("r_mv", 0.0)
    v1_r = prec.get("V1", {}).get("r_mv", 9.9)
    # Apply strict physiological progression assertion on default normal axis; informational if user rotates extreme axis
    normal_axis = axis_tgt is None or (-15.0 <= axis_tgt <= 95.0)
    prog_ok = bool(v1_rs < 1.0 and v5_rs > 1.5 and v6_r > v1_r) if normal_axis else bool(prec)
    metrics["precordial_r_progression"] = _metric_row(
        name="Precordial R-Wave Progression (V1 -> V6)",
        target="V1 R/S < 1.0, V5 R/S > 1.5, V6 R > V1 R" if normal_axis else "informational (rotated axis)",
        measured={k: prec.get(k, {}).get("r_mv") for k in ("V1", "V2", "V3", "V4", "V5", "V6")},
        unit="mV",
        tolerance="monotonic transition V1->V5/V6" if normal_axis else "informational",
        method=algos.get("precordial_r_progression", {}).get("method", ""),
        status="PASS" if prog_ok else "FAIL",
        evidence=f"V1 R/S={v1_rs}, V3 R/S={prec.get('V3', {}).get('r_to_s')}, V5 R/S={v5_rs}",
    )

    image_audit = None
    if clean_png_path is not None and clean_png_path.exists():
        image_audit = audit_ecg_png_independently(
            png_path=clean_png_path,
            expected_geometry=geometry,
            is_clean_mode=True,
        )

    try:
        meta = default_registry.get(pattern_id).metadata
        review_items_raw = list(meta.morphology_review_items)
    except KeyError:
        review_items_raw = [
            "Overall educational morphology realism of P, QRS, ST, and T waves across all 12 leads",
            "Visual appropriateness of waveform slopes and transition smoothness without artificial artifacts",
        ]

    morphology_review_checklist = [
        {
            "id": f"MORPH-{idx + 1:02d}",
            "criterion": item,
            "status": "HUMAN REVIEW REQUIRED",
            "rationale": (
                "Subjective clinical morphology and educational fidelity cannot be certified "
                "by automated numerical interval/amplitude checks alone; requires qualified "
                "clinician / ECG educator review."
            ),
        }
        for idx, item in enumerate(review_items_raw)
    ]

    signal_failed = [k for k, v in metrics.items() if v["status"] == "FAIL"]
    image_failed = (
        [k for k, v in image_audit["checks"].items() if v["status"] == "FAIL"]
        if image_audit is not None
        else []
    )
    automated_status: ValidationStatus = "PASS" if (not signal_failed and not image_failed) else "FAIL"

    return {
        "pattern_id": pattern_id,
        "qt_correction_selected": qt_method,
        "automated_numerical_status": automated_status,
        "clinical_morphology_status": "HUMAN REVIEW REQUIRED",
        "failed_signal_checks": signal_failed,
        "failed_image_checks": image_failed,
        "engineering_tolerances_note": (
            "Automated numerical tolerances (HR +/-1 bpm, PR +/-10 ms, QRS +/-8 ms, QTc +/-12 ms, "
            "limb residuals < 1e-9 mV) are engineering verification bounds for this educational prototype."
        ),
        "integrity": integrity,
        "lead_identities": identities,
        "summary": summary,
        "metrics": metrics,
        "image_audit": image_audit,
        "boundary_alignment": boundary_alignment,
        "morphology_review_checklist": morphology_review_checklist,
        "annotated_evidence": sig.get("annotated_evidence", {}),
        "algorithms": algos,
        "known_limitations": [
            "Single fixed-origin 3D cardiac dipole + documented precordial lead projection is an educational biophysical simplification of torso volume conduction.",
            "Mathematical limb-lead consistency (< 1e-9 mV Einthoven/Goldberger residual) confirms algebraic correctness but does NOT establish clinical validation.",
            "Bazett and Fridericia QTc formulas diverge away from 60 bpm; both values and physical QT are reported explicitly.",
            "Subjective waveform aesthetics and educational suitability remain HUMAN REVIEW REQUIRED until reviewed by qualified clinicians.",
        ],
    }


def validate_simulation_result(
    result: SimulationResult,
    clean_png_path: Path | None = None,
    geometry: EcgPageGeometry = DEFAULT_PAGE_GEOMETRY,
) -> dict[str, Any]:
    """Validate a SimulationResult using strictly its raw waveforms & rendered PNG."""
    return validate_waveforms_and_exports(
        time_s=result.time_s,
        leads_mv=result.leads_mv,
        config=result.config,
        clean_png_path=clean_png_path,
        boundary_alignment=result.boundary_alignment.model_dump(mode="json"),
        geometry=geometry,
    )
