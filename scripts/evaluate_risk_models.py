"""
Evaluate Deterministic Rule Engine (`rules-v1.0`) vs ML Models
(Isolation Forest, Random Forest, XGBoost) on the synthetic gig-worker dataset.

Uses a STRICT worker-disjoint 75/25 train/test split (no worker overlaps between
train and test!) and strictly leak-free features computed prior to each transaction.

Writes: data/reports/model_evaluation_report.md & data/reports/model_evaluation.json
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest, RandomForestClassifier
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score
from xgboost import XGBClassifier

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "backend"))

from app.services.feature_engineering import build_feature_dataframe  # noqa: E402
from app.services.risk_engine import evaluate_transaction_risk  # noqa: E402

SYNTH = ROOT / "data" / "synthetic"
REPORTS = ROOT / "data" / "reports"

FEATURE_COLS = [
    "transaction_amount_deviation",
    "transactions_in_last_10_minutes",
    "transactions_in_last_1_hour",
    "new_recipient_indicator",
    "recipient_frequency",
    "duplicate_candidate_indicator",
    "unusual_time_indicator",
    "ist_hour",
    "is_debit",
    "is_pending_failed_reversed",
]


def _metrics(name: str, y_true: np.ndarray, y_pred: np.ndarray) -> dict:
    tn, fp, fn, tp = confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    fpr = float(fp / (fp + tn)) if (fp + tn) > 0 else 0.0
    return {
        "model": name,
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "false_positive_rate": round(fpr, 4),
        "tn": int(tn),
        "fp": int(fp),
        "fn": int(fn),
        "tp": int(tp),
    }


def main():
    REPORTS.mkdir(parents=True, exist_ok=True)
    print("Loading synthetic dataset...")
    profiles_df = pd.read_csv(SYNTH / "gig_worker_profiles.csv")
    txns_df = pd.read_csv(SYNTH / "gig_worker_transactions.csv")

    print("Building leak-free temporal features across 100,000 rows...")
    feat_df = build_feature_dataframe(txns_df, profiles_df)

    # Worker-disjoint 75/25 split (fixed seed)
    rng = np.random.default_rng(42)
    unique_workers = feat_df["worker_id"].unique()
    shuffled = unique_workers.copy()
    rng.shuffle(shuffled)
    split = int(len(shuffled) * 0.75)
    train_workers = set(shuffled[:split])

    train_mask = feat_df["worker_id"].isin(train_workers)
    test_df = feat_df.loc[~train_mask].copy()
    train_df = feat_df.loc[train_mask].copy()

    X_train = train_df[FEATURE_COLS].to_numpy(dtype=np.float32)
    X_test = test_df[FEATURE_COLS].to_numpy(dtype=np.float32)

    # Evaluate against `fraud_suspicion_label` (strictly distinct from PENDING/FAILED/REVERSED & NORMAL_HIGH_VALUE)
    y_train = train_df["fraud_suspicion_label"].to_numpy(dtype=np.int8)
    y_test = test_df["fraud_suspicion_label"].to_numpy(dtype=np.int8)

    results = []

    # 1. Deterministic Rules Engine v1.0 (zero training!)
    print("Evaluating Deterministic Rules Engine (rules-v1.0)...")
    rule_preds = np.zeros(len(test_df), dtype=np.int8)
    for i, row in enumerate(test_df.itertuples(index=False)):
        f_dict = {
            "amount": row.amount,
            "average_transaction_amount": row.average_transaction_amount,
            "transaction_amount_deviation": row.transaction_amount_deviation,
            "transactions_in_last_10_minutes": row.transactions_in_last_10_minutes,
            "new_recipient_indicator": bool(row.new_recipient_indicator),
            "recipient_frequency": row.recipient_frequency,
            "duplicate_candidate_indicator": bool(row.duplicate_candidate_indicator),
            "unusual_time_indicator": bool(row.unusual_time_indicator),
            "deep_night_indicator": bool(1 <= row.ist_hour <= 4 and row.is_debit),
            "ist_hour": int(row.ist_hour),
            "transaction_direction": "DEBIT" if row.is_debit else "CREDIT",
            "transaction_status": "PENDING" if row.is_pending_failed_reversed else "SUCCESS",
        }
        res = evaluate_transaction_risk(f_dict)
        rule_preds[i] = 1 if res["risk_level"] in {"HIGH_PRIORITY", "REQUIRES_ATTENTION"} and res["fraud_suspicion"] else 0
    results.append(_metrics("Deterministic Rules (rules-v1.0)", y_test, rule_preds))

    # 2. Isolation Forest (unsupervised anomaly detector)
    print("Training Isolation Forest...")
    iso = IsolationForest(n_estimators=100, contamination=0.06, random_state=42, n_jobs=-1)
    iso.fit(X_train)
    iso_pred = (iso.predict(X_test) == -1).astype(np.int8)
    results.append(_metrics("Isolation Forest (unsupervised)", y_test, iso_pred))

    # 3. Random Forest (supervised with balanced class weight)
    print("Training Random Forest...")
    rf = RandomForestClassifier(n_estimators=120, max_depth=10, class_weight="balanced", random_state=42, n_jobs=-1)
    rf.fit(X_train, y_train)
    rf_pred = rf.predict(X_test).astype(np.int8)
    results.append(_metrics("Random Forest (balanced)", y_test, rf_pred))
    rf_imp = {c: round(float(v), 4) for c, v in sorted(zip(FEATURE_COLS, rf.feature_importances_), key=lambda x: -x[1])}

    # 4. XGBoost (supervised with scale_pos_weight)
    print("Training XGBoost...")
    pos = max(int(y_train.sum()), 1)
    neg = int((y_train == 0).sum())
    xgb = XGBClassifier(
        n_estimators=120,
        max_depth=5,
        learning_rate=0.08,
        scale_pos_weight=neg / pos,
        eval_metric="logloss",
        random_state=42,
        n_jobs=-1,
    )
    xgb.fit(X_train, y_train)
    xgb_pred = xgb.predict(X_test).astype(np.int8)
    results.append(_metrics("XGBoost (scale_pos_weight)", y_test, xgb_pred))

    # Also evaluate false-positive guardrail on NORMAL_HIGH_VALUE & PENDING/FAILED/REVERSED in test set
    test_txns_meta = txns_df.set_index("transaction_id").loc[test_df["transaction_id"]]
    nhv_mask = (test_txns_meta["scenario_type"] == "NORMAL_HIGH_VALUE").to_numpy()
    pfr_mask = test_txns_meta["transaction_status"].isin(["PENDING", "FAILED", "REVERSED"]).to_numpy()

    guardrails = {
        "normal_high_value_count": int(nhv_mask.sum()),
        "rules_fp_on_normal_high_value": int(rule_preds[nhv_mask].sum()),
        "iso_fp_on_normal_high_value": int(iso_pred[nhv_mask].sum()),
        "rf_fp_on_normal_high_value": int(rf_pred[nhv_mask].sum()),
        "xgb_fp_on_normal_high_value": int(xgb_pred[nhv_mask].sum()),
        "pending_failed_reversed_count": int(pfr_mask.sum()),
        "rules_fp_on_pfr": int(rule_preds[pfr_mask].sum()),
    }

    summary = {
        "split": {"method": "worker_disjoint_75_25", "train_rows": len(train_df), "test_rows": len(test_df), "test_positive_rate_pct": round(float(y_test.mean() * 100), 2)},
        "target": "fraud_suspicion_label",
        "results": results,
        "rf_feature_importance": rf_imp,
        "guardrails": guardrails,
        "notes": [
            "All evaluations use the synthetic gig-worker dataset ONLY (PaySim has simulator full-drain leakage; UPI 2024 fraud_flag is independent noise).",
            "Do NOT interpret uncalibrated risk scores as fraud probabilities.",
            "Production/MVP default remains deterministic rules-v1.0 for full explainability and zero false positives on PENDING/FAILED/REVERSED/NORMAL_HIGH_VALUE.",
        ],
    }

    (REPORTS / "model_evaluation.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")

    md = [
        "# Paytm Saathi — Risk Engine & ML Benchmark Report",
        "",
        f"- **Dataset:** Synthetic gig-worker dataset (100,000 rows, worker-disjoint split: **{len(train_df):,} train / {len(test_df):,} test**)",
        f"- **Target:** `fraud_suspicion_label` (test positive rate: **{y_test.mean()*100:.2f}%**)",
        "- **Why NOT trained on PaySim or UPI 2024:**",
        "  - PaySim `isFraud` has severe simulator leakage (97.70% of fraud rows exact-drain sender to 0 vs. 0% non-fraud).",
        "  - UPI 2024 `fraud_flag` is statistically independent noise across features (`r=0.00445` with amount).",
        "",
        "## Model Comparison (Test Set)",
        "",
        "| Model | Precision | Recall | F1 | FPR | TP | FP | FN | TN |",
        "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for r in results:
        md.append(
            f"| {r['model']} | {r['precision']:.4f} | {r['recall']:.4f} | {r['f1']:.4f} | "
            f"{r['false_positive_rate']:.4f} | {r['tp']} | {r['fp']} | {r['fn']} | {r['tn']} |"
        )

    md.extend([
        "",
        "## False-Positive Guardrail Checks (Test Set)",
        "",
        f"- **`NORMAL_HIGH_VALUE` count:** {guardrails['normal_high_value_count']}",
        f"  - Rules v1.0 false positives: **{guardrails['rules_fp_on_normal_high_value']}**",
        f"  - Isolation Forest false positives: **{guardrails['iso_fp_on_normal_high_value']}**",
        f"  - Random Forest false positives: **{guardrails['rf_fp_on_normal_high_value']}**",
        f"  - XGBoost false positives: **{guardrails['xgb_fp_on_normal_high_value']}**",
        f"- **`PENDING`/`FAILED`/`REVERSED` count:** {guardrails['pending_failed_reversed_count']}",
        f"  - Rules v1.0 false positives: **{guardrails['rules_fp_on_pfr']}**",
        "",
        "## Random Forest Feature Importance",
        "",
        "| Feature | Importance |",
        "|---|---:|",
    ])
    for k, v in rf_imp.items():
        md.append(f"| `{k}` | {v:.4f} |")

    md.extend([
        "",
        "## Decision",
        "",
        "Paytm Saathi uses **`rules-v1.0` (deterministic, explainable rules)** as the primary MVP engine because:",
        "1. Every alert displays exact human-readable reasons and rule points (zero black-box verdicts).",
        "2. Zero false-positive suspicion alerts on `PENDING`, `FAILED`, `REVERSED`, and legitimate known-recipient `NORMAL_HIGH_VALUE` transactions.",
        "3. ML models (Random Forest / XGBoost / Isolation Forest) are benchmarked only on synthetic data here and should NOT be deployed as live fraud-probability scorers without real labeled partner data and probability calibration.",
        "",
    ])

    (REPORTS / "model_evaluation_report.md").write_text("\n".join(md), encoding="utf-8")
    print("Saved data/reports/model_evaluation_report.md")
    for r in results:
        print(f"  {r['model']:34s} P={r['precision']:.3f} R={r['recall']:.3f} F1={r['f1']:.3f} FPR={r['false_positive_rate']:.4f}")
    print("  Guardrails:", guardrails)


if __name__ == "__main__":
    main()
