from __future__ import annotations

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from pymongo.database import Database

from app.core.config import get_settings
from app.core.security import get_demo_user_id, validate_upload_extension
from app.db.database import get_db
from app.schemas import ImportDatasetRequest, TransactionListResponse, TransactionOut
from app.services.analytics_service import get_daily_analytics
from app.services.ingestion_service import (
    import_paysim_sample,
    import_synthetic_dataset,
    import_upi_2024_sample,
    ingest_user_csv,
)
from app.services.transaction_service import list_transactions, serialize_transaction_safe

router = APIRouter(prefix="/transactions", tags=["Transactions"])
IST = timezone(timedelta(hours=5, minutes=30))


@router.get("", response_model=TransactionListResponse)
def get_transactions(
    direction: str | None = Query(default=None),
    status: str | None = Query(default=None),
    tx_type: str | None = Query(default=None),
    risk_level: str | None = Query(default=None),
    source_dataset: str | None = Query(default=None),
    search: str | None = Query(default=None),
    start_date: str | None = Query(default=None),
    end_date: str | None = Query(default=None),
    include_global_samples: bool = Query(default=False),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=25, ge=1, le=200),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    s_dt = datetime.fromisoformat(start_date).replace(tzinfo=IST) if start_date else None
    e_dt = (datetime.fromisoformat(end_date).replace(tzinfo=IST) + timedelta(days=1)) if end_date else None
    uid_filter = None if include_global_samples else user_id
    rows, total = list_transactions(
        db,
        user_id=uid_filter,
        start_dt=s_dt,
        end_dt=e_dt,
        direction=direction,
        status=status,
        tx_type=tx_type,
        risk_level=risk_level,
        source_dataset=source_dataset,
        search=search,
        page=page,
        page_size=page_size,
    )
    return TransactionListResponse(
        items=[TransactionOut(**serialize_transaction_safe(r)) for r in rows],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.get("/summary")
def get_transaction_summary(
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    daily = get_daily_analytics(db, user_id)
    pipeline = [{"$group": {"_id": "$source_dataset", "count": {"$sum": 1}}}]
    source_counts = {doc["_id"]: doc["count"] for doc in db["transactions"].aggregate(pipeline)}
    return {**daily, "global_dataset_counts": source_counts}


@router.get("/{transaction_id}", response_model=TransactionOut)
def get_transaction_detail(
    transaction_id: str,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    txn = db["transactions"].find_one({"transaction_id": transaction_id})
    if not txn:
        raise HTTPException(status_code=404, detail="Transaction not found.")
    if txn.get("user_id") is not None and txn.get("user_id") != user_id:
        raise HTTPException(status_code=403, detail="Access denied to another user's transaction.")
    return TransactionOut(**serialize_transaction_safe(txn))


@router.post("/upload")
async def upload_transactions_csv(
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    validate_upload_extension(file.filename or "", {".csv"})
    settings = get_settings()
    raw = await file.read()
    if len(raw) > settings.upload_max_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.upload_max_mb} MB limit.")
    try:
        return ingest_user_csv(db, user_id, file.filename or "upload.csv", raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/import")
def import_local_dataset(
    payload: ImportDatasetRequest,
    db: Database = Depends(get_db),
):
    try:
        if payload.dataset == "synthetic":
            return import_synthetic_dataset(db, worker_limit=min(payload.limit, 1000))
        if payload.dataset == "upi_2024":
            return import_upi_2024_sample(db, limit=payload.limit)
        return import_paysim_sample(db, limit=payload.limit)
    except FileNotFoundError as exc:
        raise HTTPException(status_code=404, detail=str(exc))
