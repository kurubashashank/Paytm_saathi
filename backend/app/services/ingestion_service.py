from __future__ import annotations

import csv
import hashlib
import io
import uuid
from pathlib import Path
from typing import Any

import pandas as pd
from PIL import Image
from pymongo.database import Database

from app.core.config import get_settings
from app.core.security import sanitize_filename
from app.db.database import next_sequence
from app.db.models import (
    ensure_utc,
    make_transaction_doc,
    make_transaction_source_doc,
    make_user_doc,
    make_user_preference_doc,
    make_worker_profile_doc,
)
from app.services.normalization_service import (
    normalize_paysim_row,
    normalize_synthetic_row,
    normalize_upi_2024_row,
    normalize_user_csv_row,
)
from app.services.transaction_service import assess_and_persist_risk, log_audit


def _upsert_transaction(db: Database, rec: dict[str, Any], import_id: int | None) -> tuple[dict[str, Any], bool]:
    existing = db["transactions"].find_one(
        {"source_dataset": rec["source_dataset"], "source_record_id": rec["source_record_id"]}
    )
    if existing:
        return existing, False
    rec_copy = dict(rec)
    rec_copy["source_import_id"] = import_id
    doc = make_transaction_doc(rec_copy)
    db["transactions"].insert_one(doc)
    return doc, True


def import_synthetic_dataset(db: Database, worker_limit: int = 25, assess_worker_id: str = "WK0001") -> dict[str, Any]:
    """Import synthetic gig-worker profiles & transactions (idempotent)."""
    settings = get_settings()
    synth_dir = Path(settings.synthetic_dir)
    p_path = synth_dir / "gig_worker_profiles.csv"
    t_path = synth_dir / "gig_worker_transactions.csv"

    if not p_path.exists() or not t_path.exists():
        raise FileNotFoundError("Synthetic dataset files not found. Run scripts/generate_synthetic_dataset.py first.")

    p_df = pd.read_csv(p_path)
    selected_workers = list(p_df.head(worker_limit)["worker_id"])
    selected_set = set(selected_workers)

    # Create users, profiles, preferences
    for _, row in p_df.loc[p_df["worker_id"].isin(selected_set)].iterrows():
        wid = str(row["worker_id"])
        if not db["users"].find_one({"id": wid}):
            db["users"].insert_one(
                make_user_doc(
                    id=wid,
                    display_name=str(row["display_name"]),
                    preferred_language=str(row["preferred_language"]),
                    account_status="ACTIVE",
                    is_demo=True,
                )
            )
        if not db["worker_profiles"].find_one({"worker_id": wid}):
            db["worker_profiles"].insert_one(
                make_worker_profile_doc(
                    worker_id=wid,
                    worker_category=str(row["worker_category"]),
                    city=str(row["city"]),
                    state=str(row["state"]),
                    typical_daily_income=float(row["typical_daily_income"]),
                    average_transaction_amount=float(row["average_transaction_amount"]),
                    average_daily_transaction_count=float(row["average_daily_transaction_count"]),
                    active_hours=str(row["active_hours"]),
                    usual_payment_channels=str(row["usual_payment_channels"]),
                    account_age_days=int(row["account_age_days"]),
                    primary_bank=str(row["primary_bank"]),
                    data_provenance="SYNTHETIC",
                )
            )
        if not db["user_preferences"].find_one({"user_id": wid}):
            db["user_preferences"].insert_one(
                make_user_preference_doc(user_id=wid, preferred_language=str(row["preferred_language"]))
            )

    src_id = next_sequence(db, "transaction_sources")
    src = make_transaction_source_doc(
        id=src_id,
        user_id=None,
        source_dataset="paytm_saathi_synthetic",
        source_type="SYNTHETIC",
        filename_safe=t_path.name,
        verification_level="SIMULATED",
        status="IN_PROGRESS",
    )
    db["transaction_sources"].insert_one(src)

    accepted = 0
    skipped = 0
    rejected = 0
    to_assess: list[dict[str, Any]] = []

    for chunk in pd.read_csv(t_path, chunksize=5000):
        sub = chunk.loc[chunk["worker_id"].isin(selected_set)]
        for row in sub.to_dict(orient="records"):
            norm = normalize_synthetic_row(row)
            if not norm:
                rejected += 1
                continue
            txn, created = _upsert_transaction(db, norm, src_id)
            if created:
                accepted += 1
                if txn.get("user_id") == assess_worker_id:
                    to_assess.append(txn)
            else:
                skipped += 1

    # Chronologically evaluate risk for demo worker (strictly leak-free!)
    to_assess.sort(key=lambda x: (ensure_utc(x.get("transaction_timestamp")) or 0, x["transaction_id"]))
    for txn in to_assess:
        assess_and_persist_risk(db, txn, commit=False)

    db["transaction_sources"].update_one(
        {"id": src_id},
        {
            "$set": {
                "total_rows": accepted + skipped + rejected,
                "accepted_rows": accepted,
                "rejected_rows": rejected,
                "status": "COMPLETED",
            }
        },
    )
    log_audit(db, assess_worker_id, "DATASET_IMPORTED", "transaction_source", str(src_id), {
        "dataset": "paytm_saathi_synthetic", "accepted": accepted, "skipped_existing": skipped, "workers": len(selected_workers),
    }, actor_type="SYSTEM")

    return {
        "import_id": src_id,
        "dataset": "paytm_saathi_synthetic",
        "accepted": accepted,
        "skipped_existing": skipped,
        "rejected": rejected,
        "risk_assessed_for_demo_worker": len(to_assess),
    }


def import_upi_2024_sample(db: Database, limit: int = 500) -> dict[str, Any]:
    """Import a bounded sample from upi_transactions_2024.csv preserving provenance."""
    settings = get_settings()
    path = Path(settings.upi_2024_csv_path)
    if not path.exists():
        raise FileNotFoundError(f"UPI 2024 dataset not found at {path}")

    src_id = next_sequence(db, "transaction_sources")
    src = make_transaction_source_doc(
        id=src_id,
        source_dataset="upi_2024_synthetic",
        source_type="SYNTHETIC",
        filename_safe=path.name,
        verification_level="SIMULATED",
        status="IN_PROGRESS",
    )
    db["transaction_sources"].insert_one(src)

    df = pd.read_csv(path, nrows=limit)
    accepted = 0
    skipped = 0
    rejected = 0
    for row in df.to_dict(orient="records"):
        norm = normalize_upi_2024_row(row)
        if not norm:
            rejected += 1
            continue
        _, created = _upsert_transaction(db, norm, src_id)
        if created:
            accepted += 1
        else:
            skipped += 1

    db["transaction_sources"].update_one(
        {"id": src_id},
        {
            "$set": {
                "total_rows": accepted + skipped + rejected,
                "accepted_rows": accepted,
                "rejected_rows": rejected,
                "status": "COMPLETED",
            }
        },
    )
    return {"import_id": src_id, "dataset": "upi_2024_synthetic", "accepted": accepted, "skipped_existing": skipped, "rejected": rejected}


def import_paysim_sample(db: Database, limit: int = 500) -> dict[str, Any]:
    """Chunk-read a bounded sample from the 470 MB PaySim CSV without loading the full file."""
    settings = get_settings()
    path = Path(settings.paysim_csv_path)
    if not path.exists():
        raise FileNotFoundError(f"PaySim dataset not found at {path}")

    src_id = next_sequence(db, "transaction_sources")
    src = make_transaction_source_doc(
        id=src_id,
        source_dataset="paysim_simulated",
        source_type="SYNTHETIC",
        filename_safe=path.name,
        verification_level="SIMULATED",
        status="IN_PROGRESS",
    )
    db["transaction_sources"].insert_one(src)

    accepted = 0
    skipped = 0
    rejected = 0
    row_idx = 0
    for chunk in pd.read_csv(path, chunksize=min(limit, 5000)):
        for row in chunk.to_dict(orient="records"):
            row_idx += 1
            norm = normalize_paysim_row(row, row_idx)
            if not norm:
                rejected += 1
                continue
            _, created = _upsert_transaction(db, norm, src_id)
            if created:
                accepted += 1
            else:
                skipped += 1
            if row_idx >= limit:
                break
        if row_idx >= limit:
            break

    db["transaction_sources"].update_one(
        {"id": src_id},
        {
            "$set": {
                "total_rows": accepted + skipped + rejected,
                "accepted_rows": accepted,
                "rejected_rows": rejected,
                "status": "COMPLETED",
            }
        },
    )
    return {"import_id": src_id, "dataset": "paysim_simulated", "accepted": accepted, "skipped_existing": skipped, "rejected": rejected}


def ingest_user_csv(db: Database, user_id: str, filename: str, raw_bytes: bytes) -> dict[str, Any]:
    safe_name = sanitize_filename(filename)
    checksum = hashlib.sha256(raw_bytes).hexdigest()
    import_tag = uuid.uuid4().hex[:8].upper()

    if not raw_bytes:
        raise ValueError("Uploaded CSV file is empty.")

    try:
        text = raw_bytes.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise ValueError("Unsupported file encoding. Please upload a UTF-8 CSV file.")

    reader = csv.DictReader(io.StringIO(text))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row.")

    src_id = next_sequence(db, "transaction_sources")
    src = make_transaction_source_doc(
        id=src_id,
        user_id=user_id,
        source_dataset="user_csv_upload",
        source_type="CSV_UPLOAD",
        filename_safe=safe_name,
        checksum_sha256=checksum,
        verification_level="USER_PROVIDED",
        status="IN_PROGRESS",
    )
    db["transaction_sources"].insert_one(src)

    accepted = 0
    rejected = 0
    errors: list[str] = []
    created_txns: list[dict[str, Any]] = []

    for i, row in enumerate(reader, start=1):
        norm, err = normalize_user_csv_row(row, user_id, i, import_tag)
        if err or norm is None:
            rejected += 1
            if len(errors) < 25:
                errors.append(err or f"Row {i}: invalid row")
            continue
        txn, created = _upsert_transaction(db, norm, src_id)
        if created:
            accepted += 1
            created_txns.append(txn)

    for txn in created_txns:
        assess_and_persist_risk(db, txn, commit=False)

    db["transaction_sources"].update_one(
        {"id": src_id},
        {
            "$set": {
                "total_rows": accepted + rejected,
                "accepted_rows": accepted,
                "rejected_rows": rejected,
                "error_summary_json": errors,
                "status": "COMPLETED",
            }
        },
    )
    log_audit(db, user_id, "CSV_UPLOADED", "transaction_source", str(src_id), {
        "filename": safe_name, "accepted": accepted, "rejected": rejected,
    })

    return {
        "import_id": src_id,
        "filename": safe_name,
        "checksum_sha256": checksum,
        "accepted_rows": accepted,
        "rejected_rows": rejected,
        "errors": errors,
        "verification_level": "USER_PROVIDED",
        "source_type": "CSV_UPLOAD",
    }


def process_screenshot_upload(filename: str, raw_bytes: bytes) -> dict[str, Any]:
    """
    Validate payment screenshot image and run OCR ONLY if Tesseract/pytesseract is installed.
    Never fabricates extracted payment amounts or marks a screenshot as proof of settlement.
    """
    safe_name = sanitize_filename(filename)
    checksum = hashlib.sha256(raw_bytes).hexdigest()

    try:
        img = Image.open(io.BytesIO(raw_bytes))
        width, height = img.size
        fmt = img.format
    except Exception as exc:
        raise ValueError(f"Invalid image file: {exc}")

    ocr_text = ""
    ocr_status = "UNAVAILABLE_FALLBACK"
    message = (
        "Image validated safely. Local OCR engine (Tesseract/pytesseract) is not installed in this environment, "
        "so text was NOT extracted. Please enter the visible amount, date, and reference manually as user-provided evidence."
    )

    try:
        import pytesseract  # type: ignore
        ocr_text = pytesseract.image_to_string(img).strip()
        ocr_status = "OCR_EXTRACTED"
        message = (
            "OCR extraction completed. Please review and verify every field — "
            "a screenshot can be altered and is NEVER independent proof of bank settlement."
        )
    except Exception:
        pass

    return {
        "filename": safe_name,
        "format": fmt,
        "dimensions": f"{width}x{height}",
        "checksum_sha256": checksum,
        "ocr_status": ocr_status,
        "extracted_text": ocr_text or None,
        "source_type": "SCREENSHOT_OCR",
        "verification_level": "USER_PROVIDED",
        "status_source": "OCR",
        "proof_of_settlement": False,
        "message": message,
    }
