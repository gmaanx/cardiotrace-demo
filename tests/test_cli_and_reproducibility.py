"""Tests for standalone CLI execution, all 7 artifacts, SHA-256 manifests, and reproducibility."""

from __future__ import annotations

import json
from pathlib import Path

from cardiotrace.cli import main
from cardiotrace.core.export import sha256_file

EXPECTED_FILES = {
    "ecg_clean.png",
    "ecg_annotated.png",
    "waveforms.csv",
    "configuration.json",
    "measurements.json",
    "validation_report.md",
    "generation_manifest.json",
}


def test_cli_generate_and_validate_normal_sinus(tmp_path: Path) -> None:
    out_dir = tmp_path / "normal"
    rc_gen = main(["generate", "--pattern", "normal-sinus", "--output", str(out_dir)])
    assert rc_gen == 0

    present = {p.name for p in out_dir.iterdir() if p.is_file()}
    assert EXPECTED_FILES.issubset(present)

    manifest = json.loads((out_dir / "generation_manifest.json").read_text(encoding="utf-8"))
    assert manifest["sampling_rate_hz"] == 1000
    assert manifest["seed"] == 42
    assert manifest["automated_numerical_status"] == "PASS"
    assert manifest["clinical_morphology_status"] == "HUMAN REVIEW REQUIRED"

    for fname, expected_hash in manifest["sha256_checksums"].items():
        assert sha256_file(out_dir / fname) == expected_hash

    rc_val = main(["validate", "--input", str(out_dir), "--no-write"])
    assert rc_val == 0


def test_cli_export_reproducibility_identical_runs(tmp_path: Path) -> None:
    dir_a = tmp_path / "run_a"
    dir_b = tmp_path / "run_b"
    assert main(["generate", "--pattern", "normal-sinus", "--output", str(dir_a)]) == 0
    assert main(["generate", "--pattern", "normal-sinus", "--output", str(dir_b)]) == 0

    assert sha256_file(dir_a / "waveforms.csv") == sha256_file(dir_b / "waveforms.csv")
    assert sha256_file(dir_a / "configuration.json") == sha256_file(dir_b / "configuration.json")
    assert sha256_file(dir_a / "measurements.json") == sha256_file(dir_b / "measurements.json")


def test_cli_validate_returns_nonzero_on_corrupted_csv(tmp_path: Path) -> None:
    out_dir = tmp_path / "corrupt"
    assert main(["generate", "--pattern", "normal-sinus", "--output", str(out_dir)]) == 0

    csv_path = out_dir / "waveforms.csv"
    lines = csv_path.read_text(encoding="utf-8").splitlines()
    cols = lines[500].split(",")
    cols[2] = f"{float(cols[2]) + 0.15:.12f}"
    lines[500] = ",".join(cols)
    csv_path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    rc_val = main(["validate", "--input", str(out_dir)])
    assert rc_val == 2
