from __future__ import annotations

import re
from pathlib import Path

from fastapi import Header, HTTPException

ALLOWED_UPLOAD_EXTENSIONS = {".csv", ".txt", ".pdf", ".png", ".jpg", ".jpeg", ".webp"}


def mask_identifier(value: str | None) -> str | None:
    """Mask account/recipient/UPI-like identifiers for UI and logs."""
    if not value:
        return value
    s = str(value).strip()
    if len(s) <= 4:
        return "****"
    if s.startswith("SIM_"):
        # Keep fictional readable prefix but mask trailing digits if long
        return s if len(s) <= 18 else f"{s[:10]}****{s[-4:]}"
    return f"{s[:3]}{'*' * max(2, len(s) - 6)}{s[-3:]}"


def sanitize_filename(filename: str) -> str:
    base = Path(filename or "upload").name
    clean = re.sub(r"[^A-Za-z0-9._-]", "_", base)
    return clean[:120] or "upload"


def validate_upload_extension(filename: str, allowed: set[str] | None = None) -> str:
    ext = Path(filename or "").suffix.lower()
    check_set = allowed or ALLOWED_UPLOAD_EXTENSIONS
    if ext not in check_set:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{ext or 'unknown'}'. Allowed: {', '.join(sorted(check_set))}",
        )
    return ext


def get_demo_user_id(
    authorization: str | None = Header(default=None, alias="Authorization"),
) -> str:
    """
    Strictly verifies signed Authorization Bearer token (signature, expiration, issuer, audience).
    NEVER trusts X-User-Id as proof of identity (SEC-5 remediation).
    Kept named `get_demo_user_id` for backwards compatibility with existing route dependencies.
    """
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(
            status_code=401,
            detail="Authentication required. Provide a valid Authorization Bearer token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    from app.services.auth_service import verify_session_token

    token = authorization[7:].strip()
    payload = verify_session_token(token)
    if not payload or not payload.get("sub"):
        raise HTTPException(
            status_code=401,
            detail="Invalid, malformed, or expired session token.",
            headers={"WWW-Authenticate": "Bearer"},
        )

    uid = str(payload["sub"]).strip()
    if not re.match(r"^[A-Za-z0-9_-]{2,64}$", uid):
        raise HTTPException(status_code=401, detail="Invalid authenticated principal.")
    return uid


get_current_user_id = get_demo_user_id
