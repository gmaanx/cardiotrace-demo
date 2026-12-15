"""Core deterministic cardiac source synthesis, lead derivation, QT math, and exports."""

from .leads import (
    ELECTRODE_NAMES,
    LIMB_LEAD_NAMES,
    PRECORDIAL_LEAD_NAMES,
    derive_12_lead_from_electrodes,
    project_dipole_to_electrodes,
    verify_lead_identities,
)
from .models import (
    BeatLandmarks,
    BoundaryAlignmentReport,
    DipoleComponentSpec,
    MorphologyAdvancedConfig,
    PatternMetadata,
    QTCorrectionMethod,
    SimulationConfig,
    SimulationResult,
)
from .qt import (
    check_cycle_feasibility,
    compute_qt_from_qtc_ms,
    compute_qtc_bazett_ms,
    compute_qtc_fridericia_ms,
    compute_qtc_ms,
)
from .synthesis import simulate_ecg

__all__ = [
    "ELECTRODE_NAMES",
    "LIMB_LEAD_NAMES",
    "PRECORDIAL_LEAD_NAMES",
    "BeatLandmarks",
    "BoundaryAlignmentReport",
    "DipoleComponentSpec",
    "MorphologyAdvancedConfig",
    "PatternMetadata",
    "QTCorrectionMethod",
    "SimulationConfig",
    "SimulationResult",
    "check_cycle_feasibility",
    "compute_qt_from_qtc_ms",
    "compute_qtc_bazett_ms",
    "compute_qtc_fridericia_ms",
    "compute_qtc_ms",
    "derive_12_lead_from_electrodes",
    "project_dipole_to_electrodes",
    "simulate_ecg",
    "verify_lead_identities",
]
