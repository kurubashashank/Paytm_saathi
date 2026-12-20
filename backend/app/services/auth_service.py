"""
Authentication Service for Separate Person & Gig-Worker Logins.

Features:
  - Separate roles: `PERSON` and `GIG_WORKER`
  - Validated 10-digit Indian mobile number + email address
  - Permanent, IMMUTABLE 4-digit Paytm Saathi App Safety PIN
    * Hashed using salted PBKDF2-HMAC-SHA256 (200,000 iterations) — NEVER plaintext
    * Once set, CANNOT be changed (`pin_immutable=True`)
    * Clearly distinct from UPI PIN / ATM PIN / bank password
  - Signed HMAC-SHA256 bearer session token
  - Triggers real Gmail SMTP welcome & login safety alert emails
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
import uuid
from datetime import datetime, timedelta, timezone

from pymongo import DESCENDING
from pymongo.database import Database

from app.core.config import get_settings
from app.db.database import next_sequence
from app.db.models import (
    ensure_utc,
    make_auth_account_doc,
    make_email_otp_doc,
    make_user_doc,
    make_user_preference_doc,
    make_worker_profile_doc,
    utcnow,
)
from app.services.email_service import send_login_alert_email, send_otp_email, send_welcome_email
from app.services.transaction_service import log_audit

PBKDF2_ITERS = 200_000
TOKEN_TTL_SECONDS = 24 * 3600
TOKEN_ISSUER = "paytm-saathi-api"
TOKEN_AUDIENCE = "paytm-saathi-app"


def validate_mobile(mobile: str) -> str:
    digits = re.sub(r"\D", "", mobile or "")
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    if not re.match(r"^[6-9]\d{9}$", digits):
        raise ValueError("Enter a valid 10-digit Indian mobile number (starting with 6–9).")
    return digits


def validate_email(email: str) -> str:
    em = (email or "").strip().lower()
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", em):
        raise ValueError("Enter a valid email address.")
    if not em.endswith("@gmail.com"):
        raise ValueError("Email must end with @gmail.com.")
    return em


def request_email_otp(db: Database, role: str, email: str) -> dict:
    norm_role = (role or "").strip().upper()
    if norm_role not in {"PERSON", "GIG_WORKER"}:
        raise ValueError("Role must be 'PERSON' or 'GIG_WORKER'.")
    norm_email = validate_email(email)

    otp_code = f"{secrets.randbelow(1_000_000):06d}"
    expires_at = datetime.now(timezone.utc) + timedelta(minutes=10)
    db["email_otps"].insert_one(
        make_email_otp_doc(
            id=next_sequence(db, "email_otps"),
            email=norm_email,
            role=norm_role,
            otp_hash=hash_pin(otp_code),
            expires_at=expires_at,
            used=False,
        )
    )
    log_audit(db, None, "EMAIL_OTP_SENT", "email_otp", norm_email, {"role": norm_role}, actor_type="SECURITY")

    email_result = send_otp_email(norm_email, otp_code, norm_role)
    if not email_result.get("sent"):
        raise RuntimeError(email_result.get("reason") or "Failed to send verification email.")
    return {
        "sent": True,
        "email": norm_email,
        "expires_in_minutes": 10,
        "message": f"A 6-digit verification code has been sent to {norm_email}.",
    }


def verify_email_otp(db: Database, role: str, email: str, otp_code: str) -> None:
    norm_email = validate_email(email)
    code = (otp_code or "").strip()
    if not re.match(r"^\d{6}$", code):
        raise PermissionError("Enter the 6-digit verification code sent to your Gmail.")

    record = db["email_otps"].find_one(
        {"email": norm_email, "role": role, "used": False},
        sort=[("id", DESCENDING)],
    )
    if not record:
        raise PermissionError("No active verification code found. Please click 'Send Code' first.")

    exp = ensure_utc(record["expires_at"])
    if exp is not None and datetime.now(timezone.utc) > exp:
        raise PermissionError("Verification code expired. Please request a new code.")

    if not verify_pin(code, record["otp_hash"]):
        raise PermissionError("Incorrect 6-digit email verification code.")

    db["email_otps"].update_one({"id": record["id"]}, {"$set": {"used": True}})


def validate_pin(pin: str) -> str:
    p = (pin or "").strip()
    if not re.match(r"^\d{4}$", p):
        raise ValueError("Safety PIN must be exactly 4 digits.")
    return p


def hash_pin(pin: str) -> str:
    salt = secrets.token_bytes(16)
    dk = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, PBKDF2_ITERS)
    return f"pbkdf2_sha256${PBKDF2_ITERS}${base64.b64encode(salt).decode()}${base64.b64encode(dk).decode()}"


def verify_pin(pin: str, stored_hash: str) -> bool:
    try:
        algo, iters_s, salt_b64, dk_b64 = stored_hash.split("$", 3)
        if algo != "pbkdf2_sha256":
            return False
        salt = base64.b64decode(salt_b64)
        expected = base64.b64decode(dk_b64)
        actual = hashlib.pbkdf2_hmac("sha256", pin.encode("utf-8"), salt, int(iters_s))
        return hmac.compare_digest(actual, expected)
    except Exception:
        return False


def create_session_token(user_id: str, role: str, ttl_seconds: int = TOKEN_TTL_SECONDS) -> str:
    s = get_settings()
    now = int(time.time())
    payload = {
        "sub": user_id,
        "role": role,
        "iss": TOKEN_ISSUER,
        "aud": TOKEN_AUDIENCE,
        "iat": now,
        "exp": now + ttl_seconds,
    }
    raw = base64.urlsafe_b64encode(json.dumps(payload, separators=(",", ":")).encode()).decode().rstrip("=")
    sig = hmac.new(s.app_secret_key.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).digest()
    sig_b64 = base64.urlsafe_b64encode(sig).decode().rstrip("=")
    return f"{raw}.{sig_b64}"


def verify_session_token(token: str) -> dict | None:
    try:
        if not token or token.count(".") != 1:
            return None
        s = get_settings()
        raw, sig_b64 = token.split(".", 1)
        if not raw or not sig_b64:
            return None
        expected_sig = hmac.new(s.app_secret_key.encode("utf-8"), raw.encode("utf-8"), hashlib.sha256).digest()
        expected_b64 = base64.urlsafe_b64encode(expected_sig).decode().rstrip("=")
        if not hmac.compare_digest(sig_b64, expected_b64):
            return None
        padded = raw + "=" * (-len(raw) % 4)
        payload = json.loads(base64.urlsafe_b64decode(padded).decode())
        if not isinstance(payload, dict):
            return None
        if payload.get("iss") != TOKEN_ISSUER or payload.get("aud") != TOKEN_AUDIENCE:
            return None
        if not payload.get("sub") or not isinstance(payload.get("sub"), str):
            return None
        if int(payload.get("exp", 0)) < int(time.time()):
            return None
        return payload
    except Exception:
        return None


def register_account(
    db: Database,
    role: str,
    display_name: str,
    mobile_number: str,
    email: str,
    safety_pin: str,
    otp_code: str,
    preferred_language: str = "te",
    worker_category: str = "food_delivery_partner",
) -> dict:
    norm_role = (role or "").strip().upper()
    if norm_role not in {"PERSON", "GIG_WORKER"}:
        raise ValueError("Role must be 'PERSON' or 'GIG_WORKER'.")
    mobile = validate_mobile(mobile_number)
    norm_email = validate_email(email)
    pin = validate_pin(safety_pin)
    name = (display_name or "").strip()
    if len(name) < 2:
        raise ValueError("Enter your name (at least 2 characters).")

    existing = db["auth_accounts"].find_one({"mobile_number": mobile, "role": norm_role})
    if existing:
        raise ValueError(f"A {norm_role.replace('_', ' ').title()} account already exists for mobile ending {mobile[-4:]}. Please log in with your permanent 4-digit Saathi Safety PIN.")

    # Verify Gmail OTP before creating account
    verify_email_otp(db, norm_role, norm_email, otp_code)

    prefix = "GW" if norm_role == "GIG_WORKER" else "PSN"
    user_id = f"{prefix}_{uuid.uuid4().hex[:8].upper()}"

    db["users"].insert_one(
        make_user_doc(
            id=user_id,
            display_name=name,
            preferred_language=preferred_language or "te",
            account_status="ACTIVE",
            is_demo=False,
        )
    )
    db["user_preferences"].insert_one(
        make_user_preference_doc(user_id=user_id, preferred_language=preferred_language or "te")
    )
    db["worker_profiles"].insert_one(
        make_worker_profile_doc(
            worker_id=user_id,
            worker_category=worker_category if norm_role == "GIG_WORKER" else "personal_user",
            city="Hyderabad",
            state="Telangana",
            typical_daily_income=1200.00 if norm_role == "GIG_WORKER" else 0.00,
            average_transaction_amount=500.00,
            average_daily_transaction_count=6.00,
            active_hours="08:00-22:00",
            usual_payment_channels="UPI",
            account_age_days=1,
            primary_bank="UNSPECIFIED",
            data_provenance="USER_REGISTERED",
        )
    )

    acct = make_auth_account_doc(
        id=next_sequence(db, "auth_accounts"),
        user_id=user_id,
        role=norm_role,
        mobile_number=mobile,
        email=norm_email,
        safety_pin_hash=hash_pin(pin),
        pin_immutable=True,
    )
    db["auth_accounts"].insert_one(acct)
    log_audit(db, user_id, "ACCOUNT_REGISTERED", "auth_account", str(user_id), {"role": norm_role, "pin_immutable": True})

    email_result = send_welcome_email(norm_email, name, norm_role, mobile)
    token = create_session_token(user_id, norm_role)

    return {
        "token": token,
        "user": {
            "user_id": user_id,
            "display_name": name,
            "role": norm_role,
            "mobile_masked": f"******{mobile[-4:]}",
            "email": norm_email,
            "preferred_language": preferred_language or "te",
            "worker_category": worker_category if norm_role == "GIG_WORKER" else "personal_user",
            "pin_immutable": True,
        },
        "email_notification": email_result,
    }


def login_account(
    db: Database,
    role: str,
    mobile_number: str,
    email: str,
    safety_pin: str,
    otp_code: str,
) -> dict:
    norm_role = (role or "").strip().upper()
    if norm_role not in {"PERSON", "GIG_WORKER"}:
        raise ValueError("Role must be 'PERSON' or 'GIG_WORKER'.")
    mobile = validate_mobile(mobile_number)
    norm_email = validate_email(email)
    pin = validate_pin(safety_pin)

    acct = db["auth_accounts"].find_one({"mobile_number": mobile, "role": norm_role})
    if not acct:
        raise ValueError(f"No {norm_role.replace('_', ' ').title()} account found for this mobile number. Please register first.")

    if acct["email"].lower() != norm_email:
        raise PermissionError("This Gmail address does not match the registered account for this mobile number.")

    if not verify_pin(pin, acct["safety_pin_hash"]):
        new_attempts = int(acct.get("failed_attempts", 0)) + 1
        db["auth_accounts"].update_one({"user_id": acct["user_id"]}, {"$set": {"failed_attempts": new_attempts}})
        log_audit(db, acct["user_id"], "LOGIN_FAILED_BAD_PIN", "auth_account", acct["user_id"], {"role": norm_role, "failed_attempts": new_attempts}, actor_type="SECURITY")
        raise PermissionError("Incorrect 4-digit Saathi Safety PIN.")

    # Verify Gmail 6-digit OTP code before granting session
    verify_email_otp(db, norm_role, norm_email, otp_code)

    db["auth_accounts"].update_one(
        {"user_id": acct["user_id"]},
        {"$set": {"failed_attempts": 0, "last_login_at": utcnow()}},
    )
    user = db["users"].find_one({"id": acct["user_id"]})
    wp = db["worker_profiles"].find_one({"worker_id": acct["user_id"]})
    log_audit(db, acct["user_id"], "LOGIN_SUCCESS", "auth_account", acct["user_id"], {"role": norm_role})

    email_result = send_login_alert_email(acct["email"], user["display_name"] if user else acct["user_id"], norm_role, mobile)
    token = create_session_token(acct["user_id"], norm_role)

    return {
        "token": token,
        "user": {
            "user_id": acct["user_id"],
            "display_name": user["display_name"] if user else acct["user_id"],
            "role": acct["role"],
            "mobile_masked": f"******{acct['mobile_number'][-4:]}",
            "email": acct["email"],
            "preferred_language": user["preferred_language"] if user else "te",
            "worker_category": wp["worker_category"] if wp else "personal_user",
            "pin_immutable": acct.get("pin_immutable", True),
        },
        "email_notification": email_result,
    }
