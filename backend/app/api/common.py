import json
from contextlib import nullcontext
from typing import Any, Dict, List, Optional

from app.core.config import get_settings
from app.db.database import DatabaseConnection, get_conn, new_uuid, now_iso
from app.services.storage import presign_r2_get_url
from fastapi import HTTPException


def _campus_id(conn, requested: str | None) -> str:
    if requested is None:
        row = conn.execute("SELECT id FROM campuses ORDER BY created_at, code LIMIT 1").fetchone()
    else:
        row = conn.execute("SELECT id FROM campuses WHERE id = ?", (requested,)).fetchone()
    if row is None:
        raise HTTPException(status_code=422, detail="Select a valid campus")
    return row["id"]


def _scope_admin(user: dict, campus_id: str | None) -> bool:
    return user["role"] == "super_admin" or (
        user["role"] == "campus_admin" and campus_id is not None and campus_id == user["campus_id"]
    )


def _match_parties(conn, match_row):
    return conn.execute(
        """SELECT lr.user_id AS owner, fr.user_id AS finder, lr.campus_id, fr.custody_location
           FROM lost_reports lr JOIN found_reports fr ON fr.id = ?
           WHERE lr.id = ?""",
        (match_row["found_report_id"], match_row["lost_report_id"]),
    ).fetchone()


def _audit(
    actor_user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip: Optional[str] = None,
    *,
    conn: DatabaseConnection | None = None,
) -> None:
    ts = now_iso()
    with (nullcontext(conn) if conn is not None else get_conn()) as transaction:
        transaction.execute(
            "INSERT INTO audit_logs VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (new_uuid(), actor_user_id, action, resource_type, resource_id, json.dumps(details or {}), ip, ts, ts),
        )


def _resolve_image_url(storage_path: str, public_url: Optional[str]) -> Optional[str]:
    settings = get_settings()
    if storage_path.startswith("r2://") and not settings.r2_public_url:
        # Format: r2://<bucket>/<object_key>
        parts = storage_path[5:].split("/", 1)
        if len(parts) == 2:
            return presign_r2_get_url(parts[1], expires_in=3600)
    return public_url


def _attach_image_urls(conn, report_type: str, rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    col = "lost_report_id" if report_type == "lost" else "found_report_id"
    for row in rows:
        row["images"] = []
        row["primary_image_url"] = None
    visible = {
        row["id"]: row for row in rows
        if row.get("category", row.get("detected_category")) != "ID Cards"
    }
    ids = list(visible)
    for start in range(0, len(ids), 500):
        batch = ids[start:start + 500]
        placeholders = ",".join("?" for _ in batch)
        images = conn.execute(
            f"""SELECT id, {col} AS report_id, storage_path, public_url FROM item_images
                WHERE {col} IN ({placeholders}) ORDER BY is_primary DESC, created_at DESC, id""",
            batch,
        )
        for image in images:
            row = visible[image["report_id"]]
            url = _resolve_image_url(image["storage_path"], image["public_url"])
            row["images"].append({"id": image["id"], "url": url})
            if row["primary_image_url"] is None:
                row["primary_image_url"] = url
    return rows


def _assert_match_participant_or_admin(conn, match_row, user: Dict[str, Any], *, owner_only: bool = False):
    parties = _match_parties(conn, match_row)
    allowed_ids = {parties["owner"]} if owner_only else {parties["owner"], parties["finder"]}
    if user["id"] not in allowed_ids and not _scope_admin(user, parties["campus_id"]):
        raise HTTPException(status_code=403, detail="You are not authorized to access or modify this match")
    return parties


def _sanitize_lost(row: Dict[str, Any], viewer: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    is_owner_or_admin = viewer and (
        viewer["id"] == row["user_id"] or _scope_admin(viewer, row["campus_id"])
    )
    data = dict(row)
    if not is_owner_or_admin:
        for key in ("private_verification_notes", "distinguishing_characteristics", "contact_preference", "user_id"):
            data.pop(key, None)
    return data


def _sanitize_found(row: Dict[str, Any], viewer: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    is_owner_or_admin = viewer and (
        viewer["id"] == row["user_id"] or _scope_admin(viewer, row["campus_id"])
    )
    data = dict(row)
    if not is_owner_or_admin:
        for key in ("private_identifying_details", "custody_location", "user_id"):
            data.pop(key, None)
    return data


def _require_match(conn, match_id: str):
    match = conn.execute("SELECT * FROM potential_matches WHERE id = ?", (match_id,)).fetchone()
    if not match:
        raise HTTPException(status_code=404, detail="Match not found")
    return match


def _require_match_state(match, allowed):
    if match["status"] not in allowed:
        raise HTTPException(status_code=409, detail="This action is unavailable at the current case stage")


def _set_case_status(conn, match, report_status: str, match_status: str, ts: str, *, flag: bool = False):
    conn.execute(
        "UPDATE potential_matches SET status = ?, flagged_for_admin = ?, updated_at = ? WHERE id = ?",
        (match_status, int(flag), ts, match["id"]),
    )
    locked = ("Verification Passed", "Awaiting Handover", "Recovered", "Closed")
    for report_type in ("lost", "found"):
        conn.execute(
            f"""UPDATE {report_type}_reports SET status = ?, updated_at = ?
                WHERE id = ? AND (status NOT IN (?, ?, ?, ?) OR (? IN ('Awaiting Handover', 'Recovered') AND status = 'Verification Passed') OR ? = 'Recovered')""",
            (report_status, ts, match[f"{report_type}_report_id"], *locked, report_status, report_status),
        )
