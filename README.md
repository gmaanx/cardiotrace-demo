# CardioTrace — 12-Lead ECG Simulation & Independent Validation Studio (Demo Edition)

**CardioTrace** is a self-developed, deterministic Python 12-lead ECG simulation, physically calibrated textbook rendering, and independent signal/image validation prototype built for medical education and biomedical signal processing exploration.

All 12 ECG leads are synthesized programmatically from a single shared time-dependent 3D cardiac electrical dipole vector projected onto physical surface electrodes and the Wilson Central Terminal—without AI image generation, digitized clinical recordings, or independently fabricated lead traces.

> **Educational Prototype Notice**: CardioTrace is an educational engineering prototype, not a clinical diagnostic device, medical product, or clinically validated system. Automated numerical checks verify signal-derived measurements and export calibration; clinical waveform morphology remains **`HUMAN REVIEW REQUIRED`**.

![CardioTrace Simulator Interface (Dark Theme)](docs/portfolio/01_simulator_dark.png)

---

## Normal Sinus Rhythm — 300 DPI Calibrated 12-Lead Output

Generated deterministically via `python -m cardiotrace generate --pattern normal-sinus --output outputs/normal` (seed `42`, `1000 Hz`, `25 mm/s`, `10 mm/mV`, `3300 × 2550 px` at `300 DPI`):

![Normal Sinus Rhythm Clean 12-Lead ECG](docs/portfolio/03_normal_sinus_ecg.png)

<details>
<summary><strong>View annotated technical review image &amp; additional UI screenshots</strong></summary>

#### Annotated Technical Review Output (Independent DSP Measurements)
![Annotated Normal Sinus Technical Review](docs/portfolio/04_annotated_measurements.png)

#### Light Theme Simulator (White ECG Paper Invariant)
![CardioTrace Simulator Light Theme](docs/portfolio/02_simulator_light.png)

#### Independent Validation Dashboard
![CardioTrace Validation Dashboard](docs/portfolio/05_validation_dashboard.png)

#### Pattern Registry View
![CardioTrace Pattern Registry](docs/portfolio/06_patterns_catalog.png)

</details>

---

## Technical Architecture

The scientific Python engine (`cardiotrace/`) is strictly decoupled from the web backend (`backend/`) and React frontend (`frontend/`), and executes headless from the CLI without starting any server.

```mermaid
flowchart LR
    P["PatternRegistry<br/>(normal-sinus schema)"] --> S["3D Dipole Synthesis<br/>cardiotrace/core/synthesis.py<br/>(1000 Hz, s, mV)"]
    S --> L["Physical Lead Projection<br/>cardiotrace/core/leads.py<br/>(RA/LA/LL + WCT + V1..V6)"]
    L --> R["Textbook Renderer<br/>cardiotrace/renderer/textbook.py<br/>(25 mm/s, 10 mm/mV, 300 DPI)"]
    L --> E["CSV / JSON / SHA-256 Manifest<br/>cardiotrace/core/export.py"]
    E --> V["Independent Signal Validator<br/>cardiotrace/validation/signal_metrics.py"]
    R --> IA["Independent Image Auditor<br/>cardiotrace/validation/image_audit.py"]
    V --> REP["Validation Report<br/>(JSON + Markdown)"]
    IA --> REP
    L -.-> API["FastAPI Wrapper<br/>backend/app.py"]
    R -.-> API
    REP -.-> API
    API --> UI["React 19 + TypeScript Studio<br/>(Calipers, Zoom/Pan, Exports)"]
```

### Module Layout

- `cardiotrace/core/`: Shared 3D dipole pulse synthesis (`synthesis.py`), electrode projection & lead physics (`leads.py`), Bazett/Fridericia QT correction (`qt.py`), Pydantic models (`models.py`), deterministic CSV/JSON/manifest export (`export.py`).
- `cardiotrace/patterns/`: Extensible `PatternRegistry` (`registry.py`) and declarative `normal-sinus` preset (`normal_sinus.py`).
- `cardiotrace/renderer/`: Exact physical millimeter page geometry (`geometry.py`) and Matplotlib clean/annotated 300 DPI textbook renderer (`textbook.py`).
- `cardiotrace/validation/`: Independent DSP metric extraction (`signal_metrics.py`), 9-check Pillow/NumPy PNG calibration audit (`image_audit.py`), orchestration (`runner.py`), and report builder (`report.py`).
- `backend/app.py`: Thin local FastAPI server exposing `/api/health`, `/api/patterns`, `/api/generate`, and real PNG/CSV/JSON/Markdown artifact downloads.
- `frontend/`: React 19 + TypeScript + Vite + Tailwind CSS workspace featuring dark/light themes (with a pure `#FFFFFF` ECG paper invariant), zoom/pan, fullscreen modal, and signal-space digital calipers.

---

## Shared Cardiac Vector Projection & Lead Consistency

Rather than generating 12 unrelated waveforms, `cardiotrace/core/synthesis.py` models atrial depolarization (bi-atrial P wave), multi-phase ventricular depolarization (septal, apical LV, LV freewall, and terminal basal QRS vectors), ST segment displacement, and asymmetric ventricular repolarization (T wave) as compactly supported $C^1/C^2$-smooth Beta-envelope pulses driving a single time-dependent 3D dipole vector $\mathbf{p}(t) = (p_x(t), p_y(t), p_z(t))$ in millivolts on a synchronized `1000 Hz` timebase.

`cardiotrace/core/leads.py` projects $\mathbf{p}(t)$ onto 9 physical surface electrodes (`RA`, `LA`, `LL`, and `V1`–`V6`) and derives all 12 standard leads from their physical potential differences:

- **Bipolar Limb Leads (Einthoven)**:
  - $\text{I} = \phi_{\text{LA}} - \phi_{\text{RA}}$
  - $\text{II} = \phi_{\text{LL}} - \phi_{\text{RA}}$
  - $\text{III} = \phi_{\text{LL}} - \phi_{\text{LA}}$
- **Augmented Unipolar Limb Leads (Goldberger)**:
  - $\text{aVR} = \phi_{\text{RA}} - \frac{1}{2}(\phi_{\text{LA}} + \phi_{\text{LL}})$
  - $\text{aVL} = \phi_{\text{LA}} - \frac{1}{2}(\phi_{\text{RA}} + \phi_{\text{LL}})$
  - $\text{aVF} = \phi_{\text{LL}} - \frac{1}{2}(\phi_{\text{RA}} + \phi_{\text{LA}})$
- **Precordial Leads (Wilson Central Terminal)**:
  - $\phi_{\text{WCT}} = \frac{1}{3}(\phi_{\text{RA}} + \phi_{\text{LA}} + \phi_{\text{LL}})$
  - $V_k = \phi_{V_k} - \phi_{\text{WCT}}$ for $k \in \{1, \dots, 6\}$

Algebraic limb-lead consistency ($\max |\text{II} - \text{I} - \text{III}| < 10^{-9}\text{ mV}$) guarantees mathematical compliance with electrode-potential physics; it does **not** by itself prove physiological accuracy or clinical validity.

---

## Physical Calibration Methodology

Exported textbook PNGs (`ecg_clean.png` and `ecg_annotated.png`) are constructed directly in physical millimeters (`cardiotrace/renderer/geometry.py`):

| Parameter | Specification |
|---|---|
| Canvas Physical Size | `279.4 mm × 215.9 mm` (US Letter landscape) |
| Export Resolution | `300 DPI` (`11.811024 px/mm`) -> exact `3300 × 2550 px` |
| Paper Speed | `25 mm/s` (`1 mm` = `40 ms`, `5 mm` = `200 ms`) |
| Vertical Gain | `10 mm/mV` (`1 mm` = `0.1 mV`, `5 mm` = `0.5 mV`) |
| Calibration Pulse | `1.0 mV × 200 ms` (`10 mm × 5 mm`) on all 4 rows |
| Layout | Standard `4 × 3` columns (`I/aVR/V1/V4`, `II/aVL/V2/V5`, `III/aVF/V3/V6`, `2.5 s` each) + continuous `10.0 s` Lead II rhythm strip |
| Cropping Policy | Fixed figure size in inches without `bbox_inches="tight"` to preserve exact `px/mm` scaling |
| Beat Boundary Policy | Global isoelectric phase alignment places internal column joins (`2.5 s`, `5.0 s`, `7.5 s`) on TP baseline without stretching or distorting beat timing |
| Interactive Calipers | Frontend digital calipers invert pointer coordinates through the exact `PageGeometry` millimeter grid metadata into signal `ms` and `mV` across any zoom level |

---

## Independent Numerical & Calibration Validation Results

The validation package (`cardiotrace/validation/`) computes every metric strictly from the exported voltage arrays, timestamps, and rendered PNG pixels—never by echoing input configuration targets.

### Signal-Derived Measurements (`outputs/normal/validation_report.md`)

| Metric | Target | Measured | Tolerance | Status |
|---|---:|---:|---|---|
| Numerical Stability (`NaN`/`Inf`) | `0` invalid | `finite` (`10000` samples @ `1000 Hz`) | exact | **PASS** |
| 12-Lead Timebase Sync | uniform `dt` | `dt_max_jitter = 1.22e-15 s` | `<= 1%` | **PASS** |
| Signal Continuity | `< 350 mV/s` | `94.538 mV/s` (`max_step = 0.095 mV`) | `< 350 mV/s` | **PASS** |
| Waveform Clipping | no rail clipping | `max |V| = 1.399 mV`, `0` clipped | `<= 2.3 mV` | **PASS** |
| Einthoven Residual (`II - I - III`) | `< 1e-9 mV` | `1.000e-12 mV` (CSV) / `2.22e-16 mV` (RAM) | `< 1e-9 mV` | **PASS** |
| Goldberger Augmented Residuals | `< 1e-9 mV` | `1.000e-12 mV` (CSV) / `2.22e-16 mV` (RAM) | `< 1e-9 mV` | **PASS** |
| Heart Rate | `75.000 bpm` | `75.000 bpm` (`12` interior beats) | `± 1.0 bpm` | **PASS** |
| RR Interval | `800.000 ms` | `800.000 ms` (`std = 0.0 ms`) | `± 10 ms` | **PASS** |
| Lead II P Polarity & Association | upright, `>= 95%` | `upright` (`100%`, peak `0.1307 mV`) | `>= 95%` | **PASS** |
| PR Interval | `160.000 ms` | `155.000 ms` | `± 10 ms` | **PASS** |
| QRS Duration | `90.000 ms` | `90.000 ms` (`std = 0.0 ms`) | `± 8 ms` | **PASS** |
| Frontal QRS Electrical Axis | `+45.0°` | `+45.66°` | `± 15°` | **PASS** |
| Physical QT Interval | `375.66 ms` | `377.00 ms` (tangent ref `368.50 ms`) | `± 12 ms` | **PASS** |
| QTc (Bazett — selected) | `420.00 ms` | `421.50 ms` | `± 12 ms` | **PASS** |
| QTc (Fridericia — reported) | informational | `406.11 ms` | informational | **PASS** |
| Precordial R Progression (`V1 -> V6`) | monotonic growth | `0.218 -> 0.324 -> 0.485 -> 0.926 -> 1.167 -> 1.228 mV` | `V1 R/S < 1`, `V5 R/S > 1.5` | **PASS** |

### Export Image Calibration Audit (`outputs/normal/ecg_clean.png`)

All 9 independent Pillow/NumPy pixel checks passed:
- **DPI metadata**: `300.0 × 300.0 DPI` | **Dimensions**: `3300 × 2550 px` | **Paper RGB**: `min RGB = 255`
- **Grid spacing**: `59.0 px` (`5 mm`, expected `59.055 px`) and `12.0 px` (`1 mm`, expected `11.811 px`)
- **Calibration pulse**: `199.81 ms × 1.003 mV` across `4/4` rows
- **Layout, clipping & labels**: `0` empty cells, `0` edge-clipped waveform pixels, `0` label collisions
- **Clinical morphology checklist (`MORPH-01` – `MORPH-04`)**: **`HUMAN REVIEW REQUIRED`** (never auto-passed by numeric checks)

---

## Automated Test Results (Demo Edition)

Executed on a clean virtual environment built from `requirements.txt` (`pytest -v`): **26 passed, 0 failed** (`24.48 s`), including negative corruption tests and a headless Playwright end-to-end test against the running application.

| Test Module | Tests | Coverage |
|---|---:|---|
| `tests/test_leads_and_determinism.py` | 4 | Einthoven/Goldberger residuals, WCT common-mode rejection, deterministic seeding, sampling accuracy & sync |
| `tests/test_patterns_and_qt.py` | 4 | Bazett/Fridericia exact math, Normal Sinus independent validation, configurable HR/axis/Fridericia, invalid cycle-overlap rejection |
| `tests/test_renderer_calibration.py` | 4 | 300 DPI clean & annotated physical calibration, beat boundaries without time distortion, negative PNG corruption detection |
| `tests/test_validation_and_negatives.py` | 7 | Deliberate Einthoven/Goldberger corruption, NaN injection, step discontinuity, rail clipping, signal-over-config independence, `HUMAN REVIEW REQUIRED` enforcement |
| `tests/test_cli_and_reproducibility.py` | 3 | Standalone CLI generate/validate, identical SHA-256 outputs across repeated runs, non-zero exit code on corrupted CSV |
| `tests/test_api_integration.py` | 3 | `/api/health`, `/api/patterns`, `/api/generate`, real PNG/CSV/JSON/Markdown downloads, HTTP 422 invalid parameter handling |
| `tests/test_e2e_playwright.py` | 1 | Live browser workflow: dark/light theme & white ECG paper, live HR regeneration & reset, digital calipers at 100% & 200% zoom, 4 file downloads, mobile layout, zero unexpected console errors |
| **Total** | **26** | **26 passed, 0 failed** |

Frontend production build (`npm run build` -> `tsc -b && vite build`): **0 TypeScript errors**, clean Vite bundle.

---

## Installation & Quick Start (Windows)

### Prerequisites
- Python `3.11+` (tested with Python `3.12`)
- Node.js `20+` and `npm` (for building or developing the web frontend)

### One-Command Local Startup

```powershell
# PowerShell (creates .venv, installs requirements.txt, builds frontend if needed, starts http://127.0.0.1:8000)
.\start.ps1
```

Or double-click / run from Command Prompt:

```bat
start.bat
```

For hot-reload frontend + backend development:

```powershell
.\start.ps1 -Dev
```

### Manual Setup & Running Tests

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt

cd frontend
npm ci
npm run build
cd ..

# Run the complete automated test suite (unit, calibration, negative, CLI, API, Playwright E2E)
.\.venv\Scripts\pytest.exe -v
```

---

## Standalone CLI Usage

The scientific engine runs without FastAPI or Node.js:

```powershell
# List registered patterns
.\.venv\Scripts\python.exe -m cardiotrace list-patterns

# Generate Normal Sinus Rhythm (defaults: 75 bpm, PR 160 ms, QRS 90 ms, QTc 420 ms Bazett, axis +45 deg, 1000 Hz)
.\.venv\Scripts\python.exe -m cardiotrace generate --pattern normal-sinus --output outputs/normal

# Generate with custom parameters and Fridericia QT correction
.\.venv\Scripts\python.exe -m cardiotrace generate --pattern normal-sinus --hr 88 --axis 30 --qt-correction fridericia --output outputs/custom

# Independently validate an exported directory (exits 0 on automated PASS, 1 on FAIL)
.\.venv\Scripts\python.exe -m cardiotrace validate --input outputs/normal
```

Each output directory contains 7 reproducible artifacts with SHA-256 checksums recorded in `generation_manifest.json`:
- `ecg_clean.png` — textbook 300 DPI clean 12-lead ECG
- `ecg_annotated.png` — 300 DPI technical review overlay with independent DSP markers
- `waveforms.csv` — synchronized `time_s` (`s`) and 12 lead columns (`mV`) at `1000 Hz`
- `configuration.json` — validated generation parameters
- `measurements.json` — machine-readable independent signal & image validation payload
- `validation_report.md` — human-readable Markdown validation report
- `generation_manifest.json` — software version, sampling metadata, page geometry, and SHA-256 checksums

---

## Technology Stack & Third-Party Licenses

| Layer | Technologies | Third-Party Licenses |
|---|---|---|
| Scientific Engine | Python 3.12, NumPy, SciPy, Pydantic | PSF, BSD-3-Clause, MIT |
| Renderer & Audit | Matplotlib, Pillow | PSF/BSD-style, MIT-CMU |
| Backend API | FastAPI, Uvicorn | MIT, BSD-3-Clause |
| Frontend UI | React 19, TypeScript, Vite, Tailwind CSS, Lucide React | MIT, Apache-2.0, ISC |
| Typography | Geist Variable Font (`frontend/src/assets/fonts/geist-OFL.txt`) | SIL Open Font License 1.1 |
| Testing | pytest, httpx, Playwright | MIT, BSD-3-Clause, Apache-2.0 |

**Source Code Licensing**: Third-party libraries and bundled font assets remain governed by their respective licenses (Geist font license preserved verbatim in [frontend/src/assets/fonts/geist-OFL.txt](frontend/src/assets/fonts/geist-OFL.txt)). No open-source license has been applied to the original CardioTrace source code yet; all rights remain reserved pending an explicit licensing decision by the repository owner.

---

## Scientific References, Limitations & Disclaimer

Peer-reviewed references documenting the VCG projection background, AHA/ACCF/HRS calibration standards, and QT rate-correction definitions are cataloged in [docs/REFERENCES.md](docs/REFERENCES.md).

### Known Limitations
- **Single-dipole biophysical abstraction**: Projecting a fixed-origin 3D dipole through idealized lead vectors approximates surface potentials for educational demonstration; it does not simulate heterogeneous torso geometry, action-potential ion-channel kinetics, or lead placement error.
- **Mathematical vs. physiological validity**: Near-zero Einthoven and Goldberger residuals confirm exact algebraic compliance with electrode potentials, not clinical realism.
- **QT rate-correction divergence**: Bazett ($\text{QT}/\sqrt{\text{RR}}$) and Fridericia ($\text{QT}/\text{RR}^{1/3}$) diverge away from `60 bpm`; CardioTrace always reports physical QT alongside both corrected values.
- **Non-commensurate beat geometry**: At `75 bpm` (`RR = 800 ms`), each `2.5 s` column spans `3.125` beats; internal column joins are phase-aligned to the isoelectric TP baseline without distorting time, while outer `0 s` and `10 s` page edges reflect fixed `10.0 s` recording geometry.
- **Human clinical review required**: Automated checks cannot certify subjective clinical morphology, contour naturalness, or pedagogical suitability.

### Educational-Use Disclaimer
CardioTrace is an original software engineering and educational research prototype. It is **not** intended for clinical diagnosis, patient monitoring, treatment planning, or regulatory use.
