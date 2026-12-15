"""Tests for Normal Sinus preset, configurable overrides, QT formulas, and parameter validation."""

from __future__ import annotations

import math

import pytest
from pydantic import ValidationError

from cardiotrace.core.qt import (
    compute_qt_from_qtc_ms,
    compute_qtc_bazett_ms,
    compute_qtc_fridericia_ms,
)
from cardiotrace.core.synthesis import simulate_ecg
from cardiotrace.patterns import default_registry
from cardiotrace.validation.runner import validate_simulation_result


def test_qt_correction_formulas_exact() -> None:
    # At 75 bpm, RR = 0.8 s; Bazett QTc = 420 ms => QT = 420 * sqrt(0.8) = 375.65942 ms
    rr_s = 0.8
    qt_ms = compute_qt_from_qtc_ms(420.0, rr_s, "bazett")
    assert math.isclose(qt_ms, 375.65942021996, rel_tol=1e-7)
    assert math.isclose(compute_qtc_bazett_ms(qt_ms, rr_s), 420.0, rel_tol=1e-9)

    qtcf = compute_qtc_fridericia_ms(qt_ms, rr_s)
    assert math.isclose(qtcf, qt_ms / (rr_s ** (1.0 / 3.0)), rel_tol=1e-9)
    assert qtcf < 420.0  # Bazett and Fridericia diverge away from 60 bpm
    assert math.isclose(compute_qt_from_qtc_ms(qtcf, rr_s, "fridericia"), qt_ms, rel_tol=1e-9)


def test_normal_sinus_preset_passes_independent_validation() -> None:
    cfg = default_registry.build_config("normal-sinus")
    res = simulate_ecg(cfg)
    val = validate_simulation_result(res)

    assert val["automated_numerical_status"] == "PASS", f"Failed: {val['failed_signal_checks']}"
    assert val["clinical_morphology_status"] == "HUMAN REVIEW REQUIRED"
    s = val["summary"]
    assert 74.0 <= s["heart_rate_bpm"] <= 76.0
    assert 150.0 <= s["pr_interval_ms"] <= 170.0
    assert 82.0 <= s["qrs_duration_ms"] <= 98.0
    assert 408.0 <= s["qtc_bazett_ms"] <= 432.0
    assert 30.0 <= s["frontal_qrs_axis_deg"] <= 60.0
    assert s["p_polarity_lead_ii"] == "upright"
    assert s["p_to_qrs_association_ratio"] >= 0.95
    prec = s["precordial_r_progression"]
    assert prec["V1"]["r_to_s"] < 0.8
    assert prec["V5"]["r_to_s"] > 1.5
    assert prec["V6"]["r_mv"] > prec["V1"]["r_mv"]


def test_configurable_rate_axis_and_fridericia_mode() -> None:
    cfg = default_registry.build_config(
        "normal-sinus",
        heart_rate_bpm=90.0,
        pr_interval_ms=150.0,
        qrs_duration_ms=96.0,
        qtc_ms=410.0,
        qt_correction="fridericia",
        electrical_axis_deg=15.0,
    )
    res = simulate_ecg(cfg)
    val = validate_simulation_result(res)
    assert val["automated_numerical_status"] == "PASS", f"Failed: {val['failed_signal_checks']}"
    s = val["summary"]
    assert abs(s["heart_rate_bpm"] - 90.0) <= 1.0
    assert abs(s["qtc_fridericia_ms"] - 410.0) <= 12.0
    assert abs(s["frontal_qrs_axis_deg"] - 15.0) <= 15.0


def test_invalid_parameters_and_cycle_overlap_rejected() -> None:
    with pytest.raises(KeyError):
        default_registry.build_config("nonexistent-pattern")

    with pytest.raises(ValidationError):
        default_registry.build_config("normal-sinus", heart_rate_bpm=320.0)

    with pytest.raises(ValidationError, match="overlap"):
        default_registry.build_config("normal-sinus", heart_rate_bpm=165.0, pr_interval_ms=220.0, qtc_ms=520.0)

    with pytest.raises(ValidationError, match="PR interval"):
        default_registry.build_config("normal-sinus", pr_interval_ms=92.0, advanced={"p_duration_ms": 90.0})
