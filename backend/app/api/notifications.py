from typing import Any, Dict

from app.core.security import (
    get_current_user,
)
from app.db.database import get_conn, now_iso
from fastapi import APIRouter, Depends

router = APIRouter()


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
            "SELECT COUNT(*) AS total FROM notifications WHERE user_id = ? AND is_read = 0", (user["id"],),
        ).fetchone()["total"]
    return {"notifications": rows, "unread_count": unread}


@router.get("/notifications/unread-count")
def count_unread_notifications(user: dict = Depends(get_current_user)):
    with get_conn() as conn:
        count = conn.execute(
            "SELECT COUNT(*) AS total FROM notifications WHERE user_id = ? AND is_read = 0", (user["id"],),
        ).fetchone()["total"]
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
