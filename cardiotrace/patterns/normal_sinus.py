"""Normal Sinus Rhythm (75 bpm educational reference preset)."""

from __future__ import annotations

from cardiotrace.core.models import (
    DipoleComponentSpec,
    MorphologyAdvancedConfig,
    PatternMetadata,
    SimulationConfig,
)
from .registry import default_registry

NORMAL_SINUS_METADATA = PatternMetadata(
    pattern_id="normal-sinus",
    name="Normal Sinus Rhythm",
    category="Sinus Rhythms",
    summary=(
        "Reference adult normal sinus rhythm at 75 bpm with physiological PR (160 ms), "
        "narrow QRS (90 ms), normal QTc (420 ms Bazett), upright P waves in Lead II, "
        "normal frontal axis (+45 deg), and smooth precordial R-wave progression (V1-V6)."
    ),
    educational_notes=(
        "Demonstrates standard atrial depolarization directed leftward and inferiorly "
        "(upright P in I, II, aVF; inverted in aVR), rapid His-Purkinje ventricular "
        "depolarization with initial septal q/r, dominant leftward-inferior-posterior LV "
        "activation producing smooth R-wave progression across V1-V6 (transition near V3-V4), "
        "and concordant asymmetric ventricular repolarization."
    ),
    clinical_targets={
        "heart_rate_bpm": {"target": 75.0, "tolerance": 1.0, "unit": "bpm"},
        "pr_interval_ms": {"target": 160.0, "tolerance": 10.0, "unit": "ms"},
        "qrs_duration_ms": {"target": 90.0, "tolerance": 8.0, "unit": "ms"},
        "qtc_ms": {"target": 420.0, "tolerance": 12.0, "unit": "ms", "method": "bazett"},
        "p_polarity_lead_ii": "upright",
        "p_to_qrs_association": "1:1 before every QRS",
        "precordial_r_progression": "increasing R/S from V1 to V5-V6",
    },
    documented_assumptions=[
        "Educational reference modeling targets; not a claim of clinical validation.",
        "Frontal QRS axis modeled at +45 deg with concordant T-wave axis at +44 deg.",
        "P wave modeled as two overlapping atrial sub-vectors (right atrial early anterior, left atrial late posterior) yielding upright P in II and subtle biphasic P in V1.",
        "At 75 bpm (RR = 800 ms), 2.5 s columns equal 3.125 beats; global phase alignment places all 3 internal column joins (2.5 s, 5.0 s, 7.5 s) cleanly in the isoelectric TP segment without distorting time.",
    ],
    morphology_review_items=[
        "Overall textbook visual realism of P-QRS-T contour across all 12 leads",
        "Natural asymmetric T-wave contour (gradual upslope, steeper downslope) without artificial Gaussian appearance",
        "Physiological precordial R-wave progression and V3-V4 transition appearance",
        "Appropriate limb-lead polarity concordance (upright I/II/aVF, inverted aVR)",
    ],
)


def make_normal_sinus_config() -> SimulationConfig:
    """Create the default Normal Sinus Rhythm SimulationConfig."""
    return SimulationConfig(
        pattern_id="normal-sinus",
        heart_rate_bpm=75.0,
        pr_interval_ms=160.0,
        qrs_duration_ms=90.0,
        qtc_ms=420.0,
        qt_correction="bazett",
        electrical_axis_deg=45.0,
        preset_reference_axis_deg=45.0,
        sampling_rate_hz=1000,
        duration_s=10.0,
        seed=42,
        advanced=MorphologyAdvancedConfig(
            p_duration_ms=90.0,
            p_amplitude_mv=0.16,
            p_axis_deg=55.0,
            qrs_amplitude_scale=1.0,
            terminal_vector_amplitude_mv=0.14,
            terminal_vector_angle_deg=-152.0,
            terminal_z_amplitude_mv=-0.12,
            st_displacement_mv=0.0,
            st_axis_deg=45.0,
            st_z_mv=0.0,
            t_amplitude_mv=0.34,
            t_axis_deg=44.0,
            t_z_amplitude_mv=0.22,
            t_asymmetry_alpha=3.6,
            t_asymmetry_beta=2.0,
            t_onset_fraction_of_jt=0.25,
        ),
        p_components=[
            DipoleComponentSpec(
                name="right_atrial",
                start_frac=0.0,
                end_frac=0.72,
                frontal_angle_deg=62.0,
                frontal_amplitude_mv=0.11,
                z_amplitude_mv=0.06,
                alpha=2.4,
                beta=2.4,
                rotates_with_axis=False,
            ),
            DipoleComponentSpec(
                name="left_atrial",
                start_frac=0.28,
                end_frac=1.0,
                frontal_angle_deg=44.0,
                frontal_amplitude_mv=0.085,
                z_amplitude_mv=-0.045,
                alpha=2.4,
                beta=2.4,
                rotates_with_axis=False,
            ),
        ],
        qrs_components=[
            DipoleComponentSpec(
                name="septal_initial",
                start_frac=0.00,
                end_frac=0.30,
                frontal_angle_deg=-125.0,
                frontal_amplitude_mv=0.14,
                z_amplitude_mv=0.18,
                alpha=1.9,
                beta=2.2,
                rotates_with_axis=True,
            ),
            DipoleComponentSpec(
                name="early_apical_lv",
                start_frac=0.12,
                end_frac=0.58,
                frontal_angle_deg=38.0,
                frontal_amplitude_mv=0.60,
                z_amplitude_mv=0.36,
                alpha=2.1,
                beta=2.2,
                rotates_with_axis=True,
            ),
            DipoleComponentSpec(
                name="main_lv_freewall",
                start_frac=0.20,
                end_frac=0.80,
                frontal_angle_deg=48.0,
                frontal_amplitude_mv=1.12,
                z_amplitude_mv=-0.96,
                alpha=2.1,
                beta=2.2,
                rotates_with_axis=True,
            ),
            DipoleComponentSpec(
                name="terminal_main",
                start_frac=0.62,
                end_frac=1.00,
                frontal_angle_deg=-152.0,
                frontal_amplitude_mv=0.14,
                z_amplitude_mv=-0.12,
                alpha=2.0,
                beta=2.2,
                rotates_with_axis=True,
            ),
        ],
    )


default_registry.register(NORMAL_SINUS_METADATA, make_normal_sinus_config)
