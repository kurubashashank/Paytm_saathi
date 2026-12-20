"""
Reproducible Synthetic Gig-Worker Dataset Generator for Paytm Saathi.

Creates:
  - data/synthetic/gig_worker_profiles.csv      (1,000 fictional worker profiles)
  - data/synthetic/gig_worker_transactions.csv  (~100,000 synthetic transactions)
  - data/synthetic/gig_worker_scenarios.csv     (18 documented scenarios & counts)

All identifiers are purely fictional and prefixed clearly (WK*, SIM*, SIMUTR*).
Fixed seed ensures exact reproducibility.
"""

from __future__ import annotations

import csv
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd

SEED = 20261220
IST = timezone(timedelta(hours=5, minutes=30))
ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "data" / "synthetic"

WORKER_COUNT = 1000
TARGET_TXNS = 100_000
ANCHOR_DATE = datetime(2026, 12, 20, 18, 30, 0, tzinfo=IST)

SCENARIO_SPECS = [
    ("NORMAL_INCOME", "CREDIT", "SUCCESS", 0, 0, "NONE",
     "Routine platform settlement, refund, or customer payment inside worker active hours from known sender."),
    ("NORMAL_EXPENSE", "DEBIT", "SUCCESS", 0, 0, "NONE",
     "Routine small merchant payment, recharge, or known P2P expense within normal amount range."),
    ("DELIVERY_INCOME", "CREDIT", "SUCCESS", 0, 0, "NONE",
     "Food/parcel delivery payout or customer tip credited by known delivery platform."),
    ("CAB_AUTO_EARNINGS", "CREDIT", "SUCCESS", 0, 0, "NONE",
     "Ride-hailing settlement or passenger fare credited during active shift hours."),
    ("FUEL_EXPENSE", "DEBIT", "SUCCESS", 0, 0, "NONE",
     "Petrol/diesel/CNG expense at a repeat local fuel station during work hours."),
    ("FOOD_EXPENSE", "DEBIT", "SUCCESS", 0, 0, "NONE",
     "Tea, snack, or meal purchase at a regular vendor during shift breaks."),
    ("UTILITY_PAYMENT", "DEBIT", "SUCCESS", 0, 0, "NONE",
     "Recurring electricity, water, gas, or mobile bill payment to known biller."),
    ("HIGH_VALUE_DEBIT_UNUSUAL", "DEBIT", "SUCCESS", 1, 1, "VERIFY_WITH_BANK",
     "Debit amount >= 4x worker average transaction size, to an unseen recipient or outside routine range."),
    ("NEW_RECIPIENT_PAYMENT", "DEBIT", "SUCCESS", 1, 0, "REVIEW_TRANSACTION",
     "Moderate-to-high debit sent to a recipient never seen previously in the worker's history."),
    ("SHORT_INTERVAL_BURST", "DEBIT", "SUCCESS", 1, 1, "VERIFY_WITH_BANK",
     "3+ debits occurring within a 10-minute window (velocity burst pattern)."),
    ("DUPLICATE_CANDIDATE", "DEBIT", "SUCCESS", 1, 0, "CHECK_DUPLICATE",
     "Same worker, amount, and recipient repeated within 5 minutes — possible accidental double debit."),
    ("UNUSUAL_TIMING", "DEBIT", "SUCCESS", 1, 0, "REVIEW_TRANSACTION",
     "Debit occurring between 01:00 and 04:59 IST outside the worker's declared active hours."),
    ("PENDING_TRANSACTION", "DEBIT", "PENDING", 0, 0, "MONITOR_STATUS",
     "Transaction awaiting settlement confirmation. Pending status alone is NOT fraud."),
    ("FAILED_TRANSACTION", "DEBIT", "FAILED", 0, 0, "RETRY_OR_CHECK",
     "Transaction failed (network/bank timeout). Failed status alone is NOT fraud."),
    ("REVERSED_TRANSACTION", "DEBIT", "REVERSED", 0, 0, "VERIFY_SETTLEMENT",
     "Previously debited transaction reversed/refunded to source. Represented separately from fraud."),
    ("UNRECOGNIZED_DEBIT_REPORT", "DEBIT", "SUCCESS", 1, 1, "REPORT_UNAUTHORIZED",
     "Unusual debit to an unknown recipient flagged as unrecognized in synthetic scenario testing."),
    ("SUSPICIOUS_PATTERN_COMBO", "DEBIT", "SUCCESS", 1, 1, "REPORT_UNAUTHORIZED",
     "Compound anomaly: unusually high amount + unseen recipient + unusual timing / rapid sequence."),
    ("NORMAL_HIGH_VALUE", "DEBIT", "SUCCESS", 0, 0, "NONE",
     "Legitimate high-value debit (rent, vehicle EMI, scheduled repair) to a KNOWN repeat recipient during active hours."),
]

CITIES_STATES = [
    ("Hyderabad", "Telangana", 0.22, ["te", "en", "hi"]),
    ("Vijayawada", "Andhra Pradesh", 0.10, ["te", "en"]),
    ("Bengaluru", "Karnataka", 0.18, ["kn", "en", "hi"]),
    ("Chennai", "Tamil Nadu", 0.14, ["ta", "en"]),
    ("Mumbai", "Maharashtra", 0.12, ["hi", "en"]),
    ("Pune", "Maharashtra", 0.08, ["hi", "en"]),
    ("Delhi", "Delhi", 0.10, ["hi", "en"]),
    ("Kolkata", "West Bengal", 0.06, ["hi", "en"]),
]

BANKS = ["SBI", "HDFC", "ICICI", "Axis", "PNB", "Kotak", "IndusInd", "Yes Bank"]
BANK_W = [0.25, 0.15, 0.12, 0.10, 0.10, 0.08, 0.10, 0.10]  # Prior from UPI 2024 profile

CATEGORIES = [
    ("food_delivery_partner", 0.38, (900, 1750), (350, 900), "08:00-22:00", ["SIM_SWIGGY_PAY", "SIM_ZOMATO_PAY", "SIM_ZEPTO_PAY"]),
    ("cab_auto_driver", 0.30, (1100, 2200), (380, 950), "06:00-22:00", ["SIM_UBER_PAY", "SIM_OLA_PAY", "SIM_RAPIDO_PAY"]),
    ("independent_service_provider", 0.18, (800, 1800), (420, 1100), "09:00-20:00", ["SIM_UC_PAY", "SIM_LOCAL_CLIENT"]),
    ("freelance_platform_worker", 0.14, (1200, 2800), (500, 1400), "10:00-21:00", ["SIM_PLATFORM_ESCROW", "SIM_CLIENT_PAY"]),
]

FIRST_NAMES = [
    "Ravi", "Suresh", "Kiran", "Ramesh", "Mahesh", "Venkat", "Arjun", "Vijay", "Prakash", "Rajesh",
    "Lakshmi", "Priya", "Anitha", "Kavitha", "Sunita", "Deepa", "Meena", "Rekha", "Geetha", "Swathi",
    "Imran", "Salman", "Farhan", "Karthik", "Manoj", "Deepak", "Santosh", "Ashok", "Naveen", "Srinivas",
    "Rohit", "Amit", "Nikhil", "Varun", "Harish", "Ganesh", "Balaji", "Murugan", "Selvam", "Shankar",
]
LAST_NAMES = [
    "Kumar", "Reddy", "Rao", "Nair", "Patel", "Sharma", "Verma", "Singh", "Gowda", "Murthy",
    "Naidu", "Shetty", "Iyer", "Pillai", "Khan", "Shaik", "Das", "Joshi", "Kulkarni", "Yadav",
]


def _pick_city(rng: np.random.Generator):
    probs = [c[2] for c in CITIES_STATES]
    idx = int(rng.choice(len(CITIES_STATES), p=probs))
    city, state, _, langs = CITIES_STATES[idx]
    lang = str(rng.choice(langs, p=[0.60, 0.25, 0.15] if len(langs) == 3 else [0.70, 0.30]))
    return city, state, lang


def _round_amt(val: float, rng: np.random.Generator, allow_paise: bool = True) -> float:
    val = max(10.0, float(val))
    if allow_paise and rng.random() < 0.35:
        return round(val, 2)
    return float(int(round(val)))


def generate_profiles(rng: np.random.Generator) -> tuple[pd.DataFrame, dict[str, dict[str, Any]]]:
    rows = []
    meta: dict[str, dict[str, Any]] = {}

    cat_names = [c[0] for c in CATEGORIES]
    cat_probs = [c[1] for c in CATEGORIES]

    for i in range(1, WORKER_COUNT + 1):
        wid = f"WK{i:04d}"
        if i == 1:
            # Fixed Demo Persona: Ravi Kumar
            cat = "food_delivery_partner"
            display_name = "Ravi Kumar"
            city, state, lang = "Hyderabad", "Telangana", "te"
            daily_inc = 1650.0
            avg_amt = 480.0
            daily_cnt = 10.5
            active_hours = "08:00-22:00"
            channels = "UPI|WALLET|BANK_TRANSFER"
            age_days = 420
            bank = "SBI"
            platforms = ["SIM_SWIGGY_PAY", "SIM_ZOMATO_PAY"]
        else:
            cat_idx = int(rng.choice(len(CATEGORIES), p=cat_probs))
            cat, _, inc_rng, amt_rng, active_hours, platforms = CATEGORIES[cat_idx]
            display_name = f"{rng.choice(FIRST_NAMES)} {rng.choice(LAST_NAMES)}"
            city, state, lang = _pick_city(rng)
            daily_inc = round(float(rng.uniform(*inc_rng)), 2)
            avg_amt = round(float(rng.uniform(*amt_rng)), 2)
            daily_cnt = round(float(rng.uniform(4.5, 11.5)), 1)
            ch_list = ["UPI"]
            if rng.random() < 0.55:
                ch_list.append("WALLET")
            if rng.random() < 0.45:
                ch_list.append("BANK_TRANSFER")
            if rng.random() < 0.20:
                ch_list.append("IMPS")
            channels = "|".join(ch_list)
            age_days = int(rng.integers(45, 1460))
            bank = str(rng.choice(BANKS, p=BANK_W))

        known_fuel = [f"SIM_FUEL_{i:04d}_{k}" for k in (1, 2)]
        known_food = [f"SIM_FOOD_{i:04d}_{k}" for k in (1, 2, 3)]
        known_biller = [f"SIM_BILL_ELEC_{state[:2].upper()}", f"SIM_TELCO_JIO", f"SIM_BILL_GAS_{i % 7}"]
        known_p2p = [f"SIM_FAMILY_{i:04d}", f"SIM_FRIEND_{i:04d}"]
        known_high = [f"SIM_LANDLORD_{i:04d}", f"SIM_GARAGE_{i:04d}", f"SIM_EMI_BIKE_{i:04d}"]

        rows.append({
            "worker_id": wid,
            "display_name": display_name,
            "worker_category": cat,
            "preferred_language": lang,
            "city": city,
            "state": state,
            "typical_daily_income": daily_inc,
            "average_transaction_amount": avg_amt,
            "average_daily_transaction_count": daily_cnt,
            "active_hours": active_hours,
            "usual_payment_channels": channels,
            "account_age_days": age_days,
            "primary_bank": bank,
            "data_provenance": "SYNTHETIC",
        })
        meta[wid] = {
            "category": cat,
            "daily_income": daily_inc,
            "avg_amt": avg_amt,
            "active_start": int(active_hours.split("-")[0].split(":")[0]),
            "active_end": int(active_hours.split("-")[1].split(":")[0]),
            "channels": channels.split("|"),
            "platforms": platforms,
            "known_fuel": known_fuel,
            "known_food": known_food,
            "known_biller": known_biller,
            "known_p2p": known_p2p,
            "known_high": known_high,
        }

    return pd.DataFrame(rows), meta


def _active_ts(day_dt: datetime, start_hr: int, end_hr: int, rng: np.random.Generator) -> datetime:
    hr = int(rng.integers(start_hr, end_hr))
    mn = int(rng.integers(0, 60))
    sc = int(rng.integers(0, 60))
    return day_dt.replace(hour=hr, minute=mn, second=sc, microsecond=0)


def _night_ts(day_dt: datetime, rng: np.random.Generator) -> datetime:
    hr = int(rng.integers(1, 5))
    mn = int(rng.integers(0, 60))
    sc = int(rng.integers(0, 60))
    return day_dt.replace(hour=hr, minute=mn, second=sc, microsecond=0)


def generate_transactions(
    rng: np.random.Generator,
    profiles_df: pd.DataFrame,
    worker_meta: dict[str, dict[str, Any]],
) -> pd.DataFrame:
    txns: list[dict[str, Any]] = []
    tid_counter = 1
    ref_counter = 100000

    def next_ids():
        nonlocal tid_counter, ref_counter
        tid = f"GWT{tid_counter:07d}"
        ref = f"SIMUTR{ref_counter:010d}"
        tid_counter += 1
        ref_counter += 1
        return tid, ref

    def add_txn(
        wid: str,
        ts: datetime,
        amount: float,
        tx_type: str,
        direction: str,
        status: str,
        sender_id: str,
        recipient_id: str,
        recipient_type: str,
        channel: str,
        scenario: str,
        anomaly: int,
        suspicion: int,
        expected_action: str,
        merchant_category: str,
        note: str,
    ):
        tid, ref = next_ids()
        txns.append({
            "transaction_id": tid,
            "worker_id": wid,
            "transaction_timestamp": ts.isoformat(),
            "amount": round(float(amount), 2),
            "currency": "INR",
            "transaction_type": tx_type,
            "transaction_direction": direction,
            "transaction_status": status,
            "sender_id": sender_id,
            "recipient_id": recipient_id,
            "recipient_type": recipient_type,
            "payment_channel": channel,
            "reference_number": ref,
            "source_type": "SYNTHETIC",
            "scenario_type": scenario,
            "anomaly_label": anomaly,
            "fraud_suspicion_label": suspicion,
            "expected_action": expected_action,
            "merchant_category": merchant_category,
            "note": note,
        })

    # 1. Craft deterministic, rich recent history for demo worker WK0001 (Ravi Kumar)
    ravi_id = "WK0001"
    rm = worker_meta[ravi_id]
    today = ANCHOR_DATE.replace(hour=0, minute=0, second=0, microsecond=0)

    # 59 prior days of realistic activity (~88 transactions)
    for d in range(59, 0, -1):
        day_dt = today - timedelta(days=d)
        # Delivery payout
        add_txn(ravi_id, _active_ts(day_dt, 11, 21, rng),
                _round_amt(rng.uniform(420, 980), rng), "DELIVERY_PAYOUT", "CREDIT", "SUCCESS",
                str(rng.choice(rm["platforms"])), f"SIM_{ravi_id}", "PLATFORM", "BANK_TRANSFER",
                "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Daily delivery settlement")
        if rng.random() < 0.72:
            add_txn(ravi_id, _active_ts(day_dt, 12, 22, rng),
                    _round_amt(rng.uniform(180, 620), rng), "DELIVERY_PAYOUT", "CREDIT", "SUCCESS",
                    str(rng.choice(rm["platforms"])), f"SIM_{ravi_id}", "PLATFORM", "UPI",
                    "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Evening shift payout")
        # Fuel or food
        if rng.random() < 0.45:
            add_txn(ravi_id, _active_ts(day_dt, 8, 20, rng),
                    _round_amt(rng.uniform(180, 420), rng), "FUEL", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_fuel"][d % 2], "MERCHANT", "UPI",
                    "FUEL_EXPENSE", 0, 0, "NONE", "Fuel", "Petrol refill")
        if rng.random() < 0.50:
            add_txn(ravi_id, _active_ts(day_dt, 12, 21, rng),
                    _round_amt(rng.uniform(45, 220), rng), "FOOD", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_food"][d % 3], "MERCHANT", "UPI",
                    "FOOD_EXPENSE", 0, 0, "NONE", "Food", "Shift meal")
        # Monthly rent (known high-value, NOT fraud)
        if day_dt.day == 5:
            add_txn(ravi_id, day_dt.replace(hour=10, minute=15, second=0),
                    6500.00, "RENT", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_high"][0], "PERSON", "UPI",
                    "NORMAL_HIGH_VALUE", 0, 0, "NONE", "Rent", "Monthly room rent to known landlord")
        if day_dt.day == 12:
            add_txn(ravi_id, day_dt.replace(hour=11, minute=30, second=0),
                    3200.00, "UTILITY", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_high"][2], "BILLER", "BANK_TRANSFER",
                    "NORMAL_HIGH_VALUE", 0, 0, "NONE", "Transport", "Scheduled bike EMI")
        if day_dt.day == 18:
            add_txn(ravi_id, day_dt.replace(hour=14, minute=10, second=0),
                    860.00, "UTILITY", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_biller"][0], "BILLER", "UPI",
                    "UTILITY_PAYMENT", 0, 0, "NONE", "Utilities", "Electricity bill")
        # A historical failed & reversed txn for realistic status distribution
        if d == 7:
            add_txn(ravi_id, day_dt.replace(hour=16, minute=40, second=0),
                    240.00, "FUEL", "DEBIT", "FAILED",
                    f"SIM_{ravi_id}", rm["known_fuel"][0], "MERCHANT", "UPI",
                    "FAILED_TRANSACTION", 0, 0, "RETRY_OR_CHECK", "Fuel", "Bank timeout during petrol payment")
        if d == 4:
            add_txn(ravi_id, day_dt.replace(hour=19, minute=5, second=0),
                    310.00, "MERCHANT_PAYMENT", "DEBIT", "REVERSED",
                    f"SIM_{ravi_id}", "SIM_GROCERY_HYD_01", "MERCHANT", "UPI",
                    "REVERSED_TRANSACTION", 0, 0, "VERIFY_SETTLEMENT", "Grocery", "Auto-reversed failed merchant debit")
        # One duplicate candidate 3 days ago
        if d == 3:
            dup_ts = day_dt.replace(hour=13, minute=22, second=10)
            add_txn(ravi_id, dup_ts, 180.00, "FOOD", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_food"][0], "MERCHANT", "UPI",
                    "FOOD_EXPENSE", 0, 0, "NONE", "Food", "Lunch payment")
            add_txn(ravi_id, dup_ts + timedelta(seconds=95), 180.00, "FOOD", "DEBIT", "SUCCESS",
                    f"SIM_{ravi_id}", rm["known_food"][0], "MERCHANT", "UPI",
                    "DUPLICATE_CANDIDATE", 1, 0, "CHECK_DUPLICATE", "Food", "Same amount & recipient within 2 min")

    # Today's transactions for Ravi (2026-12-20): 12 realistic records including the demo ₹4,500 alert!
    ravi_today = [
        (today.replace(hour=8, minute=45), 350.00, "DELIVERY_PAYOUT", "CREDIT", "SUCCESS", "SIM_SWIGGY_PAY", "SIM_WK0001", "PLATFORM", "BANK_TRANSFER", "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Morning Swiggy settlement"),
        (today.replace(hour=9, minute=15), 250.00, "FUEL", "DEBIT", "SUCCESS", "SIM_WK0001", rm["known_fuel"][0], "MERCHANT", "UPI", "FUEL_EXPENSE", 0, 0, "NONE", "Fuel", "Morning petrol refill"),
        (today.replace(hour=10, minute=30), 620.00, "DELIVERY_PAYOUT", "CREDIT", "SUCCESS", "SIM_ZOMATO_PAY", "SIM_WK0001", "PLATFORM", "UPI", "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Mid-morning delivery payout"),
        (today.replace(hour=11, minute=45), 85.00, "FOOD", "DEBIT", "SUCCESS", "SIM_WK0001", rm["known_food"][0], "MERCHANT", "UPI", "FOOD_EXPENSE", 0, 0, "NONE", "Food", "Tea and tiffin break"),
        (today.replace(hour=12, minute=50), 480.00, "DELIVERY_PAYOUT", "CREDIT", "SUCCESS", "SIM_SWIGGY_PAY", "SIM_WK0001", "PLATFORM", "BANK_TRANSFER", "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Lunch rush payout"),
        (today.replace(hour=13, minute=20), 140.00, "FOOD", "DEBIT", "SUCCESS", "SIM_WK0001", rm["known_food"][1], "MERCHANT", "UPI", "FOOD_EXPENSE", 0, 0, "NONE", "Food", "Lunch meal"),
        (today.replace(hour=14, minute=10), 120.00, "TIP_INCOME", "CREDIT", "SUCCESS", "SIM_CUST_TIP_01", "SIM_WK0001", "PERSON", "UPI", "NORMAL_INCOME", 0, 0, "NONE", "Delivery Platform", "Customer delivery tip"),
        (today.replace(hour=15, minute=5), 540.00, "DELIVERY_PAYOUT", "CREDIT", "SUCCESS", "SIM_ZOMATO_PAY", "SIM_WK0001", "PLATFORM", "UPI", "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Afternoon payout"),
        (today.replace(hour=15, minute=42), 145.00, "RECHARGE", "DEBIT", "PENDING", "SIM_WK0001", "SIM_TELCO_JIO", "BILLER", "UPI", "PENDING_TRANSACTION", 0, 0, "MONITOR_STATUS", "Telecom", "Data pack recharge awaiting confirmation"),
        (today.replace(hour=16, minute=30), 740.00, "DELIVERY_PAYOUT", "CREDIT", "SUCCESS", "SIM_SWIGGY_PAY", "SIM_WK0001", "PLATFORM", "BANK_TRANSFER", "DELIVERY_INCOME", 0, 0, "NONE", "Delivery Platform", "Evening payout"),
        (today.replace(hour=17, minute=12), 4500.00, "P2P_TRANSFER", "DEBIT", "SUCCESS", "SIM_WK0001", "SIM_UNK_4500_HYD", "UNKNOWN", "UPI", "SUSPICIOUS_PATTERN_COMBO", 1, 1, "REPORT_UNAUTHORIZED", "Other", "Unusually high debit to unrecognized recipient (demo alert)"),
        (today.replace(hour=17, minute=48), 95.00, "GROCERY", "DEBIT", "SUCCESS", "SIM_WK0001", "SIM_GROCERY_HYD_01", "MERCHANT", "UPI", "NORMAL_EXPENSE", 0, 0, "NONE", "Grocery", "Water bottle & essentials"),
    ]
    for row in ravi_today:
        add_txn(ravi_id, *row)

    # 2. Generate bulk synthetic transactions across WK0002..WK1000 to reach ~100,000 rows
    other_ids = [f"WK{i:04d}" for i in range(2, WORKER_COUNT + 1)]
    remaining = TARGET_TXNS - len(txns)
    base_per_worker = remaining // len(other_ids)
    extra = remaining % len(other_ids)

    # Weights across routine & special scenarios (calibrated for realistic imbalance ~9-10% anomalies, ~3.5% suspicion)
    routine_scenarios = [
        ("NORMAL_INCOME", 0.14),
        ("NORMAL_EXPENSE", 0.14),
        ("DELIVERY_INCOME", 0.15),
        ("CAB_AUTO_EARNINGS", 0.11),
        ("FUEL_EXPENSE", 0.11),
        ("FOOD_EXPENSE", 0.10),
        ("UTILITY_PAYMENT", 0.05),
        ("PENDING_TRANSACTION", 0.03),
        ("FAILED_TRANSACTION", 0.03),
        ("REVERSED_TRANSACTION", 0.015),
        ("NORMAL_HIGH_VALUE", 0.025),
        ("NEW_RECIPIENT_PAYMENT", 0.030),
        ("UNUSUAL_TIMING", 0.020),
        ("HIGH_VALUE_DEBIT_UNUSUAL", 0.015),
        ("UNRECOGNIZED_DEBIT_REPORT", 0.010),
        ("SUSPICIOUS_PATTERN_COMBO", 0.008),
        ("DUPLICATE_CANDIDATE", 0.009),
        ("SHORT_INTERVAL_BURST", 0.008),
    ]
    sc_names = [s[0] for s in routine_scenarios]
    sc_probs = np.array([s[1] for s in routine_scenarios], dtype=np.float64)
    sc_probs /= sc_probs.sum()

    for idx_w, wid in enumerate(other_ids):
        wm = worker_meta[wid]
        target_w = base_per_worker + (1 if idx_w < extra else 0)
        made = 0
        avg = wm["avg_amt"]
        s_hr, e_hr = wm["active_start"], wm["active_end"]
        chs = wm["channels"]

        while made < target_w:
            d = int(rng.integers(0, 60))
            day_dt = today - timedelta(days=d)
            sc = str(rng.choice(sc_names, p=sc_probs))
            ch = str(rng.choice(chs))

            if sc == "DUPLICATE_CANDIDATE" and target_w - made >= 2:
                base_ts = _active_ts(day_dt, s_hr, e_hr, rng)
                amt = _round_amt(rng.lognormal(np.log(max(avg * 0.45, 50)), 0.45), rng)
                rec = str(rng.choice(wm["known_food"] + wm["known_fuel"]))
                add_txn(wid, base_ts, amt, "MERCHANT_PAYMENT", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", rec, "MERCHANT", ch, "NORMAL_EXPENSE", 0, 0, "NONE", "Food", "Initial payment")
                gap_s = int(rng.integers(25, 280))
                add_txn(wid, base_ts + timedelta(seconds=gap_s), amt, "MERCHANT_PAYMENT", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", rec, "MERCHANT", ch, "DUPLICATE_CANDIDATE", 1, 0, "CHECK_DUPLICATE", "Food",
                        f"Duplicate candidate ({gap_s}s after prior identical payment)")
                made += 2
                continue

            if sc == "SHORT_INTERVAL_BURST" and target_w - made >= 3:
                base_ts = _active_ts(day_dt, s_hr, e_hr, rng)
                burst_n = 3
                for b in range(burst_n):
                    amt = _round_amt(rng.uniform(avg * 0.4, avg * 1.4), rng)
                    rec = f"SIM_BURST_{idx_w}_{d}_{b}"
                    ts_b = base_ts + timedelta(seconds=int(b * rng.integers(55, 160)))
                    add_txn(wid, ts_b, amt, "P2P_TRANSFER", "DEBIT", "SUCCESS",
                            f"SIM_{wid}", rec, "UNKNOWN", "UPI", "SHORT_INTERVAL_BURST", 1, 1,
                            "VERIFY_WITH_BANK", "Other", f"Rapid burst debit #{b + 1} within 10 min")
                    made += 1
                continue

            if sc == "NORMAL_INCOME":
                amt = _round_amt(rng.uniform(120, avg * 1.8), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "TIP_INCOME", "CREDIT", "SUCCESS",
                        f"SIM_CUST_{int(rng.integers(100, 999))}", f"SIM_{wid}", "PLATFORM", ch,
                        sc, 0, 0, "NONE", "Delivery Platform", "Normal incoming payment")
            elif sc == "NORMAL_EXPENSE":
                amt = _round_amt(rng.uniform(30, avg * 1.1), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "MERCHANT_PAYMENT", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", str(rng.choice(wm["known_food"] + wm["known_p2p"])), "MERCHANT", ch,
                        sc, 0, 0, "NONE", "Grocery", "Routine daily expense")
            elif sc == "DELIVERY_INCOME":
                amt = _round_amt(rng.uniform(220, wm["daily_income"] * 0.75), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "DELIVERY_PAYOUT", "CREDIT", "SUCCESS",
                        str(rng.choice(wm["platforms"])), f"SIM_{wid}", "PLATFORM", ch,
                        sc, 0, 0, "NONE", "Delivery Platform", "Delivery platform payout")
            elif sc == "CAB_AUTO_EARNINGS":
                amt = _round_amt(rng.uniform(180, wm["daily_income"] * 0.8), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "RIDE_FARE", "CREDIT", "SUCCESS",
                        str(rng.choice(wm["platforms"])), f"SIM_{wid}", "PLATFORM", ch,
                        sc, 0, 0, "NONE", "Transport", "Cab/auto ride fare settlement")
            elif sc == "FUEL_EXPENSE":
                # Informed by UPI 2024 Fuel category (~median ₹1,037 for cars, lower for 2-wheelers)
                hi = 1400 if wm["category"] == "cab_auto_driver" else 480
                amt = _round_amt(rng.uniform(120, hi), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "FUEL", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", str(rng.choice(wm["known_fuel"])), "MERCHANT", ch,
                        sc, 0, 0, "NONE", "Fuel", "Fuel station refill")
            elif sc == "FOOD_EXPENSE":
                # Informed by UPI 2024 Food category (low-to-mid shift meal amounts)
                amt = _round_amt(rng.uniform(35, 360), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "FOOD", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", str(rng.choice(wm["known_food"])), "MERCHANT", ch,
                        sc, 0, 0, "NONE", "Food", "Meal or refreshment")
            elif sc == "UTILITY_PAYMENT":
                amt = _round_amt(rng.uniform(199, 2400), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "UTILITY", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", str(rng.choice(wm["known_biller"])), "BILLER", ch,
                        sc, 0, 0, "NONE", "Utilities", "Recurring utility/recharge bill")
            elif sc == "PENDING_TRANSACTION":
                amt = _round_amt(rng.uniform(90, avg * 1.4), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "MERCHANT_PAYMENT", "DEBIT", "PENDING",
                        f"SIM_{wid}", str(rng.choice(wm["known_biller"] + wm["known_fuel"])), "MERCHANT", "UPI",
                        sc, 0, 0, "MONITOR_STATUS", "Other", "Awaiting bank/PSP settlement confirmation")
            elif sc == "FAILED_TRANSACTION":
                amt = _round_amt(rng.uniform(50, avg * 1.5), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "P2P_TRANSFER", "DEBIT", "FAILED",
                        f"SIM_{wid}", str(rng.choice(wm["known_p2p"] + wm["known_food"])), "PERSON", "UPI",
                        sc, 0, 0, "RETRY_OR_CHECK", "Other", "Payment failed due to timeout/insufficient response")
            elif sc == "REVERSED_TRANSACTION":
                amt = _round_amt(rng.uniform(80, avg * 1.8), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "MERCHANT_PAYMENT", "DEBIT", "REVERSED",
                        f"SIM_{wid}", str(rng.choice(wm["known_food"] + wm["known_fuel"])), "MERCHANT", "UPI",
                        sc, 0, 0, "VERIFY_SETTLEMENT", "Other", "Debited amount reversed automatically")
            elif sc == "NORMAL_HIGH_VALUE":
                amt = _round_amt(rng.uniform(max(avg * 3.5, 2500), max(avg * 8.5, 9500)), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "RENT", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", str(rng.choice(wm["known_high"])), "BILLER", "BANK_TRANSFER",
                        sc, 0, 0, "NONE", "Rent", "Known recurring high-value rent/EMI/repair")
            elif sc == "NEW_RECIPIENT_PAYMENT":
                amt = _round_amt(rng.uniform(avg * 0.8, avg * 2.5), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "P2P_TRANSFER", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", f"SIM_NEW_{idx_w}_{d}_{made}", "PERSON", "UPI",
                        sc, 1, 0, "REVIEW_TRANSACTION", "Other", "First-time unseen recipient payment")
            elif sc == "UNUSUAL_TIMING":
                amt = _round_amt(rng.uniform(avg * 0.7, avg * 2.2), rng)
                add_txn(wid, _night_ts(day_dt, rng), amt, "P2P_TRANSFER", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", str(rng.choice(wm["known_p2p"] + [f"SIM_LATE_{idx_w}_{made}"])), "PERSON", "UPI",
                        sc, 1, 0, "REVIEW_TRANSACTION", "Other", "Late-night debit outside active shift hours")
            elif sc == "HIGH_VALUE_DEBIT_UNUSUAL":
                amt = _round_amt(rng.uniform(avg * 4.2, avg * 11.0), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "P2P_TRANSFER", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", f"SIM_UNK_HI_{idx_w}_{made}", "UNKNOWN", "UPI",
                        sc, 1, 1, "VERIFY_WITH_BANK", "Other", "Unusually high debit (>=4x avg) to unseen recipient")
            elif sc == "UNRECOGNIZED_DEBIT_REPORT":
                amt = _round_amt(rng.uniform(avg * 2.5, avg * 7.5), rng)
                add_txn(wid, _active_ts(day_dt, s_hr, e_hr, rng), amt, "MERCHANT_PAYMENT", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", f"SIM_UNREC_{idx_w}_{made}", "UNKNOWN", "UPI",
                        sc, 1, 1, "REPORT_UNAUTHORIZED", "Other", "Debit marked unrecognized in synthetic test")
            else:  # SUSPICIOUS_PATTERN_COMBO
                amt = _round_amt(rng.uniform(avg * 4.5, avg * 12.0), rng)
                add_txn(wid, _night_ts(day_dt, rng), amt, "P2P_TRANSFER", "DEBIT", "SUCCESS",
                        f"SIM_{wid}", f"SIM_SUSP_{idx_w}_{made}", "UNKNOWN", "UPI",
                        sc, 1, 1, "REPORT_UNAUTHORIZED", "Other", "High amount + unseen recipient + unusual hour")

            made += 1

    df = pd.DataFrame(txns)
    df.sort_values(["worker_id", "transaction_timestamp", "transaction_id"], inplace=True)
    df.reset_index(drop=True, inplace=True)
    return df


def main():
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(SEED)

    print(f"Generating {WORKER_COUNT:,} synthetic gig-worker profiles (seed={SEED})...")
    profiles_df, worker_meta = generate_profiles(rng)

    print(f"Generating ~{TARGET_TXNS:,} synthetic gig-worker transactions...")
    txns_df = generate_transactions(rng, profiles_df, worker_meta)

    counts = txns_df["scenario_type"].value_counts().to_dict()
    scenario_rows = []
    for s_name, direction, status, anom, susp, action, desc in SCENARIO_SPECS:
        cnt = int(counts.get(s_name, 0))
        scenario_rows.append({
            "scenario_type": s_name,
            "default_direction": direction,
            "default_status": status,
            "anomaly_label": anom,
            "fraud_suspicion_label": susp,
            "expected_action": action,
            "generated_count": cnt,
            "pct_of_dataset": round(cnt / len(txns_df) * 100, 4),
            "rule_description": desc,
        })
    scenarios_df = pd.DataFrame(scenario_rows)

    p_path = OUT_DIR / "gig_worker_profiles.csv"
    t_path = OUT_DIR / "gig_worker_transactions.csv"
    s_path = OUT_DIR / "gig_worker_scenarios.csv"

    profiles_df.to_csv(p_path, index=False)
    txns_df.to_csv(t_path, index=False)
    scenarios_df.to_csv(s_path, index=False)

    print(f"Saved {len(profiles_df):,} profiles -> {p_path}")
    print(f"Saved {len(txns_df):,} transactions -> {t_path}")
    print(f"Saved {len(scenarios_df)} scenarios -> {s_path}")
    print(f"Anomaly count: {int(txns_df['anomaly_label'].sum()):,} ({txns_df['anomaly_label'].mean()*100:.2f}%)")
    print(f"Fraud suspicion count: {int(txns_df['fraud_suspicion_label'].sum()):,} ({txns_df['fraud_suspicion_label'].mean()*100:.2f}%)")
    print("Status distribution:", txns_df["transaction_status"].value_counts().to_dict())
    ravi_today = txns_df[(txns_df["worker_id"] == "WK0001") & (txns_df["transaction_timestamp"].str.startswith("2026-12-20"))]
    print(f"Ravi (WK0001) today count: {len(ravi_today)}, credits: INR {ravi_today[ravi_today['transaction_direction']=='CREDIT']['amount'].sum():.2f}, debits: INR {ravi_today[ravi_today['transaction_direction']=='DEBIT']['amount'].sum():.2f}")


if __name__ == "__main__":
    main()
