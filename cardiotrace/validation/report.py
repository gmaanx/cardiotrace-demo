"""Machine-readable JSON and human-readable Markdown validation report writers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any


def export_measurements_json(validation_result: dict[str, Any], path: Path) -> Path:
    """Write machine-readable validation results (measurements.json)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(validation_result, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    return path


def _fmt_val(val: Any) -> str:
    if val is None:
        return "N/A"
    if isinstance(val, float):
        if abs(val) > 0 and abs(val) < 1e-4:
            return f"{val:.3e}"
        return f"{val:.3f}"
    if isinstance(val, dict):
        return ", ".join(f"{k}={_fmt_val(v)}" for k, v in val.items())
    return str(val)


def format_validation_markdown(validation_result: dict[str, Any]) -> str:
    """Render a comprehensive human-readable Markdown validation report."""
    lines: list[str] = []
    pid = validation_result.get("pattern_id", "unknown")
    auto_status = validation_result.get("automated_numerical_status", "FAIL")
    clin_status = validation_result.get("clinical_morphology_status", "HUMAN REVIEW REQUIRED")
    qt_method = validation_result.get("qt_correction_selected", "bazett")

    lines.append(f"# CardioTrace Independent Validation Report — `{pid}`")
    lines.append("")
    lines.append("> **Educational Prototype Disclaimer**: Automated numerical checks verify signal-derived metrics and physical export calibration. They do **not** constitute clinical validation or regulatory clearance.")
    lines.append("")
    lines.append("## Executive Status Summary")
    lines.append("")
    lines.append(f"- **Automated Signal & Calibration Status**: `{auto_status}`")
    lines.append(f"- **Clinical Morphology Review Status**: `{clin_status}`")
    lines.append(f"- **Selected QT Correction Convention**: `{qt_method}` (both Bazett and Fridericia measured explicitly)")
    lines.append(f"- **Failed Signal Checks**: `{validation_result.get('failed_signal_checks', [])}`")
    lines.append(f"- **Failed Image Calibration Checks**: `{validation_result.get('failed_image_checks', [])}`")
    lines.append("")
    lines.append(f"*{validation_result.get('engineering_tolerances_note', '')}*")
    lines.append("")

    lines.append("## 1. Independent Signal-Derived Measurements")
    lines.append("")
    lines.append("| Metric | Target | Measured | Units | Tolerance | Status | Method / Evidence |")
    lines.append("|---|---|---|---|---|---|---|")
    for row in validation_result.get("metrics", {}).values():
        method_ev = f"{row['method']} — {row['evidence']}" if row.get("evidence") else row["method"]
        method_ev = method_ev.replace("|", "/")
        lines.append(
            f"| {row['name']} | {_fmt_val(row['target'])} | {_fmt_val(row['measured'])} | "
            f"{row['unit']} | {row['tolerance']} | **{row['status']}** | {method_ev} |"
        )
    lines.append("")

    img_audit = validation_result.get("image_audit")
    if img_audit:
        lines.append(f"## 2. Independent Export Image Calibration Audit (`{img_audit.get('file')}`)")
        lines.append("")
        lines.append("| Calibration Check | Target | Measured | Status |")
        lines.append("|---|---|---|---|")
        for key, chk in img_audit.get("checks", {}).items():
            target = chk.get("target") or chk.get("target_px") or (
                f"{chk.get('target_width_ms')} ms x {chk.get('target_height_mv')} mV"
                if "target_width_ms" in chk
                else ""
            )
            meas_parts = {
                k: v for k, v in chk.items() if k.startswith("measured") or k in ("empty_regions", "colliding_leads", "top_edge_ink_px", "bottom_edge_ink_px", "rows_detected")
            }
            lines.append(f"| `{key}` | {_fmt_val(target)} | {_fmt_val(meas_parts)} | **{chk['status']}** |")
        lines.append("")

    ba = validation_result.get("boundary_alignment")
    if ba:
        lines.append("## 3. Column Join & Complete-Beat Boundary Analysis")
        lines.append("")
        lines.append(f"- **Beats per 2.5 s column**: `{ba.get('beats_per_column_exact')}` (exact whole beats: `{ba.get('exact_whole_beats_per_column')}`)")
        lines.append(f"- **Internal column joins all isoelectric**: `{ba.get('internal_joins_all_isoelectric')}` (max RMS: `{ba.get('max_internal_join_rms_mv')} mV`)")
        lines.append(f"- **Outer edges (0 s, 10 s) all isoelectric**: `{ba.get('outer_edges_all_isoelectric')}` (max RMS: `{ba.get('max_outer_edge_rms_mv')} mV`)")
        lines.append(f"- **Policy note**: {ba.get('policy_note')}")
        lines.append("")

    lines.append("## 4. Clinical Morphology Review Checklist (Human Expert Required)")
    lines.append("")
    lines.append("| ID | Morphology Feature | Status | Rationale |")
    lines.append("|---|---|---|---|")
    for item in validation_result.get("morphology_review_checklist", []):
        lines.append(
            f"| `{item['id']}` | {item['criterion']} | **{item['status']}** | {item['rationale']} |"
        )
    lines.append("")

    lines.append("## 5. Independent Measurement Methods & Known Limitations")
    lines.append("")
    for key, info in validation_result.get("algorithms", {}).items():
        lines.append(f"- **`{key}`**: {info.get('method')} *Limitation*: {info.get('limitations')}")
    lines.append("")
    lines.append("### Global Known Limitations")
    for lim in validation_result.get("known_limitations", []):
        lines.append(f"- {lim}")
    lines.append("")

    return "\n".join(lines)


def export_validation_markdown(validation_result: dict[str, Any], path: Path) -> Path:
    """Write human-readable validation_report.md to disk."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(format_validation_markdown(validation_result), encoding="utf-8")
    return path
