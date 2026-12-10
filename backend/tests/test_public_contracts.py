"""Exercise documented user and administrator behaviour through HTTP."""

from fastapi.testclient import TestClient

from app.main import app
from test_detective import login_as


def test_public_security_headers_and_browse_rate_limit():
    with TestClient(app) as client:
        for path in ("/health", "/api/reports/lost"):
            response = client.get(path)
            assert response.status_code == 200
            assert "frame-ancestors 'none'" in response.headers["content-security-policy"]
            assert "object-src 'none'" in response.headers["content-security-policy"]
            assert response.headers["permissions-policy"] == "camera=(), microphone=(), geolocation=(self)"
            assert response.headers["x-frame-options"] == "DENY"
            assert response.headers["x-content-type-options"] == "nosniff"
            assert response.headers["referrer-policy"] == "strict-origin-when-cross-origin"

        for _ in range(119):
            assert client.get("/api/reports/lost", params={"limit": 1}).status_code == 200
        response = client.get("/api/reports/found")
        assert response.status_code == 429
        assert response.headers["retry-after"] == "60"


def test_password_recovery_reports_unconfigured_delivery_and_limits_attempts():
    with TestClient(app) as client:
        for _ in range(5):
            response = client.post("/api/auth/forgot-password", json={"email": "owner@example.test"})
            assert response.status_code == 503
        assert client.post("/api/auth/forgot-password", json={"email": "owner@example.test"}).status_code == 429


def test_profile_updates_and_my_reports_stay_owner_scoped():
    with TestClient(app) as client:
        owner = login_as(client, "alex.chen")
        finder = login_as(client, "maya.patel")
        assert client.patch("/api/auth/me", headers=owner, json={}).json() == {"status": "unchanged"}
        update = {"full_name": "Alex Chen Updated", "email_notifications": False}
        assert client.patch("/api/auth/me", headers=owner, json=update).json() == {"status": "updated"}
        profile = client.get("/api/auth/me", headers=owner).json()["profile"]
        assert profile["full_name"] == update["full_name"]
        assert client.get("/api/auth/me", headers=finder).json()["profile"]["full_name"] != update["full_name"]

        reports = client.get("/api/reports/mine", headers=owner).json()
        assert reports["lost_reports"]
        owner_id = client.get("/api/auth/me", headers=owner).json()["user"]["id"]
        assert all(report["user_id"] == owner_id for report in reports["lost_reports"] + reports["found_reports"])


def test_campuses_and_notification_read_state():
    with TestClient(app) as client:
        campuses = client.get("/api/campuses").json()
        assert campuses["campuses"] and campuses["locations"]
        owner = login_as(client, "alex.chen")
        inbox = client.get("/api/notifications", headers=owner).json()
        assert inbox["notifications"]
        assert client.get("/api/notifications/unread-count", headers=owner).json() == {
            "unread_count": inbox["unread_count"]
        }
        assert client.post("/api/notifications/read-all", headers=owner).json() == {"status": "ok"}
        assert client.get("/api/notifications/unread-count", headers=owner).json() == {"unread_count": 0}


def test_matching_configuration_can_change_only_to_valid_settings():
    with TestClient(app) as client:
        admin = login_as(client, "super.admin", "Super123!")
        current = client.get("/api/settings").json()["matching"]
        bad_weights = {**current, "weight_image": 0.45}
        assert client.put("/api/settings", headers=admin, json=bad_weights).status_code == 400
        bad_thresholds = {**current, "threshold_weak": current["threshold_possible"]}
        assert client.put("/api/settings", headers=admin, json=bad_thresholds).status_code == 422
        updated = {**current, "threshold_strong": 88}
        response = client.put("/api/settings", headers=admin, json=updated)
        assert response.status_code == 200
        assert client.get("/api/settings").json()["matching"]["threshold_strong"] == 88


def test_super_admin_can_list_users_and_cannot_demote_their_own_account():
    with TestClient(app) as client:
        staff = login_as(client, "security.admin", "Admin123!")
        assert client.get("/api/admin/users", headers=staff).status_code == 403
        admin = login_as(client, "super.admin", "Super123!")
        response = client.get("/api/admin/users", headers=admin)
        assert response.status_code == 200
        user = next(user for user in response.json()["users"] if user["role"] == "super_admin")
        assert client.patch(f"/api/admin/users/{user['id']}", headers=admin, json={"role": "student"}).status_code == 409
        assert client.patch("/api/admin/users/missing", headers=admin, json={"role": "student"}).status_code == 404
