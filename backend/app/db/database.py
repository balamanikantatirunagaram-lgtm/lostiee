import json
import sqlite3
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Generator, List, Optional

from app.core.config import get_settings
from app.core.security import hash_password


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_uuid() -> str:
    return str(uuid.uuid4())


def get_db_path() -> Path:
    settings = get_settings()
    return settings.data_dir / "detective.db"


_report_connection: ContextVar[sqlite3.Connection | None] = ContextVar("report_connection", default=None)


@contextmanager
def report_transaction():
    """Run SQLite-only report intake and its synchronous graph steps atomically."""
    with get_conn(write_lock=True) as conn:
        token = _report_connection.set(conn)
        try:
            yield conn
        finally:
            _report_connection.reset(token)


@contextmanager
def get_conn(*, write_lock: bool = False) -> Generator[sqlite3.Connection, None, None]:
    active = _report_connection.get()
    if active is not None:
        yield active
        return

    conn = sqlite3.connect(get_db_path(), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        if write_lock:
            conn.execute("BEGIN IMMEDIATE")
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                email_verified INTEGER NOT NULL DEFAULT 1,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS campuses (
                id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                code TEXT UNIQUE NOT NULL,
                city TEXT NOT NULL,
                center_lat REAL NOT NULL,
                center_lng REAL NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS profiles (
                id TEXT PRIMARY KEY,
                user_id TEXT UNIQUE NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                campus_id TEXT REFERENCES campuses(id) ON DELETE SET NULL,
                full_name TEXT NOT NULL,
                student_id TEXT,
                phone TEXT,
                department TEXT,
                avatar_url TEXT,
                fcm_token TEXT,
                email_notifications INTEGER NOT NULL DEFAULT 1,
                push_notifications INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS campus_locations (
                id TEXT PRIMARY KEY,
                campus_id TEXT NOT NULL REFERENCES campuses(id) ON DELETE CASCADE,
                name TEXT NOT NULL,
                building_code TEXT,
                zone TEXT NOT NULL,
                latitude REAL NOT NULL,
                longitude REAL NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS lost_reports (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                campus_id TEXT REFERENCES campuses(id) ON DELETE SET NULL,
                location_id TEXT REFERENCES campus_locations(id) ON DELETE SET NULL,
                item_name TEXT NOT NULL,
                category TEXT NOT NULL,
                description TEXT NOT NULL,
                distinguishing_characteristics TEXT NOT NULL DEFAULT '',
                private_verification_notes TEXT NOT NULL DEFAULT '',
                last_known_location TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                lost_at TEXT NOT NULL,
                contact_preference TEXT NOT NULL DEFAULT 'in_app',
                status TEXT NOT NULL DEFAULT 'Reported',
                priority_score REAL NOT NULL DEFAULT 0.5,
                is_suspicious INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS found_reports (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                campus_id TEXT REFERENCES campuses(id) ON DELETE SET NULL,
                location_id TEXT REFERENCES campus_locations(id) ON DELETE SET NULL,
                item_name TEXT NOT NULL,
                detected_category TEXT NOT NULL,
                description TEXT NOT NULL,
                private_identifying_details TEXT NOT NULL DEFAULT '',
                discovery_location TEXT NOT NULL,
                latitude REAL,
                longitude REAL,
                found_at TEXT NOT NULL,
                found_condition TEXT NOT NULL DEFAULT 'Good',
                custody_location TEXT NOT NULL DEFAULT 'Campus Security & Lost Property Desk',
                status TEXT NOT NULL DEFAULT 'Reported',
                is_suspicious INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS item_images (
                id TEXT PRIMARY KEY,
                report_type TEXT NOT NULL,
                lost_report_id TEXT REFERENCES lost_reports(id) ON DELETE CASCADE,
                found_report_id TEXT REFERENCES found_reports(id) ON DELETE CASCADE,
                storage_path TEXT NOT NULL,
                public_url TEXT,
                is_primary INTEGER NOT NULL DEFAULT 1,
                detected_objects TEXT NOT NULL DEFAULT '[]',
                visual_attributes TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS image_embeddings (
                id TEXT PRIMARY KEY,
                image_id TEXT UNIQUE NOT NULL REFERENCES item_images(id) ON DELETE CASCADE,
                model_name TEXT NOT NULL,
                embedding TEXT NOT NULL,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS investigations (
                id TEXT PRIMARY KEY,
                lost_report_id TEXT REFERENCES lost_reports(id) ON DELETE CASCADE,
                found_report_id TEXT REFERENCES found_reports(id) ON DELETE CASCADE,
                status TEXT NOT NULL DEFAULT 'active',
                priority TEXT NOT NULL DEFAULT 'normal',
                summary TEXT NOT NULL DEFAULT '',
                current_stage TEXT NOT NULL DEFAULT 'intake',
                state_snapshot TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS potential_matches (
                id TEXT PRIMARY KEY,
                investigation_id TEXT REFERENCES investigations(id) ON DELETE SET NULL,
                lost_report_id TEXT NOT NULL REFERENCES lost_reports(id) ON DELETE CASCADE,
                found_report_id TEXT NOT NULL REFERENCES found_reports(id) ON DELETE CASCADE,
                overall_score REAL NOT NULL,
                image_score REAL NOT NULL,
                description_score REAL NOT NULL,
                location_score REAL NOT NULL,
                time_score REAL NOT NULL,
                category_score REAL NOT NULL,
                confidence_tier TEXT NOT NULL,
                explanation TEXT NOT NULL,
                matching_characteristics TEXT NOT NULL DEFAULT '[]',
                status TEXT NOT NULL DEFAULT 'pending',
                flagged_for_admin INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(lost_report_id, found_report_id)
            );

            CREATE TABLE IF NOT EXISTS verification_questions (
                id TEXT PRIMARY KEY,
                match_id TEXT NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
                question_text TEXT NOT NULL,
                expected_answer TEXT NOT NULL,
                question_order INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS verification_responses (
                id TEXT PRIMARY KEY,
                match_id TEXT NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
                claimant_user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                answers TEXT NOT NULL DEFAULT '[]',
                evaluation_score REAL NOT NULL DEFAULT 0,
                passed INTEGER NOT NULL DEFAULT 0,
                suspicious_flag INTEGER NOT NULL DEFAULT 0,
                evaluator_notes TEXT NOT NULL DEFAULT '',
                admin_reviewed_by TEXT REFERENCES users(id) ON DELETE SET NULL,
                admin_decision TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS agent_logs (
                id TEXT PRIMARY KEY,
                investigation_id TEXT REFERENCES investigations(id) ON DELETE CASCADE,
                agent_name TEXT NOT NULL,
                action TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'completed',
                structured_output TEXT NOT NULL DEFAULT '{}',
                duration_ms INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id TEXT PRIMARY KEY,
                user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
                match_id TEXT REFERENCES potential_matches(id) ON DELETE SET NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                notification_type TEXT NOT NULL DEFAULT 'match_alert',
                channel TEXT NOT NULL DEFAULT 'in_app',
                dedupe_key TEXT UNIQUE,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS recovery_records (
                id TEXT PRIMARY KEY,
                match_id TEXT UNIQUE NOT NULL REFERENCES potential_matches(id) ON DELETE CASCADE,
                lost_report_id TEXT NOT NULL REFERENCES lost_reports(id) ON DELETE CASCADE,
                found_report_id TEXT NOT NULL REFERENCES found_reports(id) ON DELETE CASCADE,
                custody_location TEXT NOT NULL,
                scheduled_handover_at TEXT,
                approved_by_admin_id TEXT REFERENCES users(id) ON DELETE SET NULL,
                handover_code TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Awaiting Handover',
                owner_confirmed INTEGER NOT NULL DEFAULT 0,
                finder_or_authority_confirmed INTEGER NOT NULL DEFAULT 0,
                completed_at TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_logs (
                id TEXT PRIMARY KEY,
                actor_user_id TEXT REFERENCES users(id) ON DELETE SET NULL,
                action TEXT NOT NULL,
                resource_type TEXT NOT NULL,
                resource_id TEXT,
                details TEXT NOT NULL DEFAULT '{}',
                ip_address TEXT,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS system_settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        with conn:
            conn.execute("BEGIN IMMEDIATE")
            columns = {row["name"] for row in conn.execute("PRAGMA table_info(item_images)")}
            if "uploaded_by" not in columns:
                conn.execute("ALTER TABLE item_images ADD COLUMN uploaded_by TEXT REFERENCES users(id) ON DELETE CASCADE")
            for statement in (
                "CREATE INDEX IF NOT EXISTS idx_images_lost ON item_images(lost_report_id, is_primary DESC, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_images_found ON item_images(found_report_id, is_primary DESC, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_lost_campus_status ON lost_reports(campus_id, status)",
                "CREATE INDEX IF NOT EXISTS idx_found_campus_status ON found_reports(campus_id, status)",
                "CREATE INDEX IF NOT EXISTS idx_lost_user_created ON lost_reports(user_id, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_found_user_created ON found_reports(user_id, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_unread_notifications ON notifications(user_id) WHERE is_read = 0",
                "CREATE INDEX IF NOT EXISTS idx_notifications_user_created ON notifications(user_id, created_at DESC)",
                "CREATE INDEX IF NOT EXISTS idx_logs_investigation ON agent_logs(investigation_id, created_at)",
                "CREATE INDEX IF NOT EXISTS idx_verification_match ON verification_responses(match_id, created_at DESC)",
            ):
                conn.execute(statement)


def _create_sample_image(filename: str, bg_rgb: tuple[int, int, int], accent_rgb: tuple[int, int, int], label: str) -> str:
    from PIL import Image, ImageDraw

    settings = get_settings()
    path = settings.upload_dir / filename
    if not path.exists():
        img = Image.new("RGB", (480, 360), bg_rgb)
        draw = ImageDraw.Draw(img)
        draw.rounded_rectangle([80, 70, 400, 290], radius=24, fill=accent_rgb, outline=(255, 255, 255), width=4)
        draw.rectangle([120, 120, 360, 150], fill=(255, 255, 255))
        draw.text((130, 180), label[:26], fill=(255, 255, 255))
        img.save(path, format="PNG")
    return f"/uploads/{filename}"


def seed_demo_data() -> None:
    from app.services.vision import analyze_image_file

    with get_conn(write_lock=True) as conn:
        existing = conn.execute("SELECT COUNT(*) FROM users").fetchone()[0]
        if existing > 0:
            return

        ts = now_iso()
        t_minus_4h = (datetime.now(timezone.utc) - timedelta(hours=4)).isoformat()
        t_minus_2h = (datetime.now(timezone.utc) - timedelta(hours=2)).isoformat()
        t_minus_1d = (datetime.now(timezone.utc) - timedelta(days=1)).isoformat()
        t_minus_20h = (datetime.now(timezone.utc) - timedelta(hours=20)).isoformat()

        # Campuses
        campus_main = "11111111-1111-1111-1111-111111111111"
        campus_west = "22222222-2222-2222-2222-222222222222"
        conn.execute(
            "INSERT INTO campuses VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (campus_main, "Northbridge University Main Campus", "NBU-MAIN", "Cambridge", 42.3736, -71.1190, ts, ts),
        )
        conn.execute(
            "INSERT INTO campuses VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (campus_west, "Northbridge Medical & West Campus", "NBU-WEST", "Boston", 42.3370, -71.1045, ts, ts),
        )

        # Campus Locations
        locations = [
            ("loc-lib", campus_main, "Science & Engineering Library", "LIB-01", "Academic Core", 42.3748, -71.1165),
            ("loc-stu", campus_main, "Student Union Commons", "STU-02", "Central Quad", 42.3729, -71.1198),
            ("loc-cs", campus_main, "Turing Computer Science Hall", "CS-04", "North Engineering", 42.3761, -71.1172),
            ("loc-rec", campus_main, "Campus Recreation Center", "REC-01", "West Athletics", 42.3714, -71.1235),
            ("loc-sec", campus_main, "Campus Security & Lost Property Desk", "SEC-00", "Main Gate", 42.3732, -71.1211),
        ]
        for lid, cid, name, code, zone, lat, lng in locations:
            conn.execute(
                "INSERT INTO campus_locations VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)",
                (lid, cid, name, code, zone, lat, lng, ts, ts),
            )

        # Users (demo accounts)
        student_id = "user-student-1"
        finder_id = "user-student-2"
        admin_id = "user-admin-1"
        super_id = "user-super-1"

        users = [
            (student_id, "alex.chen@northbridge.edu", hash_password("Detective123!"), "student", "Alex Chen", "NBU-2026-1042", "Computer Science"),
            (finder_id, "maya.patel@northbridge.edu", hash_password("Detective123!"), "student", "Maya Patel", "NBU-2026-2189", "Electrical Engineering"),
            (admin_id, "security.admin@northbridge.edu", hash_password("Admin123!"), "campus_admin", "Officer Elena Vance", "STAFF-0041", "Campus Safety"),
            (super_id, "super.admin@northbridge.edu", hash_password("Super123!"), "super_admin", "Director Marcus Cole", "STAFF-0001", "University Operations"),
        ]
        for uid, email, pw_hash, role, full_name, sid, dept in users:
            conn.execute(
                "INSERT INTO users VALUES (?, ?, ?, ?, 1, 1, ?, ?)",
                (uid, email, pw_hash, role, ts, ts),
            )
            conn.execute(
                "INSERT INTO profiles VALUES (?, ?, ?, ?, ?, ?, ?, NULL, NULL, 1, 1, ?, ?)",
                (new_uuid(), uid, campus_main, full_name, sid, "+1-555-0199", dept, ts, ts),
            )

        # Create sample images
        img_wallet_lost_url = _create_sample_image("sample_wallet_lost.png", (24, 28, 36), (48, 56, 68), "BLACK LEATHER WALLET")
        img_wallet_found_url = _create_sample_image("sample_wallet_found.png", (28, 32, 42), (52, 60, 74), "BLACK BIFOLD WALLET")
        img_laptop_lost_url = _create_sample_image("sample_laptop_lost.png", (210, 215, 224), (140, 148, 160), "SILVER MACBOOK PRO 14")
        img_keys_found_url = _create_sample_image("sample_keys_found.png", (40, 58, 92), (200, 168, 72), "BLUE LANYARD + KEYS")

        # Lost Reports
        lost_1 = "lost-wallet-1"
        lost_2 = "lost-laptop-1"
        conn.execute(
            """
            INSERT INTO lost_reports VALUES (
                ?, ?, ?, 'loc-lib', ?, 'Wallets', ?, ?, ?, ?, 42.3748, -71.1165, ?, 'in_app', 'Awaiting Verification', 0.88, 0, ?, ?
            )
            """,
            (
                lost_1,
                student_id,
                campus_main,
                "Matte Black Leather Bifold Wallet",
                "Slim black full-grain leather bifold wallet lost near the 2nd floor quiet study desks at Science & Engineering Library.",
                "Subtle silver corner clip, slight scuff on back fold.",
                "Navy blue interior lining; contains a transit metro card and a brass guitar pick in the coin pocket.",
                "Science & Engineering Library — 2nd Floor Quiet Zone",
                t_minus_4h,
                ts,
                ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO lost_reports VALUES (
                ?, ?, ?, 'loc-cs', ?, 'Electronics', ?, ?, ?, ?, 42.3761, -71.1172, ?, 'in_app', 'Under Investigation', 0.92, 0, ?, ?
            )
            """,
            (
                lost_2,
                student_id,
                campus_main,
                "Silver 14-inch MacBook Pro",
                "Space silver 14-inch MacBook Pro in a charcoal felt sleeve, left in Turing Hall Room 204 after algorithms lecture.",
                "Small geometric sticker on bottom left corner of lid.",
                "Lock screen wallpaper shows a mountain ridge; asset tag ends in 4492.",
                "Turing Computer Science Hall — Room 204",
                t_minus_1d,
                ts,
                ts,
            ),
        )

        # Found Reports
        found_1 = "found-wallet-1"
        found_2 = "found-keys-1"
        conn.execute(
            """
            INSERT INTO found_reports VALUES (
                ?, ?, ?, 'loc-lib', ?, 'Wallets', ?, ?, ?, 42.3745, -71.1169, ?, 'Good', 'Campus Security & Lost Property Desk', 'Awaiting Verification', 0, ?, ?
            )
            """,
            (
                found_1,
                finder_id,
                campus_main,
                "Black Leather Bifold Wallet",
                "Found a slim black leather bifold wallet on a study table near the Science Library staircase.",
                "Navy blue interior lining, contains transit card and a metallic guitar pick.",
                "Science & Engineering Library — Main Staircase Landing",
                t_minus_2h,
                ts,
                ts,
            ),
        )
        conn.execute(
            """
            INSERT INTO found_reports VALUES (
                ?, ?, ?, 'loc-stu', ?, 'Keys', ?, ?, ?, 42.3729, -71.1198, ?, 'Good', 'Student Union Info Desk', 'Under Investigation', 0, ?, ?
            )
            """,
            (
                found_2,
                finder_id,
                campus_main,
                "Blue Lanyard with Brass Keys",
                "Set of 3 brass keys on a dark blue university lanyard with a small silver carabiner.",
                "Key tag has handwritten room number 312B.",
                "Student Union Commons — Coffee Counter",
                t_minus_20h,
                ts,
                ts,
            ),
        )

        # Images + real embeddings
        settings = get_settings()
        sample_imgs = [
            ("img-lost-1", "lost", lost_1, None, "sample_wallet_lost.png", img_wallet_lost_url),
            ("img-found-1", "found", None, found_1, "sample_wallet_found.png", img_wallet_found_url),
            ("img-lost-2", "lost", lost_2, None, "sample_laptop_lost.png", img_laptop_lost_url),
            ("img-found-2", "found", None, found_2, "sample_keys_found.png", img_keys_found_url),
        ]
        for iid, rtype, lrid, frid, fname, pub_url in sample_imgs:
            fpath = settings.upload_dir / fname
            analysis = analyze_image_file(fpath, use_cloud_vision=False)
            conn.execute(
                "INSERT INTO item_images (id, report_type, lost_report_id, found_report_id, storage_path, public_url, is_primary, detected_objects, visual_attributes, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, 1, ?, ?, ?, ?)",
                (
                    iid,
                    rtype,
                    lrid,
                    frid,
                    str(fpath),
                    pub_url,
                    json.dumps(analysis["detected_objects"]),
                    json.dumps(analysis["visual_attributes"]),
                    ts,
                    ts,
                ),
            )
            conn.execute(
                "INSERT INTO image_embeddings VALUES (?, ?, ?, ?, ?, ?)",
                (new_uuid(), iid, analysis["embedding_model"], json.dumps(analysis["embedding"]), ts, ts),
            )

        # Investigation + Potential Match + Verification Questions + Agent Logs + Notification
        inv_1 = "inv-wallet-1"
        conn.execute(
            "INSERT INTO investigations VALUES (?, ?, ?, 'active', 'high', ?, 'verification', ?, ?, ?)",
            (
                inv_1,
                lost_1,
                found_1,
                "Strong visual, spatial (48m apart), and temporal (2h window) correlation between lost black leather wallet and found bifold wallet at Science Library.",
                json.dumps({"stage": "verification", "confidence": 91.4}),
                ts,
                ts,
            ),
        )

        match_1 = "match-wallet-1"
        conn.execute(
            """
            INSERT INTO potential_matches VALUES (
                ?, ?, ?, ?, 91.4, 93.2, 87.5, 96.8, 91.0, 100.0, 'Strong potential match',
                ?, ?, 'awaiting_verification', 0, ?, ?
            )
            """,
            (
                match_1,
                inv_1,
                lost_1,
                found_1,
                "Both reports describe a slim black leather bifold wallet in the Science & Engineering Library within a 2-hour window. Visual embeddings and color histograms align closely.",
                json.dumps(["Black leather material", "Bifold form factor", "Science Library proximity (48m)", "2-hour temporal window"]),
                ts,
                ts,
            ),
        )

        q_items = [
            ("What colour is the interior lining of the wallet?", "Navy blue"),
            ("What small non-card item was kept inside the coin pocket?", "Brass guitar pick"),
            ("Which transit or commuter card was stored inside?", "Transit metro card"),
        ]
        for idx, (qt, ea) in enumerate(q_items, start=1):
            conn.execute(
                "INSERT INTO verification_questions VALUES (?, ?, ?, ?, ?, ?, ?)",
                (new_uuid(), match_1, qt, ea, idx, ts, ts),
            )

        agent_steps = [
            ("ObjectDetectionAgent", "Extracted visual attributes & 512-d embedding for found wallet", {"category": "Wallets", "colors": ["black", "charcoal"], "adapter": "local_cv_pillow"}, 42),
            ("IntelligentMatchingAgent", "Ranked candidate matches via cosine + weighted scoring", {"top_match_id": match_1, "overall_score": 91.4}, 38),
            ("ContextInvestigationAgent", "Evaluated campus proximity (48m) and 2h recovery window", {"location_score": 96.8, "time_score": 91.0}, 29),
            ("OwnershipVerificationAgent", "Generated 3 private ownership verification questions", {"question_count": 3, "private_fields_protected": True}, 51),
            ("NotificationAgent", "Dispatched match alert to claimant Alex Chen", {"channel": "in_app", "deduped": False}, 18),
        ]
        for aname, act, sout, dur in agent_steps:
            conn.execute(
                "INSERT INTO agent_logs VALUES (?, ?, ?, ?, 'completed', ?, ?, ?, ?)",
                (new_uuid(), inv_1, aname, act, json.dumps(sout), dur, ts, ts),
            )

        conn.execute(
            "INSERT INTO notifications VALUES (?, ?, ?, ?, ?, 'match_alert', 'in_app', ?, 0, ?, ?)",
            (
                new_uuid(),
                student_id,
                match_1,
                "Strong Match Found (91.4%): Black Leather Bifold Wallet",
                "AI Detective identified a strong potential match near Science & Engineering Library. Complete ownership verification to claim.",
                f"match:{match_1}:{student_id}",
                ts,
                ts,
            ),
        )

        # Default system settings
        default_cfg = {
            "weight_image": settings.weight_image,
            "weight_description": settings.weight_description,
            "weight_location": settings.weight_location,
            "weight_time": settings.weight_time,
            "weight_category": settings.weight_category,
            "threshold_strong": settings.threshold_strong,
            "threshold_possible": settings.threshold_possible,
            "threshold_weak": settings.threshold_weak,
        }
        conn.execute(
            "INSERT INTO system_settings VALUES ('matching_config', ?, ?)",
            (json.dumps(default_cfg), ts),
        )
        conn.execute(
            "INSERT INTO audit_logs VALUES (?, ?, 'SYSTEM_SEED', 'system', NULL, ?, '127.0.0.1', ?, ?)",
            (new_uuid(), super_id, json.dumps({"note": "Initial campus demo dataset seeded"}), ts, ts),
        )
