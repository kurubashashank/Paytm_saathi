from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, HTTPException
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.core.security import get_demo_user_id
from app.db.database import get_db
from app.db.models import ensure_utc, make_transaction_doc, make_user_preference_doc, utcnow
from app.schemas import SimulateIncomingRequest
from app.services.ingestion_service import import_synthetic_dataset
from app.services.transaction_service import assess_and_persist_risk, serialize_transaction_safe

router = APIRouter(prefix="/demo", tags=["Demo & Settings"])
IST = timezone(timedelta(hours=5, minutes=30))


@router.get("/users")
def list_demo_users(db: Database = Depends(get_db)):
    users = list(db["users"].find({}).sort([("id", ASCENDING)]).limit(15))
    out = []
    for u in users:
        wp = db["worker_profiles"].find_one({"worker_id": u["id"]})
        out.append({
            "user_id": u["id"],
            "display_name": u["display_name"],
            "preferred_language": u.get("preferred_language", "te"),
            "worker_category": wp["worker_category"] if wp else "gig_worker",
            "city": wp.get("city", "") if wp else "",
            "state": wp.get("state", "") if wp else "",
            "typical_daily_income": float(wp.get("typical_daily_income", 0.0)) if wp else 0.0,
            "average_transaction_amount": float(wp.get("average_transaction_amount", 0.0)) if wp else 0.0,
            "active_hours": wp.get("active_hours", "08:00-22:00") if wp else "08:00-22:00",
            "is_demo": u.get("is_demo", True),
            "data_provenance": "SYNTHETIC",
        })
    return {"users": out}


@router.get("/preferences")
def get_preferences(db: Database = Depends(get_db), user_id: str = Depends(get_demo_user_id)):
    pref = db["user_preferences"].find_one({"user_id": user_id})
    user = db["users"].find_one({"id": user_id})
    return {
        "user_id": user_id,
        "display_name": user["display_name"] if user else user_id,
        "preferred_language": pref["preferred_language"] if pref else "te",
        "alerts_enabled": pref.get("alerts_enabled", True) if pref else True,
        "voice_enabled": pref.get("voice_enabled", True) if pref else True,
        "consent_csv_upload": pref.get("consent_csv_upload", True) if pref else True,
        "consent_screenshot_ocr": pref.get("consent_screenshot_ocr", True) if pref else True,
    }


@router.post("/preferences")
def update_preferences(payload: dict, db: Database = Depends(get_db), user_id: str = Depends(get_demo_user_id)):
    pref = db["user_preferences"].find_one({"user_id": user_id})
    if not pref:
        pref = make_user_preference_doc(user_id=user_id)
        db["user_preferences"].insert_one(pref)

    updates: dict = {"updated_at": utcnow()}
    for k in ("preferred_language", "alerts_enabled", "voice_enabled", "consent_csv_upload", "consent_screenshot_ocr"):
        if k in payload:
            updates[k] = payload[k]
    db["user_preferences"].update_one({"user_id": user_id}, {"$set": updates})

    if "preferred_language" in payload:
        db["users"].update_one(
            {"id": user_id},
            {"$set": {"preferred_language": str(payload["preferred_language"]), "updated_at": utcnow()}},
        )
    return {"updated": True, "user_id": user_id}


@router.post("/simulate-incoming")
def simulate_incoming_transaction(
    payload: SimulateIncomingRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    """Inject a clearly labeled SYNTHETIC live event into the monitoring pipeline & evaluate risk."""
    if not db["users"].find_one({"id": user_id}):
        raise HTTPException(status_code=404, detail="User not found.")

    tid = f"GWT_LIVE_{uuid.uuid4().hex[:6].upper()}"
    ts = datetime(2026, 12, 20, 18, 15, 0, tzinfo=IST).astimezone(timezone.utc)
    txn = make_transaction_doc({
        "transaction_id": tid,
        "user_id": user_id,
        "amount": round(float(payload.amount), 2),
        "currency": "INR",
        "transaction_type": "P2P_TRANSFER",
        "transaction_direction": "DEBIT",
        "transaction_status": "SUCCESS",
        "merchant_category": "Other",
        "sender_id": f"SIM_{user_id}",
        "recipient_id": payload.recipient_id,
        "recipient_type": "UNKNOWN",
        "payment_channel": "UPI",
        "transaction_timestamp": ts,
        "reference_number": f"SIMUTRLIVE{uuid.uuid4().hex[:6].upper()}",
        "note": payload.note,
        "source_dataset": "paytm_saathi_synthetic",
        "source_record_id": tid,
        "source_type": "SYNTHETIC",
        "verification_level": "SIMULATED",
        "status_source": "SYNTHETIC",
        "data_quality": "VALID",
        "scenario_type": payload.scenario,
        "anomaly_label": 1,
        "source_fraud_label": 1,
    })
    db["transactions"].insert_one(txn)
    ra = assess_and_persist_risk(db, txn, commit=True)
    return {
        "simulated": True,
        "notice": "SYNTHETIC demonstration event — not a live bank transaction.",
        "transaction": serialize_transaction_safe(txn),
        "risk": {
            "risk_score": float(ra["risk_score"]),
            "risk_level": ra["risk_level"],
            "reasons": ra["risk_reasons"],
            "explanation": ra["explanation"],
            "recommended_action": ra["recommended_action"],
        },
    }


@router.get("/audit-logs")
def get_audit_logs(db: Database = Depends(get_db), user_id: str = Depends(get_demo_user_id)):
    logs = list(db["audit_logs"].find({"user_id": user_id}).sort([("id", DESCENDING)]).limit(30))
    return {
        "logs": [
            {
                "id": l["id"],
                "actor_type": l.get("actor_type", "USER"),
                "action": l["action"],
                "entity_type": l["entity_type"],
                "entity_id": l.get("entity_id"),
                "metadata": l.get("metadata_json"),
                "created_at": ensure_utc(l.get("created_at")),
            }
            for l in logs
        ]
    }


@router.post("/reset")
def reset_demo_state(db: Database = Depends(get_db)):
    """Reset demo worker WK0001 simulated live events, alerts, and grievances back to clean seeded state."""
    db["grievances"].delete_many({})
    db["grievance_evidence"].delete_many({})
    db["alerts"].delete_many({})
    db["risk_assessments"].delete_many({})
    db["transactions"].delete_many({"transaction_id": {"$regex": "^GWT_LIVE_"}})
    res = import_synthetic_dataset(db, worker_limit=15, assess_worker_id="WK0001")
    ravi_txns = list(
        db["transactions"]
        .find({"user_id": "WK0001"})
        .sort([("transaction_timestamp", ASCENDING), ("transaction_id", ASCENDING)])
    )
    for t in ravi_txns:
        assess_and_persist_risk(db, t, commit=False)
    return {"reset": True, "re_evaluated_ravi_txns": len(ravi_txns), "details": res}
