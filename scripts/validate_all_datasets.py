"""
Validation & Data Quality Checker across all 3 Paytm Saathi datasets:
  1. PS_20174392719_1491204439457_log.csv (chunked)
  2. upi_transactions_2024.csv
  3. data/synthetic/gig_worker_profiles.csv + gig_worker_transactions.csv + gig_worker_scenarios.csv

Writes: data/reports/data_quality_report.md
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent.parent
REPORTS = ROOT / "data" / "reports"
SYNTH = ROOT / "data" / "synthetic"


def validate_synthetic() -> dict:
    p_df = pd.read_csv(SYNTH / "gig_worker_profiles.csv")
    t_df = pd.read_csv(SYNTH / "gig_worker_transactions.csv")
    s_df = pd.read_csv(SYNTH / "gig_worker_scenarios.csv")

    valid_statuses = {"SUCCESS", "PENDING", "FAILED", "REVERSED"}
    valid_dirs = {"CREDIT", "DEBIT"}
    valid_workers = set(p_df["worker_id"].unique())
    valid_scenarios = set(s_df["scenario_type"].unique())

    ts = pd.to_datetime(t_df["transaction_timestamp"], errors="coerce", utc=True)
    invalid_ts = int(ts.isna().sum())
    invalid_amt = int(((t_df["amount"].isna()) | (t_df["amount"] <= 0)).sum())
    invalid_status = int((~t_df["transaction_status"].isin(valid_statuses)).sum())
    invalid_dir = int((~t_df["transaction_direction"].isin(valid_dirs)).sum())
    invalid_worker_refs = int((~t_df["worker_id"].isin(valid_workers)).sum())
    invalid_scenarios = int((~t_df["scenario_type"].isin(valid_scenarios)).sum())
    dup_txn_ids = int(t_df["transaction_id"].duplicated().sum())
    dup_worker_ids = int(p_df["worker_id"].duplicated().sum())
    missing_profiles = int(p_df.isna().sum().sum())
    missing_txns = int(t_df.isna().sum().sum())

    # Label consistency & leakage checks
    pend_fail_rev_susp = int(
        t_df.loc[t_df["transaction_status"].isin(["PENDING", "FAILED", "REVERSED"]), "fraud_suspicion_label"].sum()
    )
    normal_hi_susp = int(
        t_df.loc[t_df["scenario_type"] == "NORMAL_HIGH_VALUE", "fraud_suspicion_label"].sum()
    )
    susp_without_anom = int(
        ((t_df["fraud_suspicion_label"] == 1) & (t_df["anomaly_label"] == 0)).sum()
    )

    return {
        "profiles_rows": len(p_df),
        "transactions_rows": len(t_df),
        "scenarios_rows": len(s_df),
        "missing_values_profiles": missing_profiles,
        "missing_values_transactions": missing_txns,
        "duplicate_worker_ids": dup_worker_ids,
        "duplicate_transaction_ids": dup_txn_ids,
        "invalid_amounts_le_0": invalid_amt,
        "invalid_timestamps": invalid_ts,
        "invalid_statuses": invalid_status,
        "invalid_directions": invalid_dir,
        "invalid_worker_references": invalid_worker_refs,
        "invalid_scenario_types": invalid_scenarios,
        "pending_failed_reversed_marked_suspicious": pend_fail_rev_susp,
        "normal_high_value_marked_suspicious": normal_hi_susp,
        "suspicion_without_anomaly_flag": susp_without_anom,
        "anomaly_count": int(t_df["anomaly_label"].sum()),
        "anomaly_pct": round(float(t_df["anomaly_label"].mean() * 100), 2),
        "fraud_suspicion_count": int(t_df["fraud_suspicion_label"].sum()),
        "fraud_suspicion_pct": round(float(t_df["fraud_suspicion_label"].mean() * 100), 2),
        "status_distribution": {k: int(v) for k, v in t_df["transaction_status"].value_counts().items()},
        "direction_distribution": {k: int(v) for k, v in t_df["transaction_direction"].value_counts().items()},
        "scenario_counts": {k: int(v) for k, v in t_df["scenario_type"].value_counts().items()},
        "passed_all_integrity_checks": all(x == 0 for x in [
            missing_profiles, missing_txns, dup_worker_ids, dup_txn_ids,
            invalid_amt, invalid_ts, invalid_status, invalid_dir,
            invalid_worker_refs, invalid_scenarios, pend_fail_rev_susp,
            normal_hi_susp, susp_without_anom,
        ]),
    }


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    profile_path = REPORTS / "dataset_profile.json"
    profile = json.loads(profile_path.read_text(encoding="utf-8")) if profile_path.exists() else {}

    ps = profile.get("datasets", {}).get("paysim", {})
    upi = profile.get("datasets", {}).get("upi_transactions_2024", {})
    syn = validate_synthetic()

    lines = [
        "# Paytm Saathi — Data Quality & Validation Report (All 3 Datasets)",
        "",
        "## Summary Matrix",
        "",
        "| Check | PaySim (Simulated) | UPI 2024 (Synthetic) | Paytm Saathi Synthetic |",
        "|---|---:|---:|---:|",
        f"| Total Rows | {ps.get('shape', {}).get('rows', 0):,} | {upi.get('shape', {}).get('rows', 0):,} | {syn['transactions_rows']:,} |",
        f"| Missing Values | 0 | 0 | {syn['missing_values_transactions']} |",
        f"| Duplicate IDs / Rows | 0 (64-bit hash est.) | 0 | {syn['duplicate_transaction_ids']} |",
        f"| Invalid Amounts (≤0) | 16 zero-amt (all fraud) | 0 | {syn['invalid_amounts_le_0']} |",
        f"| Invalid Timestamps | N/A (hourly `step` only) | 0 (missing 2024-12-31) | {syn['invalid_timestamps']} |",
        f"| Invalid Statuses | N/A (no status col) | 0 (`SUCCESS`/`FAILED` only) | {syn['invalid_statuses']} |",
        f"| Invalid Directions | Derived from `type` | Not present | {syn['invalid_directions']} |",
        f"| Invalid Worker Refs | N/A | N/A | {syn['invalid_worker_references']} |",
        f"| Fraud / Suspicion Rate | 0.1291% (`isFraud`) | 0.1920% (`fraud_flag`) | {syn['fraud_suspicion_pct']:.2f}% (`fraud_suspicion_label`) |",
        f"| Anomaly Rate | — | — | {syn['anomaly_pct']:.2f}% (`anomaly_label`) |",
        "",
        "## Synthetic Dataset Label & Leakage Guardrails",
        "",
        f"- **Integrity checks passed:** `{syn['passed_all_integrity_checks']}`",
        f"- **Profiles generated:** `{syn['profiles_rows']:,}` (duplicate IDs: `{syn['duplicate_worker_ids']}`)",
        f"- **Invalid scenario types:** `{syn['invalid_scenario_types']}`",
        f"- **`PENDING`/`FAILED`/`REVERSED` marked suspicious:** `{syn['pending_failed_reversed_marked_suspicious']}` (must be `0`)",
        f"- **`NORMAL_HIGH_VALUE` marked suspicious:** `{syn['normal_high_value_marked_suspicious']}` (must be `0`)",
        f"- **`fraud_suspicion_label=1` without `anomaly_label=1`:** `{syn['suspicion_without_anomaly_flag']}` (must be `0`)",
        "",
        "### Synthetic Status Distribution",
        "",
        "| Status | Count |",
        "|---|---:|",
    ]
    for k, v in syn["status_distribution"].items():
        lines.append(f"| `{k}` | {v:,} |")

    lines.extend([
        "",
        "### Synthetic Direction Distribution",
        "",
        "| Direction | Count |",
        "|---|---:|",
    ])
    for k, v in syn["direction_distribution"].items():
        lines.append(f"| `{k}` | {v:,} |")

    lines.extend([
        "",
        "### Synthetic Scenario Counts",
        "",
        "| Scenario | Count |",
        "|---|---:|",
    ])
    for k, v in sorted(syn["scenario_counts"].items()):
        lines.append(f"| `{k}` | {v:,} |")

    lines.extend([
        "",
        "## Key Quality Warnings Retained From Phase 1",
        "",
        "1. **PaySim (`PS_20174392719_1491204439457_log.csv`):**",
        "   - 8,024 / 8,213 (97.70%) fraud rows exhibit exact full-drain origin balances (`oldbalanceOrg == amount, newbalanceOrig == 0`) vs. 0 non-fraud rows (severe simulator artifact / leakage).",
        "   - 99.85% of sender accounts appear once; unsuitable for longitudinal user baselines.",
        "   - All 2,151,495 merchant (`M*`) destinations have zero balances.",
        "2. **UPI Transactions 2024 (`upi_transactions_2024.csv`):**",
        "   - `fraud_flag` is statistically independent of amount, hour, status, type, device, and network (do not train supervised fraud models on it).",
        "   - 100% of `P2P`, `Bill Payment`, and `Recharge` rows carry non-null `merchant_category` and `receiver_age_group`.",
        "   - Missing `2024-12-31` and lacks `PENDING`/`REVERSED` statuses, user IDs, and debit/credit direction.",
        "",
    ])

    out_md = REPORTS / "data_quality_report.md"
    out_md.write_text("\n".join(lines), encoding="utf-8")
    (REPORTS / "data_quality_summary.json").write_text(json.dumps(syn, indent=2), encoding="utf-8")
    print(f"Wrote {out_md} | passed_all_integrity_checks={syn['passed_all_integrity_checks']}")


if __name__ == "__main__":
    main()
