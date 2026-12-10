import json
from typing import Any, Dict

from app.api.common import (
    _audit,
)
from app.core.config import get_settings
from app.core.security import (
    require_admin,
    require_super_admin,
)
from app.db.database import get_conn, now_iso, using_postgres
from app.models.schemas import (
    SystemSettingsUpdate,
    UserRoleUpdateRequest,
)
from app.services.matching import get_matching_config
from app.services.storage import active_storage_adapter
from fastapi import APIRouter, Depends, HTTPException

router = APIRouter()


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
            "database": "postgresql" if using_postgres() else "local_sqlite",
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
            """INSERT INTO system_settings VALUES ('matching_config', ?, ?)
               ON CONFLICT (key) DO UPDATE SET value = excluded.value, updated_at = excluded.updated_at""",
            (json.dumps(payload.model_dump()), ts),
        )
    _audit(admin["id"], "SYSTEM_SETTINGS_UPDATED", "system_settings", None, payload.model_dump(), admin.get("ip"))
    return {"status": "updated", "matching": payload.model_dump()}
