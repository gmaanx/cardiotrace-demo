"""Deterministic artifact export utilities (CSV, JSON, SHA-256 manifest)."""

from __future__ import annotations

import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np

from cardiotrace import LEAD_ORDER, __version__
from .models import SimulationResult


def sha256_file(path: Path) -> str:
    """Compute SHA-256 hex digest of a file on disk."""
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def export_waveforms_csv(result: SimulationResult, path: Path) -> Path:
    """Write time_s and all 12 lead voltages (mV) to CSV with deterministic precision."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header = ["time_s", *LEAD_ORDER]
    time_s = result.time_s
    lead_cols = [result.leads_mv[lead] for lead in LEAD_ORDER]

    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        for idx in range(time_s.size):
            row = [f"{time_s[idx]:.6f}"] + [f"{col[idx]:.12f}" for col in lead_cols]
            writer.writerow(row)
    return path


def load_waveforms_csv(path: Path) -> tuple[np.ndarray, dict[str, np.ndarray]]:
    """Load time_s and 12-lead waveforms (mV) from a CardioTrace waveforms.csv file."""
    with path.open("r", newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        if header[0] != "time_s":
            raise ValueError(f"Expected first CSV column 'time_s', got {header[0]!r}")
        lead_names = header[1:]
        rows = [[float(v) for v in row] for row in reader if row]
    if not rows:
        raise ValueError(f"Waveform CSV is empty: {path}")
    arr = np.asarray(rows, dtype=np.float64)
    time_s = arr[:, 0]
    leads_mv = {name: arr[:, i + 1] for i, name in enumerate(lead_names)}
    return time_s, leads_mv


def export_configuration_json(result: SimulationResult, path: Path) -> Path:
    """Write full validated SimulationConfig and ground-truth reference landmarks."""
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "schema_version": "1.0.0",
        "software_version": __version__,
        "units": {"time": "seconds", "voltage": "millivolts", "sampling_rate": "Hz"},
        "configuration": result.config.model_dump(mode="json"),
        "cycle_budget_ms": result.cycle_budget_ms,
        "boundary_alignment": result.boundary_alignment.model_dump(mode="json"),
        "generator_ground_truth_landmarks": [
            b.model_dump(mode="json") for b in result.ground_truth_beats
        ],
    }
    path.write_text(json.dumps(payload, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return path


def export_manifest_json(
    output_dir: Path,
    result: SimulationResult,
    artifact_files: list[Path],
    extra: dict[str, Any] | None = None,
) -> Path:
    """Write generation_manifest.json with units, seed, software version, and SHA-256 checksums."""
    checksums: dict[str, str] = {}
    for fp in sorted(artifact_files, key=lambda p: p.name):
        if fp.exists():
            checksums[fp.name] = sha256_file(fp)

    manifest = {
        "manifest_version": "1.0.0",
        "software": "CardioTrace ECG Simulation Studio",
        "software_version": __version__,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "educational_disclaimer": (
            "Educational research prototype only. Not a clinical diagnostic device "
            "and not clinically validated."
        ),
        "pattern_id": result.config.pattern_id,
        "sampling_rate_hz": result.config.sampling_rate_hz,
        "duration_s": result.config.duration_s,
        "sample_count": int(result.time_s.size),
        "seed": result.config.seed,
        "units": {
            "time": "s",
            "voltage": "mV",
            "intervals": "ms",
            "paper_speed": "25 mm/s",
            "gain": "10 mm/mV",
            "image_dpi": 300,
        },
        "configuration": result.config.model_dump(mode="json"),
        "sha256_checksums": checksums,
    }
    if extra:
        manifest.update(extra)

    manifest_path = output_dir / "generation_manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest_path
