# CardioTrace Independent Validation Report — `normal-sinus`

> **Educational Prototype Disclaimer**: Automated numerical checks verify signal-derived metrics and physical export calibration. They do **not** constitute clinical validation or regulatory clearance.

## Executive Status Summary

- **Automated Signal & Calibration Status**: `PASS`
- **Clinical Morphology Review Status**: `HUMAN REVIEW REQUIRED`
- **Selected QT Correction Convention**: `bazett` (both Bazett and Fridericia measured explicitly)
- **Failed Signal Checks**: `[]`
- **Failed Image Calibration Checks**: `[]`

*Automated numerical tolerances (HR +/-1 bpm, PR +/-10 ms, QRS +/-8 ms, QTc +/-12 ms, limb residuals < 1e-9 mV) are engineering verification bounds for this educational prototype.*

## 1. Independent Signal-Derived Measurements

| Metric | Target | Measured | Units | Tolerance | Status | Method / Evidence |
|---|---|---|---|---|---|---|
| Numerical Stability (No NaN/Inf) | 0 NaN/Inf values | finite | boolean | exact | **PASS** | numpy.isfinite scan over time_s and all 12 leads — sample_count=10000, sampling_rate_hz=1000.0 |
| 12-Lead Timebase Synchronization | Identical length & uniform dt | True | boolean | dt jitter <= 1% | **PASS** | Monotonic uniform time-step & equal-length verification across all 12 leads — dt_max_jitter_s=1.2212453270876722e-15 |
| Signal Continuity (No Step Discontinuities) | max_step < 0.25 mV & max |dV/dt| < 350 mV/s | 94.538 | mV/s | < 350 mV/s | **PASS** | Sample-to-sample first-difference continuity check across all 12 leads — max_step_mv=0.094538 |
| Waveform Clipping Check | No rail saturation or lane overflow (> 2.3 mV) | none | mV | <= 2.3 mV, < 8 flat rail samples | **PASS** | Flat-rail run-length & lane amplitude ceiling scan across all 12 leads — max_abs_voltage_mv=1.399092 |
| Einthoven Law Residual (II - I - III) | < 1e-9 | 1.000e-12 | mV | < 1e-9 mV | **PASS** | Sample-wise maximum absolute deviation for Einthoven (II - I - III) and Goldberger (aVR + (I+II)/2, aVL - (I-III)/2, aVF - (II+III)/2, aVR+aVL+aVF). — Proves algebraic limb-lead consistency only; does not prove physiological accuracy. |
| Goldberger Augmented Lead Residuals | < 1e-9 | 1.000e-12 | mV | < 1e-9 mV | **PASS** | max(/aVR+(I+II)/2/, /aVL-(I-III)/2/, /aVF-(II+III)/2/, /aVR+aVL+aVF/) — aVR=5.000444502911705e-13, aVL=5.000444502911705e-13, aVF=5.000444502911705e-13, sum=1.0001999228848035e-12 |
| Heart Rate | 75.000 | 75.000 | bpm | +/- 1.0 bpm | **PASS** | Multi-lead 12-channel spatial derivative energy (45 ms moving average) peak detection with 260 ms refractory period and spatial-RMS anchor refinement. — Detected 12 interior beats; RR=800.0 ms (std=0.0 ms). |
| RR Interval | 800.000 | 800.000 | ms | +/- 10 ms | **PASS** | Median interval between consecutive multi-lead spatial-RMS QRS anchors — rr_std_ms=0.0 |
| Lead II P-Wave Polarity & 1:1 Association | upright before every QRS (ratio >= 0.95) | upright (100% associated, peak 0.1307 mV) | mV / ratio | upright, >= 95% 1:1 association | **PASS** | Pre-QRS window search in Lead II referenced to local quietest baseline; P onset located by backward walk to spatial-RMS and Lead II baseline return. — median_p_ii_peak_mv=0.1307 |
| PR Interval | 160.000 | 155.000 | ms | +/- 10 ms | **PASS** | Pre-QRS window search in Lead II referenced to local quietest baseline; P onset located by backward walk to spatial-RMS and Lead II baseline return. — Measured from independent Lead II / spatial-RMS P onset to multi-lead QRS onset. |
| QRS Duration | 90.000 | 90.000 | ms | +/- 8 ms | **PASS** | Global 12-lead spatial RMS voltage and spatial velocity (dV/dt) core identification; backward walk from first active depolarization lobe to onset and forward walk from last active lobe to sustained low-velocity J-point. — std=0.0 ms; Lead II R peak=1.3991 mV. |
| Frontal QRS Electrical Axis | 45.000 | 45.660 | deg | +/- 15 deg | **PASS** | Net area-weighted frontal vector angle atan2(2/sqrt(3) * sum(aVF), sum(I)) computed across independently delineated QRS complexes. — Computed strictly from net QRS integrals in Lead I and scaled Lead aVF. |
| Physical QT Interval (Uncorrected) | 375.660 | 377.000 | ms | +/- 12 ms | **PASS** | Global 12-lead spatial-RMS T-wave peak detection followed by forward walk to baseline return (primary) alongside Lepeschkin steepest-descent tangent intersection (reference). Computes both Bazett (QT/sqrt(RR)) and Fridericia (QT/RR^(1/3)) explicitly. — Lepeschkin tangent-intersection reference QT=368.497 ms. |
| QTc (Bazett: QT / sqrt(RR)) | 420.000 | 421.499 | ms | +/- 12 ms | **PASS** | Bazett correction computed from independently measured QT and RR — Selected preset correction method: bazett. |
| QTc (Fridericia: QT / RR^(1/3)) | informational (Bazett selected) | 406.111 | ms | informational | **PASS** | Fridericia cube-root correction computed from independently measured QT and RR — Selected preset correction method: bazett. |
| Precordial R-Wave Progression (V1 -> V6) | V1 R/S < 1.0, V5 R/S > 1.5, V6 R > V1 R | V1=0.218, V2=0.324, V3=0.485, V4=0.926, V5=1.167, V6=1.228 | mV | monotonic transition V1->V5/V6 | **PASS** | Independent peak positive R and peak negative S amplitude extraction per precordial lead (V1-V6) inside delineated [QRS_on, QRS_off]. — V1 R/S=0.174, V3 R/S=1.113, V5 R/S=6.994 |

## 2. Independent Export Image Calibration Audit (`ecg_clean.png`)

| Calibration Check | Target | Measured | Status |
|---|---|---|---|
| `dpi_metadata` | 300 | measured_x=300.000, measured_y=300.000 | **PASS** |
| `pixel_dimensions` | [3300, 2550] | measured=[3300, 2550] | **PASS** |
| `paper_white_background` | >= 250 RGB | measured_min_rgb=255.000 | **PASS** |
| `grid_5mm_spacing` | 59.055 | measured_x_px=59.000, measured_y_px=59.000 | **PASS** |
| `grid_1mm_spacing` | 11.811 | measured_x_px=12.000, measured_y_px=12.000 | **PASS** |
| `calibration_pulse` | 200.0 ms x 1.0 mV | measured_width_ms=199.810, measured_height_mv=1.003, rows_detected=4 | **PASS** |
| `lead_layout_4x3_plus_rhythm` | All 12 lead cells + 4 rhythm quarters populated | empty_regions=[] | **PASS** |
| `trace_clipping` | 0 black waveform pixels touching top/bottom grid edges | top_edge_ink_px=0, bottom_edge_ink_px=0 | **PASS** |
| `label_collisions` | No waveform trace intruding into lead label clearance band | colliding_leads=[] | **PASS** |

## 3. Column Join & Complete-Beat Boundary Analysis

- **Beats per 2.5 s column**: `3.125` (exact whole beats: `False`)
- **Internal column joins all isoelectric**: `True` (max RMS: `0.0 mV`)
- **Outer edges (0 s, 10 s) all isoelectric**: `False` (max RMS: `0.269999 mV`)
- **Policy note**: Non-commensurate rhythm (3.125 beats per 2.5s column); global phase offset (332.0 ms) places all internal column joins (2.5s, 5.0s, 7.5s) in the isoelectric TP baseline without distorting beat timing, while outer 0s/10s margins reflect fixed 10.0s recording geometry.

## 4. Clinical Morphology Review Checklist (Human Expert Required)

| ID | Morphology Feature | Status | Rationale |
|---|---|---|---|
| `MORPH-01` | Overall textbook visual realism of P-QRS-T contour across all 12 leads | **HUMAN REVIEW REQUIRED** | Subjective clinical morphology and educational fidelity cannot be certified by automated numerical interval/amplitude checks alone; requires qualified clinician / ECG educator review. |
| `MORPH-02` | Natural asymmetric T-wave contour (gradual upslope, steeper downslope) without artificial Gaussian appearance | **HUMAN REVIEW REQUIRED** | Subjective clinical morphology and educational fidelity cannot be certified by automated numerical interval/amplitude checks alone; requires qualified clinician / ECG educator review. |
| `MORPH-03` | Physiological precordial R-wave progression and V3-V4 transition appearance | **HUMAN REVIEW REQUIRED** | Subjective clinical morphology and educational fidelity cannot be certified by automated numerical interval/amplitude checks alone; requires qualified clinician / ECG educator review. |
| `MORPH-04` | Appropriate limb-lead polarity concordance (upright I/II/aVF, inverted aVR) | **HUMAN REVIEW REQUIRED** | Subjective clinical morphology and educational fidelity cannot be certified by automated numerical interval/amplitude checks alone; requires qualified clinician / ECG educator review. |

## 5. Independent Measurement Methods & Known Limitations

- **`beat_detection_and_rr`**: Multi-lead 12-channel spatial derivative energy (45 ms moving average) peak detection with 260 ms refractory period and spatial-RMS anchor refinement. *Limitation*: Assumes regular or mildly variable sinus rhythm; polymorphic arrhythmias or severe noise require dedicated beat classifiers.
- **`p_wave_and_pr`**: Pre-QRS window search in Lead II referenced to local quietest baseline; P onset located by backward walk to spatial-RMS and Lead II baseline return. *Limitation*: At very high heart rates where T and P waves approach fusion, automated P-onset separation requires human review.
- **`qrs_onset_offset_duration`**: Global 12-lead spatial RMS voltage and spatial velocity (dV/dt) core identification; backward walk from first active depolarization lobe to onset and forward walk from last active lobe to sustained low-velocity J-point. *Limitation*: Smoothly tapered wave edges can introduce +/-2 to 4 ms threshold sensitivity; marked ST elevation or noise can shift J-point localization.
- **`frontal_qrs_axis`**: Net area-weighted frontal vector angle atan2(2/sqrt(3) * sum(aVF), sum(I)) computed across independently delineated QRS complexes. *Limitation*: Reflects net frontal-plane QRS integral; biphasic or low-voltage complexes increase angular uncertainty.
- **`precordial_r_progression`**: Independent peak positive R and peak negative S amplitude extraction per precordial lead (V1-V6) inside delineated [QRS_on, QRS_off]. *Limitation*: Quantitative R/S ratios verify progression trend but do not replace visual assessment of transition morphology.
- **`qt_and_qtc`**: Global 12-lead spatial-RMS T-wave peak detection followed by forward walk to baseline return (primary) alongside Lepeschkin steepest-descent tangent intersection (reference). Computes both Bazett (QT/sqrt(RR)) and Fridericia (QT/RR^(1/3)) explicitly. *Limitation*: T-wave offset is sensitive to low-amplitude tail thresholds; Bazett overcorrects at high heart rates relative to Fridericia.
- **`limb_lead_residuals`**: Sample-wise maximum absolute deviation for Einthoven (II - I - III) and Goldberger (aVR + (I+II)/2, aVL - (I-III)/2, aVF - (II+III)/2, aVR+aVL+aVF). *Limitation*: Proves strict mathematical algebraic consistency of limb leads; does NOT prove physiological or clinical accuracy.

### Global Known Limitations
- Single fixed-origin 3D cardiac dipole + documented precordial lead projection is an educational biophysical simplification of torso volume conduction.
- Mathematical limb-lead consistency (< 1e-9 mV Einthoven/Goldberger residual) confirms algebraic correctness but does NOT establish clinical validation.
- Bazett and Fridericia QTc formulas diverge away from 60 bpm; both values and physical QT are reported explicitly.
- Subjective waveform aesthetics and educational suitability remain HUMAN REVIEW REQUIRED until reviewed by qualified clinicians.
