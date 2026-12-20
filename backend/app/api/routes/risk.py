from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.core.security import get_demo_user_id
from app.db.database import get_db
from app.schemas import RiskAnalyzeRequest
from app.services.risk_engine import RISK_DISCLAIMER
from app.services.transaction_service import assess_and_persist_risk

router = APIRouter(prefix="/risk", tags=["Risk Engine"])


@router.post("/analyze")
def analyze_risk(
    payload: RiskAnalyzeRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    if payload.transaction_id:
        txn = db["transactions"].find_one({"transaction_id": payload.transaction_id, "user_id": user_id})
        if not txn:
            raise HTTPException(status_code=404, detail="Transaction not found.")
        ra = assess_and_persist_risk(db, txn, commit=True)
        return {
            "transaction_id": ra["transaction_id"],
            "risk_score": float(ra["risk_score"]),
            "risk_level": ra["risk_level"],
            "anomaly_detected": ra["anomaly_detected"],
            "fraud_suspicion": ra["fraud_suspicion"],
            "is_confirmed_fraud": False,
            "risk_reasons": ra["risk_reasons"],
            "explanation": ra["explanation"],
            "recommended_action": ra["recommended_action"],
            "detection_method": ra["detection_method"],
            "model_version": ra["model_version"],
            "disclaimer": RISK_DISCLAIMER,
        }

    if payload.re_evaluate_all_for_user:
        txns = list(
            db["transactions"].find({"user_id": user_id}).sort([("transaction_timestamp", ASCENDING)])
        )
        for t in txns:
            assess_and_persist_risk(db, t, commit=False)
        return {"user_id": user_id, "evaluated_count": len(txns), "disclaimer": RISK_DISCLAIMER}

    raise HTTPException(status_code=400, detail="Provide transaction_id or set re_evaluate_all_for_user=true.")


@router.get("/transactions/{transaction_id}")
def get_transaction_risk(
    transaction_id: str,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    txn = db["transactions"].find_one({"transaction_id": transaction_id})
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    if txn.get("user_id") is not None and txn.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied.")
    ra = db["risk_assessments"].find_one(
        {"transaction_id": transaction_id},
        sort=[("created_at", DESCENDING)],
    )
    if not ra:
        ra = assess_and_persist_risk(db, txn, commit=True)
    return {
        "transaction_id": ra["transaction_id"],
        "risk_score": float(ra["risk_score"]),
        "risk_level": ra["risk_level"],
        "anomaly_detected": ra["anomaly_detected"],
        "fraud_suspicion": ra["fraud_suspicion"],
        "is_confirmed_fraud": False,
        "risk_reasons": ra["risk_reasons"],
        "explanation": ra["explanation"],
        "recommended_action": ra["recommended_action"],
        "features": ra.get("features_json"),
        "detection_method": ra.get("detection_method", "RULE_BASED"),
        "model_version": ra.get("model_version", "rules-v1.0"),
        "disclaimer": RISK_DISCLAIMER,
    }
