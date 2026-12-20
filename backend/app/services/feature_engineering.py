"""
Leak-Free Feature Engineering Service for Paytm Saathi.

All features for a target transaction use ONLY information strictly PRIOR
to (or at the moment of) that transaction's timestamp — never future rows
and never target labels.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Any, Iterable

import numpy as np
import pandas as pd


def parse_active_hours(active_hours: str | None) -> tuple[int, int]:
    """Parse 'HH:MM-HH:MM' into (start_hour, end_hour). Default 07:00-22:00."""
    if not active_hours or "-" not in active_hours:
        return (7, 22)
    try:
        start_s, end_s = active_hours.split("-", 1)
        return (int(start_s.split(":")[0]), int(end_s.split(":")[0]))
    except (ValueError, IndexError):
        return (7, 22)


def is_hour_outside_active(hour: int, start_hr: int, end_hr: int) -> bool:
    if start_hr <= end_hr:
        return hour < start_hr or hour >= end_hr
    # Overnight shift wrap
    return end_hr <= hour < start_hr


def _to_ist_hour(ts: datetime | None) -> int | None:
    if ts is None:
        return None
    ist = timezone(timedelta(hours=5, minutes=30))
    if ts.tzinfo is None:
        # DB timestamps are stored in UTC (SQLite strips tzinfo on read) — convert UTC -> IST
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(ist).hour


def compute_transaction_features(
    target: dict[str, Any],
    prior_txns: Iterable[dict[str, Any]],
    worker_profile: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """
    Compute point-in-time, leak-free risk features for a single transaction.

    Parameters
    ----------
    target: canonical transaction dict
    prior_txns: iterable of this worker's OTHER transactions with timestamp <= target timestamp
                (caller or this function strictly filters out target & future records)
    worker_profile: optional worker baseline dict (average_transaction_amount, active_hours, etc.)
    """
    tid = target.get("transaction_id")
    t_ts = target.get("transaction_timestamp")
    if isinstance(t_ts, str):
        t_ts = datetime.fromisoformat(t_ts)
    if t_ts is not None and t_ts.tzinfo is None:
        t_ts = t_ts.replace(tzinfo=timezone.utc)

    amt = float(Decimal(str(target.get("amount", 0))))
    direction = (target.get("transaction_direction") or "").upper()
    recipient = target.get("recipient_id") or ""
    status = (target.get("transaction_status") or "UNKNOWN").upper()

    # Strictly filter prior transactions (no target self-match, no future leakage)
    history: list[dict[str, Any]] = []
    for h in prior_txns:
        if h.get("transaction_id") == tid:
            continue
        h_ts = h.get("transaction_timestamp")
        if isinstance(h_ts, str):
            h_ts = datetime.fromisoformat(h_ts)
        if h_ts is not None and h_ts.tzinfo is None:
            h_ts = h_ts.replace(tzinfo=timezone.utc)
        if t_ts is not None and h_ts is not None and h_ts > t_ts:
            continue
        history.append({**h, "_ts": h_ts})

    debit_amounts = [
        float(h["amount"])
        for h in history
        if (h.get("transaction_direction") or "").upper() == "DEBIT"
        and (h.get("transaction_status") or "").upper() == "SUCCESS"
    ]
    all_amounts = [float(h["amount"]) for h in history]

    if debit_amounts:
        baseline_avg = float(np.mean(debit_amounts))
        baseline_std = float(np.std(debit_amounts)) if len(debit_amounts) > 1 else max(baseline_avg * 0.5, 1.0)
        baseline_source = "historical_debits"
    elif worker_profile and worker_profile.get("average_transaction_amount"):
        baseline_avg = float(worker_profile["average_transaction_amount"])
        baseline_std = max(baseline_avg * 0.5, 1.0)
        baseline_source = "worker_profile_prior"
    elif all_amounts:
        baseline_avg = float(np.mean(all_amounts))
        baseline_std = float(np.std(all_amounts)) if len(all_amounts) > 1 else max(baseline_avg * 0.5, 1.0)
        baseline_source = "historical_all"
    else:
        baseline_avg = 500.0
        baseline_std = 300.0
        baseline_source = "default_fallback"

    baseline_avg = max(baseline_avg, 1.0)
    amount_ratio = amt / baseline_avg
    amount_zscore = (amt - baseline_avg) / max(baseline_std, 1.0)

    # Recipient familiarity (strictly prior)
    prior_recipient_counts: dict[str, int] = {}
    for h in history:
        r = h.get("recipient_id") or ""
        if r and (h.get("transaction_direction") or "").upper() == "DEBIT":
            prior_recipient_counts[r] = prior_recipient_counts.get(r, 0) + 1
    recipient_freq = prior_recipient_counts.get(recipient, 0) if recipient else 0
    new_recipient = bool(direction == "DEBIT" and recipient and recipient_freq == 0)

    # Velocity & duplicate detection windows
    txns_10m = 0
    txns_1h = 0
    dup_candidate = False
    daily_debit_total = 0.0
    daily_credit_total = 0.0
    daily_txn_count = 0

    if t_ts is not None:
        w10 = t_ts - timedelta(minutes=10)
        w5 = t_ts - timedelta(minutes=5)
        w60 = t_ts - timedelta(hours=1)
        ist_day = t_ts.astimezone(timezone(timedelta(hours=5, minutes=30))).date()
        for h in history:
            hts = h["_ts"]
            if hts is None:
                continue
            h_dir = (h.get("transaction_direction") or "").upper()
            h_amt = float(h["amount"])
            h_rec = h.get("recipient_id") or ""
            h_stat = (h.get("transaction_status") or "").upper()

            if h_dir == "DEBIT" and hts >= w10:
                txns_10m += 1
            if hts >= w60:
                txns_1h += 1
            if (
                direction == "DEBIT"
                and h_dir == "DEBIT"
                and hts >= w5
                and recipient
                and h_rec == recipient
                and abs(h_amt - amt) < 0.01
            ):
                dup_candidate = True
            if hts.astimezone(timezone(timedelta(hours=5, minutes=30))).date() == ist_day:
                daily_txn_count += 1
                if h_stat == "SUCCESS":
                    if h_dir == "DEBIT":
                        daily_debit_total += h_amt
                    elif h_dir == "CREDIT":
                        daily_credit_total += h_amt

    # Unusual timing relative to worker declared active hours
    start_hr, end_hr = parse_active_hours((worker_profile or {}).get("active_hours"))
    ist_hour = _to_ist_hour(t_ts)
    unusual_time = bool(
        direction == "DEBIT" and ist_hour is not None and is_hour_outside_active(ist_hour, start_hr, end_hr)
    )
    deep_night = bool(direction == "DEBIT" and ist_hour is not None and 1 <= ist_hour <= 4)

    return {
        "amount": round(amt, 2),
        "average_transaction_amount": round(baseline_avg, 2),
        "baseline_source": baseline_source,
        "amount_deviation_from_baseline": round(amt - baseline_avg, 2),
        "transaction_amount_deviation": round(amount_ratio, 3),
        "amount_zscore": round(amount_zscore, 3),
        "transactions_in_last_10_minutes": txns_10m,
        "transactions_in_last_1_hour": txns_1h,
        "recent_transaction_velocity": txns_10m,
        "new_recipient_indicator": new_recipient,
        "recipient_frequency": recipient_freq,
        "duplicate_candidate_indicator": dup_candidate,
        "unusual_time_indicator": unusual_time,
        "deep_night_indicator": deep_night,
        "daily_debit_total": round(daily_debit_total, 2),
        "daily_credit_total": round(daily_credit_total, 2),
        "daily_transaction_count": daily_txn_count,
        "ist_hour": ist_hour,
        "prior_history_count": len(history),
        "transaction_status": status,
        "transaction_direction": direction,
    }


def build_feature_dataframe(txns_df: pd.DataFrame, profiles_df: pd.DataFrame | None = None) -> pd.DataFrame:
    """
    Fast vectorized leak-free feature builder for offline model evaluation on synthetic data.
    Sorts strictly by (worker_id, transaction_timestamp, transaction_id) before computing shifts/expanding stats.
    """
    df = txns_df.copy()
    df["_ts"] = pd.to_datetime(df["transaction_timestamp"], utc=True, errors="coerce")
    df.sort_values(["worker_id", "_ts", "transaction_id"], inplace=True)
    df.reset_index(drop=True, inplace=True)

    active_map: dict[str, tuple[int, int]] = {}
    profile_avg_map: dict[str, float] = {}
    if profiles_df is not None:
        for _, row in profiles_df.iterrows():
            active_map[row["worker_id"]] = parse_active_hours(row.get("active_hours"))
            profile_avg_map[row["worker_id"]] = float(row.get("average_transaction_amount", 500.0))

    n = len(df)
    avg_base = np.zeros(n, dtype=np.float64)
    amt_ratio = np.zeros(n, dtype=np.float64)
    tx_10m = np.zeros(n, dtype=np.int32)
    tx_1h = np.zeros(n, dtype=np.int32)
    new_rec = np.zeros(n, dtype=np.int8)
    rec_freq = np.zeros(n, dtype=np.int32)
    dup_cand = np.zeros(n, dtype=np.int8)
    unusual_t = np.zeros(n, dtype=np.int8)

    # Process per-worker sequentially for strict zero-leakage correctness
    ts_ns = df["_ts"].astype("int64").to_numpy()
    amts = df["amount"].to_numpy(dtype=np.float64)
    dirs = df["transaction_direction"].to_numpy()
    recs = df["recipient_id"].to_numpy()
    wids = df["worker_id"].to_numpy()
    ist_hours = df["_ts"].dt.tz_convert("Asia/Kolkata").dt.hour.to_numpy()

    ten_min_ns = 10 * 60 * 1_000_000_000
    five_min_ns = 5 * 60 * 1_000_000_000
    one_hr_ns = 60 * 60 * 1_000_000_000

    i = 0
    while i < n:
        wid = wids[i]
        j = i
        while j < n and wids[j] == wid:
            j += 1
        s_hr, e_hr = active_map.get(wid, (7, 22))
        prior_avg = profile_avg_map.get(wid, 500.0)
        debit_sum = 0.0
        debit_cnt = 0
        seen_rec: dict[str, int] = {}
        debit_times: list[int] = []
        all_times: list[int] = []
        # track recent debits (ts, amt, rec) for dup check
        recent_debits: list[tuple[int, float, str]] = []

        left_10 = 0
        left_60 = 0
        left_dup = 0

        for k in range(i, j):
            tk = int(ts_ns[k])
            ak = float(amts[k])
            dk = dirs[k]
            rk = str(recs[k])
            hk = int(ist_hours[k])

            base = (debit_sum / debit_cnt) if debit_cnt >= 3 else prior_avg
            base = max(base, 1.0)
            avg_base[k] = base
            amt_ratio[k] = ak / base

            # 10m debit velocity (prior only)
            while left_10 < len(debit_times) and tk - debit_times[left_10] > ten_min_ns:
                left_10 += 1
            tx_10m[k] = len(debit_times) - left_10

            # 1h all velocity (prior only)
            while left_60 < len(all_times) and tk - all_times[left_60] > one_hr_ns:
                left_60 += 1
            tx_1h[k] = len(all_times) - left_60

            if dk == "DEBIT":
                rf = seen_rec.get(rk, 0)
                rec_freq[k] = rf
                new_rec[k] = 1 if rf == 0 else 0
                unusual_t[k] = 1 if is_hour_outside_active(hk, s_hr, e_hr) else 0

                while left_dup < len(recent_debits) and tk - recent_debits[left_dup][0] > five_min_ns:
                    left_dup += 1
                is_dup = 0
                for d_ts, d_amt, d_rec in recent_debits[left_dup:]:
                    if d_rec == rk and abs(d_amt - ak) < 0.01:
                        is_dup = 1
                        break
                dup_cand[k] = is_dup

                # Update state AFTER scoring (strictly leak-free!)
                seen_rec[rk] = rf + 1
                debit_times.append(tk)
                recent_debits.append((tk, ak, rk))
                debit_sum += ak
                debit_cnt += 1

            all_times.append(tk)
        i = j

    out = pd.DataFrame({
        "transaction_id": df["transaction_id"],
        "worker_id": df["worker_id"],
        "amount": amts,
        "average_transaction_amount": avg_base,
        "transaction_amount_deviation": amt_ratio,
        "transactions_in_last_10_minutes": tx_10m,
        "transactions_in_last_1_hour": tx_1h,
        "new_recipient_indicator": new_rec,
        "recipient_frequency": rec_freq,
        "duplicate_candidate_indicator": dup_cand,
        "unusual_time_indicator": unusual_t,
        "ist_hour": ist_hours,
        "is_debit": (dirs == "DEBIT").astype(np.int8),
        "is_pending_failed_reversed": df["transaction_status"].isin(["PENDING", "FAILED", "REVERSED"]).astype(np.int8),
        "anomaly_label": df["anomaly_label"].to_numpy(dtype=np.int8),
        "fraud_suspicion_label": df["fraud_suspicion_label"].to_numpy(dtype=np.int8),
    })
    return out
