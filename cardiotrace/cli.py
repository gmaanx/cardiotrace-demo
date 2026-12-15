"""Standalone one-command CLI for CardioTrace ECG Simulation Studio (Demo Edition).

Runs completely independently of the FastAPI backend and React frontend.

Examples:
    python -m cardiotrace list-patterns
    python -m cardiotrace generate --pattern normal-sinus --output outputs/normal
    python -m cardiotrace validate --input outputs/normal
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from cardiotrace.core.export import (
    export_configuration_json,
    export_manifest_json,
    export_waveforms_csv,
    load_waveforms_csv,
)
from cardiotrace.core.models import SimulationConfig
from cardiotrace.core.synthesis import simulate_ecg
from cardiotrace.patterns import default_registry
from cardiotrace.renderer.geometry import DEFAULT_PAGE_GEOMETRY
from cardiotrace.renderer.textbook import render_ecg_png
from cardiotrace.validation.report import export_measurements_json, export_validation_markdown
from cardiotrace.validation.runner import validate_waveforms_and_exports


def generate_bundle(
    config: SimulationConfig,
    output_dir: Path,
) -> dict[str, Any]:
    """Generate full reproducible ECG output bundle (7 artifacts) into output_dir."""
    output_dir.mkdir(parents=True, exist_ok=True)
    result = simulate_ecg(config)

    clean_png = output_dir / "ecg_clean.png"
    annotated_png = output_dir / "ecg_annotated.png"
    csv_path = output_dir / "waveforms.csv"
    cfg_path = output_dir / "configuration.json"
    meas_path = output_dir / "measurements.json"
    report_path = output_dir / "validation_report.md"

    export_waveforms_csv(result, csv_path)
    export_configuration_json(result, cfg_path)
    render_ecg_png(result, clean_png, annotated=False, geometry=DEFAULT_PAGE_GEOMETRY)

    time_s, leads_mv = load_waveforms_csv(csv_path)
    validation = validate_waveforms_and_exports(
        time_s=time_s,
        leads_mv=leads_mv,
        config=result.config,
        clean_png_path=clean_png,
        boundary_alignment=result.boundary_alignment.model_dump(mode="json"),
        geometry=DEFAULT_PAGE_GEOMETRY,
    )

    render_ecg_png(
        result,
        annotated_png,
        annotated=True,
        measurements=validation,
        geometry=DEFAULT_PAGE_GEOMETRY,
    )

    export_measurements_json(validation, meas_path)
    export_validation_markdown(validation, report_path)

    artifact_files = [clean_png, annotated_png, csv_path, cfg_path, meas_path, report_path]
    manifest_path = export_manifest_json(
        output_dir=output_dir,
        result=result,
        artifact_files=artifact_files,
        extra={
            "page_geometry": DEFAULT_PAGE_GEOMETRY.to_dict(),
            "automated_numerical_status": validation["automated_numerical_status"],
            "clinical_morphology_status": validation["clinical_morphology_status"],
        },
    )

    return {
        "output_dir": str(output_dir),
        "artifacts": [str(p) for p in [*artifact_files, manifest_path]],
        "validation": validation,
    }


def validate_output_directory(input_dir: Path, write_reports: bool = True) -> dict[str, Any]:
    """Independently validate an existing output directory containing waveforms.csv and ecg_clean.png."""
    csv_path = input_dir / "waveforms.csv"
    clean_png = input_dir / "ecg_clean.png"
    cfg_path = input_dir / "configuration.json"

    if not csv_path.exists():
        raise FileNotFoundError(f"Required waveform file not found: {csv_path}")

    time_s, leads_mv = load_waveforms_csv(csv_path)

    config: SimulationConfig | None = None
    boundary_alignment: dict[str, Any] | None = None
    if cfg_path.exists():
        raw_cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        if "configuration" in raw_cfg:
            config = SimulationConfig.model_validate(raw_cfg["configuration"])
        boundary_alignment = raw_cfg.get("boundary_alignment")

    validation = validate_waveforms_and_exports(
        time_s=time_s,
        leads_mv=leads_mv,
        config=config,
        clean_png_path=clean_png if clean_png.exists() else None,
        boundary_alignment=boundary_alignment,
        geometry=DEFAULT_PAGE_GEOMETRY,
    )

    if write_reports:
        export_measurements_json(validation, input_dir / "measurements.json")
        export_validation_markdown(validation, input_dir / "validation_report.md")

    return validation


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="python -m cardiotrace",
        description="CardioTrace ECG Simulation Studio (Demo Edition) — Deterministic 12-Lead ECG CLI",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list-patterns", help="List all registered ECG patterns.")

    gen = sub.add_parser("generate", help="Generate deterministic 12-lead ECG artifacts.")
    gen.add_argument("--pattern", default="normal-sinus", help="Registered pattern ID (default: normal-sinus).")
    gen.add_argument("--output", required=True, type=Path, help="Destination output directory.")
    gen.add_argument("--hr", type=float, default=None, help="Override heart rate (bpm).")
    gen.add_argument("--pr", type=float, default=None, help="Override PR interval (ms).")
    gen.add_argument("--qrs", type=float, default=None, help="Override QRS duration (ms).")
    gen.add_argument("--qtc", type=float, default=None, help="Override QTc interval (ms).")
    gen.add_argument("--qt-correction", choices=["bazett", "fridericia"], default=None, help="QT correction formula.")
    gen.add_argument("--axis", type=float, default=None, help="Override frontal electrical axis (deg).")
    gen.add_argument("--fs", type=int, default=None, help="Override sampling rate (Hz).")
    gen.add_argument("--seed", type=int, default=None, help="Override deterministic seed.")

    val = sub.add_parser("validate", help="Independently validate a generated output directory.")
    val.add_argument("--input", required=True, type=Path, help="Path to generated ECG output directory.")
    val.add_argument("--no-write", action="store_true", help="Do not overwrite measurements.json / validation_report.md.")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.command == "list-patterns":
        for meta in default_registry.list_metadata():
            print(f"{meta.pattern_id:16s} | {meta.name} [{meta.review_status}]")
        return 0

    if args.command == "generate":
        overrides: dict[str, Any] = {}
        if args.hr is not None:
            overrides["heart_rate_bpm"] = args.hr
        if args.pr is not None:
            overrides["pr_interval_ms"] = args.pr
        if args.qrs is not None:
            overrides["qrs_duration_ms"] = args.qrs
        if args.qtc is not None:
            overrides["qtc_ms"] = args.qtc
        if args.qt_correction is not None:
            overrides["qt_correction"] = args.qt_correction
        if args.axis is not None:
            overrides["electrical_axis_deg"] = args.axis
        if args.fs is not None:
            overrides["sampling_rate_hz"] = args.fs
        if args.seed is not None:
            overrides["seed"] = args.seed

        config = default_registry.build_config(args.pattern, **overrides)
        out = generate_bundle(config, args.output)
        v = out["validation"]
        s = v.get("summary", {})
        print(f"Generated CardioTrace bundle -> {args.output}")
        print(f"  Automated Status : {v['automated_numerical_status']}")
        print(f"  Clinical Status  : {v['clinical_morphology_status']}")
        print(
            f"  Measured Summary : HR={s.get('heart_rate_bpm')} bpm | PR={s.get('pr_interval_ms')} ms | "
            f"QRS={s.get('qrs_duration_ms')} ms | QT={s.get('qt_interval_ms')} ms | "
            f"QTcB={s.get('qtc_bazett_ms')} ms | QTcF={s.get('qtc_fridericia_ms')} ms | "
            f"Axis={s.get('frontal_qrs_axis_deg')} deg"
        )
        if v["failed_signal_checks"] or v["failed_image_checks"]:
            print(f"  Failed Signal    : {v['failed_signal_checks']}")
            print(f"  Failed Image     : {v['failed_image_checks']}")
        return 0 if v["automated_numerical_status"] == "PASS" else 2

    if args.command == "validate":
        v = validate_output_directory(args.input, write_reports=not args.no_write)
        s = v.get("summary", {})
        print(f"Validated CardioTrace directory <- {args.input}")
        print(f"  Pattern          : {v['pattern_id']}")
        print(f"  Automated Status : {v['automated_numerical_status']}")
        print(f"  Clinical Status  : {v['clinical_morphology_status']}")
        print(
            f"  Measured Summary : HR={s.get('heart_rate_bpm')} bpm | PR={s.get('pr_interval_ms')} ms | "
            f"QRS={s.get('qrs_duration_ms')} ms | QT={s.get('qt_interval_ms')} ms | "
            f"QTcB={s.get('qtc_bazett_ms')} ms | QTcF={s.get('qtc_fridericia_ms')} ms | "
            f"Axis={s.get('frontal_qrs_axis_deg')} deg"
        )
        if v["failed_signal_checks"] or v["failed_image_checks"]:
            print(f"  Failed Signal    : {v['failed_signal_checks']}")
            print(f"  Failed Image     : {v['failed_image_checks']}")
        return 0 if v["automated_numerical_status"] == "PASS" else 2

    return 1


if __name__ == "__main__":
    sys.exit(main())
