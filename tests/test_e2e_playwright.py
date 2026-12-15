"""End-to-end Playwright browser QA tests for CardioTrace Demo Edition.

Verifies all retained UI controls, digital calipers at 100% & 200% zoom, real file
downloads, dark/light white-paper invariance, error preservation, responsive mobile
layout, zero unexpected console errors, and captures real portfolio screenshots into
`docs/portfolio/`.
"""

from __future__ import annotations

import re
import socket
import threading
import time
from pathlib import Path

import pytest
import uvicorn
from playwright.sync_api import Browser, sync_playwright

from backend.app import app

PORTFOLIO_DIR = Path(__file__).resolve().parent.parent / "docs" / "portfolio"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _launch_chromium(p) -> Browser:
    for kwargs in ({}, {"channel": "msedge"}, {"channel": "chrome"}):
        try:
            return p.chromium.launch(headless=True, **kwargs)
        except Exception:
            continue
    raise RuntimeError("No Chromium/Edge/Chrome executable available for Playwright.")


@pytest.fixture(scope="module")
def live_server_url() -> str:
    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="error")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.time() + 15.0
    while time.time() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                break
        except OSError:
            time.sleep(0.1)
    else:
        raise RuntimeError("Local Uvicorn server did not start within 15 seconds.")

    yield f"http://127.0.0.1:{port}"
    server.should_exit = True
    thread.join(timeout=5.0)


def test_demo_frontend_workflow_calipers_downloads_and_screenshots(live_server_url: str) -> None:
    PORTFOLIO_DIR.mkdir(parents=True, exist_ok=True)
    console_errors: list[str] = []
    page_errors: list[str] = []

    with sync_playwright() as p:
        browser = _launch_chromium(p)
        context = browser.new_context(viewport={"width": 1440, "height": 960}, accept_downloads=True)
        page = context.new_page()
        page.on("console", lambda msg: console_errors.append(msg.text) if msg.type == "error" else None)
        page.on("pageerror", lambda err: page_errors.append(str(err)))

        # 1. Load Simulator & confirm Normal Sinus generation completes
        page.goto(live_server_url, wait_until="networkidle")
        page.wait_for_selector('[data-testid="ecg-image"]', timeout=15000)
        page.wait_for_selector('[data-testid="metric-hr"]', timeout=15000)
        assert "75.0" in page.inner_text('[data-testid="metric-hr"]')
        assert "90.0" in page.inner_text('[data-testid="metric-qrs"]')

        # Capture 01_simulator_dark.png & verify white ECG paper surface
        cur_theme = page.evaluate("() => document.documentElement.dataset.theme")
        if cur_theme != "dark":
            page.click("#theme-toggle-btn")
            page.wait_for_timeout(600)
        assert page.evaluate("() => document.documentElement.dataset.theme") == "dark"
        assert (
            page.eval_on_selector('[data-testid="ecg-stage"]', "el => getComputedStyle(el).backgroundColor")
            == "rgb(255, 255, 255)"
        )
        page.screenshot(path=str(PORTFOLIO_DIR / "01_simulator_dark.png"), full_page=False)

        # Toggle to light mode, verify pure white paper, capture 02_simulator_light.png
        page.click("#theme-toggle-btn")
        page.wait_for_timeout(600)
        assert page.evaluate("() => document.documentElement.dataset.theme") == "light"
        assert (
            page.eval_on_selector('[data-testid="ecg-stage"]', "el => getComputedStyle(el).backgroundColor")
            == "rgb(255, 255, 255)"
        )
        page.screenshot(path=str(PORTFOLIO_DIR / "02_simulator_light.png"), full_page=False)

        # Switch back to dark mode
        page.click("#theme-toggle-btn")
        page.wait_for_timeout(600)

        # 2. Digital Calipers accuracy test at 100% AND 200% zoom
        page.click("#tool-caliper-btn")
        for zoom_clicks in (0, 4):
            if zoom_clicks > 0:
                for _ in range(zoom_clicks):
                    page.click("#zoom-in-btn")
                assert "200%" in page.inner_text('[data-testid="zoom-level-readout"]')

            box = page.locator('[data-testid="ecg-image"]').bounding_box()
            assert box is not None and box["width"] > 200
            start_x = box["x"] + box["width"] * 0.40
            start_y = box["y"] + box["height"] * 0.55
            end_x = start_x + box["width"] * (12.5 / 279.4)
            end_y = start_y - box["height"] * (10.0 / 215.9)

            page.mouse.move(start_x, start_y)
            page.mouse.down()
            page.mouse.move(end_x, end_y, steps=6)
            page.mouse.up()

            dt_val = float(re.search(r"([0-9.]+)", page.inner_text('[data-testid="caliper-dt-ms"]')).group(1))
            dv_val = float(re.search(r"([-+0-9.]+)", page.inner_text('[data-testid="caliper-dv-mv"]')).group(1))
            assert abs(dt_val - 500.0) <= 12.0, f"Caliper dt drift: {dt_val} ms"
            assert abs(dv_val - 1.0) <= 0.06, f"Caliper dv drift: {dv_val} mV"

        page.click("#zoom-reset-btn")
        page.click("#tool-pan-btn")

        # 3. Clean/Annotated toggle + Fullscreen dialog
        page.click("#toggle-annotated-mode")
        page.wait_for_timeout(300)
        assert "ecg_annotated.png" in (page.get_attribute('[data-testid="ecg-image"]', "src") or "")
        page.click("#fullscreen-btn")
        page.wait_for_selector('[data-testid="ecg-image-fullscreen"]', timeout=5000)
        page.click("#close-fullscreen-btn")
        page.click("#toggle-clean-mode")

        # 4. Real file downloads (PNG, CSV, JSON, Validation Report)
        for btn_id, expected_ext in (
            ("#export-png-btn", ".png"),
            ("#export-csv-btn", ".csv"),
            ("#export-json-btn", ".json"),
            ("#export-report-btn", ".md"),
        ):
            with page.expect_download(timeout=15000) as dl_info:
                page.click(btn_id)
            assert dl_info.value.suggested_filename.endswith(expected_ext)

        # 5. Live parameter adjustment works (change HR to 90 bpm -> regenerates cleanly)
        page.fill("#hr-input", "90")
        page.click("#generate-ecg-btn")
        page.wait_for_function(
            "() => document.querySelector('[data-testid=\"metric-hr\"]')?.textContent?.includes('90.0')",
            timeout=15000,
        )
        page.click("#reset-preset-btn")
        page.wait_for_function(
            "() => document.querySelector('[data-testid=\"metric-hr\"]')?.textContent?.includes('75.0')",
            timeout=15000,
        )

        # Verify zero browser console errors before deliberate 422 validation check
        assert console_errors == [], f"Unexpected browser console errors: {console_errors}"

        # 6. Invalid parameter error handling preserves last valid ECG
        prev_src = page.get_attribute('[data-testid="ecg-image"]', "src")
        page.fill("#hr-input", "185")
        page.fill("#pr-input", "210")
        page.fill("#qtc-input", "540")
        page.click("#generate-ecg-btn")
        page.wait_for_selector('[data-testid="generation-error"]', timeout=10000)
        assert "overlap" in page.inner_text('[data-testid="generation-error"]').lower()
        assert page.get_attribute('[data-testid="ecg-image"]', "src") == prev_src
        unexpected_after_422 = [m for m in console_errors if "422" not in m]
        assert unexpected_after_422 == [], f"Unexpected console errors: {unexpected_after_422}"
        console_errors.clear()

        page.click("#reset-preset-btn")
        page.wait_for_timeout(600)
        assert page.locator('[data-testid="generation-error"]').count() == 0

        # 7. Validation Dashboard screenshot (05_validation_dashboard.png)
        page.click("#nav-tab-validation")
        page.wait_for_selector("#panel-validation", timeout=5000)
        page.wait_for_timeout(450)
        assert "HUMAN REVIEW REQUIRED" in page.inner_text("#panel-validation")
        assert "Einthoven" in page.inner_text("#panel-validation")
        page.locator("#panel-validation tbody tr").first.click()
        assert "Measurement Method:" in page.inner_text("#panel-validation")
        page.evaluate("() => window.scrollTo(0, 0)")
        page.wait_for_timeout(150)
        page.screenshot(path=str(PORTFOLIO_DIR / "05_validation_dashboard.png"), full_page=False)

        # 8. Patterns Catalog screenshot (06_patterns_catalog.png)
        page.click("#nav-tab-patterns")
        page.wait_for_selector("#panel-patterns", timeout=5000)
        page.wait_for_timeout(450)
        assert page.locator('[data-testid^="pattern-card-"]').count() == 1
        page.screenshot(path=str(PORTFOLIO_DIR / "06_patterns_catalog.png"), full_page=False)
        page.click("#load-preset-normal-sinus")
        page.wait_for_selector("#panel-simulator", timeout=5000)

        # 9. Responsive mobile viewport check (390x844)
        page.set_viewport_size({"width": 390, "height": 844})
        page.wait_for_timeout(300)
        overflow = page.evaluate("() => document.documentElement.scrollWidth - window.innerWidth")
        assert overflow <= 4, f"Mobile horizontal overflow detected: {overflow} px"

        browser.close()

    assert console_errors == [], f"Browser console errors: {console_errors}"
    assert page_errors == [], f"Uncaught page errors: {page_errors}"
