from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
import io
import json

import httpx
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import get_settings
from app.db.database import get_conn
from app.main import app
from app.services import vision
from test_detective import login_as


def report(report_type, **overrides):
    payload = {
        "item_name": "Bronze compass with compass rose",
        "description": "Bronze pocket compass with compass rose, stored near the entrance",
    }
    if report_type == "lost":
        payload.update(
            category="Accessories", last_known_location="Science Library",
            lost_at=(datetime.now(timezone.utc) - timedelta(hours=4)).isoformat(), private_verification_notes="Owner-only note",
        )
    else:
        payload.update(
            detected_category="Accessories", discovery_location="Science Library",
            found_at=(datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(), private_identifying_details="Private engraving ORBIT-SEVENTEEN",
        )
    return {**payload, **overrides}


def test_new_reports_match_notify_and_keep_other_party_evidence_private():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        admin = login_as(client, "security.admin", "Admin123!")

        assert client.post("/api/reports/found", headers=finder, json=report("found")).status_code == 200
        lost = client.post("/api/reports/lost", headers=owner, json=report("lost"))
        assert lost.status_code == 200, lost.text
        assert "ORBIT-SEVENTEEN" not in lost.text
        match_id = lost.json()["investigation"]["top_match"]["match_id"]
        assert client.get(f"/api/matches/{match_id}").status_code == 401
        assert client.get(f"/api/verification/{match_id}", headers=finder).status_code == 403
        assert client.get(f"/api/matches/{match_id}", headers=owner).status_code == 200
        assert "ORBIT-SEVENTEEN" not in client.get(f"/api/matches/{match_id}", headers=owner).text
        matches = client.get("/api/notifications", headers=owner).json()["notifications"]
        assert sum(item["match_id"] == match_id for item in matches) == 1

        assert client.post(f"/api/matches/{match_id}/action", headers=owner,
                           json={"action": "start_verification"}).status_code == 200
        questions = client.get(f"/api/verification/{match_id}", headers=owner).json()["questions"]
        assert len(questions) == 1
        assert "ORBIT-SEVENTEEN" not in json.dumps(questions)
        answer = {"question_id": questions[0]["id"], "answer": "Private engraving ORBIT-SEVENTEEN"}
        assert client.post(f"/api/verification/{match_id}/submit", headers=owner,
                           json={"answers": [answer, answer]}).status_code == 422
        scored = client.post(f"/api/verification/{match_id}/submit", headers=owner, json={"answers": [answer]})
        assert scored.status_code == 200 and scored.json()["passed"]
        assert client.post(f"/api/verification/{match_id}/submit", headers=owner,
                           json={"answers": [answer]}).status_code == 409
        assert not client.get("/api/recovery", headers=owner).json()["records"]
        assert "ORBIT-SEVENTEEN" in client.get(f"/api/verification/{match_id}", headers=admin).text


def test_image_mismatch_owner_binding_and_rollback(monkeypatch):
    with TestClient(app, raise_server_exceptions=False) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        invalid = client.post("/api/images/upload", headers=owner, files={"file": ("test.png", b"not an image", "image/png")})
        assert invalid.status_code == 400

        buffer = io.BytesIO()
        raw = Image.new("RGB", (40, 40))
        exif = Image.Exif()
        exif[270] = "private EXIF"
        raw.save(buffer, format="JPEG", exif=exif)
        upload = client.post("/api/images/upload", headers=owner, files={"file": ("private.jpg", buffer.getvalue(), "image/jpeg")})
        assert upload.status_code == 200, upload.text
        img = upload.json()["image_id"]
        with Image.open(get_settings().upload_dir / f"{img}.jpg") as sanitized:
            assert not sanitized.getexif()
        assert client.post("/api/reports/found", headers=finder, json=report("found", image_id=img)).status_code == 422

        def fail_graph(*args):
            raise RuntimeError("Test transaction rollback")

        with monkeypatch.context() as patch:
            patch.setattr("app.api.reports.run_detective_investigation", fail_graph)
            assert client.post("/api/reports/lost", headers=owner, json=report("lost", image_id=img)).status_code == 500
        with get_conn() as conn:
            assert conn.execute("SELECT COUNT(*) FROM lost_reports").fetchone()[0] == 2
            assert conn.execute("SELECT lost_report_id FROM item_images WHERE id = ?", (img,)).fetchone()[0] is None

        assert client.post("/api/reports/lost", headers=owner, json=report("lost", image_id=img)).status_code == 200
        assert client.post("/api/reports/lost", headers=owner, json=report("lost", image_id=img)).status_code == 422


def test_database_roles_override_sessions_and_cookie_logout():
    with TestClient(app) as client:
        credentials = {"email": "security.admin@northbridge.edu", "password": "Admin123!"}
        login = client.post("/api/auth/login", json=credentials, headers={"X-Detective-Request": "1"})
        assert "HttpOnly" in login.headers["set-cookie"]
        assert client.get("/api/admin/overview").status_code == 200
        assert client.post("/api/notifications/read-all").status_code == 403
        assert client.post("/api/auth/logout", headers={"X-Detective-Request": "1"}).status_code == 204
        assert client.get("/api/auth/me").status_code == 401

        admin = {"Authorization": f"Bearer {login.json()['access_token']}"}
        assert client.patch("/api/admin/users/user-student-1", headers=admin, json={"role": "super_admin"}).status_code == 403
        super_admin = login_as(client, "super.admin", "Super123!")
        assert client.patch("/api/admin/users/user-admin-1", headers=super_admin, json={"role": "student"}).status_code == 200
        assert client.get("/api/admin/overview", headers=admin).status_code == 403
        assert client.patch("/api/admin/users/user-admin-1", headers=super_admin,
                            json={"role": "student", "is_active": False}).status_code == 200
        assert client.get("/api/auth/me", headers=admin).status_code == 401


def test_independent_approval_and_concurrent_confirmations():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        admin = login_as(client, "security.admin", "Admin123!")
        match = "match-wallet-1"
        with get_conn() as conn:
            conn.execute("UPDATE profiles SET campus_id = ? WHERE user_id = 'user-admin-1'",
                         ("22222222-2222-2222-2222-222222222222",))
        assert client.get(f"/api/matches/{match}", headers=admin).status_code == 403
        assert client.get("/api/admin/overview", headers=admin).json()["heatmap_points"] == []
        with get_conn() as conn:
            conn.execute("UPDATE profiles SET campus_id = ? WHERE user_id = 'user-admin-1'",
                         ("11111111-1111-1111-1111-111111111111",))

        assert client.post(f"/api/matches/{match}/action", headers=owner, json={"action": "flag_admin"}).status_code == 200
        assert client.post(f"/api/verification/{match}/admin-review", headers=admin,
                           json={"decision": "approve", "notes": "Custody desk checked the engraved owner initials."}).status_code == 200
        owner_record = client.get("/api/recovery", headers=owner).json()["records"][0]
        assert "handover_code" not in client.get("/api/recovery", headers=finder).json()["records"][0]
        assert "handover_code" not in client.get("/api/recovery", headers=admin).json()["records"][0]
        code = owner_record["handover_code"]
        assert client.post(f"/api/recovery/{match}/confirm", headers=admin, json={
            "role": "owner", "handover_code": code,
        }).status_code == 403

        def confirm(headers, role):
            return client.post(f"/api/recovery/{match}/confirm", headers=headers,
                               json={"role": role, "handover_code": code})

        with ThreadPoolExecutor(max_workers=2) as pool:
            owner_result = pool.submit(confirm, owner, "owner")
            admin_result = pool.submit(confirm, admin, "authority")
            assert owner_result.result().status_code == admin_result.result().status_code == 200
        completed = client.get("/api/recovery", headers=owner).json()["records"][0]
        assert completed["status"] == "Recovered"
        assert confirm(owner, "owner").json()["status"] == "Recovered"
        with get_conn() as conn:
            assert conn.execute("SELECT status FROM investigations WHERE id = 'inv-wallet-1'").fetchone()[0] == "closed"


def test_gemini_request_contract_and_validation(monkeypatch, tmp_path):
    image_path = tmp_path / "photo.jpg"
    Image.new("RGB", (20, 20), "blue").save(image_path)
    monkeypatch.setattr(get_settings(), "gemini_api_key", "test-key")
    responses = iter([{"detected_objects": [{"label": "book", "category": "Books", "confidence": 0.9}],
                       "colors": ["blue"], "brand": None, "distinguishing_features": []},
                      {"detected_objects": [{"label": "wrong", "category": "INVALID", "confidence": 45}]}])

    def respond(request):
        assert request.url.query == b""
        assert request.headers["x-goog-api-key"] == "test-key"
        body = json.loads(request.content)
        assert body["generationConfig"]["responseMimeType"] == "application/json"
        assert body["contents"][0]["parts"][1]["inlineData"]["mimeType"] == "image/jpeg"
        return httpx.Response(200, json={"candidates": [{"content": {"parts": [{"text": json.dumps(next(responses))}]}}]})

    client_factory = httpx.Client
    monkeypatch.setattr(vision.httpx, "Client", lambda **kwargs: client_factory(transport=httpx.MockTransport(respond)))
    result = vision.analyze_image_file(image_path)
    assert result["detected_objects"][0]["category"] == "Books"

    fallback = vision.analyze_image_file(image_path)
    assert fallback["visual_attributes"]["adapter"] == "local_cv_pillow"
    assert len(fallback["embedding"]) == 512


def test_public_report_search_paginates_and_treats_wildcards_as_text():
    with TestClient(app) as client:
        page = client.get("/api/reports/lost", params={"limit": 1}).json()
        assert len(page["items"]) == 1
        assert page["next_offset"] == 1
        second = client.get("/api/reports/lost", params={"limit": 1, "offset": page["next_offset"]}).json()
        assert len(second["items"]) == 1
        assert second["items"][0]["id"] != page["items"][0]["id"]
        assert second["next_offset"] is None
        assert client.get("/api/reports/lost", params={"q": "%"}).json()["items"] == []
        assert client.get("/api/reports/lost", params={"q": "wallet library"}).json()["items"][0]["id"] == "lost-wallet-1"
