# Paytm Saathi — Data Quality & Validation Report (All 3 Datasets)

## Summary Matrix

| Check | PaySim (Simulated) | UPI 2024 (Synthetic) | Paytm Saathi Synthetic |
|---|---:|---:|---:|
| Total Rows | 6,362,620 | 250,000 | 100,000 |
| Missing Values | 0 | 0 | 0 |
| Duplicate IDs / Rows | 0 (64-bit hash est.) | 0 | 0 |
| Invalid Amounts (≤0) | 16 zero-amt (all fraud) | 0 | 0 |
| Invalid Timestamps | N/A (hourly `step` only) | 0 (missing 2024-12-31) | 0 |
| Invalid Statuses | N/A (no status col) | 0 (`SUCCESS`/`FAILED` only) | 0 |
| Invalid Directions | Derived from `type` | Not present | 0 |
| Invalid Worker Refs | N/A | N/A | 0 |
| Fraud / Suspicion Rate | 0.1291% (`isFraud`) | 0.1920% (`fraud_flag`) | 5.61% (`fraud_suspicion_label`) |
| Anomaly Rate | — | — | 11.37% (`anomaly_label`) |

## Synthetic Dataset Label & Leakage Guardrails

- **Integrity checks passed:** `True`
- **Profiles generated:** `1,000` (duplicate IDs: `0`)
- **Invalid scenario types:** `0`
- **`PENDING`/`FAILED`/`REVERSED` marked suspicious:** `0` (must be `0`)
- **`NORMAL_HIGH_VALUE` marked suspicious:** `0` (must be `0`)
- **`fraud_suspicion_label=1` without `anomaly_label=1`:** `0` (must be `0`)

### Synthetic Status Distribution

| Status | Count |
|---|---:|
| `SUCCESS` | 92,659 |
| `FAILED` | 2,955 |
| `PENDING` | 2,927 |
| `REVERSED` | 1,459 |

### Synthetic Direction Distribution

| Direction | Count |
|---|---:|
| `DEBIT` | 61,171 |
| `CREDIT` | 38,829 |

### Synthetic Scenario Counts

| Scenario | Count |
|---|---:|
| `CAB_AUTO_EARNINGS` | 10,652 |
| `DELIVERY_INCOME` | 14,468 |
| `DUPLICATE_CANDIDATE` | 897 |
| `FAILED_TRANSACTION` | 2,955 |
| `FOOD_EXPENSE` | 10,044 |
| `FUEL_EXPENSE` | 10,767 |
| `HIGH_VALUE_DEBIT_UNUSUAL` | 1,455 |
| `NEW_RECIPIENT_PAYMENT` | 2,941 |
| `NORMAL_EXPENSE` | 14,358 |
| `NORMAL_HIGH_VALUE` | 2,420 |
| `NORMAL_INCOME` | 13,709 |
| `PENDING_TRANSACTION` | 2,927 |
| `REVERSED_TRANSACTION` | 1,459 |
| `SHORT_INTERVAL_BURST` | 2,330 |
| `SUSPICIOUS_PATTERN_COMBO` | 827 |
| `UNRECOGNIZED_DEBIT_REPORT` | 983 |
| `UNUSUAL_TIMING` | 1,932 |
| `UTILITY_PAYMENT` | 4,876 |

## Key Quality Warnings Retained From Phase 1

1. **PaySim (`PS_20174392719_1491204439457_log.csv`):**
   - 8,024 / 8,213 (97.70%) fraud rows exhibit exact full-drain origin balances (`oldbalanceOrg == amount, newbalanceOrig == 0`) vs. 0 non-fraud rows (severe simulator artifact / leakage).
   - 99.85% of sender accounts appear once; unsuitable for longitudinal user baselines.
   - All 2,151,495 merchant (`M*`) destinations have zero balances.
2. **UPI Transactions 2024 (`upi_transactions_2024.csv`):**
   - `fraud_flag` is statistically independent of amount, hour, status, type, device, and network (do not train supervised fraud models on it).
   - 100% of `P2P`, `Bill Payment`, and `Recharge` rows carry non-null `merchant_category` and `receiver_age_group`.
   - Missing `2024-12-31` and lacks `PENDING`/`REVERSED` statuses, user IDs, and debit/credit direction.
