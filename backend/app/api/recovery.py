import secrets
from datetime import datetime, timezone

from app.api.common import (
    _audit,
    _match_parties,
    _require_match,
    _require_match_state,
    _scope_admin,
    _set_case_status,
)
from app.core.security import (
    get_current_user,
    rate_limit,
    require_admin,
)
from app.db.database import get_conn, now_iso
from app.models.schemas import (
    RecoveryConfirmRequest,
    RecoveryScheduleRequest,
)
from app.services.notifications import case_notice
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()


@router.get("/recovery")
def list_recovery_records(user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        rows = [
            dict(row) for row in conn.execute(
                """SELECT rr.*, lr.item_name, lr.category, lr.campus_id,
                          lr.user_id AS owner_user_id, fr.user_id AS finder_user_id
                   FROM recovery_records rr JOIN lost_reports lr ON lr.id = rr.lost_report_id
                   JOIN found_reports fr ON fr.id = rr.found_report_id
                   WHERE rr.approved_by_admin_id IS NOT NULL AND (? = 'super_admin'
                      OR (? = 'campus_admin' AND lr.campus_id = ?) OR lr.user_id = ? OR fr.user_id = ?)
                   ORDER BY rr.created_at DESC""",
                (user["role"], user["role"], user["campus_id"], user["id"], user["id"]),
            )
        ]
    for row in rows:
        owner = row.pop("owner_user_id")
        finder = row.pop("finder_user_id")
        row["can_confirm_owner"] = owner == user["id"]
        row["can_manage"] = _scope_admin(user, row.pop("campus_id")) and user["id"] not in {owner, finder}
        if not row["can_confirm_owner"] or row["status"] == "Recovered":
            row.pop("handover_code")
        row.pop("approved_by_admin_id", None)
    return {"records": rows}


def _require_recovery(conn, match_id: str):
    rec = conn.execute("SELECT * FROM recovery_records WHERE match_id = ?", (match_id,)).fetchone()
    if not rec:
        raise HTTPException(status_code=404, detail="Recovery record not found")
    if rec["approved_by_admin_id"] is None:
        raise HTTPException(status_code=409, detail="An administrator must approve this case before handover")
    return rec


@router.post("/recovery/{match_id}/schedule")
def schedule_handover(match_id: str, payload: RecoveryScheduleRequest, admin: dict = Depends(require_admin)):
    ts = now_iso()
    scheduled_at = payload.scheduled_handover_at.astimezone(timezone.utc)
    with get_conn(write_lock=True) as conn:
        rec = _require_recovery(conn, match_id)
        match = _require_match(conn, match_id)
        parties = _match_parties(conn, match)
        if not _scope_admin(admin, parties["campus_id"]) or admin["id"] in (parties["owner"], parties["finder"]):
            raise HTTPException(status_code=403, detail="An independent administrator for this campus must schedule the handover")
        _require_match_state(match, ("verification_passed",))
        if rec["owner_confirmed"] or rec["finder_or_authority_confirmed"]:
            raise HTTPException(status_code=409, detail="Handover confirmation is already in progress")
        if rec["scheduled_handover_at"] == scheduled_at.isoformat() and rec["custody_location"] == payload.custody_location:
            return {"status": "scheduled"}
        if scheduled_at <= datetime.fromisoformat(ts):
            raise HTTPException(status_code=422, detail="Choose a handover time in the future")
        conn.execute(
            """UPDATE recovery_records SET custody_location = ?, scheduled_handover_at = ?, updated_at = ?
               WHERE match_id = ?""",
            (payload.custody_location, scheduled_at.isoformat(), ts, match_id),
        )
        case_notice(conn, match_id=match_id, user_id=parties["owner"], kind="handover_scheduled",
                    title="Handover appointment updated", body="Open Recovery for the appointment time and pickup location.",
                    created_at=ts, revision=ts)
        _audit(admin["id"], "HANDOVER_SCHEDULED", "recovery_records", rec["id"],
               payload.model_dump(mode="json"), admin["ip"], conn=conn)
    return {"status": "scheduled"}


@router.post("/recovery/{match_id}/confirm")
def confirm_handover(match_id: str, payload: RecoveryConfirmRequest, user: dict = Depends(get_current_user)):
    rate_limit(f"handover:{user['id']}", max_requests=12, window_seconds=60)
    ts = now_iso()
    with get_conn(write_lock=True) as conn:
        rec = _require_recovery(conn, match_id)
        match = _require_match(conn, match_id)
        parties = _match_parties(conn, match)
        if payload.role == "owner" and parties["owner"] != user["id"]:
            raise HTTPException(status_code=403, detail="Only the lost-item reporter can confirm receipt")
        if payload.role == "authority" and (
            not _scope_admin(user, parties["campus_id"]) or user["id"] in (parties["owner"], parties["finder"])
        ):
            raise HTTPException(status_code=403, detail="An independent administrator for this campus must confirm release")
        if not secrets.compare_digest(rec["handover_code"].encode(), payload.handover_code.strip().upper().encode()):
            raise HTTPException(status_code=400, detail="Invalid handover verification code")
        if rec["status"] == "Recovered":
            return {"status": "Recovered", "owner_confirmed": True, "authority_confirmed": True}
        _require_match_state(match, ("verification_passed",))

        before_owner = bool(rec["owner_confirmed"])
        before_authority = bool(rec["finder_or_authority_confirmed"])
        owner_confirmed = before_owner or payload.role == "owner"
        authority_confirmed = before_authority or payload.role == "authority"
        if (before_owner, before_authority) == (owner_confirmed, authority_confirmed):
            return {"status": rec["status"], "owner_confirmed": owner_confirmed, "authority_confirmed": authority_confirmed}
        completed = owner_confirmed and authority_confirmed
        new_status = "Recovered" if completed else "Awaiting Handover"
        conn.execute(
            """UPDATE recovery_records SET owner_confirmed = ?, finder_or_authority_confirmed = ?,
                      status = ?, completed_at = ?, updated_at = ? WHERE match_id = ?""",
            (int(owner_confirmed), int(authority_confirmed), new_status, ts if completed else None, ts, match_id),
        )
        if completed:
            _set_case_status(conn, match, "Recovered", "recovered", ts)
            conn.execute(
                """UPDATE investigations SET status = 'closed', current_stage = 'recovered', updated_at = ?
                   WHERE lost_report_id = ? OR found_report_id = ?""",
                (ts, match["lost_report_id"], match["found_report_id"]),
            )

            conn.execute(
                """UPDATE potential_matches SET status = 'superseded', flagged_for_admin = 0, updated_at = ?
                   WHERE id != ? AND (lost_report_id = ? OR found_report_id = ?)
                     AND status IN ('pending', 'awaiting_verification', 'awaiting_admin_review', 'flagged', 'disputed')""",
                (ts, match_id, match["lost_report_id"], match["found_report_id"]),
            )
            for recipient in {parties["owner"], parties["finder"]}:
                case_notice(conn, match_id=match_id, user_id=recipient, kind="handover_complete",
                            title="Handover complete", body="The owner and campus staff confirmed the item was returned.",
                            created_at=ts)
        _audit(user["id"], "HANDOVER_CONFIRMED", "recovery_records", rec["id"],
               {"role": payload.role, "status": new_status}, user["ip"], conn=conn)
    return {"status": new_status, "owner_confirmed": owner_confirmed, "authority_confirmed": authority_confirmed}
