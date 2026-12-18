"""Demo OTP authentication behind clean send_otp / verify_otp interfaces.

Replace the Demo SMS delivery inside send_otp() with a real SMS gateway later
without changing any UI or account logic.
Rules:
  - 10-digit Indian mobile number (6-9 followed by 9 digits)
  - OTP expires in 5 minutes (300s)
  - Max 3 failed attempts per OTP
  - 30-second resend cooldown
"""

from __future__ import annotations

import re
import secrets
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import db

OTP_EXPIRY_SECONDS = 300
OTP_MAX_ATTEMPTS = 3
OTP_RESEND_COOLDOWN_SECONDS = 30


def normalize_indian_phone(raw_phone: str) -> str:
    """Extract and validate a 10-digit Indian mobile number (no Aadhaar ever)."""
    digits = re.sub(r"\D", "", raw_phone or "")
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    elif len(digits) == 11 and digits.startswith("0"):
        digits = digits[1:]
    if not re.fullmatch(r"[6-9]\d{9}", digits):
        raise ValueError("Enter a valid 10-digit Indian mobile number (starting with 6-9).")
    return digits


def mask_phone(phone: str | None) -> str:
    """Mask phone as XXXXXX1234 until seller accepts a buyer."""
    digits = re.sub(r"\D", "", phone or "")
    if len(digits) >= 4:
        return f"XXXXXX{digits[-4:]}"
    return "Not available"


def _parse_iso(ts: str) -> datetime:
    dt = datetime.fromisoformat(ts)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def send_otp(
    phone: str,
    *,
    db_path: Path | str = db.DEFAULT_DB_PATH,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Generate a 6-digit OTP, enforce 30s resend cooldown, and log to Demo SMS inbox."""
    clean_phone = normalize_indian_phone(phone)
    current = now or datetime.now(timezone.utc)

    with db.get_connection(db_path) as conn:
        latest = conn.execute(
            "SELECT * FROM otp_codes WHERE phone = ? ORDER BY id DESC LIMIT 1",
            (clean_phone,),
        ).fetchone()
        if latest:
            created = _parse_iso(latest["created_at"])
            elapsed = (current - created).total_seconds()
            if elapsed < OTP_RESEND_COOLDOWN_SECONDS:
                wait_s = max(1, int(OTP_RESEND_COOLDOWN_SECONDS - elapsed))
                return {
                    "ok": False,
                    "phone": clean_phone,
                    "code": None,
                    "cooldown_remaining": wait_s,
                    "message": f"Please wait {wait_s}s before requesting another OTP (30s cooldown).",
                }

        code = f"{secrets.randbelow(900000) + 100000}"
        expires_at = (current + timedelta(seconds=OTP_EXPIRY_SECONDS)).replace(microsecond=0).isoformat()
        created_at = current.replace(microsecond=0).isoformat()

        conn.execute(
            """
            INSERT INTO otp_codes (phone, code, expires_at, attempts, used, created_at)
            VALUES (?, ?, ?, 0, 0, ?)
            """,
            (clean_phone, code, expires_at, created_at),
        )
        # Log in Demo SMS inbox (notifications table with channel='sms')
        sms_text = f"[DEMO SMS] Your Kabadiwala Connect OTP is {code}. Valid for 5 minutes."
        conn.execute(
            """
            INSERT INTO notifications (user_id, phone, channel, title, message, related_item_id, is_read, created_at)
            VALUES (NULL, ?, 'sms', 'DEMO OTP', ?, NULL, 0, ?)
            """,
            (clean_phone, sms_text, created_at),
        )
        db.log_audit(
            conn,
            entity_type="otp",
            entity_id=mask_phone(clean_phone),
            action="send_otp",
            details="Demo OTP generated (5m expiry)",
        )

    return {
        "ok": True,
        "phone": clean_phone,
        "code": code,
        "cooldown_remaining": 0,
        "message": f"DEMO OTP sent to {mask_phone(clean_phone)}: {code} (valid 5 min).",
    }


def verify_otp(
    phone: str,
    code: str,
    *,
    db_path: Path | str = db.DEFAULT_DB_PATH,
    now: datetime | None = None,
) -> dict[str, Any]:
    """Verify OTP enforcing 5-minute expiry and max 3 attempts."""
    clean_phone = normalize_indian_phone(phone)
    clean_code = (code or "").strip()
    if not clean_code:
        return {"ok": False, "phone": clean_phone, "message": "Enter the 6-digit OTP code."}

    current = now or datetime.now(timezone.utc)
    with db.get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT * FROM otp_codes WHERE phone = ? AND used = 0 ORDER BY id DESC LIMIT 1",
            (clean_phone,),
        ).fetchone()
        if not row:
            return {
                "ok": False,
                "phone": clean_phone,
                "message": "No active OTP found. Click 'Send OTP' first.",
            }

        expires_at = _parse_iso(row["expires_at"])
        if current > expires_at:
            conn.execute("UPDATE otp_codes SET used = 1 WHERE id = ?", (row["id"],))
            return {
                "ok": False,
                "phone": clean_phone,
                "message": "OTP expired (5-minute limit). Request a new OTP.",
            }

        attempts = int(row["attempts"])
        if attempts >= OTP_MAX_ATTEMPTS:
            return {
                "ok": False,
                "phone": clean_phone,
                "message": "Maximum 3 attempts reached. Request a new OTP.",
            }

        if clean_code != row["code"]:
            new_attempts = attempts + 1
            used_flag = 1 if new_attempts >= OTP_MAX_ATTEMPTS else 0
            conn.execute(
                "UPDATE otp_codes SET attempts = ?, used = ? WHERE id = ?",
                (new_attempts, used_flag, row["id"]),
            )
            remaining = OTP_MAX_ATTEMPTS - new_attempts
            if remaining <= 0:
                return {
                    "ok": False,
                    "phone": clean_phone,
                    "message": "Incorrect OTP. All 3 attempts used — request a new OTP.",
                }
            return {
                "ok": False,
                "phone": clean_phone,
                "message": f"Incorrect OTP. {remaining} attempt(s) left.",
            }

        conn.execute("UPDATE otp_codes SET used = 1 WHERE id = ?", (row["id"],))
        db.log_audit(
            conn,
            entity_type="otp",
            entity_id=mask_phone(clean_phone),
            action="verify_otp",
            details="OTP verified",
        )

    return {"ok": True, "phone": clean_phone, "message": "OTP verified!"}
