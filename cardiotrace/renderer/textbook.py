"""Dedicated Matplotlib textbook 12-lead ECG renderer (300 DPI, physical mm calibration).

Produces two strict output modes:
1. Clean textbook ECG (`ecg_clean.png`): pure white paper, fine pink 1 mm grid,
   darker pink 5 mm grid, crisp black traces, standard 1 mV x 200 ms calibration
   pulses, 4x3 lead layout + continuous Lead II rhythm strip, non-overlapping
   lead labels, zero dashboard styling.
2. Annotated technical review ECG (`ecg_annotated.png`): identical physically
   calibrated canvas overlaid with independent signal-derived measurement markers
   (PR, QRS, QT, RR, Lead II R/T amplitude, and V1/V5 precordial progression).
"""

from __future__ import annotations

import io
from pathlib import Path
from typing import Any

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.collections import LineCollection

from cardiotrace import STANDARD_LAYOUT_GRID
from cardiotrace.core.models import SimulationResult
from .geometry import DEFAULT_PAGE_GEOMETRY, EcgPageGeometry

PAPER_WHITE = "#FFFFFF"
GRID_1MM_PINK = "#F4BEC8"
GRID_5MM_PINK = "#DF7B8D"
GRID_BORDER_PINK = "#C95E72"
TRACE_BLACK = "#111111"
LABEL_BLACK = "#141414"

ANNO_BLUE = "#1B5E8A"
ANNO_TEAL = "#0E7A5F"
ANNO_CRIMSON = "#B4232C"
ANNO_AMBER = "#9A5B04"


def _draw_pink_grid(ax: plt.Axes, geom: EcgPageGeometry) -> None:
    """Draw exact 1 mm fine pink and 5 mm bold pink calibration grid lines."""
    gw = geom.grid_width_mm
    gh = geom.grid_height_mm

    minor_segs = []
    for x in range(1, int(round(gw))):
        if x % 5 != 0:
            minor_segs.append([(float(x), 0.0), (float(x), gh)])
    for y in range(1, int(round(gh))):
        if y % 5 != 0:
            minor_segs.append([(0.0, float(y)), (gw, float(y))])

    ax.add_collection(
        LineCollection(
            minor_segs,
            colors=GRID_1MM_PINK,
            linewidths=0.42,
            zorder=1,
            antialiased=False,
        )
    )

    major_segs = []
    for x in range(0, int(round(gw)) + 1, 5):
        major_segs.append([(float(x), 0.0), (float(x), gh)])
    for y in range(0, int(round(gh)) + 1, 5):
        major_segs.append([(0.0, float(y)), (gw, float(y))])

    ax.add_collection(
        LineCollection(
            major_segs,
            colors=GRID_5MM_PINK,
            linewidths=0.88,
            zorder=2,
            antialiased=False,
        )
    )

    border_segs = [
        [(0.0, 0.0), (gw, 0.0)],
        [(gw, 0.0), (gw, gh)],
        [(gw, gh), (0.0, gh)],
        [(0.0, gh), (0.0, 0.0)],
    ]
    ax.add_collection(
        LineCollection(
            border_segs,
            colors=GRID_BORDER_PINK,
            linewidths=1.05,
            zorder=3,
            antialiased=False,
        )
    )


def _draw_calibration_pulses(ax: plt.Axes, geom: EcgPageGeometry) -> None:
    """Draw physically exact 1.0 mV (10 mm) x 200 ms (5 mm) calibration pulses on all 4 rows."""
    x0 = 0.6
    xs = geom.cal_pulse_start_mm
    xe = xs + geom.cal_pulse_width_mm
    x1 = geom.cal_zone_width_mm - 0.6
    h = geom.cal_pulse_height_mm

    for base_y in geom.row_baselines_mm:
        px = [x0, xs, xs, xe, xe, x1]
        py = [base_y, base_y, base_y + h, base_y + h, base_y, base_y]
        ax.plot(
            px,
            py,
            color=TRACE_BLACK,
            linewidth=1.15,
            solid_capstyle="butt",
            solid_joinstyle="miter",
            zorder=5,
        )


def _draw_waveforms_and_labels(
    ax: plt.Axes,
    result: SimulationResult,
    geom: EcgPageGeometry,
) -> None:
    """Draw 4x3 synchronized lead columns, column ticks, labels, and Lead II rhythm strip."""
    time_s = result.time_s
    leads = result.leads_mv
    col_dur = geom.column_duration_s

    for row_idx, row_leads in enumerate(STANDARD_LAYOUT_GRID):
        base_y = geom.row_baselines_mm[row_idx]
        for col_idx, lead_name in enumerate(row_leads):
            t_start = col_idx * col_dur
            t_end = (col_idx + 1) * col_dur

            mask = (time_s >= t_start - 1e-9) & (time_s <= t_end + 1e-9)
            t_seg = time_s[mask]
            v_seg = leads[lead_name][mask]

            x_mm = geom.trace_start_x_mm + t_seg * geom.paper_speed_mm_per_s
            y_mm = base_y + v_seg * geom.gain_mm_per_mv
            ax.plot(
                x_mm,
                y_mm,
                color=TRACE_BLACK,
                linewidth=1.05,
                solid_capstyle="round",
                solid_joinstyle="round",
                zorder=6,
            )

            lx = geom.trace_start_x_mm + t_start * geom.paper_speed_mm_per_s + geom.label_dx_mm
            ly = base_y + geom.label_dy_mm
            ax.text(
                lx,
                ly,
                lead_name,
                fontsize=9.5,
                fontweight="bold",
                fontfamily="DejaVu Sans",
                color=LABEL_BLACK,
                va="center",
                ha="left",
                zorder=8,
                bbox=dict(
                    boxstyle="square,pad=0.12",
                    facecolor=PAPER_WHITE,
                    edgecolor="none",
                    alpha=0.88,
                ),
            )

        for col_idx in range(1, geom.num_columns):
            tx = geom.trace_start_x_mm + col_idx * geom.column_width_mm
            ax.plot([tx, tx], [base_y - 3.6, base_y + 3.6], color=TRACE_BLACK, linewidth=0.85, zorder=7)

    # Row 4: Continuous 10.0 s Lead II rhythm strip
    r_base_y = geom.row_baselines_mm[3]
    mask_r = (time_s >= 0.0) & (time_s <= geom.rhythm_duration_s + 1e-9)
    rx_mm = geom.trace_start_x_mm + time_s[mask_r] * geom.paper_speed_mm_per_s
    ry_mm = r_base_y + leads[geom.rhythm_lead][mask_r] * geom.gain_mm_per_mv
    ax.plot(
        rx_mm,
        ry_mm,
        color=TRACE_BLACK,
        linewidth=1.05,
        solid_capstyle="round",
        solid_joinstyle="round",
        zorder=6,
    )
    ax.text(
        geom.trace_start_x_mm + geom.label_dx_mm,
        r_base_y + geom.label_dy_mm,
        f"{geom.rhythm_lead}  (Rhythm Strip)",
        fontsize=9.2,
        fontweight="bold",
        fontfamily="DejaVu Sans",
        color=LABEL_BLACK,
        va="center",
        ha="left",
        zorder=8,
        bbox=dict(
            boxstyle="square,pad=0.12",
            facecolor=PAPER_WHITE,
            edgecolor="none",
            alpha=0.88,
        ),
    )


def _draw_margin_headers(
    fig: plt.Figure,
    result: SimulationResult,
    geom: EcgPageGeometry,
    annotated: bool,
    measurements: dict[str, Any] | None,
) -> None:
    """Draw minimal textbook technical scale strip in top/bottom margins outside the grid."""
    left_n = geom.grid_left_mm / geom.page_width_mm
    right_n = (geom.grid_left_mm + geom.grid_width_mm) / geom.page_width_mm
    top_y_main = (geom.grid_bottom_mm + geom.grid_height_mm + 9.5) / geom.page_height_mm
    top_y_sub = (geom.grid_bottom_mm + geom.grid_height_mm + 3.6) / geom.page_height_mm
    bot_y = 4.2 / geom.page_height_mm

    if not annotated:
        fig.text(
            left_n,
            top_y_main,
            "12-LEAD ELECTROCARDIOGRAM",
            fontsize=10.5,
            fontweight="bold",
            fontfamily="DejaVu Sans",
            color=LABEL_BLACK,
            ha="left",
            va="center",
        )
        fig.text(
            right_n,
            top_y_main,
            f"25 mm/s   10 mm/mV   {result.config.sampling_rate_hz} Hz   1 mV = 10 mm (200 ms cal)",
            fontsize=8.5,
            fontfamily="DejaVu Sans Mono",
            color="#333333",
            ha="right",
            va="center",
        )
        fig.text(
            left_n,
            top_y_sub,
            "Standard 4x3 + Continuous Lead II Rhythm Strip  |  Synthetic Educational Waveform",
            fontsize=7.6,
            fontfamily="DejaVu Sans",
            color="#555555",
            ha="left",
            va="center",
        )
    else:
        fig.text(
            left_n,
            top_y_main,
            f"TECHNICAL REVIEW — INDEPENDENT SIGNAL MEASUREMENTS  ({result.config.pattern_id})",
            fontsize=9.8,
            fontweight="bold",
            fontfamily="DejaVu Sans",
            color=ANNO_BLUE,
            ha="left",
            va="center",
        )
        summary_str = "25 mm/s  10 mm/mV"
        if measurements:
            s = measurements.get("summary", {})
            parts = []
            if s.get("heart_rate_bpm") is not None:
                parts.append(f"HR {s['heart_rate_bpm']:.1f} bpm")
            if s.get("pr_interval_ms") is not None:
                parts.append(f"PR {s['pr_interval_ms']:.1f} ms")
            if s.get("qrs_duration_ms") is not None:
                parts.append(f"QRS {s['qrs_duration_ms']:.1f} ms")
            if s.get("qt_interval_ms") is not None:
                parts.append(f"QT {s['qt_interval_ms']:.1f} ms")
            if s.get("qtc_bazett_ms") is not None and s.get("qtc_fridericia_ms") is not None:
                parts.append(f"QTcB {s['qtc_bazett_ms']:.1f} / QTcF {s['qtc_fridericia_ms']:.1f} ms")
            if s.get("frontal_qrs_axis_deg") is not None:
                parts.append(f"Axis {s['frontal_qrs_axis_deg']:+.0f} deg")
            summary_str = "  |  ".join(parts)
        fig.text(
            left_n,
            top_y_sub,
            summary_str,
            fontsize=7.5,
            fontfamily="DejaVu Sans Mono",
            color="#1F2933",
            ha="left",
            va="center",
        )

    fig.text(
        left_n,
        bot_y,
        "CardioTrace Educational Research Prototype — Programmatically Synthesized, Not For Clinical Diagnosis",
        fontsize=7.0,
        fontfamily="DejaVu Sans",
        color="#666666",
        ha="left",
        va="center",
    )
    fig.text(
        right_n,
        bot_y,
        f"1 mm = 40 ms / 0.1 mV  |  5 mm = 200 ms / 0.5 mV  |  {geom.dpi} DPI ({geom.page_width_px}x{geom.page_height_px} px)",
        fontsize=7.0,
        fontfamily="DejaVu Sans Mono",
        color="#666666",
        ha="right",
        va="center",
    )


def _draw_technical_annotations(
    ax: plt.Axes,
    geom: EcgPageGeometry,
    measurements: dict[str, Any],
) -> None:
    """Overlay independent signal-derived interval and precordial markers on annotated PNG."""
    evidence = measurements.get("annotated_evidence", {})
    if not evidence:
        return

    # 1. Rhythm strip (Row 4, Lead II): PR, QRS, QT, and RR brackets
    r_base = geom.row_baselines_mm[3]
    beat = evidence.get("rhythm_beat")
    if beat:
        p_on = beat.get("p_onset_s")
        qrs_on = beat.get("qrs_onset_s")
        qrs_off = beat.get("qrs_offset_s")
        t_off = beat.get("t_offset_s")

        for t_val, col in (
            (p_on, ANNO_TEAL),
            (qrs_on, ANNO_BLUE),
            (qrs_off, ANNO_BLUE),
            (t_off, ANNO_AMBER),
        ):
            if t_val is not None and 0.0 <= t_val <= geom.rhythm_duration_s:
                xg = geom.time_to_grid_x_mm(t_val)
                ax.plot([xg, xg], [r_base - 11.5, r_base + 14.5], color=col, lw=0.75, ls="--", alpha=0.85, zorder=9)

        if p_on is not None and qrs_on is not None:
            x1, x2 = geom.time_to_grid_x_mm(p_on), geom.time_to_grid_x_mm(qrs_on)
            yb = r_base + 12.2
            ax.annotate("", xy=(x2, yb), xytext=(x1, yb), arrowprops=dict(arrowstyle="<->", color=ANNO_TEAL, lw=0.9), zorder=10)
            ax.text(
                0.5 * (x1 + x2),
                yb + 1.8,
                f"PR {(qrs_on - p_on)*1000:.0f} ms",
                fontsize=6.8,
                fontweight="bold",
                color=ANNO_TEAL,
                ha="center",
                va="bottom",
                zorder=11,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.90),
            )

        if qrs_on is not None and qrs_off is not None:
            x1, x2 = geom.time_to_grid_x_mm(qrs_on), geom.time_to_grid_x_mm(qrs_off)
            yb = r_base - 8.2
            ax.annotate("", xy=(x2, yb), xytext=(x1, yb), arrowprops=dict(arrowstyle="<->", color=ANNO_BLUE, lw=0.95), zorder=10)
            ax.text(
                0.5 * (x1 + x2),
                yb - 1.2,
                f"QRS {(qrs_off - qrs_on)*1000:.0f} ms",
                fontsize=6.8,
                fontweight="bold",
                color=ANNO_BLUE,
                ha="center",
                va="top",
                zorder=11,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.90),
            )

        if qrs_on is not None and t_off is not None:
            x1, x2 = geom.time_to_grid_x_mm(qrs_on), geom.time_to_grid_x_mm(t_off)
            yb = r_base - 13.8
            ax.annotate("", xy=(x2, yb), xytext=(x1, yb), arrowprops=dict(arrowstyle="<->", color=ANNO_AMBER, lw=0.95), zorder=10)
            ax.text(
                0.5 * (x1 + x2),
                yb - 1.1,
                f"QT {(t_off - qrs_on)*1000:.0f} ms",
                fontsize=6.8,
                fontweight="bold",
                color=ANNO_AMBER,
                ha="center",
                va="top",
                zorder=11,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.90),
            )

    rr_pair = evidence.get("rr_pair")
    if rr_pair and len(rr_pair) == 2:
        x1, x2 = geom.time_to_grid_x_mm(rr_pair[0]), geom.time_to_grid_x_mm(rr_pair[1])
        yb = r_base + 14.0
        ax.annotate("", xy=(x2, yb), xytext=(x1, yb), arrowprops=dict(arrowstyle="<->", color=ANNO_BLUE, lw=0.9), zorder=10)
        rr_ms = (rr_pair[1] - rr_pair[0]) * 1000.0
        ax.text(
            0.5 * (x1 + x2),
            yb + 1.6,
            f"RR {rr_ms:.0f} ms ({60000.0/rr_ms:.1f} bpm)",
            fontsize=6.8,
            fontweight="bold",
            color=ANNO_BLUE,
            ha="center",
            va="bottom",
            zorder=11,
            bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.90),
        )

    # 2. Lead II (Row 1, Col 0 -> 0..2.5 s): mark independent P and R peaks
    ii_ev = evidence.get("lead_ii_beat")
    if ii_ev:
        row1 = geom.row_baselines_mm[1]
        r_t, r_v = ii_ev.get("r_peak_time_s"), ii_ev.get("r_peak_mv")
        p_t, p_v = ii_ev.get("p_peak_time_s"), ii_ev.get("p_peak_mv")
        if r_t is not None and r_v is not None and 0.0 <= r_t <= 2.5:
            xr, yr = geom.time_to_grid_x_mm(r_t), geom.mv_to_grid_y_mm(r_v, 1)
            ax.plot([xr], [yr], marker="o", ms=4.0, color=ANNO_BLUE, zorder=11)
            ax.text(
                xr + 2.2,
                yr + 1.6,
                f"II R={r_v:.2f} mV",
                fontsize=6.6,
                fontweight="bold",
                color=ANNO_BLUE,
                ha="left",
                va="bottom",
                zorder=12,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=ANNO_BLUE, lw=0.45, alpha=0.92),
            )
        if p_t is not None and p_v is not None and 0.0 <= p_t <= 2.5:
            xp, yp = geom.time_to_grid_x_mm(p_t), geom.mv_to_grid_y_mm(p_v, 1)
            ax.plot([xp], [yp], marker="^", ms=3.8, color=ANNO_TEAL, zorder=11)
            ax.text(
                xp - 0.5,
                yp + 3.4,
                f"P={p_v:+.2f} mV",
                fontsize=6.4,
                fontweight="bold",
                color=ANNO_TEAL,
                ha="center",
                va="bottom",
                zorder=12,
                bbox=dict(boxstyle="round,pad=0.10", fc="white", ec="none", alpha=0.90),
            )

    # 3. Precordial R-wave progression markers on V1 (Row 0, Col 2 -> 5.0..7.5 s) and V5 (Row 1, Col 3 -> 7.5..10.0 s)
    for key, row_idx, t_lo, t_hi, tag in (
        ("v1_beat", 0, 5.0, 7.5, "V1"),
        ("v5_beat", 1, 7.5, 10.0, "V5"),
    ):
        ev = evidence.get(key)
        if not ev:
            continue
        r_t, r_v, s_v, rs = ev.get("r_peak_time_s"), ev.get("r_mv"), ev.get("s_mv"), ev.get("r_to_s")
        if r_t is not None and r_v is not None and t_lo <= r_t <= t_hi:
            xr, yr = geom.time_to_grid_x_mm(r_t), geom.mv_to_grid_y_mm(r_v, row_idx)
            ax.plot([xr], [yr], marker="o", ms=3.8, color=ANNO_CRIMSON, zorder=11)
            align_right = xr > 212.0
            ax.text(
                xr - 2.0 if align_right else xr + 2.2,
                yr + 2.2,
                f"{tag} R={r_v:.2f} / S={s_v:.2f} mV (R/S={rs:.2f})",
                fontsize=6.4,
                fontweight="bold",
                color=ANNO_CRIMSON,
                ha="right" if align_right else "left",
                va="bottom",
                zorder=12,
                bbox=dict(boxstyle="round,pad=0.12", fc="white", ec=ANNO_CRIMSON, lw=0.45, alpha=0.92),
            )


def render_ecg_png_bytes(
    result: SimulationResult,
    annotated: bool = False,
    measurements: dict[str, Any] | None = None,
    geometry: EcgPageGeometry = DEFAULT_PAGE_GEOMETRY,
) -> bytes:
    """Render a physically calibrated 300 DPI ECG PNG and return raw PNG bytes."""
    fig = plt.figure(
        figsize=(geometry.page_width_in, geometry.page_height_in),
        dpi=geometry.dpi,
        facecolor=PAPER_WHITE,
    )
    ax = fig.add_axes(geometry.axes_rect_normalized(), facecolor=PAPER_WHITE)
    ax.set_xlim(0.0, geometry.grid_width_mm)
    ax.set_ylim(0.0, geometry.grid_height_mm)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)

    _draw_pink_grid(ax, geometry)
    _draw_calibration_pulses(ax, geometry)
    _draw_waveforms_and_labels(ax, result, geometry)
    _draw_margin_headers(fig, result, geometry, annotated=annotated, measurements=measurements)

    if annotated and measurements:
        _draw_technical_annotations(ax, geometry, measurements)

    buf = io.BytesIO()
    fig.savefig(
        buf,
        format="png",
        dpi=geometry.dpi,
        facecolor=PAPER_WHITE,
        edgecolor="none",
        metadata={
            "Software": "CardioTrace ECG Simulation Studio (Demo Edition)",
            "Description": (
                "Annotated technical review 12-lead ECG (25 mm/s, 10 mm/mV, 300 DPI)"
                if annotated
                else "Clean textbook 12-lead ECG (25 mm/s, 10 mm/mV, 300 DPI)"
            ),
        },
    )
    plt.close(fig)
    return buf.getvalue()


def render_ecg_png(
    result: SimulationResult,
    output_path: Path,
    annotated: bool = False,
    measurements: dict[str, Any] | None = None,
    geometry: EcgPageGeometry = DEFAULT_PAGE_GEOMETRY,
) -> Path:
    """Render and write a physically calibrated 300 DPI ECG PNG to disk."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    raw = render_ecg_png_bytes(
        result=result,
        annotated=annotated,
        measurements=measurements,
        geometry=geometry,
    )
    output_path.write_bytes(raw)
    return output_path
