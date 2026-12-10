import io
import json
import secrets
from datetime import timezone
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any, Dict, List, Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile, Response

import httpx
from PIL import Image, ImageOps

from app.agents.detective_graph import evaluate_verification_answers, run_detective_investigation
from app.core.config import get_settings
from app.core.security import (
    SESSION_COOKIE,
    SESSION_SECONDS,
    create_access_token,
    get_current_user,
    get_optional_user,
    hash_password,
    rate_limit,
    require_admin,
    require_csrf_header,
    require_super_admin,
    settings_account_available,
    verify_password,
)
from app.db.database import get_conn, new_uuid, now_iso, report_transaction
from app.models.schemas import (
    AdminVerificationReviewRequest,
    ForgotPasswordRequest,
    FoundReportCreate,
    LoginRequest,
    LostReportCreate,
    MatchActionRequest,
    ProfileUpdateRequest,
    RecoveryConfirmRequest,
    RecoveryScheduleRequest,
    RegisterRequest,
    SystemSettingsUpdate,
    UserRoleUpdateRequest,
    VerificationSubmitRequest,
)
from app.services.matching import cosine_similarity, get_matching_config
from app.services.storage import active_storage_adapter, presign_r2_get_url, store_image
from app.services.vision import analyze_image_file

router = APIRouter(prefix="/api")

IMAGE_FORMATS = {".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG", ".webp": "WEBP"}
REVIEWABLE_MATCH_STATES = ("awaiting_admin_review", "disputed", "flagged")


def _start_session(request: Request, response: Response, user_id: str) -> str:
    token = create_access_token(user_id)
    if request.headers.get("X-Detective-Request") == "1":
        response.set_cookie(
            SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
            secure=not get_settings().is_local, samesite="lax",
        )
    return token


def _campus_id(conn, requested: str | None) -> str:
    if requested is None:
        row = conn.execute("SELECT id FROM campuses ORDER BY created_at, code LIMIT 1").fetchone()
    else:
        row = conn.execute("SELECT id FROM campuses WHERE id = ?", (requested,)).fetchone()
    if row is None:
        raise HTTPException(status_code=422, detail="Select a valid campus")
    return row["id"]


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


def _validate_image(file: UploadFile):
    settings = get_settings()
    ext = Path(file.filename or "").suffix.lower()
    image_format = IMAGE_FORMATS.get(ext)
    if not image_format:
        raise HTTPException(status_code=400, detail="Only PNG, JPEG, and WebP images are supported")
    content = file.file.read(settings.max_upload_bytes + 1)
    if len(content) > settings.max_upload_bytes:
        raise HTTPException(status_code=413, detail="Image exceeds the upload size limit")
    try:
        with Image.open(io.BytesIO(content), formats=[image_format]) as image:
            if image.width * image.height > 20_000_000 or getattr(image, "is_animated", False):
                raise ValueError("Unsupported image dimensions or animation")
            clean = ImageOps.exif_transpose(image).convert("RGB")
            clean.thumbnail((2048, 2048))
            clean.info.clear()
            with io.BytesIO() as buffer:
                clean.save(buffer, format="JPEG", quality=88)
                return buffer.getvalue()
    except (OSError, ValueError, Image.DecompressionBombError) as exc:
        raise HTTPException(status_code=400, detail="Choose a valid, non-animated image under 20 megapixels") from exc


def _analyze_image(content: bytes, hint_text: str = "", *, cloud: bool = True):
    with TemporaryDirectory(dir=get_settings().data_dir) as tmp:
        path = Path(tmp) / "photo.jpg"
        path.write_bytes(content)
        return analyze_image_file(path, hint_text=hint_text, use_cloud_vision=cloud)



def _audit(
    actor_user_id: Optional[str],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[Dict[str, Any]] = None,
    ip: Optional[str] = None,
) -> None:
    ts = now_iso()
    with get_conn() as conn:
        conn.execute(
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


# ===========================================================================
# Authentication & Profile
# ===========================================================================
@router.post("/auth/register")
def register(payload: RegisterRequest, request: Request, response: Response):
    rate_limit(f"reg:{request.client.host if request.client else 'local'}", max_requests=10, window_seconds=60)
    ts = now_iso()
    password_hash = hash_password(payload.password)
    with get_conn(write_lock=True) as conn:
        existing = conn.execute("SELECT id FROM users WHERE email = ?", (payload.email.lower(),)).fetchone()
        if existing:
            raise HTTPException(status_code=400, detail="An account with this email already exists")
        uid = new_uuid()
        conn.execute(
            "INSERT INTO users VALUES (?, ?, ?, 'student', 0, 1, ?, ?)",
            (uid, payload.email.lower(), password_hash, ts, ts),
        )
        conn.execute(
            "INSERT INTO profiles VALUES (?, ?, ?, ?, ?, NULL, ?, NULL, NULL, 1, 1, ?, ?)",
            (
                new_uuid(),
                uid,
                _campus_id(conn, payload.campus_id),
                payload.full_name,
                payload.student_id,
                payload.department,
                ts,
                ts,
            ),
        )
    token = _start_session(request, response, uid)
    _audit(uid, "USER_REGISTERED", "users", uid, {"email": payload.email.lower()})
    return {
        "access_token": token,
        "user": {
            "id": uid,
            "email": payload.email.lower(),
            "role": "student",
            "full_name": payload.full_name,
        },
    }


@router.post("/auth/login")
def login(payload: LoginRequest, request: Request, response: Response):
    rate_limit(f"login:{request.client.host if request.client else 'local'}", max_requests=25, window_seconds=60)
    with get_conn() as conn:
        user = conn.execute("SELECT * FROM users WHERE email = ?", (payload.email.lower(),)).fetchone()
        if not user or not settings_account_available(user["id"]) or not verify_password(payload.password, user["password_hash"]):
            raise HTTPException(status_code=401, detail="Invalid email or password")
        if not user["is_active"]:
            raise HTTPException(status_code=403, detail="Account is deactivated")
        prof = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user["id"],)).fetchone()
    token = _start_session(request, response, user["id"])
    return {
        "access_token": token,
        "user": {
            "id": user["id"],
            "email": user["email"],
            "role": user["role"],
            "full_name": prof["full_name"] if prof else user["email"],
            "student_id": prof["student_id"] if prof else None,
            "department": prof["department"] if prof else None,
            "campus_id": prof["campus_id"] if prof else None,
        },
    }


@router.post("/auth/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request):
    rate_limit(f"recovery-email:{request.client.host if request.client else 'local'}", max_requests=5)
    raise HTTPException(status_code=503, detail="Password reset email delivery is unavailable")


@router.post("/auth/logout", status_code=204)
def logout(request: Request, response: Response):
    require_csrf_header(request)
    response.delete_cookie(SESSION_COOKIE, secure=not get_settings().is_local, httponly=True, samesite="lax")


@router.get("/auth/me")
def get_me(user: Dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        u = conn.execute("SELECT id, email, role, email_verified, is_active, created_at FROM users WHERE id = ?", (user["id"],)).fetchone()
        p = conn.execute("SELECT * FROM profiles WHERE user_id = ?", (user["id"],)).fetchone()
    if not u:
        raise HTTPException(status_code=404, detail="User not found")
    return {"user": dict(u), "profile": dict(p) if p else None}


@router.patch("/auth/me")
def update_me(payload: ProfileUpdateRequest, user: Dict[str, Any] = Depends(get_current_user)):
    ts = now_iso()
    fields = payload.model_dump(exclude_none=True)
    if not fields:
        return {"status": "unchanged"}
    set_clauses = []
    vals: List[Any] = []
    for k, v in fields.items():
        if isinstance(v, bool):
            v = int(v)
        set_clauses.append(f"{k} = ?")
        vals.append(v)
    set_clauses.append("updated_at = ?")
    vals.append(ts)
    vals.append(user["id"])
    with get_conn() as conn:
        conn.execute(f"UPDATE profiles SET {', '.join(set_clauses)} WHERE user_id = ?", vals)
    return {"status": "updated"}


# ===========================================================================
# Campuses & Locations
# ===========================================================================
@router.get("/campuses")
def list_campuses():
    with get_conn() as conn:
        campuses = [dict(r) for r in conn.execute("SELECT * FROM campuses ORDER BY name").fetchall()]
        locs = [dict(r) for r in conn.execute("SELECT * FROM campus_locations ORDER BY name").fetchall()]
    return {"campuses": campuses, "locations": locs}


# ===========================================================================
# Image Upload & Visual Reverse Image Search
# ===========================================================================
@router.post("/images/upload")
def upload_image(
    file: UploadFile = File(...),
    hint_text: str = Form(default="", max_length=200),
    user: Dict[str, Any] = Depends(get_current_user),
):
    rate_limit(f"upload:{user['id']}", max_requests=15, window_seconds=60)
    content = _validate_image(file)
    analysis = _analyze_image(content, hint_text)
    img_id = new_uuid()
    try:
        stored = store_image(f"{img_id}.jpg", content, content_type="image/jpeg")
    except (httpx.HTTPError, OSError, ValueError) as exc:
        raise HTTPException(status_code=503, detail="Image storage is temporarily unavailable") from exc

    ts = now_iso()
    with get_conn() as conn:
        conn.execute(
            """INSERT INTO item_images
               (id, report_type, storage_path, public_url, is_primary, detected_objects, visual_attributes, created_at, updated_at, uploaded_by)
               VALUES (?, 'lost', ?, ?, 1, ?, ?, ?, ?, ?)""",
            (img_id, stored["storage_path"], stored["public_url"], json.dumps(analysis["detected_objects"]),
             json.dumps(analysis["visual_attributes"]), ts, ts, user["id"]),
        )
        conn.execute(
            "INSERT INTO image_embeddings VALUES (?, ?, ?, ?, ?, ?)",
            (new_uuid(), img_id, analysis["embedding_model"], json.dumps(analysis["embedding"]), ts, ts),
        )

    return {
        "image_id": img_id,
        "url": _resolve_image_url(stored["storage_path"], stored["public_url"]),
        "storage_adapter": stored["adapter"],
        "detected_objects": analysis["detected_objects"],
        "visual_attributes": analysis["visual_attributes"],
        "embedding_model": analysis["embedding_model"],
    }


@router.post("/images/reverse-search")
def reverse_image_search(
    request: Request,
    file: UploadFile = File(...),
    target: Literal["all", "lost", "found"] = Form(default="all"),
):
    rate_limit(f"revsearch:{request.client.host if request.client else 'local'}", max_requests=15, window_seconds=60)
    analysis = _analyze_image(_validate_image(file), cloud=False)
    results = {}
    columns = {
        "lost": ("category", "last_known_location"),
        "found": ("detected_category", "discovery_location"),
    }
    with get_conn() as conn:
        for report_type, (category, location) in columns.items():
            if target not in ("all", report_type):
                continue
            rows = conn.execute(
                f"""SELECT rep.id, rep.item_name, rep.{category} AS category, rep.{location} AS location,
                           rep.status, ii.storage_path, ii.public_url, ie.embedding
                    FROM {report_type}_reports rep JOIN item_images ii ON ii.{report_type}_report_id = rep.id
                    JOIN image_embeddings ie ON ie.image_id = ii.id
                    WHERE rep.status NOT IN ('Recovered', 'Closed') AND rep.{category} != 'ID Cards'""",
            )
            for row in rows:
                score = cosine_similarity(analysis["embedding"], json.loads(row["embedding"]))
                key = (report_type, row["id"])
                if key not in results or score > results[key][0]:
                    results[key] = (score, row)

    ranked = sorted(results.items(), key=lambda item: item[1][0], reverse=True)[:10]
    return {
        "query_attributes": analysis["visual_attributes"],
        "results": [
            {
                "report_type": report_type, "report_id": report_id, "item_name": row["item_name"],
                "category": row["category"], "location": row["location"], "status": row["status"],
                "image_url": _resolve_image_url(row["storage_path"], row["public_url"]),
                "visual_similarity": score,
            }
            for (report_type, report_id), (score, row) in ranked
        ],
    }


# ===========================================================================
# Lost & Found Reports
# ===========================================================================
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
        clauses.append(f"""(INSTR(LOWER(item_name), ?) > 0 OR INSTR(LOWER(description), ?) > 0
                           OR INSTR(LOWER({location_field}), ?) > 0)""")
        params.extend([token] * 3)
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
    q: Optional[str] = Query(default=None, max_length=200),
    category: Optional[str] = Query(default=None, max_length=80),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=80),
    campus_id: Optional[str] = Query(default=None, max_length=80),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=100),
    viewer: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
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
    q: Optional[str] = Query(default=None, max_length=200),
    category: Optional[str] = Query(default=None, max_length=80),
    status_filter: Optional[str] = Query(default=None, alias="status", max_length=80),
    campus_id: Optional[str] = Query(default=None, max_length=80),
    offset: int = Query(default=0, ge=0),
    limit: int = Query(default=24, ge=1, le=100),
    viewer: Optional[Dict[str, Any]] = Depends(get_optional_user),
):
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


# ===========================================================================
# AI Detective Investigations & Potential Matches
# ===========================================================================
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
            f"""SELECT COUNT(*) FROM investigations i
                LEFT JOIN lost_reports lr ON lr.id = i.lost_report_id
                LEFT JOIN found_reports fr ON fr.id = i.found_report_id
                WHERE {scope} AND i.status = 'active'""",
            params,
        ).fetchone()[0]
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
                           pm.time_score, pm.category_score, pm.confidence_tier, pm.explanation,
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
        "lost_report": _sanitize_lost(lost, viewer),
        "found_report": _sanitize_found(found, viewer),
        "investigation": inv,
        "agent_logs": logs,
    }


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
            if has_questions:
                _set_case_status(conn, match, "Awaiting Verification", "awaiting_verification", ts)
            else:
                _set_case_status(conn, match, "Disputed", "flagged", ts, flag=True)
        elif payload.action == "reject":
            _set_case_status(conn, match, "Under Investigation", "rejected", ts)
        else:
            _set_case_status(conn, match, "Disputed", "flagged", ts, flag=True)
    _audit(user["id"], f"MATCH_{payload.action.upper()}", "potential_matches", match_id, {"reason": payload.reason}, user["ip"])
    return {"status": "ok", "action": payload.action}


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

    _audit(user["id"], "VERIFICATION_SUBMITTED", "potential_matches", match_id, result, user["ip"])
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

    _audit(admin["id"], f"ADMIN_REVIEW_{payload.decision.upper()}", "potential_matches", match_id, {"notes": payload.notes}, admin["ip"])
    return {"status": "ok", "decision": payload.decision}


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
        if not row["can_confirm_owner"]:
            row.pop("handover_code")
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
    with get_conn(write_lock=True) as conn:
        rec = _require_recovery(conn, match_id)
        match = _require_match(conn, match_id)
        parties = _match_parties(conn, match)
        if not _scope_admin(admin, parties["campus_id"]) or admin["id"] in (parties["owner"], parties["finder"]):
            raise HTTPException(status_code=403, detail="An independent administrator for this campus must schedule the handover")
        _require_match_state(match, ("verification_passed",))
        if rec["owner_confirmed"] or rec["finder_or_authority_confirmed"]:
            raise HTTPException(status_code=409, detail="Handover confirmation is already in progress")
        conn.execute(
            """UPDATE recovery_records SET custody_location = ?, scheduled_handover_at = ?, updated_at = ?
               WHERE match_id = ?""",
            (payload.custody_location, payload.scheduled_handover_at.astimezone(timezone.utc).isoformat(), ts, match_id),
        )
    _audit(admin["id"], "HANDOVER_SCHEDULED", "recovery_records", rec["id"], payload.model_dump(mode="json"), admin["ip"])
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

        owner_confirmed = bool(rec["owner_confirmed"]) or payload.role == "owner"
        authority_confirmed = bool(rec["finder_or_authority_confirmed"]) or payload.role == "authority"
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

    _audit(user["id"], "HANDOVER_CONFIRMED", "recovery_records", rec["id"], {"role": payload.role, "status": new_status}, user["ip"])
    return {"status": new_status, "owner_confirmed": owner_confirmed, "authority_confirmed": authority_confirmed}


# ===========================================================================
# Notifications
# ===========================================================================
@router.get("/notifications")
def list_notifications(user: Dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                "SELECT * FROM notifications WHERE user_id = ? ORDER BY created_at DESC LIMIT 50",
                (user["id"],),
            ).fetchall()
        ]
        unread = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user["id"],),
        ).fetchone()[0]
    return {"notifications": rows, "unread_count": unread}


@router.get("/notifications/unread-count")
def count_unread_notifications(user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        count = conn.execute(
            "SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = 0", (user["id"],),
        ).fetchone()[0]
    return {"unread_count": count}


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: str, user: Dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1, updated_at = ? WHERE id = ? AND user_id = ?",
            (now_iso(), notif_id, user["id"]),
        )
    return {"status": "ok"}


@router.post("/notifications/read-all")
def mark_all_notifications_read(user: Dict[str, Any] = Depends(get_current_user)):
    with get_conn() as conn:
        conn.execute(
            "UPDATE notifications SET is_read = 1, updated_at = ? WHERE user_id = ?",
            (now_iso(), user["id"]),
        )
    return {"status": "ok"}


# ===========================================================================
# Admin Dashboard, User Management, System Settings
# ===========================================================================
@router.get("/admin/overview")
def admin_overview(admin: Dict[str, Any] = Depends(require_admin)):
    campus_scope = (admin["role"], admin["campus_id"])
    with get_conn() as conn:
        lost_pts = [
            dict(r)
            for r in conn.execute(
                "SELECT id, item_name, category, last_known_location AS location, latitude, longitude, status, 'lost' AS type FROM lost_reports WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND (? = 'super_admin' OR campus_id = ?)",
                campus_scope,
            ).fetchall()
        ]
        found_pts = [
            dict(r)
            for r in conn.execute(
                "SELECT id, item_name, detected_category AS category, discovery_location AS location, latitude, longitude, status, 'found' AS type FROM found_reports WHERE latitude IS NOT NULL AND longitude IS NOT NULL AND (? = 'super_admin' OR campus_id = ?)",
                campus_scope,
            ).fetchall()
        ]
        disputed = [
            dict(r)
            for r in conn.execute(
                """
                SELECT pm.*, lr.item_name AS lost_item_name, fr.item_name AS found_item_name
                FROM potential_matches pm
                JOIN lost_reports lr ON lr.id = pm.lost_report_id
                JOIN found_reports fr ON fr.id = pm.found_report_id
                WHERE (pm.flagged_for_admin = 1 OR pm.status IN ('disputed', 'flagged', 'awaiting_admin_review'))
                  AND (? = 'super_admin' OR lr.campus_id = ?)
                ORDER BY pm.updated_at DESC LIMIT 100
                """, campus_scope,
            ).fetchall()
        ]
        audit_logs = [
            dict(r) for r in conn.execute(
                """SELECT * FROM audit_logs WHERE ? = 'super_admin' OR actor_user_id = ?
                   ORDER BY created_at DESC LIMIT 40""", (admin["role"], admin["id"]),
            ).fetchall()
        ]
        for a in audit_logs:
            a["details"] = json.loads(a["details"] or "{}")

        cat_counts = [
            dict(r)
            for r in conn.execute(
                "SELECT category, COUNT(*) AS count FROM lost_reports WHERE (? = 'super_admin' OR campus_id = ?) GROUP BY category ORDER BY count DESC",
                campus_scope,
            ).fetchall()
        ]

    return {
        "heatmap_points": lost_pts + found_pts,
        "disputed_cases": disputed,
        "audit_logs": audit_logs,
        "category_breakdown": cat_counts,
    }


@router.get("/admin/users")
def admin_list_users(admin: Dict[str, Any] = Depends(require_super_admin)):
    with get_conn() as conn:
        rows = [
            dict(r)
            for r in conn.execute(
                """
                SELECT u.id, u.email, u.role, u.email_verified, u.is_active, u.created_at,
                       p.full_name, p.student_id, p.department
                FROM users u
                LEFT JOIN profiles p ON p.user_id = u.id
                ORDER BY u.created_at DESC
                """
            ).fetchall()
        ]
    return {"users": rows}


@router.patch("/admin/users/{target_user_id}")
def admin_update_user(
    target_user_id: str,
    payload: UserRoleUpdateRequest,
    admin: Dict[str, Any] = Depends(require_super_admin),
):
    ts = now_iso()
    with get_conn(write_lock=True) as conn:
        if target_user_id == admin["id"]:
            raise HTTPException(status_code=409, detail="Use a second super administrator to change your own access")
        if conn.execute("SELECT 1 FROM users WHERE id = ?", (target_user_id,)).fetchone() is None:
            raise HTTPException(status_code=404, detail="User not found")
        if payload.is_active is not None:
            conn.execute(
                "UPDATE users SET role = ?, is_active = ?, updated_at = ? WHERE id = ?",
                (payload.role, int(payload.is_active), ts, target_user_id),
            )
        else:
            conn.execute(
                "UPDATE users SET role = ?, updated_at = ? WHERE id = ?",
                (payload.role, ts, target_user_id),
            )
    _audit(admin["id"], "USER_ROLE_UPDATED", "users", target_user_id, payload.model_dump(), admin.get("ip"))
    return {"status": "updated"}


@router.get("/settings")
def get_system_settings():
    settings = get_settings()
    return {
        "matching": get_matching_config(),
        "demo_mode": settings.demo_mode,
        "adapters": {
            "database": "local_sqlite",
            "authentication": "local_auth",
            "image_storage": active_storage_adapter(),
            "vision": f"gemini_vision ({settings.gemini_model})" if settings.gemini_api_key else "local_cv_pillow",
            "notifications": "in_app",
            "image_matching": "pillow_numpy_512d",
        },
    }


@router.put("/settings")
def update_system_settings(
    payload: SystemSettingsUpdate,
    admin: Dict[str, Any] = Depends(require_super_admin),
):
    total = payload.weight_image + payload.weight_description + payload.weight_location + payload.weight_time + payload.weight_category
    if abs(total - 1.0) > 0.000001:
        raise HTTPException(status_code=400, detail=f"Matching weights must sum to 1.0 (currently {total:.2f})")
    if not payload.threshold_weak < payload.threshold_possible < payload.threshold_strong:
        raise HTTPException(status_code=422, detail="Confidence thresholds must be strictly increasing")
    ts = now_iso()
    with get_conn() as conn:
        conn.execute(
            "INSERT OR REPLACE INTO system_settings VALUES ('matching_config', ?, ?)",
            (json.dumps(payload.model_dump()), ts),
        )
    _audit(admin["id"], "SYSTEM_SETTINGS_UPDATED", "system_settings", None, payload.model_dump(), admin.get("ip"))
    return {"status": "updated", "matching": payload.model_dump()}
