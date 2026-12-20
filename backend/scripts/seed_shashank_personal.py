"""
Idempotent synthetic personal-user dataset seeder for Shashank (PSN_B3008EFA).

- Role: PERSON (NOT a gig worker)
- Mobile: 6301415646 (verified untouched)
- Security PIN: untouched (immutable PBKDF2 hash already set to 1234)
- Strictly labelled source_dataset='SYNTHETIC_PERSONAL_DEMO', source_type='SYNTHETIC', verification_level='SIMULATED'
"""

from __future__ import annotations

import hashlib
import random
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pymongo import ASCENDING

from app.db.database import get_database, init_db, next_sequence
from app.db.models import make_transaction_doc, make_transaction_source_doc, utcnow
from app.services.analytics_service import get_gig_worker_overview
from app.services.insurance_service import recommend_insurance
from app.services.transaction_service import assess_and_persist_risk

IST = timezone(timedelta(hours=5, minutes=30))
USER_ID = "PSN_B3008EFA"
SOURCE_DATASET = "SYNTHETIC_PERSONAL_DEMO"


def _ist(y: int, m: int, d: int, hh: int, mm: int) -> datetime:
    return datetime(y, m, d, hh, mm, tzinfo=IST).astimezone(timezone.utc)


def _ref(tid: str) -> str:
    return f"UTR{hashlib.sha256(tid.encode()).hexdigest()[:10].upper()}"


def build_transactions() -> list[dict]:
    rng = random.Random(20261221)
    rows: list[dict] = []
    idx = 0

    def add(
        ts_ist: datetime,
        amount: float,
        direction: str,
        txn_type: str,
        status: str,
        category: str,
        recipient: str,
        recipient_type: str,
        note: str,
        scenario: str = "NORMAL",
        anomaly: int = 0,
        channel: str = "UPI",
    ):
        nonlocal idx
        idx += 1
        tid = f"PWT_SH_{idx:04d}"
        rows.append({
            "transaction_id": tid,
            "transaction_timestamp": ts_ist,
            "amount": Decimal(f"{amount:.2f}"),
            "transaction_direction": direction,
            "transaction_type": txn_type,
            "transaction_status": status,
            "merchant_category": category,
            "sender_id": recipient if direction == "CREDIT" else USER_ID,
            "recipient_id": USER_ID if direction == "CREDIT" else recipient,
            "recipient_type": recipient_type,
            "payment_channel": channel,
            "note": note,
            "scenario_type": scenario,
            "anomaly_label": anomaly,
        })

    # --- October 2026 baseline so recurring rent/SIP/family transfers are recognized repeat recipients ---
    add(_ist(2026, 10, 1, 10, 10), 72000, "CREDIT", "BANK_TRANSFER", "SUCCESS", "Salary", "CORP_PAYROLL_TECH", "EMPLOYER", "Monthly Salary Credit (Simulated)", channel="NEFT")
    add(_ist(2026, 10, 3, 11, 15), 14000, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Rent", "LANDLORD_SRINIVAS", "PERSON", "House Rent — October", scenario="NORMAL_HIGH_VALUE")
    add(_ist(2026, 10, 5, 10, 5), 5000, "DEBIT", "BANK_TRANSFER", "SUCCESS", "Savings", "MF_SIP_INDEX", "INVESTMENT", "Monthly Index SIP (Simulated)", channel="IMPS")
    add(_ist(2026, 10, 8, 13, 20), 4000, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Family Transfer", "FAMILY_HOME_HYD", "PERSON", "Home Support Transfer")

    # --- Previous Month (November 2026): Personal salaried history + repeat landlord ---
    add(_ist(2026, 11, 1, 10, 15), 72000, "CREDIT", "BANK_TRANSFER", "SUCCESS", "Salary", "CORP_PAYROLL_TECH", "EMPLOYER", "Monthly Salary Credit (Simulated)", channel="NEFT")
    add(_ist(2026, 11, 3, 11, 20), 14000, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Rent", "LANDLORD_SRINIVAS", "PERSON", "House Rent — November", scenario="NORMAL_HIGH_VALUE")
    add(_ist(2026, 11, 5, 19, 10), 1620, "DEBIT", "BILL_PAYMENT", "SUCCESS", "Utilities", "TSSPDCL_POWER", "MERCHANT", "Electricity Bill")
    add(_ist(2026, 11, 6, 10, 5), 5000, "DEBIT", "BANK_TRANSFER", "SUCCESS", "Savings", "MF_SIP_INDEX", "INVESTMENT", "Monthly Index SIP (Simulated)", channel="IMPS")
    add(_ist(2026, 11, 8, 13, 30), 4000, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Family Transfer", "FAMILY_HOME_HYD", "PERSON", "Home Support Transfer")
    add(_ist(2026, 11, 10, 18, 45), 899, "DEBIT", "BILL_PAYMENT", "SUCCESS", "Utilities", "ACT_FIBERNET", "MERCHANT", "Broadband Bill")
    add(_ist(2026, 11, 12, 9, 40), 349, "DEBIT", "BILL_PAYMENT", "SUCCESS", "Utilities", "JIO_PREPAID", "MERCHANT", "Mobile Recharge")
    add(_ist(2026, 11, 25, 16, 12), 290, "CREDIT", "INTEREST", "SUCCESS", "Interest", "BANK_INTEREST_SBI", "BANK", "Savings Account Interest", channel="NEFT")

    food_merchants = [("MERCHANT_UDUPI", "Udupi Tiffin Centre"), ("MERCHANT_SWIGGY", "Swiggy Order"), ("MERCHANT_ZOMATO", "Zomato Dinner"), ("MERCHANT_NILOUFER", "Cafe Niloufer")]
    groc_merchants = [("MERCHANT_DMART", "DMart Groceries"), ("MERCHANT_RATNADEEP", "Ratnadeep Retail"), ("MERCHANT_BIGBASKET", "BigBasket Daily")]
    fuel_merchants = [("MERCHANT_HPCL", "HPCL Petrol Bunk"), ("MERCHANT_METRO", "Hyderabad Metro Rail"), ("MERCHANT_UBER", "Uber Commute")]

    for day in range(2, 30, 2):
        fm_id, fm_lbl = rng.choice(food_merchants)
        add(_ist(2026, 11, day, rng.randint(12, 21), rng.randint(0, 55)), rng.choice([140, 185, 220, 280, 360]), "DEBIT", "UPI_MERCHANT", "SUCCESS", "Food", fm_id, "MERCHANT", fm_lbl)
        if day % 4 == 0:
            gm_id, gm_lbl = rng.choice(groc_merchants)
            add(_ist(2026, 11, day, rng.randint(17, 20), rng.randint(0, 55)), rng.choice([340, 480, 620, 890]), "DEBIT", "UPI_MERCHANT", "SUCCESS", "Grocery", gm_id, "MERCHANT", gm_lbl)
        if day % 6 == 0:
            fl_id, fl_lbl = rng.choice(fuel_merchants)
            add(_ist(2026, 11, day, rng.randint(8, 19), rng.randint(0, 55)), rng.choice([180, 450, 650]), "DEBIT", "UPI_MERCHANT", "SUCCESS", "Fuel", fl_id, "MERCHANT", fl_lbl)

    # --- Current Month (December 1–20, 2026): Active Personal Activity ---
    add(_ist(2026, 12, 1, 10, 10), 72000, "CREDIT", "BANK_TRANSFER", "SUCCESS", "Salary", "CORP_PAYROLL_TECH", "EMPLOYER", "Monthly Salary Credit (Simulated)", channel="NEFT")
    add(_ist(2026, 12, 2, 11, 15), 14000, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Rent", "LANDLORD_SRINIVAS", "PERSON", "House Rent — December (Repeat Recipient)", scenario="NORMAL_HIGH_VALUE")
    add(_ist(2026, 12, 4, 10, 0), 5000, "DEBIT", "BANK_TRANSFER", "SUCCESS", "Savings", "MF_SIP_INDEX", "INVESTMENT", "Monthly Index SIP (Simulated)", channel="IMPS")
    add(_ist(2026, 12, 5, 19, 30), 1740, "DEBIT", "BILL_PAYMENT", "SUCCESS", "Utilities", "TSSPDCL_POWER", "MERCHANT", "Electricity Bill")
    add(_ist(2026, 12, 6, 14, 10), 4000, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Family Transfer", "FAMILY_HOME_HYD", "PERSON", "Home Support Transfer")
    add(_ist(2026, 12, 7, 17, 25), 1200, "CREDIT", "UPI_TRANSFER", "SUCCESS", "Transfer", "FRIEND_ARJUN", "PERSON", "Dinner Split Reimbursement")
    add(_ist(2026, 12, 8, 11, 5), 899, "DEBIT", "BILL_PAYMENT", "FAILED", "Utilities", "ACT_FIBERNET", "MERCHANT", "Broadband Bill (Failed Attempt)", scenario="FAILED_TXN")
    add(_ist(2026, 12, 8, 11, 18), 899, "DEBIT", "BILL_PAYMENT", "SUCCESS", "Utilities", "ACT_FIBERNET", "MERCHANT", "Broadband Bill (Retry Succeeded)")
    add(_ist(2026, 12, 10, 16, 40), 1499, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Shopping", "MERCHANT_AMAZON", "MERCHANT", "Amazon Personal Order")
    add(_ist(2026, 12, 11, 9, 25), 349, "DEBIT", "BILL_PAYMENT", "SUCCESS", "Utilities", "JIO_PREPAID", "MERCHANT", "Mobile Recharge")
    add(_ist(2026, 12, 12, 19, 10), 540, "DEBIT", "UPI_MERCHANT", "REVERSED", "Food", "MERCHANT_SWIGGY", "MERCHANT", "Order Cancelled — Auto-Reversed", scenario="REVERSED_TXN")

    # Early-to-mid Dec everyday items
    for day in range(1, 20):
        if day % 2 == 0:
            fm_id, fm_lbl = rng.choice(food_merchants)
            add(_ist(2026, 12, day, rng.randint(12, 20), rng.randint(0, 50)), rng.choice([120, 195, 240, 310, 420]), "DEBIT", "UPI_MERCHANT", "SUCCESS", "Food", fm_id, "MERCHANT", fm_lbl)
        if day in {3, 9, 14, 18}:
            gm_id, gm_lbl = rng.choice(groc_merchants)
            add(_ist(2026, 12, day, rng.randint(17, 20), rng.randint(0, 50)), rng.choice([390, 560, 740, 1120]), "DEBIT", "UPI_MERCHANT", "SUCCESS", "Grocery", gm_id, "MERCHANT", gm_lbl)
        if day in {4, 10, 15, 19}:
            fl_id, fl_lbl = rng.choice(fuel_merchants)
            add(_ist(2026, 12, day, rng.randint(8, 19), rng.randint(0, 50)), rng.choice([220, 500, 750]), "DEBIT", "UPI_MERCHANT", "SUCCESS", "Fuel", fl_id, "MERCHANT", fl_lbl)

    # --- Last 7 days & Today (2026-12-16 to 2026-12-20): Demo Showcase Events ---
    # 1. Duplicate candidate pair (₹299 twice within 2 min)
    add(_ist(2026, 12, 17, 13, 10), 299, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Food", "MERCHANT_FOOD_CAFE", "MERCHANT", "Cafe Order Payment")
    add(_ist(2026, 12, 17, 13, 12), 299, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Food", "MERCHANT_FOOD_CAFE", "MERCHANT", "Possible Duplicate Cafe Debit", scenario="DUPLICATE_CANDIDATE", anomaly=1)

    # 2. Rapid-succession burst on Dec 18 (3 debits in 6 min)
    add(_ist(2026, 12, 18, 21, 30), 650, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Shopping", "MERCHANT_MYNTRA", "MERCHANT", "Quick Apparel Payment")
    add(_ist(2026, 12, 18, 21, 33), 1200, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Other", "UNK_TRADER_551", "UNKNOWN", "Unrecognized Rapid Transfer", scenario="RAPID_BURST", anomaly=1)
    add(_ist(2026, 12, 18, 21, 36), 4800, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Other", "UNK_TRADER_551", "UNKNOWN", "Unrecognized High Rapid Debit", scenario="RAPID_BURST", anomaly=1)

    # 3. Odd-hour high-value debit to unknown recipient (triggers explainable alert!)
    add(_ist(2026, 12, 19, 2, 14), 18500, "DEBIT", "UPI_TRANSFER", "SUCCESS", "Other", "UNK_ELECTRONICS_904", "UNKNOWN", "Unusual Night Debit to Unknown Recipient", scenario="UNUSUAL_HIGH_DEBIT", anomaly=1)

    # 4. Pending transaction (NOT fraud!)
    add(_ist(2026, 12, 19, 18, 45), 1250, "DEBIT", "UPI_MERCHANT", "PENDING", "Shopping", "MERCHANT_FLIPKART", "MERCHANT", "Pending UPI Checkout — Not Fraud", scenario="PENDING_TXN")

    # 5. Today (2026-12-20 IST) personal credits & expenses
    add(_ist(2026, 12, 20, 9, 30), 150, "CREDIT", "CASHBACK", "SUCCESS", "Cashback", "PAYTM_CASHBACK", "MERCHANT", "Monthly Cashback Reward")
    add(_ist(2026, 12, 20, 10, 15), 2500, "CREDIT", "UPI_TRANSFER", "SUCCESS", "Transfer", "FAMILY_HOME_HYD", "PERSON", "Personal Reimbursement")
    add(_ist(2026, 12, 20, 11, 20), 210, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Food", "MERCHANT_UDUPI", "MERCHANT", "Breakfast & Coffee")
    add(_ist(2026, 12, 20, 12, 5), 540, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Fuel", "MERCHANT_HPCL", "MERCHANT", "Commute Petrol Refill")
    add(_ist(2026, 12, 20, 12, 35), 420, "DEBIT", "UPI_MERCHANT", "SUCCESS", "Grocery", "MERCHANT_RATNADEEP", "MERCHANT", "Fruits & Essentials")

    rows.sort(key=lambda r: r["transaction_timestamp"])
    return rows


def main():
    db = get_database()
    init_db(db)
    user = db["users"].find_one({"id": USER_ID})
    acct = db["auth_accounts"].find_one({"user_id": USER_ID})
    if not user or not acct:
        raise RuntimeError(f"Expected existing user/auth account {USER_ID} (mobile 6301415646).")

    db["users"].update_one(
        {"id": USER_ID},
        {"$set": {"display_name": "Shashank", "preferred_language": user.get("preferred_language") or "en", "updated_at": utcnow()}},
    )
    user["display_name"] = "Shashank"

    wp = db["worker_profiles"].find_one({"worker_id": USER_ID})
    if wp:
        db["worker_profiles"].update_one(
            {"worker_id": USER_ID},
            {
                "$set": {
                    "worker_category": "personal_user",
                    "work_platform": "Personal Banking / Salaried",
                    "income_sources": "Monthly Salary|Bank Interest|Cashback",
                    "city": "Hyderabad",
                    "state": "Telangana",
                    "typical_daily_income": 1750.00,
                    "average_transaction_amount": 850.00,
                    "average_daily_transaction_count": 3.00,
                    "active_hours": "08:00-22:30",
                    "usual_payment_channels": "UPI|NEFT|IMPS",
                    "data_provenance": "SYNTHETIC",
                    "updated_at": utcnow(),
                }
            },
        )

    tx_rows = build_transactions()
    src = db["transaction_sources"].find_one({"user_id": USER_ID, "source_dataset": SOURCE_DATASET})
    if not src:
        src_id = next_sequence(db, "transaction_sources")
        src = make_transaction_source_doc(
            id=src_id,
            user_id=USER_ID,
            source_dataset=SOURCE_DATASET,
            source_type="SYNTHETIC",
            filename_safe="seed_shashank_personal.py",
            verification_level="SIMULATED",
            status="COMPLETED",
            total_rows=len(tx_rows),
            accepted_rows=0,
            rejected_rows=0,
        )
        db["transaction_sources"].insert_one(src)
    else:
        src_id = src["id"]

    # Refresh only Shashank's SYNTHETIC_PERSONAL_DEMO rows (preserves auth & other users!)
    db["transactions"].delete_many({"user_id": USER_ID, "source_dataset": SOURCE_DATASET})

    inserted = 0
    for r in tx_rows:
        tid = r["transaction_id"]
        txn = make_transaction_doc({
            "transaction_id": tid,
            "user_id": USER_ID,
            "source_import_id": src_id,
            "amount": float(r["amount"]),
            "currency": "INR",
            "transaction_type": r["transaction_type"],
            "transaction_direction": r["transaction_direction"],
            "transaction_status": r["transaction_status"],
            "merchant_category": r["merchant_category"],
            "sender_id": r["sender_id"],
            "recipient_id": r["recipient_id"],
            "recipient_type": r["recipient_type"],
            "payment_channel": r["payment_channel"],
            "transaction_timestamp": r["transaction_timestamp"],
            "reference_number": _ref(tid),
            "note": r["note"],
            "source_dataset": SOURCE_DATASET,
            "source_record_id": tid,
            "source_type": "SYNTHETIC",
            "verification_level": "SIMULATED",
            "status_source": "SYNTHETIC",
            "data_quality": "VALID",
            "scenario_type": r["scenario_type"],
            "anomaly_label": r["anomaly_label"],
            "source_metadata_json": {"role": "PERSON", "synthetic_demo": True},
        })
        db["transactions"].insert_one(txn)
        inserted += 1

    db["transaction_sources"].update_one(
        {"id": src_id},
        {"$set": {"total_rows": len(tx_rows), "accepted_rows": max(src.get("accepted_rows", 0), inserted)}},
    )

    all_txns = list(db["transactions"].find({"user_id": USER_ID}).sort([("transaction_timestamp", ASCENDING)]))
    for t in all_txns:
        assess_and_persist_risk(db, t, commit=False)

    alerts = list(db["alerts"].find({"user_id": USER_ID}))
    ov = get_gig_worker_overview(db, USER_ID)
    ins = recommend_insurance(db, USER_ID)

    print(f"USER: {user['id']} | {user['display_name']} | role={acct['role']} | mobile={acct['mobile_number']} | pin_immutable={acct.get('pin_immutable', True)}")
    print(f"INSERTED: {inserted} (total={len(all_txns)}) | ALERTS_GENERATED: {len(alerts)}")
    for a in alerts:
        print(f"  ALERT: {a['alert_id']} | txn={a['transaction_id']} | score={a['risk_score']} | level={a['risk_level']} | title={a['title']}")
    print("TODAY:", ov["today"])
    print("WEEKLY:", ov["weekly"])
    print("MONTHLY:", ov["monthly"])
    print("INSURANCE_BASIS:", ins["financial_basis"])
    print("INSURANCE_RECS:", [(x["id"], x["fit_level"], x["fits_affordability_budget"]) for x in ins["recommendations"]])


if __name__ == "__main__":
    main()
