"""Tests for mathematical 12-lead consistency, WCT physics, determinism, and sampling."""

from __future__ import annotations

import numpy as np

from cardiotrace import LEAD_ORDER
from cardiotrace.core.leads import (
    derive_12_lead_from_electrodes,
    project_dipole_to_electrodes,
    verify_lead_identities,
)
from cardiotrace.core.synthesis import simulate_ecg
from cardiotrace.patterns import default_registry


def test_limb_lead_mathematical_consistency() -> None:
    for hr in (60.0, 75.0, 100.0):
        cfg = default_registry.build_config("normal-sinus", heart_rate_bpm=hr)
        res = simulate_ecg(cfg)
        ident = verify_lead_identities(res.leads_mv)
        assert ident["einthoven_max_residual_mv"] < 1e-9
        assert ident["augmented_max_residual_mv"] < 1e-9
        assert ident["avr_max_residual_mv"] < 1e-9
        assert ident["avl_max_residual_mv"] < 1e-9
        assert ident["avf_max_residual_mv"] < 1e-9
        assert ident["augmented_sum_max_residual_mv"] < 1e-9


def test_wilson_central_terminal_common_mode_rejection() -> None:
    rng = np.random.default_rng(7)
    dipole = rng.normal(0.0, 0.5, size=(500, 3))
    common_mode = 1.5 * np.sin(np.linspace(0.0, 12.0, 500)) + 0.42

    el_zero = project_dipole_to_electrodes(dipole, common_mode_offset_mv=None)
    el_cm = project_dipole_to_electrodes(dipole, common_mode_offset_mv=common_mode)

    leads_zero = derive_12_lead_from_electrodes(el_zero)
    leads_cm = derive_12_lead_from_electrodes(el_cm)

    for lead in LEAD_ORDER:
        max_diff = float(np.max(np.abs(leads_zero[lead] - leads_cm[lead])))
        assert max_diff < 1e-12, f"WCT/bipolar lead {lead} failed common-mode cancellation"


def test_signal_determinism_and_seeded_variability() -> None:
    cfg1 = default_registry.build_config("normal-sinus", seed=101)
    cfg2 = default_registry.build_config("normal-sinus", seed=101)
    r1 = simulate_ecg(cfg1)
    r2 = simulate_ecg(cfg2)
    assert np.array_equal(r1.time_s, r2.time_s)
    for lead in LEAD_ORDER:
        assert np.array_equal(r1.leads_mv[lead], r2.leads_mv[lead])

    var_a1 = default_registry.build_config(
        "normal-sinus",
        seed=55,
        advanced={"variability_enabled": True, "rr_variability_ms": 8.0, "noise_rms_mv": 0.005},
    )
    var_a2 = default_registry.build_config(
        "normal-sinus",
        seed=55,
        advanced={"variability_enabled": True, "rr_variability_ms": 8.0, "noise_rms_mv": 0.005},
    )
    var_b = default_registry.build_config(
        "normal-sinus",
        seed=99,
        advanced={"variability_enabled": True, "rr_variability_ms": 8.0, "noise_rms_mv": 0.005},
    )
    ra1, ra2, rb = simulate_ecg(var_a1), simulate_ecg(var_a2), simulate_ecg(var_b)
    for lead in LEAD_ORDER:
        assert np.array_equal(ra1.leads_mv[lead], ra2.leads_mv[lead])
    assert not np.array_equal(ra1.leads_mv["II"], rb.leads_mv["II"])
    assert verify_lead_identities(ra1.leads_mv)["einthoven_max_residual_mv"] < 1e-9
    assert verify_lead_identities(ra1.leads_mv)["augmented_max_residual_mv"] < 1e-9


def test_sampling_rate_accuracy_and_synchronization() -> None:
    for fs in (500, 1000):
        cfg = default_registry.build_config("normal-sinus", sampling_rate_hz=fs, duration_s=10.0)
        res = simulate_ecg(cfg)
        assert res.time_s.size == fs * 10
        dt = np.diff(res.time_s)
        assert np.allclose(dt, 1.0 / fs, atol=1e-12)
        for lead in LEAD_ORDER:
            assert res.leads_mv[lead].size == res.time_s.size
