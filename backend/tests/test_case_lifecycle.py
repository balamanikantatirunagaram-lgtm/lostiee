from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.db.database import get_conn, new_uuid, now_iso
from app.main import app
from test_detective import login_as

MATCH = "match-wallet-1"


def actors(client):
    return login_as(client, "alex.chen"), login_as(client, "maya.patel"), login_as(client, "security.admin", "Admin123!")


def case_notices(client, headers, kind):
    response = client.get("/api/notifications", headers=headers)
    assert response.status_code == 200
    return [notice for notice in response.json()["notifications"]
            if notice["match_id"] == MATCH and notice["notification_type"] == kind]


def enter_review(client, owner, responses):
    questions = client.get(f"/api/verification/{MATCH}", headers=owner).json()["questions"]
    result = client.post(f"/api/verification/{MATCH}/submit", headers=owner, json={
        "answers": [{"question_id": question["id"], "answer": answer} for question, answer in zip(questions, responses, strict=True)],
    })
    assert result.status_code == 200, result.text
    return result.json()


def test_disputed_claim_review_notification_and_rejection():
    with TestClient(app) as client:
        owner, finder, staff = actors(client)
        result = enter_review(client, owner, ["grey polyester", "marble", "library card"])
        assert result["passed"] is False
        [notice] = case_notices(client, staff, "review_requested")
        assert not case_notices(client, finder, "review_requested")
        assert "grey polyester" not in notice["body"]
        assert client.post(f"/api/notifications/{notice['id']}/read", headers=finder).status_code == 404
        assert client.post(f"/api/notifications/{notice['id']}/read", headers=staff).status_code == 200
        assert client.post(f"/api/notifications/{notice['id']}/read", headers=staff).status_code == 200

        path = f"/api/verification/{MATCH}/admin-review"
        assert client.post(path, headers=staff, json={"decision": "approve"}).status_code == 422
        assert client.post(path, headers=staff, json={"decision": "reject"}).status_code == 200
        assert len(case_notices(client, owner, "claim_rejected")) == 1
        assert not case_notices(client, finder, "claim_rejected")
        assert client.post(f"/api/matches/{MATCH}/action", headers=owner,
                           json={"action": "start_verification"}).status_code == 409
        assert client.get("/api/recovery", headers=owner).json()["records"] == []


def test_missing_questions_escalate_and_require_independent_evidence():
    with TestClient(app) as client:
        owner, _, staff = actors(client)
        with get_conn(write_lock=True) as conn:
            conn.execute("DELETE FROM verification_questions WHERE match_id = ?", (MATCH,))
        result = client.post(f"/api/matches/{MATCH}/action", headers=owner, json={"action": "start_verification"})
        assert result.json()["case_status"] == "flagged"
        workflow = client.get(f"/api/verification/{MATCH}", headers=staff).json()
        assert workflow["can_review"] and workflow["approval_requires_note"]
        assert workflow["questions"] == []
        assert len(case_notices(client, staff, "review_requested")) == 1

        review = f"/api/verification/{MATCH}/admin-review"
        assert client.post(review, headers=staff, json={"decision": "approve", "notes": "yes"}).status_code == 422
        assert client.get("/api/recovery", headers=owner).json()["records"] == []
        assert client.post(review, headers=staff, json={
            "decision": "approve", "notes": "Compared the claimant’s purchase record with the stored serial number.",
        }).status_code == 200
        [notice] = case_notices(client, owner, "claim_approved")
        assert "serial number" not in notice["body"]


def test_schedule_retry_authority_first_and_competing_case_closed():
    with TestClient(app) as client:
        owner, finder, staff = actors(client)
        assert enter_review(client, owner, ["Navy blue", "Brass guitar pick", "Transit metro card"])["passed"]
        assert client.post(f"/api/verification/{MATCH}/admin-review", headers=staff,
                           json={"decision": "approve"}).status_code == 200

        timestamp = now_iso()
        other = new_uuid()
        with get_conn(write_lock=True) as conn:
            conn.execute(
                """INSERT INTO potential_matches
                   (id, lost_report_id, found_report_id, overall_score, image_score, description_score,
                    location_score, time_score, category_score, confidence_tier, explanation, created_at, updated_at)
                   VALUES (?, 'lost-wallet-1', 'found-keys-1', 60, 60, 60, 60, 60, 60, 'Weak match', '', ?, ?)""",
                (other, timestamp, timestamp),
            )

        schedule = f"/api/recovery/{MATCH}/schedule"
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        future = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
        payload = {"custody_location": "Library front desk", "scheduled_handover_at": future}
        assert client.post(schedule, headers=owner, json=payload).status_code == 403
        assert client.post(schedule, headers=staff, json={**payload, "scheduled_handover_at": past}).status_code == 422
        assert client.post(schedule, headers=staff, json=payload).status_code == 200
        assert client.post(schedule, headers=staff, json=payload).status_code == 200
        assert len(case_notices(client, owner, "handover_scheduled")) == 1

        record = client.get("/api/recovery", headers=owner).json()["records"][0]
        assert record["custody_location"] == payload["custody_location"]
        assert record["scheduled_handover_at"] == future
        code = record["handover_code"]
        confirm = f"/api/recovery/{MATCH}/confirm"
        authority = {"role": "authority", "handover_code": code}
        assert client.post(confirm, headers=staff, json=authority).json()["status"] == "Awaiting Handover"
        assert client.post(confirm, headers=staff, json=authority).json()["status"] == "Awaiting Handover"
        assert client.post(schedule, headers=staff, json=payload).status_code == 409
        assert client.post(confirm, headers=owner, json={"role": "owner", "handover_code": code}).json()["status"] == "Recovered"
        assert client.get(f"/api/matches/{other}", headers=owner).json()["match"]["status"] == "superseded"
        assert len(case_notices(client, owner, "handover_complete")) == 1
        assert len(case_notices(client, finder, "handover_complete")) == 1
        assert "handover_code" not in client.get("/api/recovery", headers=owner).json()["records"][0]
        with get_conn() as conn:
            assert conn.execute(
                "SELECT COUNT(*) FROM audit_logs WHERE action = 'HANDOVER_CONFIRMED'"
            ).fetchone()[0] == 2


def test_review_rolls_back_if_its_notification_cannot_be_saved(monkeypatch):
    with TestClient(app, raise_server_exceptions=False) as client:
        owner, _, staff = actors(client)
        assert enter_review(client, owner, ["Navy blue", "Brass guitar pick", "Transit metro card"])["passed"]

        def fail_notice(*args, **kwargs):
            raise RuntimeError("simulated failed insert")

        monkeypatch.setattr("app.api.investigations.case_notice", fail_notice)
        response = client.post(f"/api/verification/{MATCH}/admin-review", headers=staff, json={"decision": "approve"})
        assert response.status_code == 500
        assert client.get("/api/recovery", headers=owner).json()["records"] == []
        verification = client.get(f"/api/verification/{MATCH}", headers=staff).json()
        assert verification["match"]["status"] == "awaiting_admin_review"
        assert verification["responses"][0]["admin_decision"] is None
