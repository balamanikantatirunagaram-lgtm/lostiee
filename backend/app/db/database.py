import json
import sqlite3
import uuid
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from pathlib import Path
from typing import Any, Generator, Sequence

from app.core.config import get_settings
from app.core.security import hash_password
from psycopg.rows import dict_row
from psycopg_pool import ConnectionPool


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def new_uuid() -> str:
    return str(uuid.uuid4())


def get_db_path() -> Path:
    settings = get_settings()
    return settings.data_dir / "detective.db"


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    def execute(self, statement: str, parameters: Sequence[Any] = ()):
        # All SQL templates come from the application. User values remain bound parameters.
        return self.connection.execute(statement.replace("?", "%s"), parameters or None)


@lru_cache(maxsize=1)
def _postgres_pool(dsn: str):
    pool = ConnectionPool(
        dsn, min_size=0, max_size=3, timeout=5, max_idle=30,
        kwargs={"row_factory": dict_row, "prepare_threshold": None, "connect_timeout": 5},
        open=False,
    )
    pool.open()
    return pool


def using_postgres() -> bool:
    return bool(get_settings().database_url)


DatabaseConnection = sqlite3.Connection | PostgresConnection
_report_connection: ContextVar[DatabaseConnection | None] = ContextVar("report_connection", default=None)


@contextmanager
def report_transaction():
    """Commit the report and all synchronous graph writes in one transaction."""
    with get_conn(write_lock=True) as conn:
        token = _report_connection.set(conn)
        try:
            yield conn
        finally:
            _report_connection.reset(token)


@contextmanager
def get_conn(*, write_lock: bool = False) -> Generator[DatabaseConnection, None, None]:
    active = _report_connection.get()
    if active is not None:
        yield active
        return

    if using_postgres():
        with _postgres_pool(get_settings().database_url).connection() as connection:
            with connection.transaction():
                connection.execute("SET LOCAL search_path TO lostiee, pg_catalog")
                if write_lock:
                    # Preserve the serialized state transitions used by the SQLite backend.
                    connection.execute("SELECT pg_advisory_xact_lock(1572366840)")
                yield PostgresConnection(connection)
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
    if using_postgres():
        # The runtime has data access. Schema changes run through the provisioning account.
        with get_conn() as conn:
            conn.execute("SELECT key FROM system_settings LIMIT 1")
        return
    with get_conn() as conn:
        conn.execute("PRAGMA journal_mode = WAL")
        conn.executescript(Path(__file__).with_name("schema.sql").read_text())
        conn.execute("BEGIN IMMEDIATE")
        columns = {row["name"] for row in conn.execute("PRAGMA table_info(item_images)")}
        if "uploaded_by" not in columns:
            conn.execute("ALTER TABLE item_images ADD COLUMN uploaded_by TEXT REFERENCES users(id) ON DELETE CASCADE")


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
        existing = conn.execute("SELECT COUNT(*) AS total FROM users").fetchone()["total"]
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
                "INSERT INTO image_embeddings (id, image_id, model_name, embedding, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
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
