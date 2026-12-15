"""FastAPI backend API integration tests for CardioTrace Demo Edition."""

from __future__ import annotations

from fastapi.testclient import TestClient

from backend.app import app

client = TestClient(app)


def test_api_health_and_patterns_catalog() -> None:
    r_h = client.get("/api/health")
    assert r_h.status_code == 200
    assert r_h.json()["status"] == "ok"

    r_p = client.get("/api/patterns")
    assert r_p.status_code == 200
    patterns = r_p.json()["patterns"]
    assert len(patterns) == 1
    assert patterns[0]["metadata"]["pattern_id"] == "normal-sinus"
    assert patterns[0]["automated_numerical_status"] == "PASS"
    assert patterns[0]["clinical_morphology_status"] == "HUMAN REVIEW REQUIRED"


def test_api_generate_and_all_downloads() -> None:
    resp = client.post(
        "/api/generate",
        json={"pattern_id": "normal-sinus", "qt_correction": "bazett"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["validation"]["automated_numerical_status"] == "PASS"
    assert data["validation"]["clinical_morphology_status"] == "HUMAN REVIEW REQUIRED"
    assert data["page_geometry"]["dpi"] == 300

    urls = data["urls"]
    r_clean = client.get(urls["clean_png"])
    assert r_clean.status_code == 200
    assert r_clean.headers["content-type"] == "image/png"
    assert r_clean.content[:8] == b"\x89PNG\r\n\x1a\n"

    r_anno = client.get(urls["annotated_png"])
    assert r_anno.status_code == 200
    assert r_anno.content[:8] == b"\x89PNG\r\n\x1a\n"

    r_csv = client.get(urls["waveforms_csv"])
    assert r_csv.status_code == 200
    assert r_csv.text.splitlines()[0].startswith("time_s,I,II,III,aVR,aVL,aVF,V1,V2,V3,V4,V5,V6")

    r_json = client.get(urls["bundle_json"])
    assert r_json.status_code == 200
    assert r_json.json()["run_id"] == data["run_id"]

    r_md = client.get(urls["report_md"])
    assert r_md.status_code == 200
    assert "HUMAN REVIEW REQUIRED" in r_md.text


def test_api_graceful_invalid_parameter_errors() -> None:
    r_overlap = client.post(
        "/api/generate",
        json={
            "pattern_id": "normal-sinus",
            "heart_rate_bpm": 180,
            "pr_interval_ms": 200,
            "qtc_ms": 540,
        },
    )
    assert r_overlap.status_code == 422
    assert "overlap" in r_overlap.json()["detail"].lower()

    r_missing = client.post("/api/generate", json={"pattern_id": "does-not-exist"})
    assert r_missing.status_code == 404
