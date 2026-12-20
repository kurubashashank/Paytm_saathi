from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.core.security import mask_identifier
from app.db.database import next_sequence
from app.db.models import ensure_utc, make_grievance_doc, make_grievance_evidence_doc, utcnow
from app.services.policy_rag import retrieve_policy_for_category
from app.services.transaction_service import log_audit


def create_grievance_draft(
    db: Database,
    user_id: str,
    category: str,
    user_statement: str,
    transaction_id: str | None = None,
    evidence_notes: list[str] | None = None,
) -> dict[str, Any]:
    txn: dict[str, Any] | None = None
    if transaction_id:
        txn = db["transactions"].find_one({"transaction_id": transaction_id, "user_id": user_id})
        if txn is None:
            raise ValueError(f"Transaction '{transaction_id}' not found for this user.")

    user = db["users"].find_one({"id": user_id})
    user_name = user["display_name"] if user else user_id
    policy = retrieve_policy_for_category(category)
    case_id = f"GRV-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:6].upper()}"

    if txn:
        ts = ensure_utc(txn.get("transaction_timestamp"))
        ts_str = ts.isoformat() if ts else "Timestamp unavailable"
        txn_block = (
            f"Transaction ID: {txn['transaction_id']}\n"
            f"Amount: {txn.get('currency') or ''} {float(txn['amount']):,.2f}\n"
            f"Date/Time: {ts_str}\n"
            f"Status (recorded): {txn.get('transaction_status')}\n"
            f"Recipient: {mask_identifier(txn.get('recipient_id')) or 'Not available'}\n"
            f"Reference / UTR: {txn.get('reference_number') or 'Not available'}\n"
            f"Data Source / Verification: {txn.get('source_type')} / {txn.get('verification_level')}"
        )
    else:
        txn_block = "Transaction: Not linked (general payment issue)"

    draft = (
        f"Subject: {category.replace('_', ' ').title()} — Case Draft {case_id}\n\n"
        f"To: Official Customer Grievance Team (Submit via your official bank/PSP app)\n\n"
        f"Complainant: {user_name}\n"
        f"Case Reference (Paytm Saathi Demo Draft): {case_id}\n\n"
        f"--- Transaction Details ---\n"
        f"{txn_block}\n\n"
        f"--- User Statement ---\n"
        f"{user_statement.strip()}\n\n"
        f"--- Notice ---\n"
        f"This complaint draft was prepared by Paytm Saathi to help organize available evidence. "
        f"It has NOT been submitted externally to any bank, PSP, or NPCI system."
    )

    g = make_grievance_doc(
        case_id=case_id,
        user_id=user_id,
        transaction_id=txn["transaction_id"] if txn else None,
        category=category.upper().replace(" ", "_"),
        user_statement=user_statement.strip(),
        complaint_draft=draft,
        policy_guidance=f"{policy['guidance']} (Source: {policy['source']}, {policy['version']})",
        next_steps_json=policy["next_steps"],
        status="DRAFT",
        submitted_externally=False,
    )
    db["grievances"].insert_one(g)

    if txn:
        db["grievance_evidence"].insert_one(
            make_grievance_evidence_doc(
                id=next_sequence(db, "grievance_evidence"),
                case_id=case_id,
                evidence_type="TRANSACTION_RECORD",
                reference_id=txn["transaction_id"],
                description=f"Linked record: ₹{float(txn['amount']):,.2f} ({txn.get('transaction_status')}, {txn.get('source_dataset')})",
                verification_level=txn.get("verification_level", "SIMULATED"),
                metadata_json={"reference_number": txn.get("reference_number"), "risk_level": txn.get("risk_level")},
            )
        )

    for note in evidence_notes or []:
        if note.strip():
            db["grievance_evidence"].insert_one(
                make_grievance_evidence_doc(
                    id=next_sequence(db, "grievance_evidence"),
                    case_id=case_id,
                    evidence_type="USER_NOTE",
                    reference_id=None,
                    description=note.strip(),
                    verification_level="USER_PROVIDED",
                )
            )

    log_audit(db, user_id, "GRIEVANCE_DRAFT_CREATED", "grievance", case_id, {
        "transaction_id": g["transaction_id"],
        "category": g["category"],
        "submitted_externally": False,
    })
    return g


def list_grievances(db: Database, user_id: str) -> list[dict[str, Any]]:
    return list(db["grievances"].find({"user_id": user_id}).sort([("created_at", DESCENDING)]))


def update_grievance(
    db: Database,
    user_id: str,
    case_id: str,
    status: str | None,
    user_statement: str | None,
    note: str | None,
) -> dict[str, Any]:
    g = db["grievances"].find_one({"case_id": case_id, "user_id": user_id})
    if not g:
        raise ValueError(f"Grievance case '{case_id}' not found.")

    updates: dict[str, Any] = {"updated_at": utcnow()}
    if status:
        updates["status"] = status
        g["status"] = status
    if user_statement:
        old_stmt = g["user_statement"]
        new_stmt = user_statement.strip()
        updates["user_statement"] = new_stmt
        g["user_statement"] = new_stmt
        if old_stmt and old_stmt in g["complaint_draft"]:
            new_draft = g["complaint_draft"].replace(old_stmt, new_stmt)
            updates["complaint_draft"] = new_draft
            g["complaint_draft"] = new_draft

    db["grievances"].update_one({"case_id": case_id, "user_id": user_id}, {"$set": updates})

    if note and note.strip():
        db["grievance_evidence"].insert_one(
            make_grievance_evidence_doc(
                id=next_sequence(db, "grievance_evidence"),
                case_id=g["case_id"],
                evidence_type="USER_NOTE",
                description=note.strip(),
                verification_level="USER_PROVIDED",
            )
        )
    log_audit(db, user_id, "GRIEVANCE_UPDATED", "grievance", g["case_id"], {
        "status": g["status"],
        "statement_updated": bool(user_statement),
        "note_added": bool(note),
    })
    return g
