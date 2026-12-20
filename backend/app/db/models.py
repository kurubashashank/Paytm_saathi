from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal
from typing import Any


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


def to_float(val: Any, default: float = 0.0) -> float:
    if val is None:
        return default
    if isinstance(val, Decimal):
        return float(val)
    return float(val)


def ensure_utc(dt: datetime | None) -> datetime | None:
    if dt is None:
        return None
    if isinstance(dt, str):
        dt = datetime.fromisoformat(dt)
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def make_user_doc(
    *,
    id: str,
    display_name: str,
    preferred_language: str = "te",
    account_status: str = "ACTIVE",
    is_demo: bool = True,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "id": id,
        "display_name": display_name,
        "preferred_language": preferred_language,
        "account_status": account_status,
        "is_demo": is_demo,
        "created_at": now,
        "updated_at": now,
    }


def make_worker_profile_doc(
    *,
    worker_id: str,
    worker_category: str,
    work_platform: str | None = "Swiggy / Zomato",
    income_sources: str | None = "Delivery Payouts|Customer Tips",
    city: str = "Hyderabad",
    state: str = "Telangana",
    typical_daily_income: float | Decimal = 0.0,
    average_transaction_amount: float | Decimal = 0.0,
    average_daily_transaction_count: float | Decimal = 0.0,
    active_hours: str = "08:00-22:00",
    usual_payment_channels: str = "UPI",
    account_age_days: int = 180,
    primary_bank: str = "SBI",
    data_provenance: str = "SYNTHETIC",
) -> dict[str, Any]:
    now = utcnow()
    return {
        "worker_id": worker_id,
        "worker_category": worker_category,
        "work_platform": work_platform,
        "income_sources": income_sources,
        "city": city,
        "state": state,
        "typical_daily_income": round(to_float(typical_daily_income), 2),
        "average_transaction_amount": round(to_float(average_transaction_amount), 2),
        "average_daily_transaction_count": round(to_float(average_daily_transaction_count), 2),
        "active_hours": active_hours,
        "usual_payment_channels": usual_payment_channels,
        "account_age_days": int(account_age_days),
        "primary_bank": primary_bank,
        "data_provenance": data_provenance,
        "created_at": now,
        "updated_at": now,
    }


def make_transaction_source_doc(
    *,
    id: int,
    user_id: str | None = None,
    source_dataset: str,
    source_type: str,
    filename_safe: str | None = None,
    checksum_sha256: str | None = None,
    verification_level: str = "SIMULATED",
    status: str = "COMPLETED",
    total_rows: int = 0,
    accepted_rows: int = 0,
    rejected_rows: int = 0,
    error_summary_json: list | None = None,
) -> dict[str, Any]:
    return {
        "id": int(id),
        "user_id": user_id,
        "source_dataset": source_dataset,
        "source_type": source_type,
        "filename_safe": filename_safe,
        "checksum_sha256": checksum_sha256,
        "verification_level": verification_level,
        "status": status,
        "total_rows": int(total_rows),
        "accepted_rows": int(accepted_rows),
        "rejected_rows": int(rejected_rows),
        "error_summary_json": error_summary_json,
        "imported_at": utcnow(),
    }


def make_transaction_doc(rec: dict[str, Any]) -> dict[str, Any]:
    now = utcnow()
    return {
        "transaction_id": rec["transaction_id"],
        "user_id": rec.get("user_id"),
        "source_import_id": rec.get("source_import_id"),
        "amount": round(to_float(rec.get("amount")), 2),
        "currency": rec.get("currency", "INR"),
        "transaction_type": rec["transaction_type"],
        "transaction_direction": rec.get("transaction_direction"),
        "transaction_status": rec.get("transaction_status", "UNKNOWN"),
        "merchant_category": rec.get("merchant_category"),
        "sender_id": rec.get("sender_id"),
        "recipient_id": rec.get("recipient_id"),
        "recipient_type": rec.get("recipient_type"),
        "payment_channel": rec.get("payment_channel"),
        "transaction_timestamp": ensure_utc(rec.get("transaction_timestamp")),
        "reference_number": rec.get("reference_number"),
        "note": rec.get("note"),
        "source_dataset": rec["source_dataset"],
        "source_record_id": rec["source_record_id"],
        "source_type": rec.get("source_type", "SYNTHETIC"),
        "verification_level": rec.get("verification_level", "SIMULATED"),
        "status_source": rec.get("status_source", "SYNTHETIC"),
        "data_quality": rec.get("data_quality", "VALID"),
        "source_fraud_label": rec.get("source_fraud_label"),
        "scenario_type": rec.get("scenario_type"),
        "anomaly_label": rec.get("anomaly_label"),
        "source_metadata_json": rec.get("source_metadata_json"),
        "risk_score": round(to_float(rec.get("risk_score", 0.0)), 2),
        "risk_level": rec.get("risk_level", "NORMAL"),
        "risk_reasons": rec.get("risk_reasons") or [],
        "created_at": now,
        "updated_at": now,
    }


def make_risk_assessment_doc(
    *,
    id: int,
    transaction_id: str,
    user_id: str | None,
    risk_score: float | Decimal,
    risk_level: str,
    anomaly_detected: bool,
    fraud_suspicion: bool,
    is_confirmed_fraud: bool,
    risk_reasons: list,
    explanation: str,
    recommended_action: str,
    features_json: dict | None,
    detection_method: str = "RULE_BASED",
    model_version: str = "rules-v1.0",
) -> dict[str, Any]:
    return {
        "id": int(id),
        "transaction_id": transaction_id,
        "user_id": user_id,
        "risk_score": round(to_float(risk_score), 2),
        "risk_level": risk_level,
        "anomaly_detected": bool(anomaly_detected),
        "fraud_suspicion": bool(fraud_suspicion),
        "is_confirmed_fraud": bool(is_confirmed_fraud),
        "risk_reasons": risk_reasons or [],
        "explanation": explanation,
        "recommended_action": recommended_action,
        "features_json": features_json,
        "detection_method": detection_method,
        "model_version": model_version,
        "created_at": utcnow(),
    }


def make_alert_doc(
    *,
    alert_id: str,
    transaction_id: str,
    user_id: str,
    risk_score: float | Decimal,
    risk_level: str,
    title: str,
    summary: str,
    reasons_json: list,
    recommended_action: str,
    status: str = "OPEN",
    user_note: str | None = None,
    model_version: str = "rules-v1.0",
    acknowledged_at: datetime | None = None,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "alert_id": alert_id,
        "transaction_id": transaction_id,
        "user_id": user_id,
        "risk_score": round(to_float(risk_score), 2),
        "risk_level": risk_level,
        "title": title,
        "summary": summary,
        "reasons_json": reasons_json or [],
        "recommended_action": recommended_action,
        "status": status,
        "user_note": user_note,
        "model_version": model_version,
        "acknowledged_at": ensure_utc(acknowledged_at),
        "created_at": now,
        "updated_at": now,
    }


def make_grievance_doc(
    *,
    case_id: str,
    user_id: str,
    transaction_id: str | None,
    category: str,
    user_statement: str,
    complaint_draft: str,
    policy_guidance: str,
    next_steps_json: list,
    status: str = "DRAFT",
    submitted_externally: bool = False,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "case_id": case_id,
        "user_id": user_id,
        "transaction_id": transaction_id,
        "category": category,
        "user_statement": user_statement,
        "complaint_draft": complaint_draft,
        "policy_guidance": policy_guidance,
        "next_steps_json": next_steps_json or [],
        "status": status,
        "submitted_externally": bool(submitted_externally),
        "created_at": now,
        "updated_at": now,
    }


def make_grievance_evidence_doc(
    *,
    id: int,
    case_id: str,
    evidence_type: str,
    reference_id: str | None = None,
    description: str,
    verification_level: str = "USER_PROVIDED",
    metadata_json: dict | None = None,
) -> dict[str, Any]:
    return {
        "id": int(id),
        "case_id": case_id,
        "evidence_type": evidence_type,
        "reference_id": reference_id,
        "description": description,
        "verification_level": verification_level,
        "metadata_json": metadata_json,
        "created_at": utcnow(),
    }


def make_conversation_doc(*, session_id: str, user_id: str, language: str = "te") -> dict[str, Any]:
    now = utcnow()
    return {
        "session_id": session_id,
        "user_id": user_id,
        "language": language,
        "created_at": now,
        "updated_at": now,
    }


def make_conversation_message_doc(
    *,
    id: int,
    session_id: str,
    role: str,
    content: str,
    language: str = "te",
    intent: str | None = None,
    sources_json: list | None = None,
    data_json: dict | None = None,
) -> dict[str, Any]:
    return {
        "id": int(id),
        "session_id": session_id,
        "role": role,
        "content": content,
        "language": language,
        "intent": intent,
        "sources_json": sources_json,
        "data_json": data_json,
        "created_at": utcnow(),
    }


def make_user_preference_doc(
    *,
    user_id: str,
    preferred_language: str = "te",
    alerts_enabled: bool = True,
    voice_enabled: bool = True,
    briefing_enabled: bool = True,
    briefing_time_ist: str = "20:00",
    briefing_language: str = "te",
    consent_csv_upload: bool = True,
    consent_screenshot_ocr: bool = True,
) -> dict[str, Any]:
    return {
        "user_id": user_id,
        "preferred_language": preferred_language,
        "alerts_enabled": alerts_enabled,
        "voice_enabled": voice_enabled,
        "briefing_enabled": briefing_enabled,
        "briefing_time_ist": briefing_time_ist,
        "briefing_language": briefing_language,
        "consent_csv_upload": consent_csv_upload,
        "consent_screenshot_ocr": consent_screenshot_ocr,
        "updated_at": utcnow(),
    }


def make_audit_log_doc(
    *,
    id: int,
    user_id: str | None,
    actor_type: str = "USER",
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    metadata_json: dict | None = None,
) -> dict[str, Any]:
    return {
        "id": int(id),
        "user_id": user_id,
        "actor_type": actor_type,
        "action": action,
        "entity_type": entity_type,
        "entity_id": entity_id,
        "metadata_json": metadata_json,
        "created_at": utcnow(),
    }


def make_auth_account_doc(
    *,
    id: int,
    user_id: str,
    role: str,
    mobile_number: str,
    email: str,
    safety_pin_hash: str,
    pin_immutable: bool = True,
    failed_attempts: int = 0,
    last_login_at: datetime | None = None,
) -> dict[str, Any]:
    now = utcnow()
    return {
        "id": int(id),
        "user_id": user_id,
        "role": role,
        "mobile_number": mobile_number,
        "email": email,
        "safety_pin_hash": safety_pin_hash,
        "pin_immutable": pin_immutable,
        "pin_set_at": now,
        "last_login_at": ensure_utc(last_login_at),
        "failed_attempts": int(failed_attempts),
        "created_at": now,
    }


def make_email_otp_doc(
    *,
    id: int,
    email: str,
    role: str,
    otp_hash: str,
    expires_at: datetime,
    used: bool = False,
) -> dict[str, Any]:
    return {
        "id": int(id),
        "email": email,
        "role": role,
        "otp_hash": otp_hash,
        "expires_at": ensure_utc(expires_at),
        "used": bool(used),
        "created_at": utcnow(),
    }
