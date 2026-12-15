"""Negative corruption tests proving the independent validator catches real signal defects."""

from __future__ import annotations

import numpy as np

from cardiotrace.core.synthesis import simulate_ecg
from cardiotrace.patterns import default_registry
from cardiotrace.validation.runner import validate_waveforms_and_exports


def _fresh_normal():
    cfg = default_registry.build_config("normal-sinus")
    res = simulate_ecg(cfg)
    leads = {k: v.copy() for k, v in res.leads_mv.items()}
    return cfg, res.time_s.copy(), leads


def test_negative_corrupted_einthoven_detected() -> None:
    cfg, t, leads = _fresh_normal()
    leads["II"] = leads["II"] + 0.015
    val = validate_waveforms_and_exports(t, leads, config=cfg)
    assert val["automated_numerical_status"] == "FAIL"
    assert "einthoven_residual" in val["failed_signal_checks"]
    assert val["lead_identities"]["einthoven_max_residual_mv"] >= 0.014


def test_negative_corrupted_augmented_lead_detected() -> None:
    cfg, t, leads = _fresh_normal()
    leads["aVR"] = leads["aVR"] + 0.02
    val = validate_waveforms_and_exports(t, leads, config=cfg)
    assert val["automated_numerical_status"] == "FAIL"
    assert "augmented_lead_residuals" in val["failed_signal_checks"]


def test_negative_nan_injection_detected() -> None:
    cfg, t, leads = _fresh_normal()
    leads["V2"][1234] = np.nan
    val = validate_waveforms_and_exports(t, leads, config=cfg)
    assert val["automated_numerical_status"] == "FAIL"
    assert "numerical_stability" in val["failed_signal_checks"]


def test_negative_step_discontinuity_detected() -> None:
    cfg, t, leads = _fresh_normal()
    leads["V4"][2500:] += 0.65
    val = validate_waveforms_and_exports(t, leads, config=cfg)
    assert val["automated_numerical_status"] == "FAIL"
    assert "signal_continuity" in val["failed_signal_checks"]


def test_negative_rail_clipping_detected() -> None:
    cfg, t, leads = _fresh_normal()
    leads["II"] = np.clip(leads["II"], -0.30, 0.30)
    val = validate_waveforms_and_exports(t, leads, config=cfg)
    assert val["automated_numerical_status"] == "FAIL"
    assert "signal_clipping" in val["failed_signal_checks"]


def test_negative_validator_measures_signal_not_config() -> None:
    """Stretch timestamps by 1.25x so true HR becomes 60 bpm while passing 75 bpm config."""
    cfg, t, leads = _fresh_normal()
    stretched_t = t * 1.25  # Actual RR becomes 1000 ms => HR = 60.0 bpm
    val = validate_waveforms_and_exports(stretched_t, leads, config=cfg)
    assert val["automated_numerical_status"] == "FAIL"
    assert "heart_rate_bpm" in val["failed_signal_checks"]
    assert abs(val["summary"]["heart_rate_bpm"] - 60.0) < 1.0


def test_clinical_morphology_never_auto_passes() -> None:
    cfg, t, leads = _fresh_normal()
    val = validate_waveforms_and_exports(t, leads, config=cfg)
    assert val["automated_numerical_status"] == "PASS"
    assert val["clinical_morphology_status"] == "HUMAN REVIEW REQUIRED"
    assert len(val["morphology_review_checklist"]) >= 3
    assert all(item["status"] == "HUMAN REVIEW REQUIRED" for item in val["morphology_review_checklist"])
