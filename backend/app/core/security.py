import base64
import hashlib
import hmac
import json
import secrets
import time
from threading import Lock
from typing import Any, Dict, Optional

from app.core.config import get_settings
from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

SESSION_COOKIE = "detective_session"
SESSION_SECONDS = 60 * 60 * 8
_DEMO_USER_IDS = {"user-student-1", "user-student-2", "user-admin-1", "user-super-1"}


def settings_account_available(user_id: str) -> bool:
    return user_id not in _DEMO_USER_IDS or get_settings().demo_mode

bearer_scheme = HTTPBearer(auto_error=False)

# Simple in-memory sliding-window rate limiter
_RATE_BUCKETS: Dict[str, tuple[float, list[float]]] = {}
_RATE_LOCK = Lock()
_LAST_SWEEP = 0.0


def hash_password(password: str, salt: Optional[str] = None) -> str:
    salt = salt or secrets.token_hex(16)
    dk = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt.encode("utf-8"), 120_000)
    return f"{salt}${dk.hex()}"


def verify_password(password: str, stored_hash: str) -> bool:
    try:
        salt, expected = stored_hash.split("$", 1)
    except ValueError:
        return False
    candidate = hash_password(password, salt)
    return hmac.compare_digest(candidate, stored_hash)


def create_access_token(user_id: str, expires_in: int = SESSION_SECONDS) -> str:
    settings = get_settings()
    payload = {
        "sub": user_id,
        "exp": int(time.time()) + expires_in,
    }
    raw = json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")
    b64 = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    sig = hmac.new(settings.secret_key.encode("utf-8"), b64.encode("ascii"), hashlib.sha256).hexdigest()
    return f"{b64}.{sig}"


def decode_access_token(token: str) -> Optional[Dict[str, Any]]:
    settings = get_settings()
    try:
        b64, sig = token.split(".", 1)
        expected_sig = hmac.new(
            settings.secret_key.encode("utf-8"), b64.encode("ascii"), hashlib.sha256
        ).hexdigest()
        if not hmac.compare_digest(sig, expected_sig):
            return None
        padding = "=" * (-len(b64) % 4)
        payload = json.loads(base64.urlsafe_b64decode(b64 + padding).decode("utf-8"))
        if payload.get("exp", 0) <= int(time.time()) or not isinstance(payload.get("sub"), str):
            return None
        return payload
    except (ValueError, AttributeError, TypeError):
        return None


def rate_limit(key: str, max_requests: int = 20, window_seconds: int = 60) -> None:
    """Record an accepted request or raise HTTP 429 with a retry interval."""
    global _LAST_SWEEP
    now = time.monotonic()
    with _RATE_LOCK:
        if now - _LAST_SWEEP >= 60:
            for expired in [name for name, (expiry, _) in _RATE_BUCKETS.items() if expiry <= now]:
                del _RATE_BUCKETS[expired]
            _LAST_SWEEP = now
        _, bucket = _RATE_BUCKETS.get(key, (0, []))
        bucket = [ts for ts in bucket if now - ts < window_seconds]
        if len(bucket) >= max_requests or (key not in _RATE_BUCKETS and len(_RATE_BUCKETS) >= 10_000):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Rate limit exceeded. Please wait before retrying.",
                headers={"Retry-After": str(window_seconds)},
            )
        _RATE_BUCKETS[key] = (now + window_seconds, [*bucket, now])


def get_optional_user(
    request: Request,
    creds: Optional[HTTPAuthorizationCredentials] = Depends(bearer_scheme),
) -> Optional[Dict[str, Any]]:
    from app.db.database import get_conn

    token = creds.credentials if creds else request.cookies.get(SESSION_COOKIE)
    if not token:
        return None
    if not creds and request.method not in {"GET", "HEAD", "OPTIONS"}:
        require_csrf_header(request)
    payload = decode_access_token(token)
    if not payload or not settings_account_available(payload["sub"]):
        return None
    with get_conn() as conn:
        row = conn.execute(
            """
            SELECT u.id, u.email, u.role, p.campus_id
            FROM users u LEFT JOIN profiles p ON p.user_id = u.id
            WHERE u.id = ? AND u.is_active = 1
            """,
            (payload["sub"],),
        ).fetchone()
    if row is None:
        return None
    return {**dict(row), "ip": request.client.host if request.client else "unknown"}


def require_csrf_header(request: Request) -> None:
    if request.headers.get("X-Detective-Request") != "1":
        raise HTTPException(status_code=403, detail="Missing session request header")


def get_current_user(user: Optional[Dict[str, Any]] = Depends(get_optional_user)) -> Dict[str, Any]:
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return user


def require_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") not in ("campus_admin", "super_admin"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Campus Administrator privileges required",
        )
    return user


def require_super_admin(user: Dict[str, Any] = Depends(get_current_user)) -> Dict[str, Any]:
    if user.get("role") != "super_admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Super Administrator privileges required",
        )
    return user
