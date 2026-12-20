"""
Canonical Transaction Normalization Service.

Maps records from:
  1. PaySim (`paysim_simulated`)
  2. UPI Transactions 2024 (`upi_2024_synthetic`)
  3. Paytm Saathi Synthetic (`paytm_saathi_synthetic`)
  4. User-uploaded CSV / statements (`user_csv_upload` / `statement_upload`)
into the unified Paytm Saathi canonical transaction dictionary.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation
from typing import Any

IST = timezone(timedelta(hours=5, minutes=30))


def _safe_decimal(value: Any) -> Decimal | None:
    if value is None or str(value).strip() == "":
        return None
    cleaned = str(value).replace(",", "").replace("₹", "").replace("INR", "").strip()
    try:
        d = Decimal(cleaned).quantize(Decimal("0.01"))
        if d <= 0:
            return None
        return d
    except (InvalidOperation, ValueError):
        return None


def _safe_timestamp(value: Any) -> datetime | None:
    if value is None or str(value).strip() == "":
        return None
    s = str(value).strip()
    try:
        dt = datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=IST)
        return dt.astimezone(timezone.utc)
    except ValueError:
        for fmt in ("%Y-%m-%d %H:%M:%S", "%d-%m-%Y %H:%M:%S", "%Y-%m-%d", "%d/%m/%Y"):
            try:
                return datetime.strptime(s, fmt).replace(tzinfo=IST).astimezone(timezone.utc)
            except ValueError:
                continue
        return None


def normalize_synthetic_row(row: dict[str, Any]) -> dict[str, Any] | None:
    amt = _safe_decimal(row.get("amount"))
    ts = _safe_timestamp(row.get("transaction_timestamp"))
    tid = str(row.get("transaction_id", "")).strip()
    wid = str(row.get("worker_id", "")).strip()
    if not tid or not wid or amt is None or ts is None:
        return None

    return {
        "transaction_id": tid,
        "user_id": wid,
        "amount": amt,
        "currency": str(row.get("currency") or "INR").upper()[:3],
        "transaction_type": str(row.get("transaction_type") or "OTHER").upper(),
        "transaction_direction": str(row.get("transaction_direction") or "DEBIT").upper(),
        "transaction_status": str(row.get("transaction_status") or "UNKNOWN").upper(),
        "merchant_category": str(row.get("merchant_category") or "Other"),
        "sender_id": str(row.get("sender_id") or "") or None,
        "recipient_id": str(row.get("recipient_id") or "") or None,
        "recipient_type": str(row.get("recipient_type") or "UNKNOWN").upper(),
        "payment_channel": str(row.get("payment_channel") or "UPI").upper(),
        "transaction_timestamp": ts,
        "reference_number": str(row.get("reference_number") or "") or None,
        "note": str(row.get("note") or "")[:300] or None,
        "source_dataset": "paytm_saathi_synthetic",
        "source_record_id": tid,
        "source_type": "SYNTHETIC",
        "verification_level": "SIMULATED",
        "status_source": "SYNTHETIC",
        "data_quality": "VALID",
        "source_fraud_label": int(row.get("fraud_suspicion_label", 0)),
        "scenario_type": str(row.get("scenario_type") or ""),
        "anomaly_label": int(row.get("anomaly_label", 0)),
        "source_metadata_json": {
            "scenario_type": row.get("scenario_type"),
            "anomaly_label": int(row.get("anomaly_label", 0)),
            "fraud_suspicion_label": int(row.get("fraud_suspicion_label", 0)),
            "expected_action": row.get("expected_action"),
        },
    }


def normalize_upi_2024_row(row: dict[str, Any]) -> dict[str, Any] | None:
    amt = _safe_decimal(row.get("amount (INR)"))
    ts = _safe_timestamp(row.get("timestamp"))
    raw_id = str(row.get("transaction id", "")).strip()
    if not raw_id or amt is None or ts is None:
        return None

    tx_type_raw = str(row.get("transaction type") or "OTHER").strip().upper().replace(" ", "_")
    rec_type_map = {"P2M": "MERCHANT", "P2P": "PERSON", "BILL_PAYMENT": "BILLER", "RECHARGE": "BILLER"}
    status = str(row.get("transaction_status") or "UNKNOWN").strip().upper()
    return {
        "transaction_id": f"UPI24_{raw_id}",
        "user_id": None,
        "amount": amt,
        "currency": "INR",
        "transaction_type": tx_type_raw,
        "transaction_direction": None,  # Not explicitly supplied for credits vs debits
        "transaction_status": status if status in {"SUCCESS", "FAILED", "PENDING", "REVERSED"} else "UNKNOWN",
        "merchant_category": str(row.get("merchant_category") or "Other"),
        "sender_id": None,
        "recipient_id": None,
        "recipient_type": rec_type_map.get(tx_type_raw, "UNKNOWN"),
        "payment_channel": "UPI",
        "transaction_timestamp": ts,
        "reference_number": None,  # Sequential synthetic TXN ID is not a real RRN/UTR
        "note": f"UPI 2024 synthetic sample ({row.get('sender_state', '')}, {row.get('sender_bank', '')}→{row.get('receiver_bank', '')})"[:300],
        "source_dataset": "upi_2024_synthetic",
        "source_record_id": raw_id,
        "source_type": "SYNTHETIC",
        "verification_level": "SIMULATED",
        "status_source": "SYNTHETIC",
        "data_quality": "PARTIAL",  # No user_id/direction
        "source_fraud_label": int(row.get("fraud_flag", 0)),
        "scenario_type": None,
        "anomaly_label": None,
        "source_metadata_json": {
            "merchant_category": row.get("merchant_category"),
            "sender_state": row.get("sender_state"),
            "sender_bank": row.get("sender_bank"),
            "receiver_bank": row.get("receiver_bank"),
            "device_type": row.get("device_type"),
            "network_type": row.get("network_type"),
            "fraud_flag": int(row.get("fraud_flag", 0)),
            "label_reliability": "independent_random_noise",
        },
    }


def normalize_paysim_row(row: dict[str, Any], row_index: int) -> dict[str, Any] | None:
    amt = _safe_decimal(row.get("amount"))
    if amt is None:
        return None
    tx_type = str(row.get("type") or "OTHER").strip().upper()
    direction = "CREDIT" if tx_type == "CASH_IN" else "DEBIT"
    dest = str(row.get("nameDest") or "")
    rec_type = "MERCHANT" if dest.startswith("M") else "CUSTOMER"
    channel = "CASH_AGENT" if tx_type in {"CASH_IN", "CASH_OUT"} else None
    return {
        "transaction_id": f"PS_{row_index:07d}",
        "user_id": None,  # Do not pollute demo user table with 6M single-txn simulator IDs
        "amount": amt,
        "currency": None,  # PaySim does not specify INR
        "transaction_type": tx_type,
        "transaction_direction": direction,
        "transaction_status": "UNKNOWN",
        "merchant_category": "Merchant" if rec_type == "MERCHANT" else "Mobile Money",
        "sender_id": str(row.get("nameOrig") or "") or None,
        "recipient_id": dest or None,
        "recipient_type": rec_type,
        "payment_channel": channel,
        "transaction_timestamp": None,  # step preserved in metadata; no fake calendar date
        "reference_number": None,
        "note": f"PaySim simulated mobile-money log (step={row.get('step')})"[:300],
        "source_dataset": "paysim_simulated",
        "source_record_id": str(row_index),
        "source_type": "SYNTHETIC",
        "verification_level": "SIMULATED",
        "status_source": "UNSPECIFIED",
        "data_quality": "PARTIAL",
        "source_fraud_label": int(row.get("isFraud", 0)),
        "scenario_type": None,
        "anomaly_label": None,
        "source_metadata_json": {
            "step": int(row.get("step", 0)),
            "oldbalanceOrg": float(row.get("oldbalanceOrg", 0)),
            "newbalanceOrig": float(row.get("newbalanceOrig", 0)),
            "oldbalanceDest": float(row.get("oldbalanceDest", 0)),
            "newbalanceDest": float(row.get("newbalanceDest", 0)),
            "isFraud": int(row.get("isFraud", 0)),
            "isFlaggedFraud": int(row.get("isFlaggedFraud", 0)),
            "warning": "PaySim balances exhibit severe simulator leakage; not Indian UPI.",
        },
    }


def normalize_user_csv_row(row: dict[str, Any], user_id: str, row_index: int, import_tag: str) -> tuple[dict[str, Any] | None, str | None]:
    """Flexible user CSV mapping with explicit validation error messages."""
    lower = {str(k).strip().lower(): v for k, v in row.items()}
    amt_raw = lower.get("amount") or lower.get("amount (inr)") or lower.get("amt") or lower.get("debit") or lower.get("credit")
    amt = _safe_decimal(amt_raw)
    if amt is None:
        return None, f"Row {row_index}: invalid or missing positive amount '{amt_raw}'."

    ts_raw = lower.get("transaction_timestamp") or lower.get("timestamp") or lower.get("date") or lower.get("datetime")
    ts = _safe_timestamp(ts_raw)
    if ts is None:
        return None, f"Row {row_index}: invalid or missing timestamp '{ts_raw}'."

    dir_raw = str(lower.get("transaction_direction") or lower.get("direction") or lower.get("dr_cr") or "").strip().upper()
    if dir_raw in {"CR", "CREDIT", "IN", "RECEIVED"}:
        direction = "CREDIT"
    elif dir_raw in {"DR", "DEBIT", "OUT", "PAID", "SENT"}:
        direction = "DEBIT"
    elif lower.get("credit") and not lower.get("debit"):
        direction = "CREDIT"
    else:
        direction = "DEBIT"

    status_raw = str(lower.get("transaction_status") or lower.get("status") or "UNKNOWN").strip().upper()
    status = status_raw if status_raw in {"SUCCESS", "PENDING", "FAILED", "REVERSED"} else "UNKNOWN"
    ext_id = str(lower.get("transaction_id") or lower.get("reference_number") or lower.get("utr") or f"R{row_index}").strip()
    tid = f"CSV_{import_tag}_{row_index}"

    return {
        "transaction_id": tid,
        "user_id": user_id,
        "amount": amt,
        "currency": str(lower.get("currency") or "INR").upper()[:3],
        "transaction_type": str(lower.get("transaction_type") or lower.get("type") or "UPLOADED_PAYMENT").upper()[:40],
        "transaction_direction": direction,
        "transaction_status": status,
        "merchant_category": str(lower.get("merchant_category") or lower.get("category") or "Other")[:64],
        "sender_id": str(lower.get("sender_id") or lower.get("sender") or "")[:128] or None,
        "recipient_id": str(lower.get("recipient_id") or lower.get("recipient") or lower.get("payee") or "")[:128] or None,
        "recipient_type": str(lower.get("recipient_type") or "UNKNOWN").upper()[:24],
        "payment_channel": str(lower.get("payment_channel") or lower.get("channel") or "UPI").upper()[:32],
        "transaction_timestamp": ts,
        "reference_number": str(lower.get("reference_number") or lower.get("utr") or lower.get("rrn") or "")[:64] or None,
        "note": str(lower.get("note") or lower.get("description") or lower.get("narration") or "User CSV upload")[:300],
        "source_dataset": "user_csv_upload",
        "source_record_id": f"{import_tag}:{ext_id}:{row_index}",
        "source_type": "CSV_UPLOAD",
        "verification_level": "USER_PROVIDED",
        "status_source": "USER_FILE",
        "data_quality": "VALID" if status != "UNKNOWN" else "PARTIAL",
        "source_fraud_label": None,
        "scenario_type": None,
        "anomaly_label": None,
        "source_metadata_json": {k: str(v)[:200] for k, v in lower.items() if v is not None},
    }, None
