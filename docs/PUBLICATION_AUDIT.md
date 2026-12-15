# Publication & Confidentiality Audit — `cardiotrace-demo`

**Audit Date**: `2026-12-15`  
**Target Repository**: `gmaanx/cardiotrace-demo` (GitHub name availability verified: `HTTP 404`)  
**Publication State**: **Approved for public release — primary source repository verified PRIVATE; ready to push**

---

## 1. Executive Audit Summary

| Audit Domain | Result | Evidence |
|---|---|---|
| Scope Isolation (Normal Sinus Demo Only) | **PASS** | `PatternRegistry` contains strictly `normal-sinus` (`1` preset); all excluded presets, targets, tests, docs, and outputs removed |
| Recursive Text Confidentiality Scan | **PASS** | `0` hits for excluded patterns, non-public notes, internal logs, or personal identifiers across all tracked text files |
| Secrets, Credentials & `.env` Scan | **PASS** | `0` API keys, tokens, private keys, or `.env` files detected |
| Git History Isolation | **PASS** | Fresh `git init -b main` repository; `0` inherited commits, no copied `.git` metadata |
| Original Workspace Integrity | **PASS** | Original sibling workspace untouched (`git status` clean, HEAD unchanged) |
| Engine / Web Decoupling & Imports | **PASS** | `0` web-framework imports inside `cardiotrace/`; `21/21` Python modules import cleanly |
| Markdown Links & Asset Verification | **PASS** | `8/8` local Markdown links resolve cleanly (`0` dead links); all `6` portfolio screenshots + `2` textbook PNGs verified |
| Licensing & Third-Party Notices | **PASS** | Third-party notices preserved (`geist-OFL.txt` intact); original source code remains unlicensed (all rights reserved) unless owner selects a license |
| Independent QA Suite (`pytest -v`) | **PASS** | **26 passed, 0 failed** (`24.48 s`) on clean `.venv` (unit, calibration, negative corruption, CLI, API, Playwright E2E) |
| Frontend Production Build | **PASS** | `npm ci && npm run build` (`tsc -b && vite build`) succeeded with `0` TypeScript errors |
| Pre-Publication Privacy Gate | **PASS** | Primary source repository verified **PRIVATE** (`HTTP 404` unauthenticated); owner approved public publication |

---

## 2. Confidentiality, Scope Isolation & Secret Audit

All tracked text files (`README.md`, `pyproject.toml`, `requirements.txt`, `start.ps1`, `start.bat`, `.gitignore`, `docs/REFERENCES.md`, `cardiotrace/**`, `backend/**`, `frontend/**`, `tests/**`, and `outputs/normal/**`) were scanned recursively using automated regex inspection:

- **Excluded pattern / non-demo logic checks**: `0` matches across source code, tests, docs, configs, and generated `outputs/normal/` files.
- **Internal operational logs & non-public metadata**: `0` agent logs, internal status memos, or non-public checklist files present.
- **Secrets & credentials scan**: `0` matches for GitHub tokens (`ghp_*`, `github_pat_*`), API keys (`sk-*`, `AKIA*`), PEM private keys, hardcoded passwords/secrets, or `.env*` files.
- **Benign review notes**: Automated scan flagged `13` standard software occurrences of the word `client` (`react-dom/client`, DOM pointer client coordinates in `caliper.ts`, and FastAPI `TestClient` variable names in `test_api_integration.py`) — all verified benign.
- **Binary assets**: `10` binary files tracked (`6` portfolio UI/ECG PNGs in `docs/portfolio/`, `2` calibrated Normal Sinus PNGs in `outputs/normal/`, and `2` Geist `.woff2` font files in `frontend/src/assets/fonts/`). All `8` PNG images were visually inspected at full resolution and verified free of non-demo content.

---

## 3. Architecture, Build & Link Verification

- **Scientific Decoupling (AST Scan)**: Parsed all Python ASTs under `cardiotrace/` — **0** imports of `fastapi`, `starlette`, `uvicorn`, or `backend`.
- **Module Import Check**: Programmatically imported all `21` modules under `cardiotrace/` and `backend/` inside the clean `.venv` — **0** import errors.
- **Markdown Relative Links**: Checked all `8` relative image/file links across `README.md`, `docs/REFERENCES.md`, and `outputs/normal/validation_report.md` — **0** dead links.
- **Frontend Build Hygiene**: `frontend/tsconfig.tsbuildinfo` ignored via `.gitignore` and excluded from Git tracking; `npm run build` compiles with `0` errors.

---

## 4. Independent QA Execution Results (Demo Edition)

All checks below were executed freshly against `cardiotrace-demo` inside a newly created Python `3.12` virtual environment installed strictly from `requirements.txt` and `frontend/node_modules` installed via `npm ci`:

- **Standalone CLI**:
  - `python -m cardiotrace list-patterns` -> `normal-sinus` only
  - `python -m cardiotrace generate --pattern normal-sinus --output outputs/normal` -> generated all `7` reproducible artifacts with SHA-256 checksums (`Automated Status: PASS`, `Clinical Status: HUMAN REVIEW REQUIRED`)
  - `python -m cardiotrace validate --input outputs/normal` -> exit code `0` (`PASS`)
- **Automated Pytest Suite (`pytest -v`)**: **26 passed, 0 failed**:
  - `tests/test_leads_and_determinism.py`: `4 passed`
  - `tests/test_patterns_and_qt.py`: `4 passed`
  - `tests/test_renderer_calibration.py`: `4 passed`
  - `tests/test_validation_and_negatives.py`: `7 passed` (deliberate Einthoven/Goldberger/NaN/discontinuity/clipping/config-independence/morphology negative checks)
  - `tests/test_cli_and_reproducibility.py`: `3 passed`
  - `tests/test_api_integration.py`: `3 passed`
  - `tests/test_e2e_playwright.py`: `1 passed` (live FastAPI + built UI in headless Chromium/Edge covering dark/light white-paper invariant, live HR regeneration, signal-space digital calipers at 100% & 200% zoom, 4 file downloads, invalid-parameter preservation, mobile layout, zero unexpected console errors)
- **Measured Normal Sinus Metrics (`outputs/normal/validation_report.md`)**:
  - `HR = 75.000 bpm`, `RR = 800.000 ms`, `PR = 155.000 ms`, `QRS = 90.000 ms`, `Frontal QRS Axis = +45.66 deg`, `QT = 377.000 ms`, `QTc Bazett = 421.499 ms`, `QTc Fridericia = 406.111 ms`
  - `Einthoven residual = 1.000e-12 mV` (CSV) / `2.22e-16 mV` (RAM), `Goldberger max residual = 1.000e-12 mV` (CSV) / `2.22e-16 mV` (RAM)
  - `PNG Audit`: `300.0 × 300.0 DPI`, `3300 × 2550 px`, `min RGB = 255`, `5 mm = 59.0 px`, `1 mm = 12.0 px`, calibration pulse `199.81 ms × 1.003 mV` (`4/4` rows), `0` clipped pixels, `0` label collisions
  - `Clinical Morphology Checklist (MORPH-01 .. MORPH-04)`: `HUMAN REVIEW REQUIRED`

---

## 5. Licensing & Third-Party Attribution Review

- **Third-Party Dependencies**: Retained libraries and their licenses are documented in `README.md`. The bundled Geist Variable font license is preserved verbatim at `frontend/src/assets/fonts/geist-OFL.txt` (SIL Open Font License 1.1).
- **Original Source Code License**: No `LICENSE` file has been created and no `MIT` or other open-source license identifier has been added to `pyproject.toml` or `frontend/package.json`. Original code remains unlicensed (all rights reserved) pending explicit owner approval.

---

## 6. Pre-Publication Gate & Release Status

1. **Primary Source Repository Visibility**: **VERIFIED PRIVATE** (`HTTP 404` on unauthenticated GitHub REST API and web probes).
2. **Owner Publication Sign-Off**: **APPROVED** for public publication at `https://github.com/gmaanx/cardiotrace-demo`.
3. **Source-Code License**: Unlicensed (all rights reserved; third-party notices preserved) pending any future owner license choice.
4. **GitHub Repository Creation**: Ready to push clean initial commit on `main` once the empty `gmaanx/cardiotrace-demo` repository is created on GitHub.
