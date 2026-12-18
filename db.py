"""SQLite database layer (WAL mode), idempotent CSV loaders, workflows, and demo seed."""

from __future__ import annotations

import csv
import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_DB_PATH = DATA_DIR / "app.db"

RECYCLERS_REQUIRED_COLUMNS = [
    "centre_id",
    "name",
    "centre_type",
    "zone",
    "zone_areas",
    "area",
    "address_line",
    "landmark",
    "city",
    "pincode",
    "full_address",
    "phone",
    "hours",
    "accepts_ewaste",
    "accepted_materials",
    "doorstep_pickup",
    "app_route_fit",
    "registration_no",
    "verification_status",
    "maps_search_link",
    "notes",
    "source",
]

AMC_REQUIRED_COLUMNS = [
    "item",
    "type",
    "run_by",
    "handles",
    "coverage",
    "e_waste_relevant",
    "note",
]

CATALOG_REQUIRED_COLUMNS = [
    "catalog_id",
    "name",
    "category",
    "size_class",
    "hazard_flags",
    "wipe_data_needed",
    "default_route_hint",
    "indicative_value_range",
]

LISTING_STATUSES = (
    "DRAFT",
    "AI_CHECKING",
    "REJECTED",
    "NEEDS_INFO",
    "ROUTE_SUGGESTED",
    "ROUTE_CONFIRMED",
    "LISTED",
    "NGO_SELECTED",
    "PICKUP_REQUESTED",
    "DROPOFF_PENDING",
    "SCRAP_BROADCAST",
    "RESERVED",
    "COMPLETED",
)

ALLOWED_TRANSITIONS: dict[str, set[str]] = {
    "DRAFT": {"AI_CHECKING"},
    "AI_CHECKING": {"REJECTED", "NEEDS_INFO", "ROUTE_SUGGESTED"},
    "NEEDS_INFO": {"AI_CHECKING", "REJECTED", "ROUTE_SUGGESTED"},
    "REJECTED": set(),
    "ROUTE_SUGGESTED": {"ROUTE_CONFIRMED", "NEEDS_INFO"},
    "ROUTE_CONFIRMED": {
        "LISTED",
        "NGO_SELECTED",
        "PICKUP_REQUESTED",
        "DROPOFF_PENDING",
        "SCRAP_BROADCAST",
    },
    "LISTED": {"RESERVED", "PICKUP_REQUESTED", "DROPOFF_PENDING", "NGO_SELECTED", "SCRAP_BROADCAST"},
    "NGO_SELECTED": {"RESERVED", "COMPLETED"},
    "PICKUP_REQUESTED": {"RESERVED", "COMPLETED"},
    "DROPOFF_PENDING": {"RESERVED", "COMPLETED"},
    "SCRAP_BROADCAST": {"RESERVED", "COMPLETED"},
    "RESERVED": {"COMPLETED", "LISTED", "PICKUP_REQUESTED", "DROPOFF_PENDING", "SCRAP_BROADCAST"},
    "COMPLETED": set(),
}

CITY_CODE_MAP = {
    "ahmedabad": "AMD",
    "gandhinagar": "GND",
    "surat": "SRT",
    "vadodara": "BRD",
    "rajkot": "RJK",
    "mumbai": "MUM",
    "pune": "PNQ",
    "delhi": "DEL",
    "bengaluru": "BLR",
    "bangalore": "BLR",
    "hyderabad": "HYD",
    "chennai": "MAA",
    "kolkata": "CCU",
    "jaipur": "JAI",
}

VERIFIED_WHY_RECYCLE_FACTS = [
    {
        "fact": "Only 22.3% (13.8 billion kg) of the record 62 billion kg of global e-waste generated in 2022 was formally collected and recycled.",
        "source": "Global E-waste Monitor 2024 (ITU & UNITAR)",
        "url": "https://ewastemonitor.info/",
    },
    {
        "fact": "Under India's E-Waste (Management) Rules, 2022, only CPCB/SPCB registered recyclers are authorised to dismantle e-waste and recover metals safely.",
        "source": "Central Pollution Control Board (CPCB)",
        "url": "https://cpcb.nic.in/",
    },
    {
        "fact": "Recycling 1 million cell phones recovers over 35,000 lb of copper, 772 lb of silver, 75 lb of gold, and 33 lb of palladium, reducing virgin mining.",
        "source": "U.S. EPA Electronics Recycling",
        "url": "https://www.epa.gov/recycle/electronics-donation-and-recycling",
    },
]


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def city_to_code(city: str) -> str:
    cleaned = (city or "").strip().lower()
    if cleaned in CITY_CODE_MAP:
        return CITY_CODE_MAP[cleaned]
    letters = "".join(ch for ch in cleaned.upper() if ch.isalpha())
    return (letters[:3] or "CTY").ljust(3, "X")


def catalog_to_cat3(catalog_id: str) -> str:
    prefix = (catalog_id or "").split("-", 1)[0].strip().upper()
    letters = "".join(ch for ch in prefix if ch.isalnum())
    return (letters[:3] or "GEN").ljust(3, "X")


def get_connection(db_path: Path | str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    path = Path(db_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(path), timeout=10.0)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL;")
    conn.execute("PRAGMA foreign_keys=ON;")
    conn.execute("PRAGMA busy_timeout=5000;")
    return conn


def init_db(db_path: Path | str = DEFAULT_DB_PATH) -> None:
    with get_connection(db_path) as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL DEFAULT '',
                role TEXT NOT NULL DEFAULT 'citizen',
                language TEXT NOT NULL DEFAULT 'en',
                verified INTEGER NOT NULL DEFAULT 0,
                city TEXT NOT NULL DEFAULT 'Ahmedabad',
                area TEXT NOT NULL DEFAULT '',
                pincode TEXT NOT NULL DEFAULT '',
                college TEXT NOT NULL DEFAULT '',
                green_points INTEGER NOT NULL DEFAULT 0,
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS business_profiles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL UNIQUE,
                business_name TEXT NOT NULL,
                business_type TEXT NOT NULL,
                city TEXT NOT NULL,
                service_pincodes TEXT NOT NULL DEFAULT '',
                registration_no TEXT NOT NULL DEFAULT '',
                delivers_to TEXT NOT NULL DEFAULT '',
                document_path TEXT NOT NULL DEFAULT '',
                approval_status TEXT NOT NULL DEFAULT 'Pending',
                approved_at TEXT,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            );

            CREATE TABLE IF NOT EXISTS catalog (
                catalog_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                category TEXT NOT NULL,
                size_class TEXT NOT NULL,
                hazard_flags TEXT NOT NULL DEFAULT 'none',
                wipe_data_needed TEXT NOT NULL DEFAULT 'No',
                default_route_hint TEXT NOT NULL DEFAULT 'RECYCLE',
                indicative_value_range TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS listings (
                item_id TEXT PRIMARY KEY,
                owner_id INTEGER,
                catalog_id TEXT,
                title TEXT NOT NULL,
                category TEXT NOT NULL DEFAULT '',
                size_class TEXT NOT NULL DEFAULT 'small',
                hazard_flags TEXT NOT NULL DEFAULT 'none',
                wipe_data_needed TEXT NOT NULL DEFAULT 'No',
                brand TEXT NOT NULL DEFAULT '',
                age_years REAL,
                working_status TEXT NOT NULL DEFAULT 'unknown',
                condition TEXT NOT NULL DEFAULT 'good',
                quantity INTEGER NOT NULL DEFAULT 1,
                wants_money INTEGER NOT NULL DEFAULT 0,
                price REAL,
                city TEXT NOT NULL DEFAULT 'Ahmedabad',
                area TEXT NOT NULL DEFAULT '',
                pincode TEXT NOT NULL DEFAULT '',
                route TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'DRAFT',
                photos_json TEXT NOT NULL DEFAULT '[]',
                ai_provider_used TEXT NOT NULL DEFAULT '',
                ai_notes TEXT NOT NULL DEFAULT '',
                qr_path TEXT NOT NULL DEFAULT '',
                label_path TEXT NOT NULL DEFAULT '',
                dropoff_proof_path TEXT NOT NULL DEFAULT '',
                assigned_user_id INTEGER,
                buyer_user_id INTEGER,
                certificate_path TEXT NOT NULL DEFAULT '',
                is_student_corner INTEGER NOT NULL DEFAULT 0,
                student_meta_json TEXT NOT NULL DEFAULT '{}',
                is_demo INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (owner_id) REFERENCES users(id),
                FOREIGN KEY (catalog_id) REFERENCES catalog(catalog_id)
            );

            CREATE TABLE IF NOT EXISTS notifications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                phone TEXT NOT NULL DEFAULT '',
                channel TEXT NOT NULL DEFAULT 'bell',
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                related_item_id TEXT,
                is_read INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS otp_codes (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                phone TEXT NOT NULL,
                code TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                attempts INTEGER NOT NULL DEFAULT 0,
                used INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS audit_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL,
                action TEXT NOT NULL,
                old_status TEXT,
                new_status TEXT,
                actor TEXT NOT NULL DEFAULT 'system',
                details TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS support_tickets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                category TEXT NOT NULL DEFAULT 'general',
                message TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'open',
                created_at TEXT NOT NULL,
                FOREIGN KEY (user_id) REFERENCES users(id)
            );

            CREATE TABLE IF NOT EXISTS directory_centres (
                centre_id TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                centre_type TEXT NOT NULL DEFAULT '',
                zone TEXT NOT NULL DEFAULT '',
                zone_areas TEXT NOT NULL DEFAULT '',
                area TEXT NOT NULL DEFAULT '',
                address_line TEXT NOT NULL DEFAULT '',
                landmark TEXT NOT NULL DEFAULT '',
                city TEXT NOT NULL DEFAULT '',
                pincode TEXT NOT NULL DEFAULT '',
                full_address TEXT NOT NULL DEFAULT '',
                phone TEXT NOT NULL DEFAULT '',
                hours TEXT NOT NULL DEFAULT '',
                accepts_ewaste TEXT NOT NULL DEFAULT '',
                accepted_materials TEXT NOT NULL DEFAULT '',
                doorstep_pickup TEXT NOT NULL DEFAULT '',
                app_route_fit TEXT NOT NULL DEFAULT '',
                registration_no TEXT NOT NULL DEFAULT '',
                verification_status TEXT NOT NULL DEFAULT '',
                maps_search_link TEXT NOT NULL DEFAULT '',
                notes TEXT NOT NULL DEFAULT '',
                source TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS amc_services (
                item TEXT PRIMARY KEY,
                type TEXT NOT NULL DEFAULT '',
                run_by TEXT NOT NULL DEFAULT '',
                handles TEXT NOT NULL DEFAULT '',
                coverage TEXT NOT NULL DEFAULT '',
                e_waste_relevant TEXT NOT NULL DEFAULT '',
                note TEXT NOT NULL DEFAULT ''
            );

            CREATE TABLE IF NOT EXISTS id_sequences (
                seq_key TEXT PRIMARY KEY,
                last_seq INTEGER NOT NULL DEFAULT 0
            );
            """
        )


def _read_and_validate_csv(csv_path: Path, required_columns: list[str]) -> list[dict[str, str]]:
    if not csv_path.exists():
        msg = f"CSV load error: file not found: {csv_path}"
        print(msg)
        raise FileNotFoundError(msg)

    with csv_path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if not reader.fieldnames:
            msg = f"CSV load error: {csv_path.name} has no header row."
            print(msg)
            raise ValueError(msg)

        present = {col.strip() for col in reader.fieldnames}
        missing = [col for col in required_columns if col not in present]
        if missing:
            msg = f"CSV load error: {csv_path.name} is missing required column(s): {', '.join(missing)}"
            print(msg)
            raise ValueError(msg)

        rows: list[dict[str, str]] = []
        for raw_row in reader:
            cleaned = {k.strip(): (v.strip() if isinstance(v, str) else "") for k, v in raw_row.items() if k}
            if any(cleaned.values()):
                rows.append(cleaned)
        return rows


def load_recyclers_csv(
    csv_path: Path | str = DATA_DIR / "recyclers.csv",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    rows = _read_and_validate_csv(Path(csv_path), RECYCLERS_REQUIRED_COLUMNS)
    cols_sql = ", ".join(RECYCLERS_REQUIRED_COLUMNS)
    placeholders = ", ".join("?" for _ in RECYCLERS_REQUIRED_COLUMNS)
    updates = ", ".join(
        f"{col}=excluded.{col}" for col in RECYCLERS_REQUIRED_COLUMNS if col != "centre_id"
    )
    sql = (
        f"INSERT INTO directory_centres ({cols_sql}) VALUES ({placeholders}) "
        f"ON CONFLICT(centre_id) DO UPDATE SET {updates}"
    )
    with get_connection(db_path) as conn:
        for row in rows:
            conn.execute(sql, [row.get(col, "") for col in RECYCLERS_REQUIRED_COLUMNS])
    return len(rows)


def load_amc_services_csv(
    csv_path: Path | str = DATA_DIR / "amc_services.csv",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    rows = _read_and_validate_csv(Path(csv_path), AMC_REQUIRED_COLUMNS)
    cols_sql = ", ".join(AMC_REQUIRED_COLUMNS)
    placeholders = ", ".join("?" for _ in AMC_REQUIRED_COLUMNS)
    updates = ", ".join(f"{col}=excluded.{col}" for col in AMC_REQUIRED_COLUMNS if col != "item")
    sql = (
        f"INSERT INTO amc_services ({cols_sql}) VALUES ({placeholders}) "
        f"ON CONFLICT(item) DO UPDATE SET {updates}"
    )
    with get_connection(db_path) as conn:
        for row in rows:
            conn.execute(sql, [row.get(col, "") for col in AMC_REQUIRED_COLUMNS])
    return len(rows)


def load_catalog_csv(
    csv_path: Path | str = DATA_DIR / "catalog.csv",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    rows = _read_and_validate_csv(Path(csv_path), CATALOG_REQUIRED_COLUMNS)
    cols_sql = ", ".join(CATALOG_REQUIRED_COLUMNS)
    placeholders = ", ".join("?" for _ in CATALOG_REQUIRED_COLUMNS)
    updates = ", ".join(
        f"{col}=excluded.{col}" for col in CATALOG_REQUIRED_COLUMNS if col != "catalog_id"
    )
    sql = (
        f"INSERT INTO catalog ({cols_sql}) VALUES ({placeholders}) "
        f"ON CONFLICT(catalog_id) DO UPDATE SET {updates}"
    )
    with get_connection(db_path) as conn:
        for row in rows:
            conn.execute(sql, [row.get(col, "") for col in CATALOG_REQUIRED_COLUMNS])
    return len(rows)


def bootstrap_db(
    db_path: Path | str = DEFAULT_DB_PATH,
    data_dir: Path | str = DATA_DIR,
) -> dict[str, int]:
    init_db(db_path)
    data = Path(data_dir)
    return {
        "directory_centres": load_recyclers_csv(data / "recyclers.csv", db_path),
        "amc_services": load_amc_services_csv(data / "amc_services.csv", db_path),
        "catalog": load_catalog_csv(data / "catalog.csv", db_path),
    }


def generate_item_id(
    city: str,
    catalog_id: str,
    db_path: Path | str = DEFAULT_DB_PATH,
    when: datetime | None = None,
) -> str:
    dt = when or datetime.now()
    yymm = dt.strftime("%y%m")
    city3 = city_to_code(city)
    cat3 = catalog_to_cat3(catalog_id)
    seq_key = f"{yymm}-{city3}-{cat3}"

    conn = get_connection(db_path)
    try:
        conn.execute("BEGIN IMMEDIATE")
        row = conn.execute(
            "SELECT last_seq FROM id_sequences WHERE seq_key = ?", (seq_key,)
        ).fetchone()
        next_seq = (int(row["last_seq"]) + 1) if row else 1
        conn.execute(
            """
            INSERT INTO id_sequences (seq_key, last_seq) VALUES (?, ?)
            ON CONFLICT(seq_key) DO UPDATE SET last_seq = excluded.last_seq
            """,
            (seq_key, next_seq),
        )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    return f"EW-{yymm}-{city3}-{cat3}-{next_seq:04d}"


def log_audit(
    conn: sqlite3.Connection,
    entity_type: str,
    entity_id: str,
    action: str,
    old_status: str | None = None,
    new_status: str | None = None,
    actor: str = "system",
    details: str = "",
) -> None:
    conn.execute(
        """
        INSERT INTO audit_log
            (entity_type, entity_id, action, old_status, new_status, actor, details, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (entity_type, entity_id, action, old_status, new_status, actor, details, utc_now_iso()),
    )


# ---------------------------------------------------------------------------
# Phase 2: Users, Business Profiles & Verification
# ---------------------------------------------------------------------------

def upsert_verified_user(
    *,
    phone: str,
    name: str,
    role: str = "citizen",
    city: str = "Ahmedabad",
    area: str = "",
    pincode: str = "",
    college: str = "",
    language: str = "en",
    is_demo: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    now = utc_now_iso()
    clean_role = role if role in ("citizen", "kabadiwala", "recycler", "admin") else "citizen"
    with get_connection(db_path) as conn:
        existing = conn.execute("SELECT * FROM users WHERE phone = ?", (phone,)).fetchone()
        if existing:
            conn.execute(
                """
                UPDATE users
                SET name = CASE WHEN ? != '' THEN ? ELSE name END,
                    role = ?,
                    verified = 1,
                    city = CASE WHEN ? != '' THEN ? ELSE city END,
                    area = CASE WHEN ? != '' THEN ? ELSE area END,
                    pincode = CASE WHEN ? != '' THEN ? ELSE pincode END,
                    college = CASE WHEN ? != '' THEN ? ELSE college END
                WHERE id = ?
                """,
                (
                    name.strip(), name.strip(),
                    clean_role,
                    city.strip(), city.strip(),
                    area.strip(), area.strip(),
                    pincode.strip(), pincode.strip(),
                    college.strip(), college.strip(),
                    existing["id"],
                ),
            )
            uid = int(existing["id"])
        else:
            cur = conn.execute(
                """
                INSERT INTO users
                    (phone, name, role, language, verified, city, area, pincode, college, green_points, is_demo, created_at)
                VALUES (?, ?, ?, ?, 1, ?, ?, ?, ?, 0, ?, ?)
                """,
                (
                    phone,
                    name.strip() or f"DEMO User {phone[-4:]}",
                    clean_role,
                    language,
                    city.strip() or "Ahmedabad",
                    area.strip(),
                    pincode.strip(),
                    college.strip(),
                    1 if is_demo else 0,
                    now,
                ),
            )
            uid = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM users WHERE id = ?", (uid,)).fetchone()
        return dict(row)


def get_user_by_id(user_id: int | None, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    if not user_id:
        return None
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if not row:
            return None
        user = dict(row)
        bp = conn.execute("SELECT * FROM business_profiles WHERE user_id = ?", (user_id,)).fetchone()
        user["business_profile"] = dict(bp) if bp else None
        return user


def get_user_by_phone(phone: str, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM users WHERE phone = ?", (phone.strip(),)).fetchone()
        if not row:
            return None
        return get_user_by_id(int(row["id"]), db_path=db_path)


def set_user_language(user_id: int, language: str, db_path: Path | str = DEFAULT_DB_PATH) -> None:
    if language not in ("en", "hi", "gu"):
        return
    with get_connection(db_path) as conn:
        conn.execute("UPDATE users SET language = ? WHERE id = ?", (language, user_id))


def register_business_profile(
    *,
    user_id: int,
    business_name: str,
    business_type: str,
    city: str,
    service_pincodes: str,
    registration_no: str,
    delivers_to: str = "",
    document_path: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Create or update a Pending business profile (kabadiwala or recycler)."""
    btype = business_type.strip().lower()
    if btype not in ("kabadiwala", "recycler"):
        raise ValueError("business_type must be 'kabadiwala' or 'recycler'.")
    if not business_name.strip():
        raise ValueError("Business name is required.")

    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO business_profiles (
                user_id, business_name, business_type, city, service_pincodes,
                registration_no, delivers_to, document_path, approval_status, approved_at, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'Pending', NULL, ?)
            ON CONFLICT(user_id) DO UPDATE SET
                business_name = excluded.business_name,
                business_type = excluded.business_type,
                city = excluded.city,
                service_pincodes = excluded.service_pincodes,
                registration_no = excluded.registration_no,
                delivers_to = excluded.delivers_to,
                document_path = CASE WHEN excluded.document_path != '' THEN excluded.document_path ELSE business_profiles.document_path END,
                approval_status = 'Pending',
                approved_at = NULL
            """,
            (
                user_id,
                business_name.strip(),
                btype,
                city.strip() or "Ahmedabad",
                service_pincodes.strip(),
                registration_no.strip(),
                delivers_to.strip(),
                document_path.strip(),
                now,
            ),
        )
        conn.execute("UPDATE users SET role = ? WHERE id = ?", (btype, user_id))
        log_audit(
            conn,
            entity_type="business_profile",
            entity_id=str(user_id),
            action="submit_pending",
            old_status=None,
            new_status="Pending",
            actor=f"user:{user_id}",
            details=f"{btype}: {business_name.strip()}",
        )
        row = conn.execute("SELECT * FROM business_profiles WHERE user_id = ?", (user_id,)).fetchone()
        return dict(row)


def list_business_profiles(
    status_filter: str = "All",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        sql = """
            SELECT bp.*, u.phone, u.name AS owner_name, u.verified AS user_verified, u.is_demo
            FROM business_profiles bp
            JOIN users u ON u.id = bp.user_id
        """
        params: list[Any] = []
        if status_filter and status_filter != "All":
            sql += " WHERE bp.approval_status = ?"
            params.append(status_filter)
        sql += " ORDER BY bp.id DESC"
        rows = conn.execute(sql, params).fetchall()
        return [dict(r) for r in rows]


def approve_business_profile(
    business_id: int,
    *,
    decision: str = "Approved",
    actor: str = "admin",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    if decision not in ("Approved", "Rejected", "Pending"):
        raise ValueError("Decision must be Approved, Rejected, or Pending.")
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM business_profiles WHERE id = ?", (business_id,)).fetchone()
        if not row:
            raise KeyError(f"Business profile #{business_id} not found.")
        old = row["approval_status"]
        approved_at = now if decision == "Approved" else None
        conn.execute(
            "UPDATE business_profiles SET approval_status = ?, approved_at = ? WHERE id = ?",
            (decision, approved_at, business_id),
        )
        log_audit(
            conn,
            entity_type="business_profile",
            entity_id=str(business_id),
            action="admin_review",
            old_status=old,
            new_status=decision,
            actor=actor,
            details=f"Business '{row['business_name']}' marked {decision}",
        )
        u = conn.execute("SELECT phone FROM users WHERE id = ?", (row["user_id"],)).fetchone()
        if u:
            _insert_notification(
                conn,
                user_id=int(row["user_id"]),
                phone=u["phone"],
                channel="bell",
                title=f"Business Account {decision}",
                message=f"Your {row['business_type']} account ({row['business_name']}) is now {decision}.",
                related_item_id=None,
            )
        updated = conn.execute("SELECT * FROM business_profiles WHERE id = ?", (business_id,)).fetchone()
        return dict(updated)


def is_verified_for_trading(user: dict[str, Any] | None) -> tuple[bool, str]:
    """Only OTP-verified accounts (and Approved businesses) may list or buy."""
    if not user or not user.get("verified"):
        return False, "Please verify your 10-digit mobile number with OTP in Tab 1 before listing or buying."
    role = user.get("role", "citizen")
    if role in ("kabadiwala", "recycler"):
        bp = user.get("business_profile")
        if not bp or bp.get("approval_status") != "Approved":
            return False, "Your business account is Pending Admin approval."
    return True, "OK"


def award_green_points(user_id: int | None, points: int, db_path: Path | str = DEFAULT_DB_PATH) -> None:
    if not user_id or points <= 0:
        return
    with get_connection(db_path) as conn:
        conn.execute("UPDATE users SET green_points = green_points + ? WHERE id = ?", (points, user_id))


# ---------------------------------------------------------------------------
# Notifications & Demo SMS Inbox
# ---------------------------------------------------------------------------

def _insert_notification(
    conn: sqlite3.Connection,
    *,
    user_id: int | None,
    phone: str,
    channel: str,
    title: str,
    message: str,
    related_item_id: str | None = None,
) -> int:
    cur = conn.execute(
        """
        INSERT INTO notifications (user_id, phone, channel, title, message, related_item_id, is_read, created_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?)
        """,
        (user_id, phone, channel, title, message, related_item_id, utc_now_iso()),
    )
    return int(cur.lastrowid)


def create_notification(
    *,
    user_id: int | None = None,
    phone: str = "",
    channel: str = "bell",
    title: str,
    message: str,
    related_item_id: str | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    with get_connection(db_path) as conn:
        return _insert_notification(
            conn,
            user_id=user_id,
            phone=phone,
            channel=channel,
            title=title,
            message=message,
            related_item_id=related_item_id,
        )


def list_notifications(
    *,
    user_id: int | None = None,
    phone: str = "",
    channel: str | None = None,
    limit: int = 50,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if user_id and phone:
        clauses.append("(user_id = ? OR phone = ?)")
        params.extend([user_id, phone])
    elif user_id:
        clauses.append("user_id = ?")
        params.append(user_id)
    elif phone:
        clauses.append("phone = ?")
        params.append(phone)

    if channel:
        clauses.append("channel = ?")
        params.append(channel)

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT * FROM notifications {where_sql} ORDER BY id DESC LIMIT ?",
            [*params, limit],
        ).fetchall()
        return [dict(r) for r in rows]


def count_unread_notifications(
    user_id: int | None = None,
    phone: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> int:
    if not user_id and not phone:
        return 0
    with get_connection(db_path) as conn:
        if user_id and phone:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE (user_id = ? OR phone = ?) AND is_read = 0",
                (user_id, phone),
            ).fetchone()
        elif user_id:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE user_id = ? AND is_read = 0",
                (user_id,),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE phone = ? AND is_read = 0",
                (phone,),
            ).fetchone()
        return int(row["cnt"]) if row else 0


def mark_all_notifications_read(
    user_id: int | None = None,
    phone: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> None:
    if not user_id and not phone:
        return
    with get_connection(db_path) as conn:
        if user_id and phone:
            conn.execute(
                "UPDATE notifications SET is_read = 1 WHERE user_id = ? OR phone = ?",
                (user_id, phone),
            )
        elif user_id:
            conn.execute("UPDATE notifications SET is_read = 1 WHERE user_id = ?", (user_id,))
        else:
            conn.execute("UPDATE notifications SET is_read = 1 WHERE phone = ?", (phone,))


# ---------------------------------------------------------------------------
# Phase 1, 3, 4, 5: Listings & Route Handlers
# ---------------------------------------------------------------------------

def create_listing(
    *,
    item_id: str,
    owner_id: int | None = None,
    catalog_id: str | None,
    title: str,
    category: str = "",
    size_class: str = "small",
    hazard_flags: str = "none",
    wipe_data_needed: str = "No",
    brand: str = "",
    age_years: float | None = None,
    working_status: str = "working",
    condition: str = "good",
    quantity: int = 1,
    wants_money: bool = False,
    price: float | None = None,
    city: str = "Ahmedabad",
    area: str = "",
    pincode: str = "",
    route: str = "",
    photos: list[str] | None = None,
    ai_provider_used: str = "",
    ai_notes: str = "",
    qr_path: str = "",
    label_path: str = "",
    is_student_corner: bool = False,
    student_meta: dict[str, Any] | None = None,
    is_demo: bool = True,
    actor: str = "demo_user",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        conn.execute(
            """
            INSERT INTO listings (
                item_id, owner_id, catalog_id, title, category, size_class, hazard_flags,
                wipe_data_needed, brand, age_years, working_status, condition, quantity,
                wants_money, price, city, area, pincode, route, status, photos_json,
                ai_provider_used, ai_notes, qr_path, label_path,
                is_student_corner, student_meta_json, is_demo, created_at, updated_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                item_id,
                owner_id,
                catalog_id,
                title,
                category,
                size_class,
                hazard_flags,
                wipe_data_needed,
                brand,
                age_years,
                working_status,
                condition,
                max(1, int(quantity)),
                1 if wants_money else 0,
                price,
                city,
                area,
                pincode,
                route,
                json.dumps(photos or []),
                ai_provider_used,
                ai_notes,
                qr_path,
                label_path,
                1 if is_student_corner else 0,
                json.dumps(student_meta or {}),
                1 if is_demo else 0,
                now,
                now,
            ),
        )
        log_audit(
            conn,
            entity_type="listing",
            entity_id=item_id,
            action="create",
            old_status=None,
            new_status="DRAFT",
            actor=actor,
            details=f"Created listing for {title}",
        )
    return get_listing(item_id, db_path) or {}


def transition_listing_status(
    item_id: str,
    new_status: str,
    actor: str = "system",
    details: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    target = (new_status or "").strip().upper()
    if target not in LISTING_STATUSES:
        raise ValueError(f"Unknown status '{new_status}'. Allowed: {', '.join(LISTING_STATUSES)}")

    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM listings WHERE item_id = ?", (item_id,)).fetchone()
        if not row:
            raise KeyError(f"Listing '{item_id}' not found.")

        old_status = row["status"]
        allowed = ALLOWED_TRANSITIONS.get(old_status, set())
        if target not in allowed:
            allowed_txt = ", ".join(sorted(allowed)) if allowed else "none (final state)"
            raise ValueError(
                f"Cannot move {item_id} from {old_status} to {target}. Allowed next: {allowed_txt}."
            )

        conn.execute(
            "UPDATE listings SET status = ?, updated_at = ? WHERE item_id = ?",
            (target, utc_now_iso(), item_id),
        )
        log_audit(
            conn,
            entity_type="listing",
            entity_id=item_id,
            action="status_change",
            old_status=old_status,
            new_status=target,
            actor=actor,
            details=details or f"Moved from {old_status} to {target}",
        )
    return get_listing(item_id, db_path) or {}


def route_to_active_status(route: str, size_class: str) -> str:
    r = (route or "RECYCLE").strip().upper()
    if r == "RESALE":
        return "LISTED"
    if r == "DONATE":
        return "NGO_SELECTED"
    if r == "SCRAP":
        return "SCRAP_BROADCAST"
    # RECYCLE: heavy/medium -> PICKUP_REQUESTED; small -> DROPOFF_PENDING
    return "PICKUP_REQUESTED" if (size_class or "").strip().lower() in ("heavy", "medium") else "DROPOFF_PENDING"


def _matching_businesses(
    conn: sqlite3.Connection,
    business_types: tuple[str, ...],
    city: str,
    pincode: str,
) -> list[dict[str, Any]]:
    placeholders = ",".join("?" for _ in business_types)
    rows = conn.execute(
        f"""
        SELECT bp.*, u.phone
        FROM business_profiles bp
        JOIN users u ON u.id = bp.user_id
        WHERE bp.approval_status = 'Approved'
          AND bp.business_type IN ({placeholders})
          AND LOWER(bp.city) = LOWER(?)
        """,
        [*business_types, city],
    ).fetchall()
    result = []
    for r in rows:
        d = dict(r)
        pins = {p.strip() for p in (d.get("service_pincodes") or "").split(",") if p.strip()}
        if not pincode or not pins or pincode in pins:
            result.append(d)
    return result


def check_and_send_bulk_alert(
    *,
    area: str,
    city: str,
    demo_mode: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> bool:
    """Send 'Bulk collection alert' when scrap/recycle requests in one area pass N in 24h."""
    threshold = 3 if demo_mode else 5
    clean_area = (area or "").strip()
    if not clean_area:
        return False
    cutoff = (datetime.now(timezone.utc) - timedelta(hours=24)).replace(microsecond=0).isoformat()
    with get_connection(db_path) as conn:
        row = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM listings
            WHERE LOWER(area) = LOWER(?)
              AND LOWER(city) = LOWER(?)
              AND status IN ('PICKUP_REQUESTED', 'DROPOFF_PENDING', 'SCRAP_BROADCAST')
              AND created_at >= ?
            """,
            (clean_area, city, cutoff),
        ).fetchone()
        cnt = int(row["cnt"]) if row else 0
        if cnt < threshold:
            return False

        # Avoid repeating identical bulk alert within 1 hour for the same area
        recent = conn.execute(
            """
            SELECT COUNT(*) AS cnt FROM notifications
            WHERE title = 'Bulk collection alert' AND message LIKE ? AND created_at >= ?
            """,
            (f"%{clean_area}%", (datetime.now(timezone.utc) - timedelta(hours=1)).replace(microsecond=0).isoformat()),
        ).fetchone()
        if recent and int(recent["cnt"]) > 0:
            return False

        targets = _matching_businesses(conn, ("kabadiwala", "recycler"), city, "")
        for t_biz in targets:
            msg = (
                f"Bulk collection alert: {cnt} scrap/recycle requests in {clean_area}, {city} "
                "within 24 hours. Coordinate a joint pickup!"
            )
            _insert_notification(
                conn,
                user_id=int(t_biz["user_id"]),
                phone=t_biz["phone"],
                channel="bell",
                title="Bulk collection alert",
                message=msg,
                related_item_id=None,
            )
            _insert_notification(
                conn,
                user_id=int(t_biz["user_id"]),
                phone=t_biz["phone"],
                channel="sms",
                title="DEMO SMS: Bulk Alert",
                message=msg,
                related_item_id=None,
            )
        log_audit(
            conn,
            entity_type="bulk_alert",
            entity_id=clean_area,
            action="bulk_collection_alert",
            details=f"Count={cnt} >= {threshold}; notified {len(targets)} approved collector(s)",
        )
        return True


def dispatch_route_notifications(
    item_id: str,
    *,
    demo_mode: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Notify owner and relevant in-app approved collectors based on active status."""
    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        return {"notified_collectors": 0, "bulk_alert": False}

    owner = get_user_by_id(listing.get("owner_id"), db_path=db_path)
    owner_phone = owner["phone"] if owner else ""
    status = listing["status"]
    notified = 0

    with get_connection(db_path) as conn:
        if owner:
            _insert_notification(
                conn,
                user_id=int(owner["id"]),
                phone=owner_phone,
                channel="bell",
                title=f"Item registered ({status})",
                message=f"{listing['title']} ({item_id}) registered via {listing['route']} route.",
                related_item_id=item_id,
            )
            _insert_notification(
                conn,
                user_id=int(owner["id"]),
                phone=owner_phone,
                channel="sms",
                title="DEMO SMS: Listing Created",
                message=f"[DEMO SMS] Registered {item_id} ({listing['title']}) -> {status}.",
                related_item_id=item_id,
            )

        if status == "PICKUP_REQUESTED":
            targets = _matching_businesses(conn, ("recycler",), listing["city"], listing.get("pincode", ""))
            for biz in targets:
                msg = f"Pickup requested in {listing['area']}, {listing['city']}: {listing['title']} ({item_id})."
                _insert_notification(
                    conn,
                    user_id=int(biz["user_id"]),
                    phone=biz["phone"],
                    channel="bell",
                    title="New Recycle Pickup Request",
                    message=msg,
                    related_item_id=item_id,
                )
                _insert_notification(
                    conn,
                    user_id=int(biz["user_id"]),
                    phone=biz["phone"],
                    channel="sms",
                    title="DEMO SMS: Pickup Request",
                    message=msg,
                    related_item_id=item_id,
                )
                notified += 1
        elif status == "SCRAP_BROADCAST":
            targets = _matching_businesses(conn, ("kabadiwala",), listing["city"], listing.get("pincode", ""))
            for biz in targets:
                msg = f"Scrap broadcast in {listing['area']}, {listing['city']}: {listing['title']} ({item_id}). First to accept gets it!"
                _insert_notification(
                    conn,
                    user_id=int(biz["user_id"]),
                    phone=biz["phone"],
                    channel="bell",
                    title="New Scrap Broadcast",
                    message=msg,
                    related_item_id=item_id,
                )
                _insert_notification(
                    conn,
                    user_id=int(biz["user_id"]),
                    phone=biz["phone"],
                    channel="sms",
                    title="DEMO SMS: Scrap Job",
                    message=msg,
                    related_item_id=item_id,
                )
                notified += 1

    bulk_sent = False
    if status in ("PICKUP_REQUESTED", "DROPOFF_PENDING", "SCRAP_BROADCAST"):
        bulk_sent = check_and_send_bulk_alert(
            area=listing.get("area", ""),
            city=listing.get("city", "Ahmedabad"),
            demo_mode=demo_mode,
            db_path=db_path,
        )
    return {"notified_collectors": notified, "bulk_alert": bulk_sent}


def request_to_buy(
    item_id: str,
    buyer_user_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    buyer = get_user_by_id(buyer_user_id, db_path=db_path)
    ok, msg = is_verified_for_trading(buyer)
    if not ok:
        raise PermissionError(msg)

    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        raise KeyError("Listing not found.")
    if listing["status"] != "LISTED":
        raise ValueError(f"Item {item_id} is currently {listing['status']}, not available for buy requests.")
    if listing.get("owner_id") == buyer_user_id:
        raise ValueError("You cannot request to buy your own listing.")

    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET buyer_user_id = ?, updated_at = ? WHERE item_id = ?",
            (buyer_user_id, utc_now_iso(), item_id),
        )
        owner = get_user_by_id(listing.get("owner_id"), db_path=db_path)
        if owner:
            from utils.otp import mask_phone

            note = (
                f"{buyer['name']} ({mask_phone(buyer['phone'])}) requested to buy "
                f"{listing['title']} ({item_id}). Accept in Account / Sell tab to share contacts."
            )
            _insert_notification(
                conn,
                user_id=int(owner["id"]),
                phone=owner["phone"],
                channel="bell",
                title="New Buy Request!",
                message=note,
                related_item_id=item_id,
            )
            _insert_notification(
                conn,
                user_id=int(owner["id"]),
                phone=owner["phone"],
                channel="sms",
                title="DEMO SMS: Buy Request",
                message=f"[DEMO SMS] {note}",
                related_item_id=item_id,
            )
        log_audit(
            conn,
            entity_type="listing",
            entity_id=item_id,
            action="buy_request",
            old_status="LISTED",
            new_status="LISTED",
            actor=f"user:{buyer_user_id}",
            details=f"Buyer {buyer['name']} requested item",
        )
    return get_listing(item_id, db_path=db_path) or {}


def respond_buy_request(
    item_id: str,
    seller_user_id: int,
    accept: bool,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        raise KeyError("Listing not found.")
    if listing.get("owner_id") and int(listing["owner_id"]) != int(seller_user_id):
        raise PermissionError("Only the seller can accept or decline this request.")
    buyer_id = listing.get("buyer_user_id")
    if not buyer_id:
        raise ValueError("No pending buyer request on this listing.")

    buyer = get_user_by_id(int(buyer_id), db_path=db_path)
    seller = get_user_by_id(int(seller_user_id), db_path=db_path)
    if accept:
        updated = transition_listing_status(
            item_id,
            "RESERVED",
            actor=f"user:{seller_user_id}",
            details="Seller accepted buy request; contact numbers revealed to both parties.",
            db_path=db_path,
        )
        with get_connection(db_path) as conn:
            if buyer and seller:
                msg_b = f"Accepted! Seller {seller['name']} contact: {seller['phone']} for {item_id} ({listing['title']})."
                msg_s = f"Confirmed! Buyer {buyer['name']} contact: {buyer['phone']} for {item_id} ({listing['title']})."
                for uid, ph, ttl, m in [
                    (int(buyer["id"]), buyer["phone"], "Buy Request Accepted!", msg_b),
                    (int(buyer["id"]), buyer["phone"], "DEMO SMS: Contact Shared", msg_b),
                    (int(seller["id"]), seller["phone"], "Contact Shared with Buyer", msg_s),
                    (int(seller["id"]), seller["phone"], "DEMO SMS: Buyer Contact", msg_s),
                ]:
                    ch = "sms" if ttl.startswith("DEMO SMS") else "bell"
                    _insert_notification(
                        conn, user_id=uid, phone=ph, channel=ch, title=ttl, message=m, related_item_id=item_id
                    )
        return updated

    # Decline
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET buyer_user_id = NULL, updated_at = ? WHERE item_id = ?",
            (utc_now_iso(), item_id),
        )
        if buyer:
            _insert_notification(
                conn,
                user_id=int(buyer["id"]),
                phone=buyer["phone"],
                channel="bell",
                title="Buy Request Declined",
                message=f"Your request for {item_id} ({listing['title']}) was declined by the seller.",
                related_item_id=item_id,
            )
        log_audit(
            conn,
            entity_type="listing",
            entity_id=item_id,
            action="buy_declined",
            old_status=listing["status"],
            new_status=listing["status"],
            actor=f"user:{seller_user_id}",
            details="Seller declined buy request",
        )
    return get_listing(item_id, db_path=db_path) or {}


def accept_collector_job(
    item_id: str,
    collector_user_id: int,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    """Approved kabadiwala/recycler accepts a SCRAP_BROADCAST or PICKUP_REQUESTED job (first wins)."""
    collector = get_user_by_id(collector_user_id, db_path=db_path)
    if not collector:
        raise KeyError("Collector account not found.")
    bp = collector.get("business_profile")
    if not bp or bp.get("approval_status") != "Approved":
        raise PermissionError("Only Admin-approved kabadiwala/recycler accounts can accept collection jobs.")

    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        raise KeyError("Listing not found.")

    if listing["status"] == "SCRAP_BROADCAST" and collector["role"] != "kabadiwala":
        raise ValueError("Scrap broadcasts are handled by approved kabadiwala accounts.")
    if listing["status"] == "PICKUP_REQUESTED" and collector["role"] not in ("recycler", "kabadiwala"):
        raise ValueError("Pickup requests are handled by approved recycler/collector accounts.")
    if listing["status"] not in ("SCRAP_BROADCAST", "PICKUP_REQUESTED"):
        raise ValueError(f"Job already claimed or in status {listing['status']}.")

    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET assigned_user_id = ?, updated_at = ? WHERE item_id = ?",
            (collector_user_id, utc_now_iso(), item_id),
        )
    updated = transition_listing_status(
        item_id,
        "RESERVED",
        actor=f"user:{collector_user_id}",
        details=f"Accepted by {bp['business_name']} ({collector['role']})",
        db_path=db_path,
    )
    owner = get_user_by_id(listing.get("owner_id"), db_path=db_path)
    if owner:
        create_notification(
            user_id=int(owner["id"]),
            phone=owner["phone"],
            channel="bell",
            title="Collector Accepted!",
            message=f"{bp['business_name']} ({collector['phone']}) accepted {item_id}.",
            related_item_id=item_id,
            db_path=db_path,
        )
        create_notification(
            user_id=int(owner["id"]),
            phone=owner["phone"],
            channel="sms",
            title="DEMO SMS: Collector Assigned",
            message=f"[DEMO SMS] {bp['business_name']} accepted {item_id}. Contact: {collector['phone']}",
            related_item_id=item_id,
            db_path=db_path,
        )
    return updated


def lower_price_or_switch_recycle(
    item_id: str,
    seller_user_id: int,
    *,
    new_price: float | None = None,
    switch_to_recycle: bool = False,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        raise KeyError("Listing not found.")
    if listing.get("owner_id") and int(listing["owner_id"]) != int(seller_user_id):
        raise PermissionError("Only the owner can update this listing.")

    if switch_to_recycle:
        target = "PICKUP_REQUESTED" if listing.get("size_class") in ("heavy", "medium") else "DROPOFF_PENDING"
        with get_connection(db_path) as conn:
            conn.execute(
                "UPDATE listings SET route = 'RECYCLE', wants_money = 0, price = 0, updated_at = ? WHERE item_id = ?",
                (utc_now_iso(), item_id),
            )
        updated = transition_listing_status(
            item_id,
            target,
            actor=f"user:{seller_user_id}",
            details="Switched stale resale listing to RECYCLE",
            db_path=db_path,
        )
        dispatch_route_notifications(item_id, db_path=db_path)
        return updated

    if new_price is None or new_price < 0:
        raise ValueError("Enter a valid non-negative price.")
    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET price = ?, updated_at = ? WHERE item_id = ?",
            (float(new_price), utc_now_iso(), item_id),
        )
        log_audit(
            conn,
            entity_type="listing",
            entity_id=item_id,
            action="price_update",
            old_status=listing["status"],
            new_status=listing["status"],
            actor=f"user:{seller_user_id}",
            details=f"Price lowered to Rs {new_price:.0f}",
        )
    return get_listing(item_id, db_path=db_path) or {}


def complete_listing(
    item_id: str,
    actor: str = "system",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> tuple[dict[str, Any], str]:
    """Complete a listing and generate a Responsible Disposal Certificate (PNG + PDF)."""
    from utils import certificate

    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        raise KeyError(f"Listing '{item_id}' not found.")

    if listing["status"] != "COMPLETED":
        listing = transition_listing_status(
            item_id,
            "COMPLETED",
            actor=actor,
            details="Handover confirmed and completed",
            db_path=db_path,
        )

    owner = get_user_by_id(listing.get("owner_id"), db_path=db_path)
    collector = get_user_by_id(listing.get("assigned_user_id"), db_path=db_path)
    buyer = get_user_by_id(listing.get("buyer_user_id"), db_path=db_path)

    citizen_label = owner["name"] if owner else "DEMO Citizen"
    if collector:
        bp = collector.get("business_profile") or {}
        collector_label = f"{bp.get('business_name', collector['name'])} ({collector['role']})"
        if collector["role"] == "recycler":
            reg = bp.get("registration_no") or "DEMO CPCB EPR"
            recycler_label = f"{bp.get('business_name', collector['name'])} [{reg}]"
        else:
            delivers = bp.get("delivers_to") or "DEMO Registered Recycler"
            recycler_label = delivers
    elif buyer:
        collector_label = f"{buyer['name']} (Buyer)"
        recycler_label = "Direct Reuse / Second Life"
    elif listing.get("route") == "DONATE":
        collector_label = "DEMO Partner NGO"
        recycler_label = "Community Reuse"
    else:
        collector_label = "Verified Drop-off Point"
        recycler_label = "DEMO Registered E-Waste Recycler"

    png_path, pdf_path = certificate.generate_disposal_certificate(
        item_id=item_id,
        item_title=listing["title"],
        route=listing.get("route") or "RECYCLE",
        citizen_label=citizen_label,
        collector_label=collector_label,
        recycler_label=recycler_label,
        city=listing.get("city") or "Ahmedabad",
        area=listing.get("area") or "",
        completed_at=listing.get("updated_at") or utc_now_iso(),
        is_demo=bool(listing.get("is_demo")),
    )

    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET certificate_path = ?, updated_at = ? WHERE item_id = ?",
            (str(png_path), utc_now_iso(), item_id),
        )
        if owner:
            _insert_notification(
                conn,
                user_id=int(owner["id"]),
                phone=owner["phone"],
                channel="bell",
                title="Certificate Ready!",
                message=f"Disposal certificate generated for {item_id} ({listing['title']}).",
                related_item_id=item_id,
            )
    award_green_points(listing.get("owner_id"), 15, db_path=db_path)
    return get_listing(item_id, db_path=db_path) or {}, str(pdf_path)


def submit_dropoff_proof(
    item_id: str,
    proof_photo_path: str | None,
    *,
    manual_confirm: bool = False,
    actor: str = "citizen",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> tuple[bool, str, str | None]:
    """Verify small-item drop-off tag via OpenCV QR read (or manual fallback) & complete."""
    from utils import qr

    listing = get_listing(item_id, db_path=db_path)
    if not listing:
        return False, f"Listing {item_id} not found.", None
    if listing["status"] not in ("DROPOFF_PENDING", "RESERVED"):
        return False, f"Listing is {listing['status']}, not waiting for drop-off proof.", None
    if not proof_photo_path:
        return False, "Upload a photo of your item with its QR or paper Item ID tag.", None

    decoded = qr.decode_qr_from_image(proof_photo_path)
    verified = (decoded == item_id) or manual_confirm
    if not verified:
        return (
            False,
            f"Could not read QR '{item_id}' in the photo (detected: {decoded or 'none'}). "
            "Check 'Manual fallback: paper tag clearly visible' if you wrote the ID by hand.",
            None,
        )

    with get_connection(db_path) as conn:
        conn.execute(
            "UPDATE listings SET dropoff_proof_path = ?, updated_at = ? WHERE item_id = ?",
            (str(proof_photo_path), utc_now_iso(), item_id),
        )
        log_audit(
            conn,
            entity_type="listing",
            entity_id=item_id,
            action="dropoff_proof",
            old_status=listing["status"],
            new_status=listing["status"],
            actor=actor,
            details="QR tag verified by OpenCV" if decoded == item_id else "Verified via manual paper-tag review fallback",
        )
    updated, pdf_path = complete_listing(item_id, actor=actor, db_path=db_path)
    mode_msg = "QR matched via OpenCV!" if decoded == item_id else "Accepted via manual paper-tag review."
    return True, f"{mode_msg} {item_id} is now COMPLETED and your certificate is ready.", pdf_path


def get_listing(item_id: str, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM listings WHERE item_id = ?", (item_id.strip(),)).fetchone()
        return dict(row) if row else None


def list_listings(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM listings ORDER BY created_at DESC, item_id DESC").fetchall()
        return [dict(r) for r in rows]


def search_listings(
    *,
    search_text: str = "",
    category: str = "All",
    catalog_id: str = "All",
    condition: str = "All",
    min_price: float | None = None,
    max_price: float | None = None,
    route_type: str = "All",
    area: str = "",
    pincode: str = "",
    city: str = "",
    size_filter: str = "All",
    verified_only: bool = False,
    student_corner_only: bool = False,
    college_filter: str = "",
    coat_size_filter: str = "All",
    include_non_listed: bool = False,
    newest_first: bool = True,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    """Query Buy / Student Corner listings with all Phase 5 filters."""
    clauses: list[str] = []
    params: list[Any] = []

    if not include_non_listed:
        clauses.append("l.status IN ('LISTED', 'NGO_SELECTED')")
    if student_corner_only:
        clauses.append("l.is_student_corner = 1")
    if category and category != "All":
        clauses.append("l.category = ?")
        params.append(category)
    if catalog_id and catalog_id != "All":
        clauses.append("l.catalog_id = ?")
        params.append(catalog_id)
    if condition and condition != "All":
        clauses.append("LOWER(l.condition) = LOWER(?)")
        params.append(condition)
    if route_type == "sale":
        clauses.append("(l.route = 'RESALE' OR l.wants_money = 1)")
    elif route_type == "free":
        clauses.append("(l.route = 'DONATE' OR l.wants_money = 0 OR COALESCE(l.price, 0) = 0)")
    if min_price is not None and min_price > 0:
        clauses.append("COALESCE(l.price, 0) >= ?")
        params.append(float(min_price))
    if max_price is not None and max_price > 0:
        clauses.append("COALESCE(l.price, 0) <= ?")
        params.append(float(max_price))
    if area.strip():
        clauses.append("LOWER(l.area) LIKE ?")
        params.append(f"%{area.strip().lower()}%")
    if pincode.strip():
        clauses.append("l.pincode = ?")
        params.append(pincode.strip())
    if city.strip():
        clauses.append("LOWER(l.city) LIKE ?")
        params.append(f"%{city.strip().lower()}%")
    if size_filter in ("heavy", "medium", "small"):
        clauses.append("LOWER(l.size_class) = ?")
        params.append(size_filter)
    elif size_filter == "pickup":
        clauses.append("LOWER(l.size_class) IN ('heavy', 'medium')")
    elif size_filter == "dropoff":
        clauses.append("LOWER(l.size_class) = 'small'")
    if verified_only:
        clauses.append("COALESCE(u.verified, 0) = 1")
    if search_text.strip():
        like = f"%{search_text.strip()}%"
        clauses.append("(l.title LIKE ? OR l.brand LIKE ? OR l.item_id LIKE ? OR l.area LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    order_sql = "ORDER BY l.created_at DESC, l.item_id DESC" if newest_first else "ORDER BY l.created_at ASC, l.item_id ASC"

    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"""
            SELECT l.*, u.name AS seller_name, u.phone AS seller_phone,
                   COALESCE(u.verified, 0) AS seller_verified, u.college AS seller_college
            FROM listings l
            LEFT JOIN users u ON u.id = l.owner_id
            {where_sql}
            {order_sql}
            """,
            params,
        ).fetchall()

    results: list[dict[str, Any]] = []
    c_low = college_filter.strip().lower()
    for r in rows:
        d = dict(r)
        try:
            meta = json.loads(d.get("student_meta_json") or "{}")
        except Exception:
            meta = {}
        d["student_meta"] = meta
        if c_low:
            col_val = str(meta.get("college") or d.get("seller_college") or "").lower()
            if c_low not in col_val:
                continue
        if coat_size_filter and coat_size_filter != "All":
            if str(meta.get("size", "")).upper() != coat_size_filter.upper():
                continue
        results.append(d)
    return results


def list_catalog(
    search: str = "",
    category: str = "All",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if category and category != "All":
        clauses.append("category = ?")
        params.append(category)
    if search and search.strip():
        like = f"%{search.strip()}%"
        clauses.append("(name LIKE ? OR catalog_id LIKE ? OR category LIKE ?)")
        params.extend([like, like, like])
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(f"SELECT * FROM catalog {where_sql} ORDER BY category, name", params).fetchall()
        return [dict(r) for r in rows]


def get_catalog_item(catalog_id: str, db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM catalog WHERE catalog_id = ?", (catalog_id.strip(),)).fetchone()
        return dict(row) if row else None


def list_directory_centres(
    route_fit: str = "All",
    city: str = "",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM directory_centres ORDER BY centre_id").fetchall()
    result = [dict(r) for r in rows]
    if city.strip():
        c_low = city.strip().lower()
        result = [r for r in result if r.get("city", "").lower() == c_low]
    if route_fit and route_fit != "All":
        result = [
            r
            for r in result
            if route_fit in {part.strip() for part in (r.get("app_route_fit") or "").split("|")}
        ]
    return result


def list_amc_services(db_path: Path | str = DEFAULT_DB_PATH) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        rows = conn.execute("SELECT * FROM amc_services ORDER BY rowid").fetchall()
        return [dict(r) for r in rows]


def list_audit_log(
    entity_id: str = "",
    limit: int = 100,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    with get_connection(db_path) as conn:
        if entity_id.strip():
            rows = conn.execute(
                "SELECT * FROM audit_log WHERE entity_id = ? ORDER BY id DESC LIMIT ?",
                (entity_id.strip(), limit),
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [dict(r) for r in rows]


def format_blank(value: str | None) -> str:
    text = (value or "").strip()
    return text if text else "Not available"


def size_handling_label(size_class: str) -> str:
    sc = (size_class or "").strip().lower()
    return "Pickup" if sc in ("heavy", "medium") else "Drop-off"


# ---------------------------------------------------------------------------
# Phase 6: Support Tickets
# ---------------------------------------------------------------------------

def create_support_ticket(
    category: str,
    message: str,
    user_id: int | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    clean_msg = (message or "").strip()
    if not clean_msg:
        raise ValueError("Support ticket message cannot be empty.")
    clean_cat = (category or "general").strip().lower()
    now = utc_now_iso()
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            INSERT INTO support_tickets (user_id, category, message, status, created_at)
            VALUES (?, ?, ?, 'open', ?)
            """,
            (user_id, clean_cat, clean_msg, now),
        )
        ticket_id = int(cur.lastrowid)
        log_audit(
            conn,
            entity_type="support_ticket",
            entity_id=str(ticket_id),
            action="create",
            old_status=None,
            new_status="open",
            actor=f"user:{user_id}" if user_id else "guest",
            details=f"Category: {clean_cat}",
        )
        row = conn.execute("SELECT * FROM support_tickets WHERE id = ?", (ticket_id,)).fetchone()
        return dict(row)


def list_support_tickets(
    status: str = "All",
    user_id: int | None = None,
    db_path: Path | str = DEFAULT_DB_PATH,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []
    if status and status != "All":
        clauses.append("status = ?")
        params.append(status)
    if user_id is not None:
        clauses.append("user_id = ?")
        params.append(user_id)
    where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
    with get_connection(db_path) as conn:
        rows = conn.execute(f"SELECT * FROM support_tickets {where_sql} ORDER BY id DESC", params).fetchall()
        return [dict(r) for r in rows]


def resolve_support_ticket(
    ticket_id: int,
    actor: str = "admin",
    db_path: Path | str = DEFAULT_DB_PATH,
) -> dict[str, Any]:
    with get_connection(db_path) as conn:
        row = conn.execute("SELECT * FROM support_tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not row:
            raise KeyError(f"Ticket #{ticket_id} not found.")
        conn.execute("UPDATE support_tickets SET status = 'resolved' WHERE id = ?", (ticket_id,))
        log_audit(
            conn,
            entity_type="support_ticket",
            entity_id=str(ticket_id),
            action="resolve",
            old_status=row["status"],
            new_status="resolved",
            actor=actor,
            details="Marked resolved",
        )
        updated = conn.execute("SELECT * FROM support_tickets WHERE id = ?", (ticket_id,)).fetchone()
        return dict(updated)


# ---------------------------------------------------------------------------
# Phase 3 & 7: Impact Factors, Dashboard, Leaderboard
# ---------------------------------------------------------------------------

def load_impact_factors(path: Path = DATA_DIR / "impact_factors.csv") -> dict[str, dict[str, Any]]:
    if not path.exists():
        return {}
    out: dict[str, dict[str, Any]] = {}
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            cid = (row.get("catalog_id") or "").strip()
            if cid:
                out[cid] = {
                    "catalog_id": cid,
                    "product_group": row.get("product_group", ""),
                    "approx_kg_recovered": float(row.get("approx_kg_recovered") or 0.5),
                    "approx_co2e_kg_avoided": float(row.get("approx_co2e_kg_avoided") or 2.0),
                    "label_note": row.get("label_note", "approximate"),
                    "source_name": row.get("source_name", ""),
                    "source_url": row.get("source_url", ""),
                }
    return out


def get_impact_for_item(
    catalog_id: str | None,
    size_class: str = "small",
    is_student_corner: bool = False,
) -> dict[str, Any]:
    factors = load_impact_factors()
    if is_student_corner and "STUDENT_CORNER" in factors:
        return factors["STUDENT_CORNER"]
    if catalog_id and catalog_id in factors:
        return factors[catalog_id]
    sc = (size_class or "small").lower()
    fallback_key = f"DEFAULT_{sc.upper()}"
    return factors.get(fallback_key) or {
        "catalog_id": "DEFAULT",
        "product_group": "Electronic Item",
        "approx_kg_recovered": 1.0,
        "approx_co2e_kg_avoided": 3.0,
        "label_note": "approximate",
        "source_name": "Global E-waste Monitor 2024 (ITU/UNITAR)",
        "source_url": "https://ewastemonitor.info/",
    }


def get_impact_dashboard(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, Any]:
    """Compute live dashboard totals, top areas, and college/hostel leaderboard."""
    listings = list_listings(db_path=db_path)
    by_route: dict[str, int] = {"RESALE": 0, "DONATE": 0, "RECYCLE": 0, "SCRAP": 0}
    area_counts: dict[str, int] = {}
    total_kg = 0.0
    total_co2 = 0.0
    completed_count = 0

    for item in listings:
        if item["status"] == "REJECTED":
            continue
        r = (item.get("route") or "RECYCLE").upper()
        by_route[r] = by_route.get(r, 0) + 1
        if item["status"] == "COMPLETED":
            completed_count += 1
        area = (item.get("area") or item.get("city") or "Other").strip()
        area_counts[area] = area_counts.get(area, 0) + 1
        imp = get_impact_for_item(
            item.get("catalog_id"),
            item.get("size_class", "small"),
            bool(item.get("is_student_corner")),
        )
        qty = int(item.get("quantity") or 1)
        total_kg += imp["approx_kg_recovered"] * qty
        total_co2 += imp["approx_co2e_kg_avoided"] * qty

    top_areas = sorted(area_counts.items(), key=lambda x: (-x[1], x[0]))[:8]

    with get_connection(db_path) as conn:
        college_rows = conn.execute(
            """
            SELECT college, SUM(green_points) AS pts, COUNT(*) AS members
            FROM users
            WHERE college != ''
            GROUP BY college
            ORDER BY pts DESC
            LIMIT 10
            """
        ).fetchall()
    leaderboard = [[r["college"], int(r["pts"]), int(r["members"])] for r in college_rows]

    return {
        "total_listings": len([l for l in listings if l["status"] != "REJECTED"]),
        "completed_count": completed_count,
        "by_route": by_route,
        "approx_total_kg": round(total_kg, 1),
        "approx_total_co2e": round(total_co2, 1),
        "top_areas": top_areas,
        "leaderboard": leaderboard,
    }


# ---------------------------------------------------------------------------
# Phase 8: Demo Seed & Reset
# ---------------------------------------------------------------------------

def reset_demo_data(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, int]:
    """Delete DEMO accounts, listings, notifications, tickets, and re-seed fresh demo data."""
    with get_connection(db_path) as conn:
        conn.execute("DELETE FROM notifications")
        conn.execute("DELETE FROM otp_codes")
        conn.execute("DELETE FROM support_tickets")
        conn.execute("DELETE FROM listings")
        conn.execute("DELETE FROM business_profiles")
        conn.execute("DELETE FROM users")
        conn.execute("DELETE FROM audit_log")
        conn.execute("DELETE FROM id_sequences")
    return seed_demo_data(db_path=db_path)


def seed_demo_data(db_path: Path | str = DEFAULT_DB_PATH) -> dict[str, int]:
    """Idempotently seed 5 DEMO accounts + 28 varied listings if DB has no users yet."""
    with get_connection(db_path) as conn:
        existing_users = int(conn.execute("SELECT COUNT(*) FROM users").fetchone()[0])
        if existing_users > 0:
            existing_listings = int(conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0])
            return {"users": existing_users, "listings": existing_listings, "seeded": 0}

    from utils import qr

    # 5 Fictional DEMO accounts (clearly labelled DEMO)
    seller = upsert_verified_user(
        phone="9898011111", name="DEMO Aarav Patel (Seller)", role="citizen",
        city="Ahmedabad", area="Navrangpura", pincode="380009",
        college="LD College of Engineering - Hostel B", db_path=db_path,
    )
    buyer = upsert_verified_user(
        phone="9898022222", name="DEMO Diya Shah (Buyer)", role="citizen",
        city="Ahmedabad", area="Vastrapur", pincode="380015",
        college="Nirma University Hostel", db_path=db_path,
    )
    student2 = upsert_verified_user(
        phone="9898033333", name="DEMO Kabir Mehta (Student)", role="citizen",
        city="Ahmedabad", area="Paldi", pincode="380007",
        college="CEPT / HL Campus", db_path=db_path,
    )
    kabadi = upsert_verified_user(
        phone="9898044444", name="DEMO Ramesh Scrap Hub (Kabadiwala)", role="kabadiwala",
        city="Ahmedabad", area="Vasna", pincode="380007", db_path=db_path,
    )
    recycler = upsert_verified_user(
        phone="9898055555", name="DEMO GreenChain Recyclers (Recycler)", role="recycler",
        city="Ahmedabad", area="Bodakdev", pincode="380054", db_path=db_path,
    )
    admin = upsert_verified_user(
        phone="9898099999", name="DEMO Admin User", role="admin",
        city="Ahmedabad", area="Navrangpura", pincode="380009", db_path=db_path,
    )

    bp_k = register_business_profile(
        user_id=int(kabadi["id"]),
        business_name="DEMO Ramesh Scrap Hub",
        business_type="kabadiwala",
        city="Ahmedabad",
        service_pincodes="380007,380009,380015",
        registration_no="DEMO-PERMIT-AMD-01",
        delivers_to="DEMO GreenChain Recyclers (CPCB-DEMO-GJ-001)",
        db_path=db_path,
    )
    approve_business_profile(int(bp_k["id"]), decision="Approved", actor="seed_demo", db_path=db_path)

    bp_r = register_business_profile(
        user_id=int(recycler["id"]),
        business_name="DEMO GreenChain Recyclers",
        business_type="recycler",
        city="Ahmedabad",
        service_pincodes="380009,380015,380054,380007",
        registration_no="CPCB-DEMO-GJ-001",
        db_path=db_path,
    )
    approve_business_profile(int(bp_r["id"]), decision="Approved", actor="seed_demo", db_path=db_path)

    # Pending business for Admin approval demo
    pending_biz_user = upsert_verified_user(
        phone="9898066666", name="DEMO Suraj Eco Collector", role="kabadiwala",
        city="Ahmedabad", area="Sabarmati", pincode="380005", db_path=db_path,
    )
    register_business_profile(
        user_id=int(pending_biz_user["id"]),
        business_name="DEMO Suraj Eco Collector",
        business_type="kabadiwala",
        city="Ahmedabad",
        service_pincodes="380005",
        registration_no="DEMO-PERMIT-09",
        delivers_to="DEMO GreenChain Recyclers",
        db_path=db_path,
    )

    # 28 varied listings across RESALE, DONATE, RECYCLE, SCRAP, Student Corner, and COMPLETED
    specs = [
        # RESALE (LISTED)
        ("FRG-001", "LG Single Door Fridge 190L (DEMO)", "LG", 4, "working", "good", 1, 3800, "Ahmedabad", "Navrangpura", "380009", "RESALE", "LISTED", seller["id"], False, {}),
        ("LPT-001", "Dell Latitude i5 Laptop (DEMO)", "Dell", 3, "working", "like-new", 1, 14500, "Ahmedabad", "Vastrapur", "380015", "RESALE", "LISTED", buyer["id"], False, {}),
        ("MNT-001", "HP 22-inch LED Monitor (DEMO)", "HP", 2, "working", "good", 1, 3200, "Ahmedabad", "Bodakdev", "380054", "RESALE", "LISTED", seller["id"], False, {}),
        ("SMP-001", "Redmi Note 11 Smartphone (DEMO)", "Xiaomi", 2, "working", "good", 1, 5500, "Ahmedabad", "Paldi", "380007", "RESALE", "LISTED", student2["id"], False, {}),
        ("MXR-001", "Bajaj Mixer Grinder 750W (DEMO)", "Bajaj", 2, "working", "good", 1, 950, "Ahmedabad", "Sabarmati", "380005", "RESALE", "LISTED", seller["id"], False, {}),
        ("RTR-001", "TP-Link Dual Band Router (DEMO)", "TP-Link", 1, "working", "like-new", 1, 650, "Ahmedabad", "Navrangpura", "380009", "RESALE", "LISTED", student2["id"], False, {}),
        ("BSP-001", "JBL Flip Bluetooth Speaker (DEMO)", "JBL", 2, "working", "good", 1, 1400, "Ahmedabad", "Prahlad Nagar", "380015", "RESALE", "LISTED", buyer["id"], False, {}),
        ("CAM-001", "Canon EOS 1500D DSLR (DEMO)", "Canon", 3, "working", "like-new", 1, 18000, "Ahmedabad", "Bodakdev", "380054", "RESALE", "LISTED", seller["id"], False, {}),
        # DONATE (NGO_SELECTED)
        ("TBL-001", "Lenovo Study Tablet (DEMO)", "Lenovo", 3, "working", "good", 1, 0, "Ahmedabad", "Navrangpura", "380009", "DONATE", "NGO_SELECTED", seller["id"], False, {}),
        ("KBD-001", "Logitech USB Keyboard + Mouse Set (DEMO)", "Logitech", 1, "working", "good", 2, 0, "Ahmedabad", "Vastrapur", "380015", "DONATE", "NGO_SELECTED", buyer["id"], False, {}),
        ("ARD-001", "Arduino Uno Starter Kit (DEMO)", "Arduino", 1, "working", "like-new", 1, 0, "Ahmedabad", "Paldi", "380007", "DONATE", "NGO_SELECTED", student2["id"], False, {}),
        ("FAN-002", "Usha Table Fan (DEMO)", "Usha", 4, "working", "good", 1, 0, "Ahmedabad", "Sabarmati", "380005", "DONATE", "NGO_SELECTED", seller["id"], False, {}),
        # RECYCLE PICKUP (heavy/medium -> PICKUP_REQUESTED)
        ("WSM-001", "Whirlpool Semi-Auto Washer (DEMO)", "Whirlpool", 8, "partly working", "poor", 1, 0, "Ahmedabad", "Vasna", "380007", "RECYCLE", "PICKUP_REQUESTED", seller["id"], False, {}),
        ("ACP-001", "Voltas 1.5T Split AC Indoor+Outdoor (DEMO)", "Voltas", 9, "partly working", "poor", 1, 0, "Ahmedabad", "Vastrapur", "380015", "RECYCLE", "PICKUP_REQUESTED", buyer["id"], False, {}),
        ("TVL-002", "Old Sony CRT Box TV (DEMO)", "Sony", 15, "partly working", "poor", 1, 0, "Ahmedabad", "Bodakdev", "380054", "RECYCLE", "PICKUP_REQUESTED", seller["id"], False, {}),
        ("PRT-001", "Epson Inkjet Printer (DEMO)", "Epson", 5, "partly working", "poor", 1, 0, "Ahmedabad", "Navrangpura", "380009", "RECYCLE", "PICKUP_REQUESTED", student2["id"], False, {}),
        ("UPS-001", "APC 600VA UPS Backup (DEMO)", "APC", 6, "partly working", "poor", 1, 0, "Ahmedabad", "Memnagar", "380052", "RECYCLE", "PICKUP_REQUESTED", seller["id"], False, {}),
        # RECYCLE DROPOFF (small -> DROPOFF_PENDING)
        ("ERB-001", "boAt Airdopes Wireless Earbuds (DEMO)", "boAt", 2, "partly working", "poor", 1, 0, "Ahmedabad", "Prahlad Nagar", "380015", "RECYCLE", "DROPOFF_PENDING", seller["id"], False, {}),
        ("PWB-001", "Mi 10000mAh Power Bank (DEMO)", "Mi", 3, "partly working", "poor", 1, 0, "Ahmedabad", "Navrangpura", "380009", "RECYCLE", "DROPOFF_PENDING", student2["id"], False, {}),
        ("CHG-001", "Mixed Phone Chargers & USB Cables (DEMO)", "Generic", 3, "partly working", "poor", 4, 0, "Ahmedabad", "Paldi", "380007", "RECYCLE", "DROPOFF_PENDING", buyer["id"], False, {}),
        ("RMT-001", "Old TV & Set-Top Box Remotes (DEMO)", "Mixed", 4, "partly working", "poor", 3, 0, "Ahmedabad", "Bodakdev", "380054", "RECYCLE", "DROPOFF_PENDING", seller["id"], False, {}),
        # SCRAP (SCRAP_BROADCAST)
        ("MWV-001", "Dead Samsung Microwave (DEMO)", "Samsung", 10, "dead", "destroyed", 1, 0, "Ahmedabad", "Navrangpura", "380009", "SCRAP", "SCRAP_BROADCAST", seller["id"], False, {}),
        ("FAN-001", "Burnt Ceiling Fan Motor (DEMO)", "Crompton", 12, "dead", "destroyed", 1, 0, "Ahmedabad", "Dariyapur", "380001", "SCRAP", "SCRAP_BROADCAST", student2["id"], False, {}),
        ("DSK-001", "Dead Desktop CPU Tower (DEMO)", "Assembled", 11, "dead", "destroyed", 1, 0, "Ahmedabad", "Vasna", "380007", "SCRAP", "SCRAP_BROADCAST", buyer["id"], False, {}),
        # STUDENT CORNER (LISTED)
        ("LBC-001", "Chemistry Lab Coat White Size M (DEMO)", "CampusWear", 1, "working", "like-new", 1, 220, "Ahmedabad", "Navrangpura", "380009", "RESALE", "LISTED", seller["id"], True, {"branch": "Chemical", "size": "M", "college": "LD College of Engineering", "year": "1st Year", "washed": True, "stained": False}),
        ("LBC-002", "Mechanical Workshop Coat Khaki Size L (DEMO)", "CampusWear", 1, "working", "good", 1, 180, "Ahmedabad", "Paldi", "380007", "RESALE", "LISTED", student2["id"], True, {"branch": "Mechanical", "size": "L", "college": "CEPT / HL Campus", "year": "2nd Year", "washed": False, "stained": True}),
        ("DRF-001", "Omega Mini Drafter + Engineering Drawing Kit (DEMO)", "Omega", 1, "working", "like-new", 1, 350, "Ahmedabad", "Vastrapur", "380015", "RESALE", "LISTED", buyer["id"], True, {"branch": "Civil", "size": "Free", "college": "Nirma University", "year": "1st Year", "washed": True, "stained": False}),
        ("SCL-001", "Casio fx-991EX Scientific Calculator (DEMO)", "Casio", 1, "working", "like-new", 1, 650, "Ahmedabad", "Navrangpura", "380009", "RESALE", "LISTED", seller["id"], True, {"branch": "EC / Computer", "size": "Free", "college": "LD College of Engineering", "year": "1st Year", "washed": True, "stained": False}),
    ]

    count = 0
    for (
        cid, title, brand, age, ws, cond, qty, price, city, area, pin, route, target_status,
        owner_id, is_sc, sc_meta,
    ) in specs:
        cat = get_catalog_item(cid, db_path=db_path)
        item_id = generate_item_id(city, cid, db_path=db_path)
        qr_p = qr.generate_qr_png(item_id)
        lbl_p = qr.generate_printable_label(
            item_id, title, category=cat["category"] if cat else "", size_class=cat["size_class"] if cat else "small",
            city=city, is_student_corner=is_sc,
        )
        create_listing(
            item_id=item_id,
            owner_id=owner_id,
            catalog_id=cid,
            title=title,
            category=cat["category"] if cat else "",
            size_class=cat["size_class"] if cat else "small",
            hazard_flags=cat["hazard_flags"] if cat else "none",
            wipe_data_needed=cat["wipe_data_needed"] if cat else "No",
            brand=brand,
            age_years=age,
            working_status=ws,
            condition=cond,
            quantity=qty,
            wants_money=price > 0,
            price=price,
            city=city,
            area=area,
            pincode=pin,
            route=route,
            ai_provider_used="offline rules",
            ai_notes="Seeded DEMO item",
            qr_path=str(qr_p),
            label_path=str(lbl_p),
            is_student_corner=is_sc,
            student_meta=sc_meta,
            is_demo=True,
            actor="seed_demo",
            db_path=db_path,
        )
        for step in ("AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", target_status):
            transition_listing_status(item_id, step, actor="seed_demo", details="Seeded DEMO state", db_path=db_path)
        award_green_points(owner_id, 20 if route in ("RECYCLE", "DONATE") else 10, db_path=db_path)
        count += 1

    # Complete one fridge listing so certificate preview works immediately!
    done_cat = get_catalog_item("FRG-002", db_path=db_path)
    done_id = generate_item_id("Ahmedabad", "FRG-002", db_path=db_path)
    done_qr = qr.generate_qr_png(done_id)
    done_lbl = qr.generate_printable_label(done_id, "Whirlpool Double Door Fridge (DEMO)", category="Large Appliances", size_class="heavy", city="Ahmedabad")
    create_listing(
        item_id=done_id,
        owner_id=seller["id"],
        catalog_id="FRG-002",
        title="Whirlpool Double Door Fridge (DEMO)",
        category=done_cat["category"] if done_cat else "Large Appliances",
        size_class="heavy",
        hazard_flags="refrigerant",
        brand="Whirlpool",
        age_years=11,
        working_status="partly working",
        condition="poor",
        city="Ahmedabad",
        area="Navrangpura",
        pincode="380009",
        route="RECYCLE",
        ai_provider_used="offline rules",
        qr_path=str(done_qr),
        label_path=str(done_lbl),
        is_demo=True,
        actor="seed_demo",
        db_path=db_path,
    )
    for step in ("AI_CHECKING", "ROUTE_SUGGESTED", "ROUTE_CONFIRMED", "PICKUP_REQUESTED"):
        transition_listing_status(done_id, step, actor="seed_demo", db_path=db_path)
    accept_collector_job(done_id, int(recycler["id"]), db_path=db_path)
    complete_listing(done_id, actor="seed_demo", db_path=db_path)
    count += 1

    create_support_ticket("general", "DEMO sample ticket: How do I print QR labels from mobile?", user_id=int(seller["id"]), db_path=db_path)
    return {"users": 7, "listings": count, "seeded": 1}
