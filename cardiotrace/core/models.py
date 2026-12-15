"""Validated Pydantic data models for CardioTrace ECG simulation."""

from __future__ import annotations

from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict, Field, model_validator

from .qt import QTCorrectionMethod, check_cycle_feasibility, compute_qt_from_qtc_ms


class DipoleComponentSpec(BaseModel):
    """Single smooth compactly supported 3D cardiac dipole wave sub-component.

    Timing is specified as normalized fractions [start_frac, end_frac] inside the
    owning physiological phase (P, QRS, or ST-T). Direction is specified by a
    frontal-plane electrical angle (degrees, standard ECG hexaxial system where
    0 deg = Lead I, +60 deg = Lead II, +90 deg = aVF, -150 deg = aVR) plus an
    independent sagittal/anterior-posterior Z amplitude (+Z anterior toward V2).
    """

    model_config = ConfigDict(extra="forbid")

    name: str
    start_frac: float = Field(ge=0.0, lt=1.0)
    end_frac: float = Field(gt=0.0, le=1.0)
    frontal_angle_deg: float = Field(ge=-180.0, le=360.0)
    frontal_amplitude_mv: float = Field(ge=0.0, le=5.0)
    z_amplitude_mv: float = Field(ge=-5.0, le=5.0)
    alpha: float = Field(default=2.4, ge=1.5, le=12.0)
    beta: float = Field(default=2.4, ge=1.5, le=12.0)
    rotates_with_axis: bool = True

    @model_validator(mode="after")
    def _validate_window(self) -> DipoleComponentSpec:
        if self.end_frac <= self.start_frac:
            raise ValueError(
                f"DipoleComponentSpec '{self.name}': end_frac ({self.end_frac}) "
                f"must exceed start_frac ({self.start_frac})."
            )
        return self


class MorphologyAdvancedConfig(BaseModel):
    """General shared-source cardiac dipole morphology controls."""

    model_config = ConfigDict(extra="forbid")

    p_duration_ms: float = Field(default=90.0, ge=45.0, le=140.0)
    p_amplitude_mv: float = Field(default=0.16, ge=0.04, le=0.45)
    p_axis_deg: float = Field(default=55.0, ge=-30.0, le=110.0)

    qrs_amplitude_scale: float = Field(default=1.0, ge=0.4, le=2.0)
    terminal_vector_amplitude_mv: float = Field(default=0.14, ge=0.0, le=1.2)
    terminal_vector_angle_deg: float = Field(default=-152.0, ge=-180.0, le=180.0)
    terminal_z_amplitude_mv: float = Field(default=-0.12, ge=-1.0, le=1.0)

    st_displacement_mv: float = Field(default=0.0, ge=-0.4, le=0.4)
    st_axis_deg: float = Field(default=45.0, ge=-180.0, le=180.0)
    st_z_mv: float = Field(default=0.0, ge=-0.4, le=0.4)

    t_amplitude_mv: float = Field(default=0.34, ge=0.05, le=0.90)
    t_axis_deg: float = Field(default=44.0, ge=-180.0, le=180.0)
    t_z_amplitude_mv: float = Field(default=0.22, ge=-0.8, le=0.8)
    t_asymmetry_alpha: float = Field(default=3.6, ge=1.8, le=8.0)
    t_asymmetry_beta: float = Field(default=2.0, ge=1.5, le=8.0)
    t_onset_fraction_of_jt: float = Field(default=0.25, ge=0.05, le=0.55)

    # Optional seeded variability (disabled by default for textbook reproducibility)
    variability_enabled: bool = False
    rr_variability_ms: float = Field(default=0.0, ge=0.0, le=30.0)
    respiratory_amp_mod: float = Field(default=0.0, ge=0.0, le=0.12)
    noise_rms_mv: float = Field(default=0.0, ge=0.0, le=0.05)


class SimulationConfig(BaseModel):
    """Complete, validated, reproducible simulation specification."""

    model_config = ConfigDict(extra="forbid")

    pattern_id: str = Field(default="normal-sinus", min_length=1)
    heart_rate_bpm: float = Field(default=75.0, ge=35.0, le=200.0)
    pr_interval_ms: float = Field(default=160.0, ge=90.0, le=320.0)
    qrs_duration_ms: float = Field(default=90.0, ge=60.0, le=220.0)
    qtc_ms: float = Field(default=420.0, ge=320.0, le=620.0)
    qt_correction: QTCorrectionMethod = "bazett"
    electrical_axis_deg: float = Field(default=45.0, ge=-90.0, le=180.0)

    sampling_rate_hz: int = Field(default=1000, ge=250, le=2000)
    duration_s: float = Field(default=10.0, ge=5.0, le=20.0)
    seed: int = Field(default=42, ge=0, le=2_147_483_647)

    # Reference axis of the underlying preset so electrical_axis_deg rotates QRS consistently
    preset_reference_axis_deg: float = Field(default=45.0, ge=-90.0, le=180.0)

    advanced: MorphologyAdvancedConfig = Field(default_factory=MorphologyAdvancedConfig)

    # Detailed dipole sub-phase templates (populated by registered patterns)
    p_components: list[DipoleComponentSpec] = Field(default_factory=list)
    qrs_components: list[DipoleComponentSpec] = Field(default_factory=list)

    @model_validator(mode="after")
    def _validate_cycle_timing(self) -> SimulationConfig:
        rr_s = 60.0 / self.heart_rate_bpm
        qt_ms = compute_qt_from_qtc_ms(self.qtc_ms, rr_s, self.qt_correction)
        check_cycle_feasibility(
            heart_rate_bpm=self.heart_rate_bpm,
            pr_interval_ms=self.pr_interval_ms,
            p_duration_ms=self.advanced.p_duration_ms,
            qrs_duration_ms=self.qrs_duration_ms,
            qt_ms=qt_ms,
        )
        return self

    @property
    def rr_interval_s(self) -> float:
        return 60.0 / self.heart_rate_bpm

    @property
    def target_qt_ms(self) -> float:
        return compute_qt_from_qtc_ms(self.qtc_ms, self.rr_interval_s, self.qt_correction)


class BeatLandmarks(BaseModel):
    """Generator ground-truth landmarks for a single beat (reference only, never replaces validation)."""

    beat_index: int
    cycle_start_s: float
    p_onset_s: float
    p_peak_s: float
    p_offset_s: float
    qrs_onset_s: float
    qrs_offset_s: float
    t_onset_s: float
    t_peak_s: float
    t_offset_s: float
    rr_s: float


class BoundaryAlignmentReport(BaseModel):
    """Explicit diagnostic report for 2.5-second column join alignment."""

    column_duration_s: float
    boundaries_s: list[float]
    internal_joins_s: list[float]
    phase_offset_s: float
    beats_per_column_exact: float
    exact_whole_beats_per_column: bool
    internal_joins_all_isoelectric: bool
    outer_edges_all_isoelectric: bool
    max_internal_join_rms_mv: float
    max_outer_edge_rms_mv: float
    boundary_details: list[dict[str, Any]]
    policy_note: str


class PatternMetadata(BaseModel):
    """Descriptive clinical and educational metadata for a registered ECG pattern."""

    pattern_id: str
    name: str
    category: str
    summary: str
    educational_notes: str
    review_status: Literal["ENGINEERING_PROTOTYPE_PENDING_CLINICAL_REVIEW"] = (
        "ENGINEERING_PROTOTYPE_PENDING_CLINICAL_REVIEW"
    )
    clinical_targets: dict[str, Any]
    documented_assumptions: list[str]
    morphology_review_items: list[str]


class SimulationResult:
    """In-memory container for a synchronized 12-lead ECG synthesis run."""

    def __init__(
        self,
        config: SimulationConfig,
        time_s: np.ndarray,
        dipole_mv: np.ndarray,
        electrodes_mv: dict[str, np.ndarray],
        leads_mv: dict[str, np.ndarray],
        ground_truth_beats: list[BeatLandmarks],
        boundary_alignment: BoundaryAlignmentReport,
        cycle_budget_ms: dict[str, float],
    ) -> None:
        self.config = config
        self.time_s = time_s
        self.dipole_mv = dipole_mv
        self.electrodes_mv = electrodes_mv
        self.leads_mv = leads_mv
        self.ground_truth_beats = ground_truth_beats
        self.boundary_alignment = boundary_alignment
        self.cycle_budget_ms = cycle_budget_ms
