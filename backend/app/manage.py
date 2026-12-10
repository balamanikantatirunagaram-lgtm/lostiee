"""Local operator commands for a fresh deployment without demo accounts."""

import argparse
import json

from app.db.database import get_conn, init_db, new_uuid, now_iso


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    campus = commands.add_parser("add-campus")
    campus.add_argument("code")
    campus.add_argument("name")
    campus.add_argument("city")
    campus.add_argument("latitude", type=float)
    campus.add_argument("longitude", type=float)
    promote = commands.add_parser("bootstrap-admin")
    promote.add_argument("email")
    args = parser.parse_args()
    init_db()
    ts = now_iso()

    with get_conn(write_lock=True) as conn:
        if args.command == "add-campus":
            if not -90 <= args.latitude <= 90 or not -180 <= args.longitude <= 180:
                parser.error("Campus coordinates are out of bounds")
            conn.execute(
                "INSERT INTO campuses VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (new_uuid(), args.name, args.code, args.city, args.latitude, args.longitude, ts, ts),
            )
            print("Campus created.")
            return

        if conn.execute("SELECT 1 FROM users WHERE role = 'super_admin' AND is_active = 1").fetchone():
            parser.error("A super administrator already exists")
        row = conn.execute(
            "SELECT id FROM users WHERE email = ? AND is_active = 1",
            (args.email.strip().lower(),),
        ).fetchone()
        if not row:
            parser.error("Register the intended staff account before running this command")
        conn.execute("UPDATE users SET role = 'super_admin', updated_at = ? WHERE id = ?", (ts, row["id"]))
        conn.execute(
            "INSERT INTO audit_logs VALUES (?, NULL, 'BOOTSTRAP_SUPER_ADMIN', 'users', ?, ?, NULL, ?, ?)",
            (new_uuid(), row["id"], json.dumps({"actor": "deployment operator"}), ts, ts),
        )
        print("Super administrator created.")


if __name__ == "__main__":
    main()
