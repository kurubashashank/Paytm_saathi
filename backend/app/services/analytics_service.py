from __future__ import annotations

from collections import defaultdict
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.core.config import get_settings
from app.db.models import ensure_utc

IST = timezone(timedelta(hours=5, minutes=30))


def _resolve_anchor_date(db: Database, user_id: str) -> date:
    """Use configured demo anchor date (2026-12-20) or latest transaction date for the user."""
    settings = get_settings()
    try:
        configured = date.fromisoformat(settings.demo_anchor_date)
    except ValueError:
        configured = date(2026, 12, 20)

    latest_doc = db["transactions"].find_one(
        {"user_id": user_id, "transaction_timestamp": {"$ne": None}},
        sort=[("transaction_timestamp", DESCENDING)],
    )
    if not latest_doc or latest_doc.get("transaction_timestamp") is None:
        return configured
    latest_ts = ensure_utc(latest_doc["transaction_timestamp"])
    assert latest_ts is not None
    return max(latest_ts.astimezone(IST).date(), configured)


def _date_bounds_utc(start_d: date, end_d: date) -> tuple[datetime, datetime]:
    start_ist = datetime.combine(start_d, time.min, tzinfo=IST)
    end_ist = datetime.combine(end_d, time.max, tzinfo=IST)
    return start_ist.astimezone(timezone.utc), end_ist.astimezone(timezone.utc)


def compute_summary_for_range(db: Database, user_id: str, start_d: date, end_d: date) -> dict[str, Any]:
    s_utc, e_utc = _date_bounds_utc(start_d, end_d)
    raw_txns = list(
        db["transactions"]
        .find(
            {
                "user_id": user_id,
                "transaction_timestamp": {
                    "$gte": s_utc - timedelta(days=1),
                    "$lte": e_utc + timedelta(days=1),
                },
            }
        )
        .sort([("transaction_timestamp", DESCENDING)])
    )
    txns = []
    for t in raw_txns:
        ts = ensure_utc(t.get("transaction_timestamp"))
        if ts is None:
            continue
        d_ist = ts.astimezone(IST).date()
        if start_d <= d_ist <= end_d:
            txns.append(t)

    credits = Decimal("0.00")
    debits = Decimal("0.00")
    incoming_cnt = 0
    outgoing_cnt = 0
    pending_cnt = 0
    failed_cnt = 0
    reversed_cnt = 0
    attention_cnt = 0
    high_priority_cnt = 0
    by_category: dict[str, Decimal] = defaultdict(Decimal)
    by_status: dict[str, int] = defaultdict(int)
    by_day: dict[str, dict[str, float]] = {}

    cur = start_d
    while cur <= end_d:
        by_day[cur.isoformat()] = {"date": cur.isoformat(), "income": 0.0, "expense": 0.0, "count": 0}
        cur += timedelta(days=1)

    for t in txns:
        st = (t.get("transaction_status") or "UNKNOWN").upper()
        dr = (t.get("transaction_direction") or "").upper()
        amt = Decimal(str(t["amount"]))
        by_status[st] += 1
        if st == "PENDING":
            pending_cnt += 1
        elif st == "FAILED":
            failed_cnt += 1
        elif st == "REVERSED":
            reversed_cnt += 1

        if t.get("risk_level") == "REQUIRES_ATTENTION":
            attention_cnt += 1
        elif t.get("risk_level") == "HIGH_PRIORITY":
            high_priority_cnt += 1

        ts = ensure_utc(t.get("transaction_timestamp"))
        day_key = None
        if ts is not None:
            day_key = ts.astimezone(IST).date().isoformat()
            if day_key in by_day:
                by_day[day_key]["count"] += 1

        if dr == "CREDIT":
            incoming_cnt += 1
            if st == "SUCCESS":
                credits += amt
                if day_key in by_day:
                    by_day[day_key]["income"] = round(by_day[day_key]["income"] + float(amt), 2)
        elif dr == "DEBIT":
            outgoing_cnt += 1
            if st == "SUCCESS":
                debits += amt
                cat = t.get("merchant_category") or "Other"
                by_category[cat] += amt
                if day_key in by_day:
                    by_day[day_key]["expense"] = round(by_day[day_key]["expense"] + float(amt), 2)

    open_alerts = int(db["alerts"].count_documents({"user_id": user_id, "status": "OPEN"}))
    open_grievances = int(db["grievances"].count_documents({"user_id": user_id, "status": {"$ne": "RESOLVED_DEMO"}}))

    user = db["users"].find_one({"id": user_id})
    first_name = (user["display_name"].split()[0] if user and user.get("display_name") else "Partner")

    briefing = (
        f"Good evening, {first_name}. "
        f"You received ₹{credits:,.2f} and spent ₹{debits:,.2f} across {len(txns)} recorded transactions "
        f"({start_d.isoformat()} to {end_d.isoformat()}). "
    )
    flagged_total = attention_cnt + high_priority_cnt
    if flagged_total > 0:
        briefing += f"{flagged_total} transaction(s) in this period require your attention."
    else:
        briefing += "No unusual transactions were flagged in this period."

    return {
        "user_id": user_id,
        "start_date": start_d.isoformat(),
        "end_date": end_d.isoformat(),
        "total_income": float(credits),
        "total_expense": float(debits),
        "net_recorded_activity": float(credits - debits),
        "total_transactions": len(txns),
        "incoming_transactions": incoming_cnt,
        "outgoing_transactions": outgoing_cnt,
        "pending_transactions": pending_cnt,
        "failed_transactions": failed_cnt,
        "reversed_transactions": reversed_cnt,
        "requiring_attention_count": flagged_total,
        "high_priority_count": high_priority_cnt,
        "open_alerts_total": open_alerts,
        "open_grievances_total": open_grievances,
        "status_distribution": dict(by_status),
        "spending_by_category": [
            {"category": k, "amount": float(v)}
            for k, v in sorted(by_category.items(), key=lambda x: -x[1])
        ],
        "daily_series": list(by_day.values()),
        "daily_briefing": briefing,
        "balance_disclaimer": "Totals reflect available recorded transactions only — not your live bank account balance.",
        "data_provenance_note": "Demo records are SYNTHETIC unless uploaded by you.",
    }


def get_daily_analytics(db: Database, user_id: str, target_date: date | None = None) -> dict[str, Any]:
    d = target_date or _resolve_anchor_date(db, user_id)
    return compute_summary_for_range(db, user_id, d, d)


def get_weekly_analytics(db: Database, user_id: str, end_date: date | None = None) -> dict[str, Any]:
    ed = end_date or _resolve_anchor_date(db, user_id)
    return compute_summary_for_range(db, user_id, ed - timedelta(days=6), ed)


def get_monthly_analytics(db: Database, user_id: str, end_date: date | None = None) -> dict[str, Any]:
    ed = end_date or _resolve_anchor_date(db, user_id)
    return compute_summary_for_range(db, user_id, ed - timedelta(days=29), ed)


WORK_INCOME_TYPES = {"DELIVERY_PAYOUT", "RIDE_FARE", "SERVICE_FEE", "TIP_INCOME"}
WORK_EXPENSE_CATS = {"Fuel", "Transport", "Repair", "Telecom"}


def _pct_change(curr: float, prev: float) -> float | None:
    if prev <= 0:
        return None
    return round((curr - prev) / prev * 100.0, 1)


def get_gig_worker_overview(db: Database, user_id: str, end_date: date | None = None) -> dict[str, Any]:
    """
    Comprehensive Phase 3 Gig-Worker Financial Analytics.
    Clearly distinguishes:
      - confirmed work-related income vs unverified incoming transfers
      - recorded net cash flow vs actual accounting/business profit
      - fuel, food, and other work-related expenses
      - week-over-week & month-over-month comparisons
      - pending payouts, income deviation, and bilingual Telugu/English briefings
    """
    ed = end_date or _resolve_anchor_date(db, user_id)
    daily = compute_summary_for_range(db, user_id, ed, ed)
    weekly = compute_summary_for_range(db, user_id, ed - timedelta(days=6), ed)
    prev_week = compute_summary_for_range(db, user_id, ed - timedelta(days=13), ed - timedelta(days=7))
    monthly = compute_summary_for_range(db, user_id, ed - timedelta(days=29), ed)
    prev_month = compute_summary_for_range(db, user_id, ed - timedelta(days=59), ed - timedelta(days=30))

    all_txns = list(
        db["transactions"].find({"user_id": user_id}).sort([("transaction_timestamp", DESCENDING)])
    )

    week_start = ed - timedelta(days=6)
    month_start = ed - timedelta(days=29)

    fuel_week = Decimal("0.00")
    food_week = Decimal("0.00")
    other_work_week = Decimal("0.00")
    fuel_month = Decimal("0.00")
    food_month = Decimal("0.00")
    other_work_month = Decimal("0.00")
    delivery_income_month = Decimal("0.00")

    confirmed_work_income_month = Decimal("0.00")
    unverified_income_month = Decimal("0.00")
    income_sources_map: dict[str, Decimal] = defaultdict(Decimal)
    pending_payouts_list: list[dict[str, Any]] = []
    pending_total = Decimal("0.00")
    pending_credit_total = Decimal("0.00")

    for t in all_txns:
        ts = ensure_utc(t.get("transaction_timestamp"))
        if ts is None:
            continue
        d_ist = ts.astimezone(IST).date()
        amt = Decimal(str(t["amount"]))
        st = (t.get("transaction_status") or "UNKNOWN").upper()
        dr = (t.get("transaction_direction") or "").upper()
        tx_type = (t.get("transaction_type") or "").upper()
        cat = t.get("merchant_category") or "Other"

        if st == "PENDING":
            pending_total += amt
            if dr == "CREDIT":
                pending_credit_total += amt
            pending_payouts_list.append({
                "transaction_id": t["transaction_id"],
                "amount": float(amt),
                "direction": dr,
                "transaction_type": tx_type,
                "recipient_id": t.get("recipient_id"),
                "date_ist": d_ist.isoformat(),
                "verification_level": t.get("verification_level"),
                "note": t.get("note"),
            })

        if month_start <= d_ist <= ed and st == "SUCCESS":
            if dr == "CREDIT":
                if tx_type in WORK_INCOME_TYPES:
                    confirmed_work_income_month += amt
                    if tx_type == "DELIVERY_PAYOUT":
                        delivery_income_month += amt
                    label = tx_type.replace("_", " ").title()
                else:
                    unverified_income_month += amt
                    label = "Unverified Incoming Transfer"
                income_sources_map[label] += amt
            elif dr == "DEBIT":
                if cat == "Fuel" or tx_type == "FUEL":
                    fuel_month += amt
                    if d_ist >= week_start:
                        fuel_week += amt
                elif cat == "Food" or tx_type == "FOOD":
                    food_month += amt
                    if d_ist >= week_start:
                        food_week += amt
                elif cat in WORK_EXPENSE_CATS or tx_type in {"RECHARGE", "REPAIR"}:
                    other_work_month += amt
                    if d_ist >= week_start:
                        other_work_week += amt

    month_days = monthly["daily_series"]
    active_earning_days = [d for d in month_days if d["income"] > 0]
    avg_daily_earnings = round(sum(d["income"] for d in active_earning_days) / len(active_earning_days), 2) if active_earning_days else 0.0
    highest_day = max(month_days, key=lambda d: d["income"]) if month_days else {"date": ed.isoformat(), "income": 0.0}

    wp = db["worker_profiles"].find_one({"worker_id": user_id})
    baseline_daily = float(wp["typical_daily_income"]) if (wp and wp.get("typical_daily_income")) else avg_daily_earnings
    income_dev_pct = _pct_change(daily["total_income"], baseline_daily) if baseline_daily > 0 else None

    user = db["users"].find_one({"id": user_id})
    first_name = user["display_name"].split()[0] if (user and user.get("display_name")) else "Partner"
    open_alerts = daily["open_alerts_total"]

    briefing_en = (
        f"Good evening, {first_name}. Today you recorded ₹{daily['total_income']:,.2f} in earnings "
        f"and ₹{daily['total_expense']:,.2f} in expenses. "
        f"This week: ₹{weekly['total_income']:,.2f} earned, ₹{fuel_week:,.2f} fuel. "
        f"{len(pending_payouts_list)} pending transaction(s) (₹{pending_total:,.2f}). "
        f"{open_alerts} open alert(s) need review."
    )
    briefing_te = (
        f"Namaskaram {first_name}. Ee roju mee recorded earnings ₹{daily['total_income']:,.2f}, "
        f"kharchulu ₹{daily['total_expense']:,.2f}. "
        f"Ee vaaram earnings ₹{weekly['total_income']:,.2f}, fuel kharchu ₹{fuel_week:,.2f}. "
        f"{len(pending_payouts_list)} pending transaction(s) (₹{pending_total:,.2f}). "
        f"{open_alerts} alert(s) review cheyyandi."
    )

    return {
        "anchor_date": ed.isoformat(),
        "today": {
            "earnings": daily["total_income"],
            "expenses": daily["total_expense"],
            "net_cash_flow": daily["net_recorded_activity"],
            "transactions": daily["total_transactions"],
        },
        "weekly": {
            "earnings": weekly["total_income"],
            "expenses": weekly["total_expense"],
            "net_cash_flow": weekly["net_recorded_activity"],
            "transactions": weekly["total_transactions"],
            "fuel_expense": float(fuel_week),
            "food_expense": float(food_week),
            "other_work_expenses": float(other_work_week),
            "total_work_related_expense": float(fuel_week + food_week + other_work_week),
        },
        "monthly": {
            "earnings": monthly["total_income"],
            "expenses": monthly["total_expense"],
            "net_cash_flow": monthly["net_recorded_activity"],
            "transactions": monthly["total_transactions"],
            "fuel_expense": float(fuel_month),
            "food_expense": float(food_month),
            "other_work_expenses": float(other_work_month),
            "total_work_related_expense": float(fuel_month + food_month + other_work_month),
            "delivery_income": float(delivery_income_month),
            "confirmed_work_income": float(confirmed_work_income_month),
            "unverified_income": float(unverified_income_month),
        },
        "comparisons": {
            "week_over_week": {
                "current_earnings": weekly["total_income"],
                "previous_earnings": prev_week["total_income"],
                "earnings_change_pct": _pct_change(weekly["total_income"], prev_week["total_income"]),
                "current_expenses": weekly["total_expense"],
                "previous_expenses": prev_week["total_expense"],
                "expenses_change_pct": _pct_change(weekly["total_expense"], prev_week["total_expense"]),
            },
            "month_over_month": {
                "current_earnings": monthly["total_income"],
                "previous_earnings": prev_month["total_income"],
                "earnings_change_pct": _pct_change(monthly["total_income"], prev_month["total_income"]),
                "current_expenses": monthly["total_expense"],
                "previous_expenses": prev_month["total_expense"],
                "expenses_change_pct": _pct_change(monthly["total_expense"], prev_month["total_expense"]),
            },
        },
        "insights": {
            "average_daily_earnings": avg_daily_earnings,
            "active_earning_days_30d": len(active_earning_days),
            "highest_earning_day": {"date": highest_day["date"], "amount": highest_day["income"]},
            "baseline_daily_income": baseline_daily,
            "today_income_deviation_pct": income_dev_pct,
        },
        "income_source_breakdown": [
            {"source": k, "amount": float(v), "verified_work_source": k != "Unverified Incoming Transfer"}
            for k, v in sorted(income_sources_map.items(), key=lambda x: -x[1])
        ],
        "pending_payouts": {
            "count": len(pending_payouts_list),
            "total_amount": float(pending_total),
            "pending_credits_amount": float(pending_credit_total),
            "items": pending_payouts_list[:10],
        },
        "daily_briefing_en": briefing_en,
        "daily_briefing_te": briefing_te,
        "profit_disclaimer": (
            "Recorded net cash flow reflects available incoming minus outgoing transactions only — "
            "it is NOT accounting or business profit (cash expenses, taxes, depreciation, and offline income may be excluded)."
        ),
        "open_alerts_total": open_alerts,
    }
