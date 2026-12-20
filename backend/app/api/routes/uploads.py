from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from pymongo.database import Database

from app.core.config import get_settings
from app.core.security import get_demo_user_id, validate_upload_extension
from app.db.database import get_db
from app.services.ingestion_service import ingest_user_csv, process_screenshot_upload

router = APIRouter(prefix="/uploads", tags=["Uploads"])


@router.post("/statement")
async def upload_statement(
    file: UploadFile = File(...),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    ext = validate_upload_extension(file.filename or "", {".csv", ".txt"})
    settings = get_settings()
    raw = await file.read()
    if len(raw) > settings.upload_max_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.upload_max_mb} MB limit.")
    try:
        if ext == ".csv":
            return ingest_user_csv(db, user_id, file.filename or "statement.csv", raw)
        return {
            "filename": file.filename,
            "status": "TEXT_RECEIVED_MANUAL_MAPPING_REQUIRED",
            "verification_level": "USER_PROVIDED",
            "message": "Plain text statements require column mapping. Upload a UTF-8 CSV for automatic normalization.",
        }
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@router.post("/screenshot")
async def upload_screenshot(
    file: UploadFile = File(...),
    _user_id: str = Depends(get_demo_user_id),
):
    validate_upload_extension(file.filename or "", {".png", ".jpg", ".jpeg", ".webp"})
    settings = get_settings()
    raw = await file.read()
    if len(raw) > settings.upload_max_mb * 1024 * 1024:
        raise HTTPException(status_code=413, detail=f"File exceeds {settings.upload_max_mb} MB limit.")
    try:
        return process_screenshot_upload(file.filename or "screenshot.png", raw)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))
