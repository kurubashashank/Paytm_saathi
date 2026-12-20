from __future__ import annotations

import re
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.core.security import mask_identifier
from app.db.database import next_sequence
from app.db.models import ensure_utc, make_alert_doc, make_audit_log_doc, make_risk_assessment_doc, utcnow
from app.services.feature_engineering import compute_transaction_features
from app.services.risk_engine import evaluate_transaction_risk

IST = timezone(timedelta(hours=5, minutes=30))


def log_audit(
    db: Database,
    user_id: str | None,
    action: str,
    entity_type: str,
    entity_id: str | None = None,
    metadata: dict[str, Any] | None = None,
    actor_type: str = "USER",
) -> None:
    doc = make_audit_log_doc(
        id=next_sequence(db, "audit_logs"),
        user_id=user_id,
        actor_type=actor_type,
        action=action,
        entity_type=entity_type,
        entity_id=entity_id,
        metadata_json=metadata or {},
    )
    db["audit_logs"].insert_one(doc)


def _txn_to_dict(t: dict[str, Any]) -> dict[str, Any]:
    return {
        "transaction_id": t["transaction_id"],
        "amount": float(t["amount"]),
        "transaction_direction": t.get("transaction_direction"),
        "transaction_status": t.get("transaction_status"),
        "recipient_id": t.get("recipient_id"),
        "transaction_timestamp": ensure_utc(t.get("transaction_timestamp")),
    }


def _worker_profile_dict(db: Database, user_id: str | None) -> dict[str, Any] | None:
    if not user_id:
        return None
    wp = db["worker_profiles"].find_one({"worker_id": user_id})
    if not wp:
        return None
    return {
        "worker_id": wp["worker_id"],
        "worker_category": wp["worker_category"],
        "typical_daily_income": float(wp.get("typical_daily_income", 0.0)),
        "average_transaction_amount": float(wp.get("average_transaction_amount", 0.0)),
        "active_hours": wp.get("active_hours", "08:00-22:00"),
    }


def assess_and_persist_risk(db: Database, txn: dict[str, Any], commit: bool = False) -> dict[str, Any]:
    """Compute leak-free features, evaluate deterministic risk rules, store RiskAssessment & Alert if warranted."""
    prior_txns: list[dict[str, Any]] = []
    if txn.get("user_id"):
        query: dict[str, Any] = {
            "user_id": txn["user_id"],
            "transaction_id": {"$ne": txn["transaction_id"]},
        }
        txn_ts = ensure_utc(txn.get("transaction_timestamp"))
        if txn_ts is not None:
            query["$or"] = [
                {"transaction_timestamp": None},
                {"transaction_timestamp": {"$lte": txn_ts}},
            ]
        prior_txns = list(
            db["transactions"].find(query).sort([("transaction_timestamp", ASCENDING)])
        )

    wp_dict = _worker_profile_dict(db, txn.get("user_id"))
    features = compute_transaction_features(_txn_to_dict(txn), [_txn_to_dict(p) for p in prior_txns], wp_dict)
    result = evaluate_transaction_risk(features)

    ra = make_risk_assessment_doc(
        id=next_sequence(db, "risk_assessments"),
        transaction_id=txn["transaction_id"],
        user_id=txn.get("user_id"),
        risk_score=round(float(result["risk_score"]), 2),
        risk_level=result["risk_level"],
        anomaly_detected=result["anomaly_detected"],
        fraud_suspicion=result["fraud_suspicion"],
        is_confirmed_fraud=False,
        risk_reasons=result["risk_reasons"],
        explanation=result["explanation"],
        recommended_action=result["recommended_action"],
        features_json=features,
        detection_method=result["detection_method"],
        model_version=result["model_version"],
    )
    db["risk_assessments"].insert_one(ra)

    txn["risk_score"] = ra["risk_score"]
    txn["risk_level"] = ra["risk_level"]
    txn["risk_reasons"] = ra["risk_reasons"]
    db["transactions"].update_one(
        {"transaction_id": txn["transaction_id"]},
        {
            "$set": {
                "risk_score": ra["risk_score"],
                "risk_level": ra["risk_level"],
                "risk_reasons": ra["risk_reasons"],
                "updated_at": utcnow(),
            }
        },
    )

    # Generate Alert for REQUIRES_ATTENTION or HIGH_PRIORITY (deduped by transaction_id + model_version)
    if txn.get("user_id") and result["risk_level"] in {"REQUIRES_ATTENTION", "HIGH_PRIORITY"}:
        existing = db["alerts"].find_one(
            {"transaction_id": txn["transaction_id"], "model_version": result["model_version"]}
        )
        if not existing:
            title = (
                f"Unusual debit detected — ₹{float(txn['amount']):,.0f}"
                if result["risk_level"] == "HIGH_PRIORITY"
                else f"Transaction needs review — ₹{float(txn['amount']):,.0f}"
            )
            alert = make_alert_doc(
                alert_id=f"ALT_{uuid.uuid4().hex[:10].upper()}",
                transaction_id=txn["transaction_id"],
                user_id=txn["user_id"],
                risk_score=ra["risk_score"],
                risk_level=ra["risk_level"],
                title=title,
                summary=result["explanation"],
                reasons_json=result["risk_reasons"],
                recommended_action=result["recommended_action"],
                status="OPEN",
                model_version=result["model_version"],
            )
            db["alerts"].insert_one(alert)
            log_audit(
                db,
                txn["user_id"],
                "ALERT_CREATED",
                "alert",
                alert["alert_id"],
                {
                    "transaction_id": txn["transaction_id"],
                    "risk_level": alert["risk_level"],
                    "risk_score": float(alert["risk_score"]),
                },
                actor_type="RISK_ENGINE",
            )

    return ra


def list_transactions(
    db: Database,
    user_id: str | None = None,
    start_dt: datetime | None = None,
    end_dt: datetime | None = None,
    direction: str | None = None,
    status: str | None = None,
    tx_type: str | None = None,
    risk_level: str | None = None,
    source_dataset: str | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 25,
) -> tuple[list[dict[str, Any]], int]:
    query: dict[str, Any] = {}
    if user_id is not None:
        query["user_id"] = user_id
    if start_dt is not None or end_dt is not None:
        ts_cond: dict[str, Any] = {}
        if start_dt is not None:
            ts_cond["$gte"] = ensure_utc(start_dt)
        if end_dt is not None:
            ts_cond["$lte"] = ensure_utc(end_dt)
        query["transaction_timestamp"] = ts_cond
    if direction:
        query["transaction_direction"] = direction.upper()
    if status:
        query["transaction_status"] = status.upper()
    if tx_type:
        query["transaction_type"] = tx_type.upper()
    if risk_level:
        query["risk_level"] = risk_level.upper()
    if source_dataset:
        query["source_dataset"] = source_dataset
    if search:
        pat = re.escape(search.strip())
        regex = {"$regex": pat, "$options": "i"}
        query["$or"] = [
            {"transaction_id": regex},
            {"recipient_id": regex},
            {"sender_id": regex},
            {"note": regex},
            {"merchant_category": regex},
            {"reference_number": regex},
        ]

    total = int(db["transactions"].count_documents(query))
    rows = list(
        db["transactions"]
        .find(query)
        .sort([("transaction_timestamp", DESCENDING), ("created_at", DESCENDING)])
        .skip((page - 1) * page_size)
        .limit(page_size)
    )
    return rows, total


def serialize_transaction_safe(t: dict[str, Any]) -> dict[str, Any]:
    return {
        "transaction_id": t["transaction_id"],
        "user_id": t.get("user_id"),
        "amount": float(t["amount"]),
        "currency": t.get("currency", "INR"),
        "transaction_type": t["transaction_type"],
        "transaction_direction": t.get("transaction_direction"),
        "transaction_status": t.get("transaction_status", "UNKNOWN"),
        "merchant_category": t.get("merchant_category"),
        "sender_id": mask_identifier(t.get("sender_id")),
        "recipient_id": mask_identifier(t.get("recipient_id")),
        "recipient_type": t.get("recipient_type"),
        "payment_channel": t.get("payment_channel"),
        "transaction_timestamp": ensure_utc(t.get("transaction_timestamp")),
        "reference_number": t.get("reference_number"),
        "note": t.get("note"),
        "source_dataset": t["source_dataset"],
        "source_record_id": t["source_record_id"],
        "source_type": t.get("source_type", "SYNTHETIC"),
        "verification_level": t.get("verification_level", "SIMULATED"),
        "status_source": t.get("status_source", "SYNTHETIC"),
        "data_quality": t.get("data_quality", "VALID"),
        "scenario_type": t.get("scenario_type"),
        "risk_score": float(t.get("risk_score", 0.0)),
        "risk_level": t.get("risk_level", "NORMAL"),
        "risk_reasons": t.get("risk_reasons") or [],
    }
