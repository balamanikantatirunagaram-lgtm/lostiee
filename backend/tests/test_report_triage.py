from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from app.core.config import get_settings
from app.db.database import get_conn
from app.main import app
from app.services import vision
from test_detective import _make_test_png, login_as


def sample_report(kind, event_time, **changes):
    report = {
        "item_name": "Illustrated campus bird guide",
        "description": "Green pocket field guide with illustrated local birds and a stitched cover.",
        "latitude": 42.3736,
        "longitude": -71.119,
    }
    if kind == "lost":
        report.update(category="Books", last_known_location="Botany lab", lost_at=event_time.isoformat())
    else:
        report.update(detected_category="Books", discovery_location="Botany lab", found_at=event_time.isoformat())
    return {**report, **changes}


@pytest.mark.parametrize("kind", ["lost", "found"])
def test_report_rejects_a_future_event_date(kind):
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        future = datetime.now(timezone.utc) + timedelta(hours=2)
        response = client.post(f"/api/reports/{kind}", headers=owner, json=sample_report(kind, future))
        assert response.status_code == 422
        assert "Report time must be in the past" in response.text


@pytest.mark.parametrize(("hours_after_loss", "expect_match"), [
    (-1, False),
    (337, False),
    (2, True),
])
def test_matching_only_scores_candidates_in_the_configured_window(hours_after_loss, expect_match):
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        lost_time = datetime.now(timezone.utc) - timedelta(days=15)
        found_time = lost_time + timedelta(hours=hours_after_loss)
        found = client.post("/api/reports/found", headers=finder, json=sample_report("found", found_time))
        lost = client.post("/api/reports/lost", headers=owner, json=sample_report("lost", lost_time))
        assert found.status_code == lost.status_code == 200
        with get_conn() as conn:
            match = conn.execute(
                "SELECT id FROM potential_matches WHERE lost_report_id = ? AND found_report_id = ?",
                (lost.json()["report"]["id"], found.json()["report"]["id"]),
            ).fetchone()
        assert (match is not None) == expect_match


def test_distance_prefilter_uses_coordinates_when_both_reports_have_them():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        lost_time = datetime.now(timezone.utc) - timedelta(hours=3)
        found_time = lost_time + timedelta(hours=1)
        found = client.post("/api/reports/found", headers=finder, json=sample_report("found", found_time, latitude=42.465))
        lost = client.post("/api/reports/lost", headers=owner, json=sample_report("lost", lost_time))
        assert found.status_code == lost.status_code == 200
        with get_conn() as conn:
            match = conn.execute(
                "SELECT id FROM potential_matches WHERE lost_report_id = ? AND found_report_id = ?",
                (lost.json()["report"]["id"], found.json()["report"]["id"]),
            ).fetchone()
        assert match is None


def test_upload_rejects_a_decodable_image_above_the_application_byte_limit(monkeypatch):
    image = _make_test_png()
    monkeypatch.setattr(get_settings(), "max_upload_bytes", len(image) - 1)
    with TestClient(app) as client:
        sender = login_as(client, "maya.patel")
        result = client.post("/api/images/upload", headers=sender, files={"file": ("guide.png", image, "image/png")})
        assert result.status_code == 413
        assert "upload size limit" in result.text


def test_cloud_image_analysis_requires_opt_in_and_skips_id_cards(monkeypatch):
    calls = []
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")

    def provider_unavailable(path):
        calls.append(path.name)
        return None

    monkeypatch.setattr(vision, "_call_gemini_vision", provider_unavailable)
    with TestClient(app) as client:
        sender = login_as(client, "maya.patel")
        file = {"file": ("guide.png", _make_test_png(), "image/png")}
        for form in (
            {"category": "Books"},
            {"category": "ID Cards", "ai_assist": "true"},
            {"category": "Books", "ai_assist": "true"},
        ):
            response = client.post("/api/images/upload", headers=sender, files=file, data=form)
            assert response.status_code == 200
            assert response.json()["visual_attributes"]["adapter"] == "local_cv_pillow"
        assert calls == ["photo.jpg"]
