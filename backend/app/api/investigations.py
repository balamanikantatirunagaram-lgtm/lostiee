import json
import secrets
from typing import Any, Dict, List, Optional

from app.agents.detective_graph import evaluate_verification_answers
from app.api.common import (
    _assert_match_participant_or_admin,
    _attach_image_urls,
    _audit,
    _match_parties,
    _require_match,
    _require_match_state,
    _sanitize_found,
    _sanitize_lost,
    _scope_admin,
    _set_case_status,
)
from app.core.security import (
    get_current_user,
    get_optional_user,
    rate_limit,
    require_admin,
)
from app.db.database import get_conn, new_uuid, now_iso
from app.models.schemas import (
    AdminVerificationReviewRequest,
    MatchActionRequest,
    VerificationSubmitRequest,
)
from app.services.notifications import case_notice, notify_reviewers
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()

REVIEWABLE_MATCH_STATES = ("awaiting_admin_review", "disputed", "flagged")


@router.get("/investigations")
def get_investigations_dashboard(viewer: Optional[dict] = Depends(get_optional_user)):
    scope, params = "0", ()
    if viewer:
        if viewer["role"] == "super_admin":
            scope = "1"
        elif viewer["role"] == "campus_admin":
            scope, params = "COALESCE(lr.campus_id, fr.campus_id) = ?", (viewer["campus_id"],)
        else:
            scope, params = "(lr.user_id = ? OR fr.user_id = ?)", (viewer["id"], viewer["id"])

    match_source = f"""FROM potential_matches pm
        JOIN lost_reports lr ON lr.id = pm.lost_report_id
        JOIN found_reports fr ON fr.id = pm.found_report_id WHERE {scope}"""
    investigation_source = f"""JOIN investigations i ON i.id = {{investigation_id}}
        LEFT JOIN lost_reports lr ON lr.id = i.lost_report_id
        LEFT JOIN found_reports fr ON fr.id = i.found_report_id WHERE {scope}"""
    with get_conn() as conn:
        stats = dict(conn.execute(
            """SELECT (SELECT COUNT(*) FROM lost_reports) AS total_lost,
                      (SELECT COUNT(*) FROM found_reports) AS total_found,
                      (SELECT COUNT(*) FROM recovery_records WHERE status IN ('Recovered', 'Closed')) AS recovered_items"""
        ).fetchone())
        active = conn.execute(
            f"""SELECT COUNT(*) AS total FROM investigations i
                LEFT JOIN lost_reports lr ON lr.id = i.lost_report_id
                LEFT JOIN found_reports fr ON fr.id = i.found_report_id
                WHERE {scope} AND i.status = 'active'""",
            params,
        ).fetchone()["total"]
        distribution = dict(conn.execute(
            f"""SELECT COUNT(*) AS total,
                COUNT(CASE WHEN pm.overall_score >= 85 THEN 1 END) AS strong_85_100,
                COUNT(CASE WHEN pm.overall_score >= 70 AND pm.overall_score < 85 THEN 1 END) AS possible_70_84,
                COUNT(CASE WHEN pm.overall_score >= 50 AND pm.overall_score < 70 THEN 1 END) AS weak_50_69,
                COUNT(CASE WHEN pm.overall_score < 50 THEN 1 END) AS below_50
                {match_source}""", params,
        ).fetchone())
        matches = [
            dict(row) for row in conn.execute(
                f"""SELECT pm.id, pm.overall_score, pm.image_score, pm.description_score, pm.location_score,
                           pm.time_score, pm.category_score, pm.confidence_tier, pm.explanation, pm.status,
                           lr.item_name AS lost_item_name, fr.item_name AS found_item_name, lr.last_known_location
                    {match_source} ORDER BY pm.overall_score DESC LIMIT 50""", params,
            )
        ]
        agent_logs = [
            dict(row) for row in conn.execute(
                f"""SELECT al.id, al.agent_name, al.action, al.status, al.duration_ms, al.created_at
                    FROM agent_logs al {investigation_source.format(investigation_id="al.investigation_id")}
                    ORDER BY al.created_at DESC LIMIT 30""", params,
            )
        ]

    return {
        "stats": {**stats, "active_investigations": active, "potential_matches": distribution.pop("total")},
        "confidence_distribution": distribution,
        "matches": matches,
        "agent_logs": agent_logs,
    }


@router.get("/matches/{match_id}")
def get_match_details(match_id: str, viewer: Dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        match = conn.execute("SELECT * FROM potential_matches WHERE id = ?", (match_id,)).fetchone()
        if not match:
            raise HTTPException(status_code=404, detail="Match not found")
        parties = _assert_match_participant_or_admin(conn, match, viewer)
        can_verify = viewer["id"] == parties["owner"]
        can_review = (
            _scope_admin(viewer, parties["campus_id"])
            and viewer["id"] not in (parties["owner"], parties["finder"])
            and match["status"] in REVIEWABLE_MATCH_STATES
        )
        m = dict(match)
        m["matching_characteristics"] = json.loads(m["matching_characteristics"] or "[]")

        lost = dict(conn.execute("SELECT * FROM lost_reports WHERE id = ?", (m["lost_report_id"],)).fetchone())
        found = dict(conn.execute("SELECT * FROM found_reports WHERE id = ?", (m["found_report_id"],)).fetchone())
        _attach_image_urls(conn, "lost", [lost])
        _attach_image_urls(conn, "found", [found])

        inv = None
        logs: List[Dict[str, Any]] = []
        if m["investigation_id"]:
            inv_row = conn.execute("SELECT * FROM investigations WHERE id = ?", (m["investigation_id"],)).fetchone()
            inv = dict(inv_row) if inv_row else None
            if inv:
                inv.pop("state_snapshot", None)
            logs = [
                dict(r)
                for r in conn.execute(
                    "SELECT * FROM agent_logs WHERE investigation_id = ? ORDER BY created_at ASC",
                    (m["investigation_id"],),
                ).fetchall()
            ]
            for al in logs:
                al.pop("structured_output", None)

    return {
        "match": m,
        "can_verify": can_verify,
        "can_review": can_review,
        "lost_report": _sanitize_lost(lost, viewer),
        "found_report": _sanitize_found(found, viewer),
        "investigation": inv,
        "agent_logs": logs,
    }


@router.post("/matches/{match_id}/action")
def act_on_match(match_id: str, payload: MatchActionRequest, user: dict = Depends(get_current_user)):
    ts = now_iso()
    with get_conn(write_lock=True) as conn:
        match = _require_match(conn, match_id)
        parties = _assert_match_participant_or_admin(conn, match, user)
        _require_match_state(match, ("pending", "awaiting_verification"))
        if payload.action == "start_verification":
            if user["id"] != parties["owner"]:
                raise HTTPException(status_code=403, detail="Only the lost-item reporter can start verification")
            has_questions = conn.execute(
                "SELECT 1 FROM verification_questions WHERE match_id = ?", (match_id,),
            ).fetchone()
            report_status, status = (
                ("Awaiting Verification", "awaiting_verification") if has_questions else ("Disputed", "flagged")
            )
        elif payload.action == "reject":
            report_status, status = "Under Investigation", "rejected"
        else:
            report_status, status = "Disputed", "flagged"

        if status != match["status"]:
            _set_case_status(conn, match, report_status, status, ts, flag=status == "flagged")
            if status == "flagged":
                notify_reviewers(conn, match_id, parties, ts)
            _audit(
                user["id"], f"MATCH_{payload.action.upper()}", "potential_matches", match_id,
                {"reason": payload.reason}, user["ip"], conn=conn,
            )
    return {"status": "ok", "action": payload.action, "case_status": status}


@router.get("/verification/{match_id}")
def get_verification_workflow(match_id: str, user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        match = _require_match(conn, match_id)
        parties = _assert_match_participant_or_admin(conn, match, user, owner_only=True)
        can_review = _scope_admin(user, parties["campus_id"]) and user["id"] not in (parties["owner"], parties["finder"])
        questions = [
            dict(row) for row in conn.execute(
                "SELECT id, question_text, question_order, expected_answer FROM verification_questions WHERE match_id = ? ORDER BY question_order",
                (match_id,),
            )
        ]
        responses = [
            dict(row) for row in conn.execute(
                """SELECT id, evaluation_score, passed, suspicious_flag, admin_decision, created_at, answers
                   FROM verification_responses WHERE match_id = ? ORDER BY created_at DESC""",
                (match_id,),
            )
        ]
    for question in questions:
        if not can_review:
            question.pop("expected_answer", None)
    for response in responses:
        answers = response.pop("answers")
        if can_review:
            response["answers"] = json.loads(answers)
    return {
        "match": dict(match), "questions": questions, "responses": responses,
        "can_submit": user["id"] == parties["owner"] and match["status"] == "awaiting_verification",
        "can_review": can_review and match["status"] in REVIEWABLE_MATCH_STATES,
        "approval_requires_note": match["status"] != "awaiting_admin_review",
    }


@router.post("/verification/{match_id}/submit")
def submit_verification_answers(match_id: str, payload: VerificationSubmitRequest, user: dict = Depends(get_current_user)):
    rate_limit(f"verify:{user['id']}", max_requests=8, window_seconds=60)
    ts = now_iso()
    answers = [answer.model_dump() for answer in payload.answers]
    with get_conn(write_lock=True) as conn:
        match = _require_match(conn, match_id)
        parties = _match_parties(conn, match)
        if user["id"] != parties["owner"]:
            raise HTTPException(status_code=403, detail="Only the lost-item reporter can submit answers")
        _require_match_state(match, ("awaiting_verification",))
        questions = [
            dict(row) for row in conn.execute(
                "SELECT * FROM verification_questions WHERE match_id = ? ORDER BY question_order", (match_id,),
            )
        ]
        question_ids = {q["id"] for q in questions}
        if not question_ids or len(answers) != len(question_ids) or {a["question_id"] for a in answers} != question_ids:
            raise HTTPException(status_code=422, detail="Answer each assigned question once")

        result = evaluate_verification_answers(questions, answers)
        response_id = new_uuid()
        conn.execute(
            "INSERT INTO verification_responses VALUES (?, ?, ?, ?, ?, ?, ?, ?, NULL, NULL, ?, ?)",
            (response_id, match_id, user["id"], json.dumps(answers), result["evaluation_score"],
             int(result["passed"]), int(result["suspicious_flag"]), result["evaluator_notes"], ts, ts),
        )
        report_status = "Awaiting Verification" if result["passed"] else "Disputed"
        match_status = "awaiting_admin_review" if result["passed"] else "disputed"
        _set_case_status(conn, match, report_status, match_status, ts, flag=True)
        notify_reviewers(conn, match_id, parties, ts)
        _audit(user["id"], "VERIFICATION_SUBMITTED", "potential_matches", match_id, result, user["ip"], conn=conn)
    return {"response_id": response_id, **result}


@router.post("/verification/{match_id}/admin-review")
def admin_review_verification(match_id: str, payload: AdminVerificationReviewRequest, admin: dict = Depends(require_admin)):
    ts = now_iso()
    with get_conn(write_lock=True) as conn:
        match = _require_match(conn, match_id)
        parties = _match_parties(conn, match)
        if not _scope_admin(admin, parties["campus_id"]) or admin["id"] in (parties["owner"], parties["finder"]):
            raise HTTPException(status_code=403, detail="An independent administrator for this campus must review the case")
        _require_match_state(match, REVIEWABLE_MATCH_STATES)
        if payload.decision == "approve" and match["status"] != "awaiting_admin_review" and len(payload.notes) < 10:
            raise HTTPException(status_code=422, detail="Describe the independent evidence you checked before approving this case")
        if payload.decision == "dispute" and match["status"] == "disputed":
            return {"status": "ok", "decision": payload.decision}
        conn.execute(
            "UPDATE verification_responses SET admin_reviewed_by = ?, admin_decision = ?, updated_at = ? WHERE match_id = ?",
            (admin["id"], payload.decision, ts, match_id),
        )
        if payload.decision == "approve":
            occupied = conn.execute(
                """SELECT 1 FROM recovery_records WHERE match_id != ? AND approved_by_admin_id IS NOT NULL
                   AND (lost_report_id = ? OR found_report_id = ?)""",
                (match_id, match["lost_report_id"], match["found_report_id"]),
            ).fetchone()
            if occupied:
                raise HTTPException(status_code=409, detail="An approved recovery already exists for this report")
            conn.execute(
                """INSERT INTO recovery_records VALUES (?, ?, ?, ?, ?, NULL, ?, ?, 'Awaiting Handover', 0, 0, NULL, ?, ?)
                   ON CONFLICT(match_id) DO UPDATE SET
                       approved_by_admin_id = excluded.approved_by_admin_id, handover_code = excluded.handover_code,
                       owner_confirmed = 0, finder_or_authority_confirmed = 0, completed_at = NULL,
                       status = excluded.status, updated_at = excluded.updated_at""",
                (new_uuid(), match_id, match["lost_report_id"], match["found_report_id"], parties["custody_location"],
                 admin["id"], f"NBU-{secrets.token_hex(8).upper()}", ts, ts),
            )
            _set_case_status(conn, match, "Awaiting Handover", "verification_passed", ts)
        elif payload.decision == "reject":
            _set_case_status(conn, match, "Under Investigation", "rejected", ts)
        else:
            _set_case_status(conn, match, "Disputed", "disputed", ts, flag=True)

        titles = {
            "approve": ("claim_approved", "Ownership approved", "Open Recovery to see the handover instructions."),
            "reject": ("claim_rejected", "Match closed after review", "Your report remains open for other matches."),
            "dispute": ("claim_disputed", "Campus staff need more evidence", "Contact your campus lost-property desk about this case."),
        }
        kind, title, body = titles[payload.decision]
        case_notice(conn, match_id=match_id, user_id=parties["owner"], kind=kind,
                    title=title, body=body, created_at=ts)
        _audit(
            admin["id"], f"ADMIN_REVIEW_{payload.decision.upper()}", "potential_matches", match_id,
            {"notes": payload.notes}, admin["ip"], conn=conn,
        )
    return {"status": "ok", "decision": payload.decision}
