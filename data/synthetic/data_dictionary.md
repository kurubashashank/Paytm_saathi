# Paytm Saathi — Synthetic Gig-Worker Data Dictionary

> **Provenance:** 100% fictional, synthetically generated via [`scripts/generate_synthetic_dataset.py`](../../scripts/generate_synthetic_dataset.py) using fixed random seed `20261220`. Contains **zero** real bank account numbers, phone numbers, UPI handles, or personal information. All identifiers use prefixes `WK*`, `SIM*`, `GWT*`, and `SIMUTR*`.

## 1. `gig_worker_profiles.csv` (~1,000 rows)

| Field | Type | Description |
|---|---|---|
| `worker_id` | string | Unique fictional worker ID (`WK0001`–`WK1000`). `WK0001` is demo persona Ravi Kumar. |
| `display_name` | string | Fictional worker name for UI display. |
| `worker_category` | enum | `food_delivery_partner`, `cab_auto_driver`, `independent_service_provider`, `freelance_platform_worker`. |
| `preferred_language` | enum | ISO code: `te`, `en`, `hi`, `ta`, `kn`. |
| `city`, `state` | string | Indian city and state (fictional assignment). |
| `typical_daily_income` | decimal (INR) | Worker's typical daily earnings baseline. |
| `average_transaction_amount` | decimal (INR) | Worker's typical single-transaction baseline. |
| `average_daily_transaction_count` | float | Expected daily transaction frequency. |
| `active_hours` | string | Shift window in IST (`HH:MM-HH:MM`), used for unusual-time checks. |
| `usual_payment_channels` | string | Pipe-delimited channels (e.g., `UPI|WALLET|BANK_TRANSFER`). |
| `account_age_days` | int | Simulated tenure in days. |
| `primary_bank` | string | Fictional bank label sampled from UPI 2024 bank distribution priors. |
| `data_provenance` | constant | Always `SYNTHETIC`. |

## 2. `gig_worker_transactions.csv` (~100,000 rows)

| Field | Type | Description |
|---|---|---|
| `transaction_id` | string | Globally unique synthetic transaction ID (`GWT0000001`–`GWT0100000`). |
| `worker_id` | string (FK) | References `gig_worker_profiles.worker_id`. |
| `transaction_timestamp` | ISO-8601 TIMESTAMPTZ | Timezone-aware IST timestamp (`+05:30`). |
| `amount` | decimal(14,2) | Positive monetary amount in INR (includes realistic paise decimals). |
| `currency` | constant | `INR`. |
| `transaction_type` | enum | `DELIVERY_PAYOUT`, `RIDE_FARE`, `TIP_INCOME`, `FUEL`, `FOOD`, `UTILITY`, `RECHARGE`, `RENT`, `GROCERY`, `P2P_TRANSFER`, `MERCHANT_PAYMENT`. |
| `transaction_direction` | enum | `CREDIT` (incoming to worker) or `DEBIT` (outgoing from worker). |
| `transaction_status` | enum | `SUCCESS`, `PENDING`, `FAILED`, `REVERSED`. |
| `sender_id` | string | Fictional sender handle (`SIM_*`). |
| `recipient_id` | string | Fictional recipient handle (`SIM_*`). |
| `recipient_type` | enum | `PLATFORM`, `MERCHANT`, `PERSON`, `BILLER`, `UNKNOWN`. |
| `payment_channel` | enum | `UPI`, `IMPS`, `BANK_TRANSFER`, `WALLET`. |
| `reference_number` | string | Fictional UTR prefixed `SIMUTR` (never a real bank reference). |
| `source_type` | constant | `SYNTHETIC`. |
| `scenario_type` | enum | One of the 18 scenarios documented in `gig_worker_scenarios.csv`. |
| `anomaly_label` | binary (`0`/`1`) | Deterministic label: `1` if transaction deviates from baseline/pattern rules; `0` otherwise. **Not confirmed fraud.** |
| `fraud_suspicion_label` | binary (`0`/`1`) | Stricter deterministic label: `1` only for compound/high-risk debit scenarios warranting verification. **Always `0` for `PENDING`, `FAILED`, `REVERSED`, and `NORMAL_HIGH_VALUE`. Never confirmed fraud.** |
| `expected_action` | enum | `NONE`, `MONITOR_STATUS`, `RETRY_OR_CHECK`, `VERIFY_SETTLEMENT`, `REVIEW_TRANSACTION`, `CHECK_DUPLICATE`, `VERIFY_WITH_BANK`, `REPORT_UNAUTHORIZED`. |
| `merchant_category` | string | Contextual category (`Delivery Platform`, `Fuel`, `Food`, `Grocery`, `Utilities`, `Telecom`, `Transport`, `Rent`, `Other`). |
| `note` | string | Human-readable scenario context. |

## 3. `gig_worker_scenarios.csv` (18 rows)

Documents exact rule definitions, default directions/statuses, `anomaly_label`, `fraud_suspicion_label`, `expected_action`, and actual generated counts for all 18 scenarios.

## Label Policy (Non-Negotiable)

- `PENDING`, `FAILED`, and `REVERSED` transactions are **never** labeled suspicious (`fraud_suspicion_label = 0`).
- `NORMAL_HIGH_VALUE` transactions (rent, vehicle EMI, scheduled repair to known recipients during active hours) are **never** labeled suspicious (`anomaly_label = 0, fraud_suspicion_label = 0`).
- `anomaly_label = 1` does **not** imply fraud (`NEW_RECIPIENT_PAYMENT`, `DUPLICATE_CANDIDATE`, and `UNUSUAL_TIMING` have `fraud_suspicion_label = 0`).
- `fraud_suspicion_label = 1` means *warrants verification/review with official bank channels* — **not confirmed fraud**.
