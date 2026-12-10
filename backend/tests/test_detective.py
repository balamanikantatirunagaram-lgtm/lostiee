import io
import uuid
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.services.matching import compute_weighted_match, haversine_meters
from app.services.storage import presign_r2_get_url


def login_as(client, email, password="Detective123!"):
    response = client.post("/api/auth/login", json={"email": f"{email}@northbridge.edu", "password": password})
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _make_test_png(color=(30, 35, 45)) -> bytes:
    buf = io.BytesIO()
    img = Image.new("RGB", (120, 120), color)
    img.save(buf, format="PNG")
    return buf.getvalue()


def test_matching_engine_math_and_thresholds():
    dist = haversine_meters(42.3748, -71.1165, 42.3745, -71.1169)
    assert 30 < dist < 80

    lost = {
        "item_name": "Black Leather Wallet",
        "category": "Wallets",
        "description": "Slim black leather bifold wallet lost in Science Library",
        "distinguishing_characteristics": "Silver corner clip",
        "last_known_location": "Science Library",
        "latitude": 42.3748,
        "longitude": -71.1165,
        "lost_at": "2026-12-10T10:00:00Z",
    }
    found = {
        "item_name": "Black Leather Bifold Wallet",
        "detected_category": "Wallets",
        "description": "Found black leather bifold wallet in Science Library",
        "discovery_location": "Science Library",
        "latitude": 42.3745,
        "longitude": -71.1169,
        "found_at": "2026-12-10T11:30:00Z",
    }
    emb = [1.0] + [0.0] * 511
    res = compute_weighted_match(lost, found, emb, emb)
    assert res["overall_score"] >= 85.0
    assert res["confidence_tier"] == "Strong potential match"


def test_r2_presigned_url_format():
    url = presign_r2_get_url("uploads/sample.png", expires_in=3600)
    assert "X-Amz-Algorithm=AWS4-HMAC-SHA256" in url
    assert "X-Amz-Signature=" in url
    assert "X-Amz-Expires=3600" in url


def test_health_and_seeded_investigations():
    with TestClient(app) as client:
        res = client.get("/health")
        assert res.status_code == 200
        assert res.json()["status"] == "ok"

        inv = client.get("/api/investigations")
        assert inv.status_code == 200
        data = inv.json()
        assert data["stats"]["total_lost"] >= 2
        assert data["stats"]["total_found"] >= 2
        assert data["matches"] == []
        headers = login_as(client, "alex.chen", "Detective123!")
        private_dashboard = client.get("/api/investigations", headers=headers).json()
        assert len(private_dashboard["matches"]) >= 1
        assert len(private_dashboard["agent_logs"]) >= 5

        cfg = client.get("/api/settings")
        assert cfg.status_code == 200
        assert "adapters" in cfg.json()


def test_end_to_end_detective_workflow_and_privacy():
    with TestClient(app) as client:
        login = client.post(
            "/api/auth/login",
            json={"email": "alex.chen@northbridge.edu", "password": "Detective123!"},
        )
        assert login.status_code == 200
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}

        # Reject invalid file type
        bad_up = client.post(
            "/api/images/upload",
            headers=headers,
            files={"file": ("malware.exe", b"MZ...", "application/octet-stream")},
        )
        assert bad_up.status_code == 400

        # Valid image upload
        up = client.post(
            "/api/images/upload",
            headers=headers,
            files={"file": ("headphones.png", _make_test_png((25, 25, 30)), "image/png")},
            data={"hint_text": "Sony black wireless headphones"},
        )
        assert up.status_code == 200
        img_id = up.json()["image_id"]

        # Report lost item -> triggers 6-agent LangGraph pipeline
        lost = client.post(
            "/api/reports/lost",
            headers=headers,
            json={
                "item_name": "Sony WH-1000XM5 Headphones",
                "category": "Electronics",
                "description": "Matte black noise cancelling over-ear headphones in hard zip case.",
                "last_known_location": "Science & Engineering Library",
                "latitude": 42.3748,
                "longitude": -71.1165,
                "lost_at": (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(),
                "distinguishing_characteristics": "Silver initial sticker M inside case",
                "private_verification_notes": "Contains a USB-C braided blue cable inside pouch",
                "image_id": img_id,
            },
        )
        assert lost.status_code == 200
        trace_agents = [step["agent"] for step in lost.json()["investigation"]["agent_trace"]]
        assert trace_agents == [
            "ObjectDetectionAgent",
            "IntelligentMatchingAgent",
            "ContextInvestigationAgent",
            "OwnershipVerificationAgent",
            "NotificationAgent",
            "RecoveryCoordinationAgent",
        ]

        # Private expected_answer is NEVER leaked
        ver = client.get("/api/verification/match-wallet-1", headers=headers)
        assert ver.status_code == 200
        for q in ver.json()["questions"]:
            assert "expected_answer" not in q

        # Public browse never leaks private_identifying_details
        found_list = client.get("/api/reports/found")
        assert found_list.status_code == 200
        for item in found_list.json()["items"]:
            assert "private_identifying_details" not in item

        # Reverse image search
        rev = client.post(
            "/api/images/reverse-search",
            files={"file": ("query.png", _make_test_png((24, 28, 36)), "image/png")},
        )
        assert rev.status_code == 200
        assert len(rev.json()["results"]) >= 1


def test_authorization_idor_and_recovery_guards():
    with TestClient(app) as client:
        # Register a third-party unrelated student (unique email so repeated runs are idempotent)
        reg = client.post(
            "/api/auth/register",
            json={
                "email": f"stranger-{uuid.uuid4().hex[:8]}@northbridge.edu",
                "password": "Password123!",
                "full_name": "Stranger Student",
            },
        )
        assert reg.status_code == 200
        stranger_headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

        # Stranger cannot act on match-wallet-1 or read its verification questions
        assert client.post(
            "/api/matches/match-wallet-1/action",
            headers=stranger_headers,
            json={"action": "reject"},
        ).status_code == 403
        assert client.get("/api/verification/match-wallet-1", headers=stranger_headers).status_code == 403
        assert client.get("/api/admin/overview", headers=stranger_headers).status_code == 403
        assert client.put(
            "/api/settings",
            headers=stranger_headers,
            json={
                "weight_image": 0.4,
                "weight_description": 0.25,
                "weight_location": 0.15,
                "weight_time": 0.15,
                "weight_category": 0.05,
                "threshold_strong": 85,
                "threshold_possible": 70,
                "threshold_weak": 50,
            },
        ).status_code == 403

        # Owner completes verification -> Admin approves & confirms authority release
        owner_login = client.post(
            "/api/auth/login",
            json={"email": "alex.chen@northbridge.edu", "password": "Detective123!"},
        )
        owner_headers = {"Authorization": f"Bearer {owner_login.json()['access_token']}"}
        ver_get = client.get("/api/verification/match-wallet-1", headers=owner_headers).json()
        qs = ver_get["questions"]
        submit = client.post(
            "/api/verification/match-wallet-1/submit",
            headers=owner_headers,
            json={
                "answers": [
                    {"question_id": qs[0]["id"], "answer": "Navy blue"},
                    {"question_id": qs[1]["id"], "answer": "Brass guitar pick"},
                    {"question_id": qs[2]["id"], "answer": "Transit metro card"},
                ]
            },
        )
        assert submit.status_code == 200
        assert submit.json()["passed"] is True

        assert client.get("/api/recovery", headers=owner_headers).json()["records"] == []
        admin_headers = login_as(client, "security.admin", "Admin123!")
        assert client.post(
            "/api/verification/match-wallet-1/admin-review", headers=admin_headers,
            json={"decision": "approve"},
        ).status_code == 200

        # Owner CANNOT self-confirm as authority
        rec_list = client.get("/api/recovery", headers=owner_headers).json()["records"]
        wallet_rec = next(r for r in rec_list if r["match_id"] == "match-wallet-1")
        assert client.post(
            "/api/recovery/match-wallet-1/confirm",
            headers=owner_headers,
            json={"role": "authority", "handover_code": wallet_rec["handover_code"]},
        ).status_code == 403

        # Wrong handover code rejected
        assert client.post(
            "/api/recovery/match-wallet-1/confirm",
            headers=owner_headers,
            json={"role": "owner", "handover_code": "WRONG-CODE"},
        ).status_code == 400

        # Owner confirms receipt + Admin confirms authority -> Recovered
        assert client.post(
            "/api/recovery/match-wallet-1/confirm",
            headers=owner_headers,
            json={"role": "owner", "handover_code": wallet_rec["handover_code"]},
        ).json()["owner_confirmed"] is True

        final_confirm = client.post(
            "/api/recovery/match-wallet-1/confirm",
            headers=admin_headers,
            json={"role": "authority", "handover_code": wallet_rec["handover_code"]},
        )
        assert final_confirm.status_code == 200
        assert final_confirm.json()["status"] == "Recovered"


def test_input_validation_and_security_headers():
    with TestClient(app) as client:
        health = client.get("/health")
        assert health.status_code == 200
        assert health.headers.get("x-content-type-options") == "nosniff"
        assert health.headers.get("x-frame-options") == "DENY"

        # Invalid registration email rejected
        bad_reg = client.post(
            "/api/auth/register",
            json={"email": "not-an-email", "password": "Password123!", "full_name": "Test User"},
        )
        assert bad_reg.status_code == 422

        # Out-of-bounds GPS coordinates rejected
        login = client.post(
            "/api/auth/login",
            json={"email": "alex.chen@northbridge.edu", "password": "Detective123!"},
        )
        headers = {"Authorization": f"Bearer {login.json()['access_token']}"}
        bad_report = client.post(
            "/api/reports/lost",
            headers=headers,
            json={
                "item_name": "Wallet",
                "category": "Wallets",
                "description": "Black leather wallet",
                "last_known_location": "Library",
                "latitude": 999.0,
                "longitude": -71.1,
                "lost_at": (datetime.now(timezone.utc) - timedelta(hours=3)).isoformat(),
            },
        )
        assert bad_report.status_code == 422
