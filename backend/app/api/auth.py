from typing import Any, Dict, List

from app.api.common import (
    _audit,
    _campus_id,
)
from app.core.config import get_settings
from app.core.security import (
    SESSION_COOKIE,
    SESSION_SECONDS,
    create_access_token,
    get_current_user,
    hash_password,
    rate_limit,
    require_csrf_header,
    settings_account_available,
    verify_password,
)
from app.db.database import get_conn, new_uuid, now_iso
from app.models.schemas import (
    ForgotPasswordRequest,
    LoginRequest,
    ProfileUpdateRequest,
    RegisterRequest,
)
from fastapi import APIRouter, Depends, HTTPException, Request, Response

router = APIRouter()


def _start_session(request: Request, response: Response, user_id: str) -> str:
    token = create_access_token(user_id)
    if request.headers.get("X-Detective-Request") == "1":
        response.set_cookie(
            SESSION_COOKIE, token, max_age=SESSION_SECONDS, httponly=True,
            secure=not get_settings().is_local, samesite="lax",
        )
    return token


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
