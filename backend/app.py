"""FastAPI backend for CardioTrace ECG Simulation Studio (Demo Edition).

Thin local API layer wrapping the decoupled `cardiotrace` scientific Python core.
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
import tempfile
from collections import OrderedDict
from pathlib import Path
from typing import Any

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from cardiotrace import LEAD_ORDER, __version__
from cardiotrace.core.models import QTCorrectionMethod, SimulationConfig
from cardiotrace.core.synthesis import simulate_ecg
from cardiotrace.patterns import default_registry
from cardiotrace.renderer.geometry import DEFAULT_PAGE_GEOMETRY
from cardiotrace.renderer.textbook import render_ecg_png, render_ecg_png_bytes
from cardiotrace.validation.report import format_validation_markdown
from cardiotrace.validation.runner import validate_simulation_result

MAX_CACHE_ENTRIES = 24


class AdvancedOverrideRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    p_duration_ms: float | None = None
    p_amplitude_mv: float | None = None
    p_axis_deg: float | None = None
    qrs_amplitude_scale: float | None = None
    terminal_vector_amplitude_mv: float | None = None
    terminal_vector_angle_deg: float | None = None
    terminal_z_amplitude_mv: float | None = None
    st_displacement_mv: float | None = None
    t_amplitude_mv: float | None = None
    t_axis_deg: float | None = None
    t_asymmetry_alpha: float | None = None
    t_asymmetry_beta: float | None = None
    variability_enabled: bool | None = None
    rr_variability_ms: float | None = None
    respiratory_amp_mod: float | None = None
    noise_rms_mv: float | None = None


class GenerateRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    pattern_id: str = Field(default="normal-sinus")
    heart_rate_bpm: float | None = None
    pr_interval_ms: float | None = None
    qrs_duration_ms: float | None = None
    qtc_ms: float | None = None
    qt_correction: QTCorrectionMethod | None = None
    electrical_axis_deg: float | None = None
    sampling_rate_hz: int | None = None
    seed: int | None = None
    advanced: AdvancedOverrideRequest | None = None


class CachedRun:
    def __init__(
        self,
        run_id: str,
        config: SimulationConfig,
        clean_png: bytes,
        annotated_png: bytes,
        csv_text: str,
        validation: dict[str, Any],
        report_md: str,
        cycle_budget_ms: dict[str, float],
        boundary_alignment: dict[str, Any],
        ground_truth_beats: list[dict[str, Any]],
        signal_preview: dict[str, Any],
    ) -> None:
        self.run_id = run_id
        self.config = config
        self.clean_png = clean_png
        self.annotated_png = annotated_png
        self.csv_text = csv_text
        self.validation = validation
        self.report_md = report_md
        self.cycle_budget_ms = cycle_budget_ms
        self.boundary_alignment = boundary_alignment
        self.ground_truth_beats = ground_truth_beats
        self.signal_preview = signal_preview


_RUN_CACHE: OrderedDict[str, CachedRun] = OrderedDict()


def _config_to_run_id(config: SimulationConfig) -> str:
    raw = json.dumps(config.model_dump(mode="json"), sort_keys=True).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()[:16]


def _build_csv_text(time_s: Any, leads_mv: dict[str, Any]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["time_s", *LEAD_ORDER])
    cols = [leads_mv[l] for l in LEAD_ORDER]
    for i in range(len(time_s)):
        writer.writerow([f"{time_s[i]:.6f}"] + [f"{c[i]:.12f}" for c in cols])
    return buf.getvalue()


def _execute_and_cache(config: SimulationConfig) -> CachedRun:
    run_id = _config_to_run_id(config)
    if run_id in _RUN_CACHE:
        _RUN_CACHE.move_to_end(run_id)
        return _RUN_CACHE[run_id]

    result = simulate_ecg(config)

    with tempfile.TemporaryDirectory() as tmp:
        clean_path = Path(tmp) / "ecg_clean.png"
        render_ecg_png(result, clean_path, annotated=False, geometry=DEFAULT_PAGE_GEOMETRY)
        clean_png = clean_path.read_bytes()
        validation = validate_simulation_result(
            result=result,
            clean_png_path=clean_path,
            geometry=DEFAULT_PAGE_GEOMETRY,
        )

    annotated_png = render_ecg_png_bytes(
        result=result,
        annotated=True,
        measurements=validation,
        geometry=DEFAULT_PAGE_GEOMETRY,
    )
    csv_text = _build_csv_text(result.time_s, result.leads_mv)
    report_md = format_validation_markdown(validation)

    signal_preview = {
        "sampling_rate_hz": config.sampling_rate_hz,
        "duration_s": config.duration_s,
        "sample_count": int(result.time_s.size),
        "leads": list(LEAD_ORDER),
    }

    cached = CachedRun(
        run_id=run_id,
        config=config,
        clean_png=clean_png,
        annotated_png=annotated_png,
        csv_text=csv_text,
        validation=validation,
        report_md=report_md,
        cycle_budget_ms=result.cycle_budget_ms,
        boundary_alignment=result.boundary_alignment.model_dump(mode="json"),
        ground_truth_beats=[b.model_dump(mode="json") for b in result.ground_truth_beats],
        signal_preview=signal_preview,
    )
    _RUN_CACHE[run_id] = cached
    while len(_RUN_CACHE) > MAX_CACHE_ENTRIES:
        _RUN_CACHE.popitem(last=False)
    return cached


def _format_run_response(run: CachedRun) -> dict[str, Any]:
    return {
        "run_id": run.run_id,
        "software_version": __version__,
        "configuration": run.config.model_dump(mode="json"),
        "cycle_budget_ms": run.cycle_budget_ms,
        "boundary_alignment": run.boundary_alignment,
        "page_geometry": DEFAULT_PAGE_GEOMETRY.to_dict(),
        "signal_meta": run.signal_preview,
        "validation": run.validation,
        "report_markdown": run.report_md,
        "urls": {
            "clean_png": f"/api/runs/{run.run_id}/ecg_clean.png",
            "annotated_png": f"/api/runs/{run.run_id}/ecg_annotated.png",
            "waveforms_csv": f"/api/runs/{run.run_id}/waveforms.csv",
            "bundle_json": f"/api/runs/{run.run_id}/bundle.json",
            "report_md": f"/api/runs/{run.run_id}/validation_report.md",
        },
        "clean_png_sha256": hashlib.sha256(run.clean_png).hexdigest(),
        "annotated_png_sha256": hashlib.sha256(run.annotated_png).hexdigest(),
    }


app = FastAPI(
    title="CardioTrace ECG Simulation Studio API (Demo Edition)",
    version=__version__,
    description="Deterministic 12-lead ECG synthesis, calibrated rendering, and independent validation API.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://127.0.0.1:5173",
        "http://localhost:5173",
        "http://127.0.0.1:8000",
        "http://localhost:8000",
    ],
    allow_credentials=False,
    allow_methods=["GET", "POST"],
    allow_headers=["*"],
)


@app.get("/api/health")
def health() -> dict[str, Any]:
    return {
        "status": "ok",
        "software": "CardioTrace ECG Simulation Studio (Demo Edition)",
        "version": __version__,
        "patterns_registered": default_registry.list_ids(),
    }


@app.get("/api/patterns")
def list_patterns() -> dict[str, Any]:
    items = []
    for meta in default_registry.list_metadata():
        default_cfg = default_registry.build_config(meta.pattern_id)
        run = _execute_and_cache(default_cfg)
        items.append(
            {
                "metadata": meta.model_dump(mode="json"),
                "default_config": default_cfg.model_dump(mode="json"),
                "preview_run_id": run.run_id,
                "preview_clean_png_url": f"/api/runs/{run.run_id}/ecg_clean.png",
                "preview_annotated_png_url": f"/api/runs/{run.run_id}/ecg_annotated.png",
                "automated_numerical_status": run.validation["automated_numerical_status"],
                "clinical_morphology_status": run.validation["clinical_morphology_status"],
                "measured_summary": run.validation["summary"],
            }
        )
    return {"patterns": items}


@app.post("/api/generate")
def generate_ecg(req: GenerateRequest) -> dict[str, Any]:
    overrides: dict[str, Any] = {}
    for field_name in (
        "heart_rate_bpm",
        "pr_interval_ms",
        "qrs_duration_ms",
        "qtc_ms",
        "qt_correction",
        "electrical_axis_deg",
        "sampling_rate_hz",
        "seed",
    ):
        val = getattr(req, field_name)
        if val is not None:
            overrides[field_name] = val

    if req.advanced is not None:
        adv_dict = {k: v for k, v in req.advanced.model_dump().items() if v is not None}
        if adv_dict:
            overrides["advanced"] = adv_dict

    try:
        config = default_registry.build_config(req.pattern_id, **overrides)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except (ValidationError, ValueError) as exc:
        if isinstance(exc, ValidationError):
            msgs = "; ".join(e.get("msg", str(e)) for e in exc.errors())
            raise HTTPException(status_code=422, detail=msgs) from exc
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    run = _execute_and_cache(config)
    return _format_run_response(run)


def _get_run_or_404(run_id: str) -> CachedRun:
    run = _RUN_CACHE.get(run_id)
    if run is None:
        raise HTTPException(status_code=404, detail=f"Simulation run '{run_id}' not found in cache.")
    _RUN_CACHE.move_to_end(run_id)
    return run


@app.get("/api/runs/{run_id}/ecg_clean.png")
def download_clean_png(run_id: str) -> Response:
    run = _get_run_or_404(run_id)
    return Response(
        content=run.clean_png,
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="cardiotrace_{run.config.pattern_id}_{run_id}_clean.png"',
            "Cache-Control": "public, max-age=3600",
        },
    )


@app.get("/api/runs/{run_id}/ecg_annotated.png")
def download_annotated_png(run_id: str) -> Response:
    run = _get_run_or_404(run_id)
    return Response(
        content=run.annotated_png,
        media_type="image/png",
        headers={
            "Content-Disposition": f'inline; filename="cardiotrace_{run.config.pattern_id}_{run_id}_annotated.png"',
            "Cache-Control": "public, max-age=3600",
        },
    )


@app.get("/api/runs/{run_id}/waveforms.csv")
def download_waveforms_csv(run_id: str) -> Response:
    run = _get_run_or_404(run_id)
    return Response(
        content=run.csv_text.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="cardiotrace_{run.config.pattern_id}_{run_id}_waveforms.csv"',
        },
    )


@app.get("/api/runs/{run_id}/bundle.json")
def download_bundle_json(run_id: str) -> Response:
    run = _get_run_or_404(run_id)
    payload = {
        "run_id": run.run_id,
        "software_version": __version__,
        "configuration": run.config.model_dump(mode="json"),
        "page_geometry": DEFAULT_PAGE_GEOMETRY.to_dict(),
        "cycle_budget_ms": run.cycle_budget_ms,
        "boundary_alignment": run.boundary_alignment,
        "validation": run.validation,
        "generator_ground_truth_landmarks": run.ground_truth_beats,
    }
    return Response(
        content=(json.dumps(payload, indent=2, sort_keys=True) + "\n").encode("utf-8"),
        media_type="application/json; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="cardiotrace_{run.config.pattern_id}_{run_id}_bundle.json"',
        },
    )


@app.get("/api/runs/{run_id}/validation_report.md")
def download_validation_report(run_id: str) -> Response:
    run = _get_run_or_404(run_id)
    return Response(
        content=run.report_md.encode("utf-8"),
        media_type="text/markdown; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="cardiotrace_{run.config.pattern_id}_{run_id}_validation_report.md"',
        },
    )


_DIST_DIR = Path(__file__).resolve().parent.parent / "frontend" / "dist"
if _DIST_DIR.exists() and (_DIST_DIR / "index.html").exists():
    app.mount("/", StaticFiles(directory=str(_DIST_DIR), html=True), name="frontend")
