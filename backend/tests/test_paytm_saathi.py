from __future__ import annotations

import asyncio
import io
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi import HTTPException
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.api.routes import alerts as alerts_route  # noqa: E402
from app.api.routes import analytics as analytics_route  # noqa: E402
from app.api.routes import assistant as assistant_route  # noqa: E402
from app.api.routes import demo as demo_route  # noqa: E402
from app.api.routes import grievances as grievances_route  # noqa: E402
from app.api.routes import language as language_route  # noqa: E402
from app.api.routes import transactions as txn_route  # noqa: E402
from app.db.database import get_database, init_db  # noqa: E402
from app.main import health  # noqa: E402
from app.schemas import (  # noqa: E402
    AlertAcknowledgeRequest,
    AssistantQueryRequest,
    GrievanceCreateRequest,
    GrievanceUpdateRequest,
    SpeakRequest,
)
from app.services.feature_engineering import compute_transaction_features  # noqa: E402
from app.services.ingestion_service import import_synthetic_dataset, ingest_user_csv, process_screenshot_upload  # noqa: E402
from app.services.normalization_service import (  # noqa: E402
    normalize_paysim_row,
    normalize_upi_2024_row,
    normalize_user_csv_row,
)
from app.services.risk_engine import evaluate_transaction_risk  # noqa: E402

IST = timezone(timedelta(hours=5, minutes=30))


@pytest.fixture()
def db():
    database = get_database()
    init_db(database)
    if database["users"].count_documents({}) == 0:
        import_synthetic_dataset(database, worker_limit=15, assess_worker_id="WK0001")
    yield database


# ---------------------------------------------------------------------------
# 1. Normalization & Data Pipeline Tests
# ---------------------------------------------------------------------------
def test_normalize_paysim_preserves_provenance():
    row = {
        "step": 1, "type": "CASH_OUT", "amount": 181.0, "nameOrig": "C111",
        "oldbalanceOrg": 181.0, "newbalanceOrig": 0.0, "nameDest": "C222",
        "oldbalanceDest": 0.0, "newbalanceDest": 0.0, "isFraud": 1, "isFlaggedFraud": 0,
    }
    out = normalize_paysim_row(row, 42)
    assert out is not None
    assert out["transaction_id"] == "PS_0000042"
    assert out["currency"] is None
    assert out["transaction_timestamp"] is None
    assert out["transaction_direction"] == "DEBIT"
    assert out["verification_level"] == "SIMULATED"
    assert out["source_dataset"] == "paysim_simulated"


def test_normalize_upi_2024_handles_spaced_columns():
    row = {
        "transaction id": "TXN0000000001", "timestamp": "2024-10-08 15:17:28",
        "transaction type": "P2M", "merchant_category": "Grocery", "amount (INR)": 868,
        "transaction_status": "SUCCESS", "sender_state": "Delhi", "sender_bank": "Axis",
        "receiver_bank": "SBI", "device_type": "Android", "network_type": "4G", "fraud_flag": 0,
    }
    out = normalize_upi_2024_row(row)
    assert out is not None
    assert out["transaction_id"] == "UPI24_TXN0000000001"
    assert out["amount"] == Decimal("868.00")
    assert out["currency"] == "INR"
    assert out["reference_number"] is None
    assert out["transaction_direction"] is None


def test_normalize_user_csv_rejects_invalid_amount_and_timestamp():
    _, err_amt = normalize_user_csv_row({"amount": "-50", "timestamp": "2026-12-20 10:00:00"}, "WK0001", 1, "T1")
    assert err_amt is not None
    _, err_ts = normalize_user_csv_row({"amount": "100", "timestamp": "not-a-date"}, "WK0001", 2, "T1")
    assert err_ts is not None
    ok, err_ok = normalize_user_csv_row({"amount": "250.50", "timestamp": "2026-12-20 10:00:00", "direction": "CREDIT", "status": "SUCCESS"}, "WK0001", 3, "T1")
    assert err_ok is None and ok is not None and ok["verification_level"] == "USER_PROVIDED"


# ---------------------------------------------------------------------------
# 2. Leak-Free Feature Engineering & Risk Engine Tests
# ---------------------------------------------------------------------------
def test_risk_engine_credit_and_lifecycle_statuses_not_fraud():
    for scenario_features in [
        {"amount": 5000, "transaction_direction": "CREDIT", "transaction_status": "SUCCESS"},
        {"amount": 145, "transaction_direction": "DEBIT", "transaction_status": "PENDING"},
        {"amount": 240, "transaction_direction": "DEBIT", "transaction_status": "FAILED"},
        {"amount": 310, "transaction_direction": "DEBIT", "transaction_status": "REVERSED"},
    ]:
        res = evaluate_transaction_risk(scenario_features)
        assert res["is_confirmed_fraud"] is False
        assert res["fraud_suspicion"] is False
        assert res["risk_level"] in {"NORMAL", "INFORMATIONAL"}


def test_risk_engine_normal_high_value_known_recipient_guardrail():
    prior = [
        {"transaction_id": "P1", "amount": 500, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_LANDLORD", "transaction_timestamp": datetime(2026, 11, 5, 10, 0, tzinfo=IST)},
        {"transaction_id": "P2", "amount": 500, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_FUEL", "transaction_timestamp": datetime(2026, 12, 1, 10, 0, tzinfo=IST)},
    ]
    target = {"transaction_id": "T1", "amount": 6500, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_LANDLORD", "transaction_timestamp": datetime(2026, 12, 5, 10, 15, tzinfo=IST)}
    feats = compute_transaction_features(target, prior, {"active_hours": "08:00-22:00"})
    res = evaluate_transaction_risk(feats)
    assert feats["new_recipient_indicator"] is False
    assert res["fraud_suspicion"] is False
    assert res["risk_level"] == "INFORMATIONAL"


def test_risk_engine_flags_unusual_high_debit_new_recipient_burst_and_duplicate():
    base_ts = datetime(2026, 12, 20, 2, 15, tzinfo=IST)
    prior = [
        {"transaction_id": "P1", "amount": 200, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_OLD", "transaction_timestamp": base_ts - timedelta(days=5)},
        {"transaction_id": "P2", "amount": 300, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_OLD", "transaction_timestamp": base_ts - timedelta(minutes=3)},
        {"transaction_id": "P3", "amount": 4500, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_UNK", "transaction_timestamp": base_ts - timedelta(minutes=2)},
    ]
    target = {"transaction_id": "T_HIGH", "amount": 4500, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_UNK", "transaction_timestamp": base_ts}
    feats = compute_transaction_features(target, prior, {"active_hours": "08:00-22:00"})
    assert feats["duplicate_candidate_indicator"] is True
    assert feats["transactions_in_last_10_minutes"] == 2
    assert feats["unusual_time_indicator"] is True
    res = evaluate_transaction_risk(feats)
    assert res["risk_level"] == "HIGH_PRIORITY"
    assert res["is_confirmed_fraud"] is False
    assert any(r["code"] == "DUPLICATE_CANDIDATE" for r in res["risk_reasons"])


def test_feature_engineering_ignores_future_transactions():
    t_now = datetime(2026, 12, 20, 12, 0, tzinfo=IST)
    future = [{"transaction_id": "F1", "amount": 999, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_TARGET", "transaction_timestamp": t_now + timedelta(hours=1)}]
    target = {"transaction_id": "T_NOW", "amount": 999, "transaction_direction": "DEBIT", "transaction_status": "SUCCESS", "recipient_id": "SIM_TARGET", "transaction_timestamp": t_now}
    feats = compute_transaction_features(target, future)
    assert feats["prior_history_count"] == 0
    assert feats["new_recipient_indicator"] is True


# ---------------------------------------------------------------------------
# 3. Route Handler & Database Integration Tests
# ---------------------------------------------------------------------------
def test_health_and_demo_users(db):
    h = health()
    assert h["status"] == "ok"
    u = demo_route.list_demo_users(db=db)
    assert any(x["user_id"] == "WK0001" for x in u["users"])


def test_transactions_and_analytics_exact_ravi_today(db):
    tx = txn_route.get_transactions(
        direction=None, status=None, tx_type=None, risk_level=None, source_dataset=None,
        search=None, start_date=None, end_date=None, include_global_samples=False,
        page=1, page_size=20, db=db, user_id="WK0001",
    )
    assert tx.total >= 12

    daily = analytics_route.daily_analytics(target_date="2026-12-20", db=db, user_id="WK0001")
    assert daily["total_income"] == pytest.approx(2850.0, abs=0.01)
    assert daily["total_transactions"] == 12
    assert daily["pending_transactions"] == 1

    weekly = analytics_route.weekly_analytics(end_date="2026-12-20", db=db, user_id="WK0001")
    assert weekly["total_income"] >= 2850.0
    monthly = analytics_route.monthly_analytics(end_date="2026-12-20", db=db, user_id="WK0001")
    assert monthly["total_transactions"] >= 30


def test_cross_user_access_blocked(db):
    tx = txn_route.get_transactions(
        direction=None, status=None, tx_type=None, risk_level=None, source_dataset=None,
        search=None, start_date=None, end_date=None, include_global_samples=False,
        page=1, page_size=1, db=db, user_id="WK0001",
    )
    tid = tx.items[0].transaction_id
    with pytest.raises(HTTPException) as exc:
        txn_route.get_transaction_detail(transaction_id=tid, db=db, user_id="WK0002")
    assert exc.value.status_code == 403


def test_alerts_and_acknowledge(db):
    al = alerts_route.list_alerts(status=None, risk_level=None, db=db, user_id="WK0001")
    assert len(al) >= 1
    aid = al[0].alert_id
    ack = alerts_route.acknowledge_alert(
        alert_id=aid,
        payload=AlertAcknowledgeRequest(status="ACKNOWLEDGED", user_note="Checked in test"),
        db=db,
        user_id="WK0001",
    )
    assert ack.status == "ACKNOWLEDGED"
    alerts_route.acknowledge_alert(alert_id=aid, payload=AlertAcknowledgeRequest(status="OPEN"), db=db, user_id="WK0001")


# ---------------------------------------------------------------------------
# 4. Multilingual 11-Node Assistant Tests (Zero Hallucination)
# ---------------------------------------------------------------------------
def test_assistant_telugu_and_english_grounded_queries(db):
    r1 = assistant_route.query_assistant(
        AssistantQueryRequest(message="Naa account lo suspicious transactions emaina unnaya?", language="te"),
        db=db, user_id="WK0001",
    )
    assert r1.intent == "SUSPICIOUS_SUMMARY"
    assert len(r1.agent_trace) == 11
    assert len(r1.sources) >= 1

    r2 = assistant_route.query_assistant(
        AssistantQueryRequest(message="Today entha amount receive ayyindi?", language="te"),
        db=db, user_id="WK0001",
    )
    assert r2.intent == "INCOME_SUMMARY"
    assert "2,850.00" in r2.response_text

    r3 = assistant_route.query_assistant(
        AssistantQueryRequest(message="Last one hour lo enni transactions jarigayi?", language="te"),
        db=db, user_id="WK0001",
    )
    assert r3.intent == "VELOCITY_QUERY"

    r4 = assistant_route.query_assistant(
        AssistantQueryRequest(message="Why was GWT9999999 flagged?", language="en"),
        db=db, user_id="WK0001",
    )
    assert "could not find" in r4.response_text.lower()


# ---------------------------------------------------------------------------
# 5. Grievance, Uploads & Language Fallback Tests
# ---------------------------------------------------------------------------
def test_grievance_lifecycle_never_claims_external_submission(db):
    tx = txn_route.get_transactions(
        direction=None, status=None, tx_type=None, risk_level=None, source_dataset=None,
        search="4500", start_date=None, end_date=None, include_global_samples=False,
        page=1, page_size=5, db=db, user_id="WK0001",
    )
    tid = tx.items[0].transaction_id if tx.items else None
    g = grievances_route.create_grievance(
        GrievanceCreateRequest(
            transaction_id=tid,
            category="UNAUTHORIZED_TRANSACTION",
            user_statement="I did not authorize this 4500 payment.",
            evidence_notes=["Checked official app"],
        ),
        db=db, user_id="WK0001",
    )
    assert g.submitted_externally is False
    assert g.status == "DRAFT"
    assert g.case_id.startswith("GRV-")

    upd = grievances_route.update_grievance_case(
        g.case_id, GrievanceUpdateRequest(status="READY_TO_SUBMIT"), db=db, user_id="WK0001",
    )
    assert upd.status == "READY_TO_SUBMIT"


def test_csv_upload_and_screenshot_fallback(db):
    csv_bytes = b"timestamp,amount,direction,status,recipient\n2026-12-20 19:00:00,120.50,DEBIT,SUCCESS,SIM_TEST_SHOP\n2026-12-20 19:05:00,-10,DEBIT,SUCCESS,BAD\n"
    res = ingest_user_csv(db, "WK0001", "test.csv", csv_bytes)
    try:
        assert res["accepted_rows"] == 1
        assert res["rejected_rows"] == 1
        assert res["verification_level"] == "USER_PROVIDED"
    finally:
        # Clean up test CSV rows so Ravi's demo state remains pristine
        db["transactions"].delete_many({"source_import_id": res["import_id"]})

    buf = io.BytesIO()
    Image.new("RGB", (64, 64), color="white").save(buf, format="PNG")
    sc = process_screenshot_upload("pay.png", buf.getvalue())
    assert sc["proof_of_settlement"] is False
    assert sc["verification_level"] == "USER_PROVIDED"


def test_languages_and_sarvam_voice_configured():
    langs = language_route.get_languages()
    codes = {l["code"] for l in langs["languages"]}
    assert {"te", "en", "hi", "ta", "kn"}.issubset(codes)
    assert langs["voice"]["provider"] in {"SARVAM_AI", "UNCONFIGURED_TEXT_FALLBACK"}
    assert "sarvam_configured" in langs["voice"]
    assert "groq_configured" in langs["voice"]
