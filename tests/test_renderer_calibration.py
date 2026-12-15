"""Positive and negative tests for 300 DPI PNG calibration and complete-beat boundaries."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from cardiotrace.core.synthesis import simulate_ecg
from cardiotrace.patterns import default_registry
from cardiotrace.renderer.geometry import DEFAULT_PAGE_GEOMETRY
from cardiotrace.renderer.textbook import render_ecg_png
from cardiotrace.validation.image_audit import audit_ecg_png_independently
from cardiotrace.validation.runner import validate_simulation_result


def test_clean_png_calibration_passes_normal_sinus(tmp_path: Path) -> None:
    cfg = default_registry.build_config("normal-sinus")
    res = simulate_ecg(cfg)
    clean_path = tmp_path / "normal_clean.png"
    render_ecg_png(res, clean_path, annotated=False)

    audit = audit_ecg_png_independently(clean_path, DEFAULT_PAGE_GEOMETRY)
    assert audit["all_passed"], f"PNG audit failed: {audit['checks']}"
    assert audit["checks"]["dpi_metadata"]["measured_x"] == 300.0
    assert audit["checks"]["pixel_dimensions"]["measured"] == [3300, 2550]
    assert audit["checks"]["calibration_pulse"]["rows_detected"] == 4
    assert abs(audit["checks"]["calibration_pulse"]["measured_width_ms"] - 200.0) <= 5.0
    assert abs(audit["checks"]["calibration_pulse"]["measured_height_mv"] - 1.0) <= 0.03


def test_annotated_png_preserves_exact_physical_dimensions(tmp_path: Path) -> None:
    cfg = default_registry.build_config("normal-sinus")
    res = simulate_ecg(cfg)
    val = validate_simulation_result(res)
    anno_path = tmp_path / "normal_annotated.png"
    render_ecg_png(res, anno_path, annotated=True, measurements=val)

    img = Image.open(anno_path)
    assert img.size == (3300, 2550)
    assert round(img.info["dpi"][0]) == 300


def test_column_beat_boundaries_no_time_distortion() -> None:
    # 72 bpm => RR = 833.33 ms => exact 3.000 beats per 2.5 s column -> all 5 boundaries isoelectric!
    comm_res = simulate_ecg(default_registry.build_config("normal-sinus", heart_rate_bpm=72.0))
    ba_comm = comm_res.boundary_alignment
    assert ba_comm.exact_whole_beats_per_column is True
    assert ba_comm.beats_per_column_exact == 3.0
    assert ba_comm.internal_joins_all_isoelectric is True
    assert ba_comm.outer_edges_all_isoelectric is True
    assert ba_comm.max_internal_join_rms_mv == 0.0

    # 75 bpm Normal Sinus => 3.125 beats/col -> all 3 internal joins placed cleanly in TP
    ns_res = simulate_ecg(default_registry.build_config("normal-sinus"))
    ba_ns = ns_res.boundary_alignment
    assert ba_ns.exact_whole_beats_per_column is False
    assert ba_ns.internal_joins_all_isoelectric is True
    assert ba_ns.max_internal_join_rms_mv == 0.0

    # Arbitrary rate (83 bpm): never stretches or distorts individual beats
    arb_res = simulate_ecg(default_registry.build_config("normal-sinus", heart_rate_bpm=83.0))
    rr_s = [b.rr_s for b in arb_res.ground_truth_beats]
    assert all(abs(r - (60.0 / 83.0)) < 1e-5 for r in rr_s)


def test_negative_png_corruptions_caught_by_image_auditor(tmp_path: Path) -> None:
    cfg = default_registry.build_config("normal-sinus")
    res = simulate_ecg(cfg)
    base_png = tmp_path / "base.png"
    render_ecg_png(res, base_png, annotated=False)

    # 1. Wrong DPI metadata (150 DPI)
    bad_dpi = tmp_path / "bad_dpi.png"
    Image.open(base_png).save(bad_dpi, dpi=(150, 150))
    a_dpi = audit_ecg_png_independently(bad_dpi)
    assert not a_dpi["all_passed"]
    assert a_dpi["checks"]["dpi_metadata"]["status"] == "FAIL"

    # 2. Horizontal aspect distortion
    bad_aspect = tmp_path / "bad_aspect.png"
    Image.open(base_png).resize((2800, 2550)).save(bad_aspect, dpi=(300, 300))
    a_asp = audit_ecg_png_independently(bad_aspect)
    assert not a_asp["all_passed"]
    assert a_asp["checks"]["pixel_dimensions"]["status"] == "FAIL"
    assert a_asp["checks"]["grid_5mm_spacing"]["status"] == "FAIL"

    # 3. Dark-tinted paper margins
    bad_bg = tmp_path / "bad_bg.png"
    arr = np.asarray(Image.open(base_png).convert("RGB")).copy()
    arr[:30, :30, :] = [20, 24, 22]
    Image.fromarray(arr).save(bad_bg, dpi=(300, 300))
    a_bg = audit_ecg_png_independently(bad_bg)
    assert not a_bg["all_passed"]
    assert a_bg["checks"]["paper_white_background"]["status"] == "FAIL"

    # 4. Erased calibration pulses
    no_cal = tmp_path / "no_cal.png"
    arr2 = np.asarray(Image.open(base_png).convert("RGB")).copy()
    x0_px, _ = DEFAULT_PAGE_GEOMETRY.grid_mm_to_image_px(0.5, 0.0)
    x1_px, _ = DEFAULT_PAGE_GEOMETRY.grid_mm_to_image_px(9.5, 0.0)
    arr2[:, int(x0_px) : int(x1_px), :] = 255
    Image.fromarray(arr2).save(no_cal, dpi=(300, 300))
    a_cal = audit_ecg_png_independently(no_cal)
    assert not a_cal["all_passed"]
    assert a_cal["checks"]["calibration_pulse"]["status"] == "FAIL"
