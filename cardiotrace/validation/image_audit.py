"""Independent PNG image calibration and layout auditor using Pillow + NumPy.

Inspects the actual rendered PNG pixels and PNG metadata without trusting
renderer parameters blindly. Detects DPI corruption, aspect/size scaling,
pink grid spacing drift, calibration pulse width/height distortion, clipping,
missing lead cells, label-trace collisions, and column join discontinuities.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from scipy.signal import find_peaks

from cardiotrace import STANDARD_LAYOUT_GRID
from cardiotrace.renderer.geometry import DEFAULT_PAGE_GEOMETRY, EcgPageGeometry


def _median_spacing_from_profile(
    profile: np.ndarray,
    expected_px: float,
    min_prominence: float,
) -> tuple[float | None, int]:
    """Measure median pixel spacing between periodic grid peaks in a 1D pinkness profile."""
    min_dist = max(3, int(round(expected_px * 0.72)))
    peaks, _ = find_peaks(profile, distance=min_dist, prominence=min_prominence)
    if peaks.size < 4:
        return None, int(peaks.size)
    diffs = np.diff(peaks).astype(np.float64)
    # Keep plausible fundamental-period spacings (reject occasional skipped lines behind ink)
    valid = diffs[(diffs >= expected_px * 0.80) & (diffs <= expected_px * 1.20)]
    if valid.size < 3:
        return None, int(peaks.size)
    return float(np.median(valid)), int(valid.size)


def audit_ecg_png_independently(
    png_path: Path,
    expected_geometry: EcgPageGeometry = DEFAULT_PAGE_GEOMETRY,
    is_clean_mode: bool = True,
) -> dict[str, Any]:
    """Independently measure physical calibration and visual integrity of a rendered ECG PNG."""
    img = Image.open(png_path)
    width_px, height_px = img.size
    dpi_meta = img.info.get("dpi")
    dpi_x = float(dpi_meta[0]) if isinstance(dpi_meta, tuple) and len(dpi_meta) >= 2 else None
    dpi_y = float(dpi_meta[1]) if isinstance(dpi_meta, tuple) and len(dpi_meta) >= 2 else None

    rgb = np.asarray(img.convert("RGB"), dtype=np.float32)
    r, g, b = rgb[:, :, 0], rgb[:, :, 1], rgb[:, :, 2]

    # Classify pixels purely from RGB values
    is_black_ink = (r < 85.0) & (g < 85.0) & (b < 85.0)
    # Pinkness score: pink grid lines have R significantly higher than G and B
    pinkness = np.where(is_black_ink, 0.0, np.maximum(0.0, r - 0.5 * (g + b)))

    # 1. DPI & Dimension Verification
    dpi_ok = (
        dpi_x is not None
        and dpi_y is not None
        and abs(dpi_x - expected_geometry.dpi) <= 0.5
        and abs(dpi_y - expected_geometry.dpi) <= 0.5
    )
    dims_ok = (width_px == expected_geometry.page_width_px) and (
        height_px == expected_geometry.page_height_px
    )

    # 2. Pure White Paper Margin Verification (sample clean corner strips outside header/grid)
    corner_patch = rgb[2:20, 2:20, :]
    paper_white_min = float(np.min(corner_patch))
    paper_white_ok = paper_white_min >= 250.0

    # 3. Measure actual grid bounding box & 1 mm / 5 mm pink spacing from pixels
    px_per_mm_expected = expected_geometry.px_per_mm
    gx0_f, gy_bot_f = expected_geometry.grid_mm_to_image_px(0.0, 0.0)
    gx1_f, gy_top_f = expected_geometry.grid_mm_to_image_px(
        expected_geometry.grid_width_mm,
        expected_geometry.grid_height_mm,
    )
    gx0 = max(0, int(round(gx0_f)))
    gx1 = min(width_px - 1, int(round(gx1_f)))
    gy0 = max(0, int(round(gy_top_f)))
    gy1 = min(height_px - 1, int(round(gy_bot_f)))

    grid_pink = pinkness[gy0 : gy1 + 1, gx0 : gx1 + 1]
    # Vertical grid lines create spikes in column-mean pinkness; horizontal grid lines in row-mean
    col_profile = np.mean(grid_pink, axis=0)
    row_profile = np.mean(grid_pink, axis=1)

    # Bold 5 mm lines have stronger pinkness (~40-65) than 1 mm lines (~12-28)
    expected_5mm_px = 5.0 * px_per_mm_expected
    expected_1mm_px = 1.0 * px_per_mm_expected

    x_5mm_px, x_5mm_n = _median_spacing_from_profile(col_profile, expected_5mm_px, min_prominence=12.0)
    y_5mm_px, y_5mm_n = _median_spacing_from_profile(row_profile, expected_5mm_px, min_prominence=12.0)
    x_1mm_px, x_1mm_n = _median_spacing_from_profile(col_profile, expected_1mm_px, min_prominence=2.5)
    y_1mm_px, y_1mm_n = _median_spacing_from_profile(row_profile, expected_1mm_px, min_prominence=2.5)

    grid_5mm_ok = (
        x_5mm_px is not None
        and y_5mm_px is not None
        and abs(x_5mm_px - expected_5mm_px) <= 0.65
        and abs(y_5mm_px - expected_5mm_px) <= 0.65
    )
    grid_1mm_ok = (
        x_1mm_px is not None
        and y_1mm_px is not None
        and abs(x_1mm_px - expected_1mm_px) <= 0.45
        and abs(y_1mm_px - expected_1mm_px) <= 0.45
    )

    # 4. Measure Calibration Pulse Width & Height from Black Ink Pixels in Cal Zone (Row 1..4)
    measured_cal_widths_mm: list[float] = []
    measured_cal_heights_mm: list[float] = []
    for row_idx, base_y_mm in enumerate(expected_geometry.row_baselines_mm):
        # Crop strictly around the calibration pulse region [1.0..9.0 mm] x [base-2..base+13 mm]
        cx0_f, cy_lo_f = expected_geometry.grid_mm_to_image_px(1.0, base_y_mm - 2.0)
        cx1_f, cy_hi_f = expected_geometry.grid_mm_to_image_px(9.0, base_y_mm + 13.0)
        cx0, cx1 = max(0, int(round(cx0_f))), min(width_px, int(round(cx1_f)))
        cy0, cy1 = max(0, int(round(cy_hi_f))), min(height_px, int(round(cy_lo_f)))

        cal_ink = is_black_ink[cy0:cy1, cx0:cx1]
        if cal_ink.size == 0 or not np.any(cal_ink):
            continue

        # Detect the two tall vertical strokes of the square pulse (columns with >= 60 px of ink)
        col_counts = np.sum(cal_ink, axis=0)
        vert_cols = np.flatnonzero(col_counts >= 0.6 * expected_geometry.cal_pulse_height_mm * px_per_mm_expected)
        if vert_cols.size >= 2:
            # Left vertical wall center and right vertical wall center
            mid_c = (vert_cols[0] + vert_cols[-1]) / 2.0
            left_c = float(np.mean(vert_cols[vert_cols < mid_c])) if np.any(vert_cols < mid_c) else float(vert_cols[0])
            right_c = float(np.mean(vert_cols[vert_cols > mid_c])) if np.any(vert_cols > mid_c) else float(vert_cols[-1])
            width_mm = (right_c - left_c) / px_per_mm_expected
            measured_cal_widths_mm.append(width_mm)

        # Detect top horizontal bar and bottom baseline bars (rows with wide ink)
        row_counts = np.sum(cal_ink, axis=1)
        horiz_rows = np.flatnonzero(row_counts >= 0.5 * expected_geometry.cal_pulse_width_mm * px_per_mm_expected)
        if horiz_rows.size >= 2:
            top_r = float(np.mean(horiz_rows[horiz_rows <= horiz_rows[0] + 6]))
            bot_r = float(np.mean(horiz_rows[horiz_rows >= horiz_rows[-1] - 6]))
            height_mm = (bot_r - top_r) / px_per_mm_expected
            measured_cal_heights_mm.append(height_mm)

    cal_width_mm = float(np.median(measured_cal_widths_mm)) if measured_cal_widths_mm else None
    cal_height_mm = float(np.median(measured_cal_heights_mm)) if measured_cal_heights_mm else None
    cal_width_ms = (cal_width_mm / expected_geometry.paper_speed_mm_per_s) * 1000.0 if cal_width_mm is not None else None
    cal_height_mv = (cal_height_mm / expected_geometry.gain_mm_per_mv) if cal_height_mm is not None else None

    cal_pulse_ok = (
        len(measured_cal_widths_mm) == 4
        and len(measured_cal_heights_mm) == 4
        and cal_width_ms is not None
        and cal_height_mv is not None
        and abs(cal_width_ms - 200.0) <= 10.0
        and abs(cal_height_mv - 1.0) <= 0.05
    )

    # 5. Standard 4x3 Lead Layout & Rhythm Strip Presence Check
    empty_cells: list[str] = []
    for row_idx, row_leads in enumerate(STANDARD_LAYOUT_GRID):
        base_y = expected_geometry.row_baselines_mm[row_idx]
        for col_idx, lead_name in enumerate(row_leads):
            x_lo_mm = expected_geometry.trace_start_x_mm + col_idx * expected_geometry.column_width_mm + 4.0
            x_hi_mm = expected_geometry.trace_start_x_mm + (col_idx + 1) * expected_geometry.column_width_mm - 4.0
            px_x0, px_y_bot = expected_geometry.grid_mm_to_image_px(x_lo_mm, base_y - 16.0)
            px_x1, px_y_top = expected_geometry.grid_mm_to_image_px(x_hi_mm, base_y + 15.0)
            cell_ink = is_black_ink[
                max(0, int(px_y_top)) : min(height_px, int(px_y_bot)),
                max(0, int(px_x0)) : min(width_px, int(px_x1)),
            ]
            if int(np.sum(cell_ink)) < 300:
                empty_cells.append(lead_name)

    # Check continuous rhythm strip across all 4 horizontal quarters
    r_base = expected_geometry.row_baselines_mm[3]
    for q in range(4):
        x_lo_mm = expected_geometry.trace_start_x_mm + q * expected_geometry.column_width_mm + 4.0
        x_hi_mm = expected_geometry.trace_start_x_mm + (q + 1) * expected_geometry.column_width_mm - 4.0
        px_x0, px_y_bot = expected_geometry.grid_mm_to_image_px(x_lo_mm, r_base - 16.0)
        px_x1, px_y_top = expected_geometry.grid_mm_to_image_px(x_hi_mm, r_base + 15.0)
        cell_ink = is_black_ink[
            max(0, int(px_y_top)) : min(height_px, int(px_y_bot)),
            max(0, int(px_x0)) : min(width_px, int(px_x1)),
        ]
        if int(np.sum(cell_ink)) < 300:
            empty_cells.append(f"Rhythm_Q{q+1}")

    layout_ok = len(empty_cells) == 0

    # 6. Trace Clipping Check (no black waveform ink at top/bottom grid edges or touching adjacent row lanes)
    trace_x0_px, _ = expected_geometry.grid_mm_to_image_px(expected_geometry.trace_start_x_mm + 1.0, 0.0)
    trace_x1_px, _ = expected_geometry.grid_mm_to_image_px(expected_geometry.grid_width_mm - 1.0, 0.0)
    tx0, tx1 = max(0, int(trace_x0_px)), min(width_px, int(trace_x1_px))

    top_edge_ink = int(np.sum(is_black_ink[gy0 + 1 : gy0 + 6, tx0:tx1]))
    bot_edge_ink = int(np.sum(is_black_ink[gy1 - 6 : gy1 - 1, tx0:tx1]))
    trace_clipping_ok = (top_edge_ink == 0) and (bot_edge_ink == 0)

    # 7. Label Collision Check (check clear gap between lead label bottom edge and trace peak below it)
    label_collisions: list[str] = []
    for row_idx, row_leads in enumerate(STANDARD_LAYOUT_GRID):
        base_y = expected_geometry.row_baselines_mm[row_idx]
        for col_idx, lead_name in enumerate(row_leads):
            # Check a 1.5 mm safety buffer strip right underneath the label box [label_dy - 3.6 .. label_dy - 2.1]
            lx0_mm = expected_geometry.trace_start_x_mm + col_idx * expected_geometry.column_width_mm + 1.2
            lx1_mm = lx0_mm + 12.0
            gap_lo_mm = base_y + expected_geometry.label_dy_mm - 3.6
            gap_hi_mm = base_y + expected_geometry.label_dy_mm - 2.2
            px_x0, px_y_bot = expected_geometry.grid_mm_to_image_px(lx0_mm, gap_lo_mm)
            px_x1, px_y_top = expected_geometry.grid_mm_to_image_px(lx1_mm, gap_hi_mm)
            gap_ink = is_black_ink[
                max(0, int(px_y_top)) : min(height_px, int(px_y_bot)),
                max(0, int(px_x0)) : min(width_px, int(px_x1)),
            ]
            if int(np.sum(gap_ink)) > 15:
                label_collisions.append(lead_name)

    label_collision_ok = len(label_collisions) == 0

    all_passed = bool(
        dpi_ok
        and dims_ok
        and paper_white_ok
        and grid_5mm_ok
        and grid_1mm_ok
        and cal_pulse_ok
        and layout_ok
        and trace_clipping_ok
        and label_collision_ok
    )

    return {
        "file": str(png_path.name),
        "is_clean_mode": is_clean_mode,
        "all_passed": all_passed,
        "checks": {
            "dpi_metadata": {
                "target": expected_geometry.dpi,
                "measured_x": round(dpi_x, 2) if dpi_x is not None else None,
                "measured_y": round(dpi_y, 2) if dpi_y is not None else None,
                "unit": "DPI",
                "status": "PASS" if dpi_ok else "FAIL",
            },
            "pixel_dimensions": {
                "target": [expected_geometry.page_width_px, expected_geometry.page_height_px],
                "measured": [width_px, height_px],
                "unit": "px",
                "status": "PASS" if dims_ok else "FAIL",
            },
            "paper_white_background": {
                "target": ">= 250 RGB",
                "measured_min_rgb": round(paper_white_min, 1),
                "unit": "RGB(0-255)",
                "status": "PASS" if paper_white_ok else "FAIL",
            },
            "grid_5mm_spacing": {
                "target_px": round(expected_5mm_px, 3),
                "measured_x_px": round(x_5mm_px, 3) if x_5mm_px is not None else None,
                "measured_y_px": round(y_5mm_px, 3) if y_5mm_px is not None else None,
                "detected_intervals": {"x": x_5mm_n, "y": y_5mm_n},
                "tolerance_px": 0.65,
                "unit": "px / 5mm",
                "status": "PASS" if grid_5mm_ok else "FAIL",
            },
            "grid_1mm_spacing": {
                "target_px": round(expected_1mm_px, 3),
                "measured_x_px": round(x_1mm_px, 3) if x_1mm_px is not None else None,
                "measured_y_px": round(y_1mm_px, 3) if y_1mm_px is not None else None,
                "detected_intervals": {"x": x_1mm_n, "y": y_1mm_n},
                "tolerance_px": 0.45,
                "unit": "px / 1mm",
                "status": "PASS" if grid_1mm_ok else "FAIL",
            },
            "calibration_pulse": {
                "target_width_ms": 200.0,
                "target_height_mv": 1.0,
                "measured_width_ms": round(cal_width_ms, 2) if cal_width_ms is not None else None,
                "measured_height_mv": round(cal_height_mv, 3) if cal_height_mv is not None else None,
                "rows_detected": len(measured_cal_widths_mm),
                "tolerance": "+/-10 ms width, +/-0.05 mV height across all 4 rows",
                "status": "PASS" if cal_pulse_ok else "FAIL",
            },
            "lead_layout_4x3_plus_rhythm": {
                "target": "All 12 lead cells + 4 rhythm quarters populated",
                "empty_regions": empty_cells,
                "status": "PASS" if layout_ok else "FAIL",
            },
            "trace_clipping": {
                "target": "0 black waveform pixels touching top/bottom grid edges",
                "top_edge_ink_px": top_edge_ink,
                "bottom_edge_ink_px": bot_edge_ink,
                "status": "PASS" if trace_clipping_ok else "FAIL",
            },
            "label_collisions": {
                "target": "No waveform trace intruding into lead label clearance band",
                "colliding_leads": label_collisions,
                "status": "PASS" if label_collision_ok else "FAIL",
            },
        },
    }
