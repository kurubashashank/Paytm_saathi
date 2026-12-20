from __future__ import annotations

from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import DESCENDING
from pymongo.database import Database

from app.core.security import get_demo_user_id
from app.db.database import get_db
from app.db.models import ensure_utc, utcnow
from app.schemas import AlertAcknowledgeRequest, AlertOut, TransactionOut
from app.services.transaction_service import log_audit, serialize_transaction_safe

router = APIRouter(prefix="/alerts", tags=["Alerts"])


def _serialize_alert(db: Database, a: dict) -> AlertOut:
    txn = db["transactions"].find_one({"transaction_id": a["transaction_id"]})
    return AlertOut(
        alert_id=a["alert_id"],
        transaction_id=a["transaction_id"],
        user_id=a["user_id"],
        risk_score=float(a["risk_score"]),
        risk_level=a["risk_level"],
        title=a["title"],
        summary=a["summary"],
        reasons_json=a.get("reasons_json") or [],
        recommended_action=a["recommended_action"],
        status=a["status"],
        user_note=a.get("user_note"),
        model_version=a.get("model_version", "rules-v1.0"),
        acknowledged_at=ensure_utc(a.get("acknowledged_at")),
        created_at=ensure_utc(a.get("created_at")),
        transaction=TransactionOut(**serialize_transaction_safe(txn)) if txn else None,
    )


@router.get("", response_model=list[AlertOut])
def list_alerts(
    status: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    query: dict = {"user_id": user_id}
    if status:
        query["status"] = status.upper()
    if risk_level:
        query["risk_level"] = risk_level.upper()
    rows = list(db["alerts"].find(query).sort([("risk_score", DESCENDING), ("created_at", DESCENDING)]))
    return [_serialize_alert(db, a) for a in rows]


@router.get("/{alert_id}", response_model=AlertOut)
def get_alert_detail(
    alert_id: str,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    a = db["alerts"].find_one({"alert_id": alert_id, "user_id": user_id})
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found.")
    return _serialize_alert(db, a)


@router.post("/{alert_id}/acknowledge", response_model=AlertOut)
def acknowledge_alert(
    alert_id: str,
    payload: AlertAcknowledgeRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    a = db["alerts"].find_one({"alert_id": alert_id, "user_id": user_id})
    if not a:
        raise HTTPException(status_code=404, detail="Alert not found.")

    now = utcnow()
    updates: dict = {"status": payload.status, "updated_at": now}
    a["status"] = payload.status
    if payload.user_note is not None:
        updates["user_note"] = payload.user_note
        a["user_note"] = payload.user_note
    if payload.status in {"ACKNOWLEDGED", "DISMISSED", "ESCALATED"}:
        updates["acknowledged_at"] = now
        a["acknowledged_at"] = now

    db["alerts"].update_one({"alert_id": alert_id, "user_id": user_id}, {"$set": updates})
    log_audit(db, user_id, "ALERT_REVIEWED", "alert", a["alert_id"], {"status": a["status"]})
    return _serialize_alert(db, a)
