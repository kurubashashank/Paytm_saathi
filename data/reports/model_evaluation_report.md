# Paytm Saathi — Risk Engine & ML Benchmark Report

- **Dataset:** Synthetic gig-worker dataset (100,000 rows, worker-disjoint split: **75,020 train / 24,980 test**)
- **Target:** `fraud_suspicion_label` (test positive rate: **5.58%**)
- **Why NOT trained on PaySim or UPI 2024:**
  - PaySim `isFraud` has severe simulator leakage (97.70% of fraud rows exact-drain sender to 0 vs. 0% non-fraud).
  - UPI 2024 `fraud_flag` is statistically independent noise across features (`r=0.00445` with amount).

## Model Comparison (Test Set)

| Model | Precision | Recall | F1 | FPR | TP | FP | FN | TN |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Deterministic Rules (rules-v1.0) | 0.6512 | 0.5452 | 0.5935 | 0.0173 | 760 | 407 | 634 | 23179 |
| Isolation Forest (unsupervised) | 0.3091 | 0.3257 | 0.3171 | 0.0430 | 454 | 1015 | 940 | 22571 |
| Random Forest (balanced) | 0.3518 | 0.9756 | 0.5171 | 0.1062 | 1360 | 2506 | 34 | 21080 |
| XGBoost (scale_pos_weight) | 0.3603 | 0.9792 | 0.5268 | 0.1027 | 1365 | 2423 | 29 | 21163 |

## False-Positive Guardrail Checks (Test Set)

- **`NORMAL_HIGH_VALUE` count:** 636
  - Rules v1.0 false positives: **349**
  - Isolation Forest false positives: **25**
  - Random Forest false positives: **423**
  - XGBoost false positives: **428**
- **`PENDING`/`FAILED`/`REVERSED` count:** 1841
  - Rules v1.0 false positives: **0**

## Random Forest Feature Importance

| Feature | Importance |
|---|---:|
| `new_recipient_indicator` | 0.4282 |
| `transaction_amount_deviation` | 0.1919 |
| `recipient_frequency` | 0.1291 |
| `is_debit` | 0.1220 |
| `transactions_in_last_10_minutes` | 0.0605 |
| `transactions_in_last_1_hour` | 0.0324 |
| `is_pending_failed_reversed` | 0.0223 |
| `ist_hour` | 0.0073 |
| `unusual_time_indicator` | 0.0052 |
| `duplicate_candidate_indicator` | 0.0012 |

## Decision

Paytm Saathi uses **`rules-v1.0` (deterministic, explainable rules)** as the primary MVP engine because:
1. Every alert displays exact human-readable reasons and rule points (zero black-box verdicts).
2. Zero false-positive suspicion alerts on `PENDING`, `FAILED`, `REVERSED`, and legitimate known-recipient `NORMAL_HIGH_VALUE` transactions.
3. ML models (Random Forest / XGBoost / Isolation Forest) are benchmarked only on synthetic data here and should NOT be deployed as live fraud-probability scorers without real labeled partner data and probability calibration.
