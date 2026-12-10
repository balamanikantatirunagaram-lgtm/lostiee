from app.db.database import DatabaseConnection, new_uuid


def case_notice(
    conn: DatabaseConnection,
    *,
    match_id: str,
    user_id: str,
    kind: str,
    title: str,
    body: str,
    created_at: str,
    revision: str = "",
) -> None:
    """Insert a participant notification in the same transaction as its case change."""
    conn.execute(
        """INSERT INTO notifications
               (id, user_id, match_id, title, body, notification_type, channel, dedupe_key, is_read, created_at, updated_at)
           VALUES (?, ?, ?, ?, ?, ?, 'in_app', ?, 0, ?, ?)
           ON CONFLICT(dedupe_key) DO NOTHING""",
        (new_uuid(), user_id, match_id, title, body, kind,
         f"{kind}:{match_id}:{user_id}:{revision}", created_at, created_at),
    )


def notify_reviewers(conn: DatabaseConnection, match_id: str, parties, ts: str) -> None:
    reviewers = conn.execute(
        """SELECT u.id FROM users u LEFT JOIN profiles p ON p.user_id = u.id
           WHERE u.is_active = 1 AND u.id NOT IN (?, ?)
             AND (u.role = 'super_admin' OR (u.role = 'campus_admin' AND p.campus_id = ?))""",
        (parties["owner"], parties["finder"], parties["campus_id"]),
    )
    for reviewer in reviewers:
        case_notice(
            conn, match_id=match_id, user_id=reviewer["id"], kind="review_requested",
            title="Ownership review needed", body="Review the case evidence and record a decision.",
            created_at=ts,
        )
