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


def test_duplicate_report_flags_notify_campus_staff():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        event_time = datetime.now(timezone.utc) - timedelta(hours=1)
        for _ in range(2):
            response = client.post("/api/reports/lost", headers=owner, json=sample_report("lost", event_time))
            assert response.status_code == 200
        detection = response.json()["investigation"]["agent_trace"][0]
        assert "suspicious_flags" not in detection
        staff = login_as(client, "security.admin", "Admin123!")
        inbox = client.get("/api/notifications", headers=staff).json()["notifications"]
        alerts = [notice for notice in inbox if notice["title"] == "Suspicious Report Flagged: Illustrated campus bird guide"]
        assert len(alerts) == 1
        assert "Potential duplicate" in alerts[0]["body"]


def test_report_specific_fields_persist_without_exposing_private_contact_preferences():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        now = datetime.now(timezone.utc)
        loss = client.post("/api/reports/lost", headers=owner, json=sample_report(
            "lost", now - timedelta(hours=3), contact_preference="in_app",
        ))
        discovery = client.post("/api/reports/found", headers=finder, json=sample_report(
            "found", now - timedelta(hours=1), found_condition="Damaged", custody_location="Private cabinet",
        ))
        assert loss.status_code == discovery.status_code == 200
        own_report = next(report for report in client.get("/api/reports/mine", headers=owner).json()["lost_reports"]
                          if report["id"] == loss.json()["report"]["id"])
        assert own_report["contact_preference"] == "in_app"
        public_loss = next(report for report in client.get("/api/reports/lost").json()["items"]
                           if report["id"] == own_report["id"])
        public_discovery = next(report for report in client.get("/api/reports/found").json()["items"]
                                if report["id"] == discovery.json()["report"]["id"])
        assert "contact_preference" not in public_loss
        assert "custody_location" not in public_discovery
        assert public_discovery["found_condition"] == "Damaged"


def test_report_creation_limits_requests_per_account():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        payload = sample_report("lost", datetime.now(timezone.utc) - timedelta(hours=1))
        for _ in range(15):
            assert client.post("/api/reports/lost", headers=owner, json=payload).status_code == 200
        response = client.post("/api/reports/lost", headers=owner, json=payload)
        assert response.status_code == 429
        assert response.headers["retry-after"] == "60"
        assert client.post("/api/reports/lost", headers=finder, json=payload).status_code == 200


def test_verification_limits_repeated_incomplete_submissions():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        path = "/api/verification/match-wallet-1/submit"
        incomplete = {"answers": [{"question_id": "missing-question", "answer": "Sample answer"}]}
        for _ in range(8):
            assert client.post(path, headers=owner, json=incomplete).status_code == 422
        response = client.post(path, headers=owner, json=incomplete)
        assert response.status_code == 429
        assert response.headers["retry-after"] == "60"
