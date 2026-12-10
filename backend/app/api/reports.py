from datetime import timezone
from typing import Any, Dict, Optional

from app.agents.detective_graph import run_detective_investigation
from app.api.common import (
    _attach_image_urls,
    _audit,
    _campus_id,
    _sanitize_found,
    _sanitize_lost,
)
from app.core.security import (
    get_current_user,
    get_optional_user,
    rate_limit,
)
from app.db.database import get_conn, new_uuid, now_iso, report_transaction
from app.models.schemas import (
    FoundReportCreate,
    LostReportCreate,
)
from fastapi import APIRouter, Depends, HTTPException, Query, Request

router = APIRouter()


def _attach_uploaded_image(conn, image_id: str | None, user_id: str, report_type: str, report_id: str, ts: str):
    if not image_id:
        return
    column = "lost_report_id" if report_type == "lost" else "found_report_id"
    changed = conn.execute(
        f"""UPDATE item_images SET report_type = ?, {column} = ?, updated_at = ?
            WHERE id = ? AND uploaded_by = ? AND lost_report_id IS NULL AND found_report_id IS NULL""",
        (report_type, report_id, ts, image_id, user_id),
    )
    if changed.rowcount != 1:
        raise HTTPException(status_code=422, detail="Choose an unused image uploaded by your account")


def _investigation_response(state):
    top = state["top_match"]
    return {
        "investigation_id": state["investigation_id"],
        "context_summary": state["context_summary"],
        "top_match": {k: v for k, v in top.items() if k not in {"lost_report", "found_report"}} if top else None,
        "agent_trace": [
            {k: v for k, v in step.items() if k not in {"detected_objects", "visual_attributes", "suspicious_flags"}}
            for step in state["agent_trace"]
        ],
    }


def _browse_reports(conn, report_type, q, category, status_filter, campus_id, offset, limit):
    category_field, location_field = (
        ("category", "last_known_location") if report_type == "lost"
        else ("detected_category", "discovery_location")
    )
    clauses = ["1=1"]
    params = []
    for field, value in ((category_field, category), ("status", status_filter), ("campus_id", campus_id)):
        if value and value != "All":
            clauses.append(f"{field} = ?")
            params.append(value)
    for token in (q or "").lower().split()[:12]:
        clauses.append(f"""(LOWER(item_name) LIKE ? ESCAPE '!' OR LOWER(description) LIKE ? ESCAPE '!'
                           OR LOWER({location_field}) LIKE ? ESCAPE '!')""")
        token = token.replace("!", "!!").replace("%", "!%").replace("_", "!_")
        params.extend([f"%{token}%"] * 3)
    rows = [
        dict(row) for row in conn.execute(
            f"""SELECT * FROM {report_type}_reports WHERE {' AND '.join(clauses)}
                ORDER BY created_at DESC, id DESC LIMIT ? OFFSET ?""",
            (*params, limit + 1, offset),
        )
    ]
    _attach_image_urls(conn, report_type, rows[:limit])
    return rows[:limit], offset + limit if len(rows) > limit else None


@router.get("/reports/lost")
def list_lost_reports(
    request: Request,
    q: Optional[str] = Query(default=None, max_length=200),
    category: Optional[str] = Query(default=None, max_length=80),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=80),
    campus_id: Optional[str] = Query(default=None, max_length=80),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=100),
    viewer: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    rate_limit(f"browse:{request.client.host if request.client else 'local'}", max_requests=120)
    with get_conn() as conn:
        rows, next_offset = _browse_reports(conn, "lost", q, category, status_filter, campus_id, offset, limit)
    return {"items": [_sanitize_lost(row, viewer) for row in rows], "next_offset": next_offset}


@router.post("/reports/lost")
def create_lost_report(
    payload: LostReportCreate,
    user: Dict[str, Any] = Depends(get_current_user),
):
    rate_limit(f"report:{user['id']}", max_requests=15, window_seconds=60)
    rid = new_uuid()
    ts = now_iso()
    with report_transaction() as conn:
        conn.execute(
            """
            INSERT INTO lost_reports VALUES (
                ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Reported', 0.75, 0, ?, ?
            )
            """,
            (
                rid,
                user["id"],
                _campus_id(conn, payload.campus_id or user["campus_id"]),
                payload.item_name,
                payload.category,
                payload.description,
                payload.distinguishing_characteristics,
                payload.private_verification_notes,
                payload.last_known_location,
                payload.latitude,
                payload.longitude,
                payload.lost_at.astimezone(timezone.utc).isoformat(),
                payload.contact_preference,
                ts,
                ts,
            ),
        )
        _attach_uploaded_image(conn, payload.image_id, user["id"], "lost", rid, ts)
        report_row = dict(conn.execute("SELECT * FROM lost_reports WHERE id = ?", (rid,)).fetchone())

        investigation_state = run_detective_investigation("lost", report_row)
        _audit(user["id"], "LOST_REPORT_CREATED", "lost_reports", rid, {"item_name": payload.item_name}, user.get("ip"))

    return {
        "report": report_row,
        "investigation": _investigation_response(investigation_state),
    }


@router.get("/reports/found")
def list_found_reports(
    request: Request,
    q: Optional[str] = Query(default=None, max_length=200),
    category: Optional[str] = Query(default=None, max_length=80),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=80),
    campus_id: Optional[str] = Query(default=None, max_length=80),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=100),
    viewer: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
    rate_limit(f"browse:{request.client.host if request.client else 'local'}", max_requests=120)
    with get_conn() as conn:
        rows, next_offset = _browse_reports(conn, "found", q, category, status_filter, campus_id, offset, limit)
    return {"items": [_sanitize_found(row, viewer) for row in rows], "next_offset": next_offset}


@router.post("/reports/found")
def create_found_report(
    payload: FoundReportCreate,
    user: Dict[str, Any] = Depends(get_current_user),
):
    rate_limit(f"report:{user['id']}", max_requests=15, window_seconds=60)
    rid = new_uuid()
    ts = now_iso()
    with report_transaction() as conn:
        conn.execute(
            """
            INSERT INTO found_reports VALUES (
                ?, ?, ?, NULL, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'Reported', 0, ?, ?
            )
            """,
            (
                rid,
                user["id"],
                _campus_id(conn, payload.campus_id or user["campus_id"]),
                payload.item_name,
                payload.detected_category,
                payload.description,
                payload.private_identifying_details,
                payload.discovery_location,
                payload.latitude,
                payload.longitude,
                payload.found_at.astimezone(timezone.utc).isoformat(),
                payload.found_condition,
                payload.custody_location,
                ts,
                ts,
            ),
        )
        _attach_uploaded_image(conn, payload.image_id, user["id"], "found", rid, ts)
        report_row = dict(conn.execute("SELECT * FROM found_reports WHERE id = ?", (rid,)).fetchone())

        investigation_state = run_detective_investigation("found", report_row)
        _audit(user["id"], "FOUND_REPORT_CREATED", "found_reports", rid, {"item_name": payload.item_name}, user.get("ip"))

    return {
        "report": report_row,
        "investigation": _investigation_response(investigation_state),
    }


@router.get("/reports/mine")
def list_my_reports(user: Dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        lost = [dict(r) for r in conn.execute("SELECT * FROM lost_reports WHERE user_id = ? ORDER BY created_at DESC", (user["id"],)).fetchall()]
        found = [dict(r) for r in conn.execute("SELECT * FROM found_reports WHERE user_id = ? ORDER BY created_at DESC", (user["id"],)).fetchall()]
        _attach_image_urls(conn, "lost", lost)
        _attach_image_urls(conn, "found", found)
    return {"lost_reports": lost, "found_reports": found}
