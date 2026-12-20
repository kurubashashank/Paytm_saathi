# Paytm Saathi — Phase 2 Canonical Schema & Dataset Mapping

> **Status:** Complete  
> **Source Datasets Inspected:**
> 1. `PS_20174392719_1491204439457_log.csv` (PaySim — 6,362,620 rows, simulated mobile money)
> 2. `upi_transactions_2024.csv` (UPI 2024 — 250,000 rows, synthetic UPI-style records)
> 3. `data/synthetic/gig_worker_transactions.csv` (Paytm Saathi Synthetic — ~100,000 rows across 1,000 fictional gig workers, generated in Phase 3)

---

## 1. Canonical Transaction Schema

Every ingested record — whether from PaySim, UPI 2024, the Paytm Saathi synthetic generator, user-uploaded CSV/statements, or OCR-extracted screenshots — maps to this canonical schema. Missing fields remain `NULL` unless derived using the transparent rules documented below.

| Canonical Field | SQL Type | Required | Description | Allowed / Controlled Values |
|---|---|---|---|---|
| `transaction_id` | `VARCHAR(64)` PK | Yes | Globally unique canonical ID (prefixed by source) | `PS_*`, `UPI24_*`, `GWT_*`, `CSV_*`, `OCR_*` |
| `user_id` | `VARCHAR(64)` FK | Nullable | Internal Paytm Saathi user/worker ID | `WK0001`..`WK1000`, `C*` (PaySim), `NULL` (UPI 2024) |
| `transaction_timestamp` | `TIMESTAMPTZ` | Nullable | Event time with timezone (IST `+05:30` for synthetic/UPI) | ISO-8601 UTC/IST; `NULL` for PaySim (`step` kept in source JSON) |
| `amount` | `NUMERIC(14,2)` | Yes | Transaction monetary amount (`>= 0`) | Decimal — **never** floating-point in DB |
| `currency` | `CHAR(3)` | Nullable | ISO-4217 currency code | `'INR'` or `NULL` (PaySim unspecified) |
| `transaction_type` | `VARCHAR(40)` | Yes | Normalized category of transaction | `P2P`, `P2M`, `BILL_PAYMENT`, `RECHARGE`, `PLATFORM_PAYOUT`, `RIDE_FARE`, `FUEL`, `FOOD`, `UTILITY`, `TRANSFER`, `CASH_OUT`, `CASH_IN`, `PAYMENT`, `DEBIT`, `OTHER` |
| `transaction_direction` | `VARCHAR(16)` | Nullable | Cash flow direction from `user_id` perspective | `CREDIT`, `DEBIT`, `NULL` |
| `transaction_status` | `VARCHAR(24)` | Nullable | Settlement/lifecycle status | `SUCCESS`, `PENDING`, `FAILED`, `REVERSED`, `UNKNOWN` |
| `sender_id` | `VARCHAR(128)` | Nullable | Originator identifier (masked in UI/API responses) | Fictional ID or masked handle |
| `recipient_id` | `VARCHAR(128)` | Nullable | Beneficiary identifier (masked in UI/API responses) | Fictional ID or masked handle |
| `recipient_type` | `VARCHAR(24)` | Nullable | Entity class of recipient | `MERCHANT`, `PERSON`, `CUSTOMER`, `PLATFORM`, `BILLER`, `UNKNOWN` |
| `payment_channel` | `VARCHAR(32)` | Nullable | Rail / payment instrument | `UPI`, `IMPS`, `BANK_TRANSFER`, `WALLET`, `CARD`, `CASH_AGENT`, `NULL` |
| `reference_number` | `VARCHAR(64)` | Nullable | RRN / UTR / reference if available | Real/synthetic reference or `NULL` |
| `source_dataset` | `VARCHAR(40)` | Yes | Origin dataset identifier | `paysim_simulated`, `upi_2024_synthetic`, `paytm_saathi_synthetic`, `user_csv_upload`, `statement_upload`, `screenshot_ocr` |
| `source_record_id` | `VARCHAR(64)` | Yes | Original row identifier or 1-based row index | Traceability back to source file |
| `source_type` | `VARCHAR(32)` | Yes | Ingestion channel category | `SYNTHETIC`, `CSV_UPLOAD`, `STATEMENT_UPLOAD`, `SCREENSHOT_OCR`, `AUTHORIZED_API` |
| `verification_level` | `VARCHAR(32)` | Yes | Evidentiary strength (separate from status!) | `SIMULATED`, `USER_PROVIDED`, `PARSED`, `PROVIDER_CONFIRMED` |
| `status_source` | `VARCHAR(32)` | Yes | Where the status assertion originated | `SYNTHETIC`, `USER_FILE`, `OCR`, `PROVIDER_RESPONSE`, `UNSPECIFIED` |
| `data_quality` | `VARCHAR(24)` | Yes | Validation result | `VALID`, `PARTIAL`, `NEEDS_REVIEW` |
| `source_metadata_json` | `JSON` | Nullable | Preserved original columns / labels for auditability | Original fraud flags, `step`, bank/state/device, scenario |
| `fraud_label` | `SMALLINT` | Nullable | Original source label ONLY (never overwritten by engine) | `0`, `1`, `NULL` |
| `risk_score` | `NUMERIC(5,2)` | Nullable | Engine-assigned anomaly score (`0–100`; **not** a fraud probability) | `0.00`–`100.00` |
| `risk_level` | `VARCHAR(24)` | Nullable | Explainable alert tier | `NORMAL`, `INFORMATIONAL`, `REQUIRES_ATTENTION`, `HIGH_PRIORITY` |
| `risk_reasons` | `JSON` | Nullable | Structured list of triggered reason codes & text | e.g. `["HIGH_AMOUNT", "NEW_RECIPIENT"]` |

---

## 2. Dataset-by-Dataset Column Mapping

### A. PaySim (`PS_20174392719_1491204439457_log.csv` → `paysim_simulated`)

**Best Use:** Simulated transfer/cash-out fraud pattern experiments, balance-drain artifact education, and skewed amount distribution benchmarks.  
**Not Suited For:** Per-worker behavioral baselines (99.85% senders appear once), UPI-specific UI demo, status analysis (`PENDING`/`FAILED`/`REVERSED`).

| Canonical Field | Source Column / Rule | Transformation / Derivation Notes |
|---|---|---|
| `transaction_id` | *Derived* | `f"PS_{row_index:07d}"` (1-based CSV row index) |
| `user_id` | `nameOrig` | Stored as `C*` (no repeat profile baseline) |
| `transaction_timestamp` | `NULL` | `step` (1..743 hourly index) preserved in `source_metadata_json.step`; **no fabricated calendar date** |
| `amount` | `amount` | Rounded to `NUMERIC(14,2)`; original value also kept in metadata |
| `currency` | `NULL` | PaySim specification does not confirm currency as INR |
| `transaction_type` | `type` | Direct (`CASH_OUT`, `PAYMENT`, `CASH_IN`, `TRANSFER`, `DEBIT`) |
| `transaction_direction` | *Derived* from `type` | `CASH_IN` → `CREDIT`; `CASH_OUT`, `PAYMENT`, `TRANSFER`, `DEBIT` → `DEBIT` (origin perspective) |
| `transaction_status` | `'UNKNOWN'` | PaySim has no status column |
| `sender_id` | `nameOrig` | Masked in API/UI responses |
| `recipient_id` | `nameDest` | Masked in API/UI responses |
| `recipient_type` | *Derived* from `nameDest` prefix | `M*` → `MERCHANT`; `C*` → `CUSTOMER` |
| `payment_channel` | `'CASH_AGENT'` / `NULL` | `CASH_IN`/`CASH_OUT` → `CASH_AGENT`; others → `NULL` (mobile-money simulator) |
| `reference_number` | `NULL` | Not present in source |
| `fraud_label` | `isFraud` | Stored as simulator label in `source_metadata_json` + `fraud_label`; **not** real confirmed fraud |
| `source_metadata_json` | Original columns | `{"step", "oldbalanceOrg", "newbalanceOrig", "oldbalanceDest", "newbalanceDest", "isFraud", "isFlaggedFraud"}` |
| `verification_level` | Constant | `'SIMULATED'` |
| `status_source` | Constant | `'UNSPECIFIED'` |

### B. UPI Transactions 2024 (`upi_transactions_2024.csv` → `upi_2024_synthetic`)

**Best Use:** Empirical Indian INR amount priors by `merchant_category`, realistic diurnal hour-of-day curves, device/network/bank/state context, and baseline failure rate (~4.95%).  
**Not Suited For:** Supervised fraud classification (`fraud_flag` is statistically independent noise), user-level velocity/recipient/duplicate analysis (no IDs).

| Canonical Field | Source Column / Rule | Transformation / Derivation Notes |
|---|---|---|
| `transaction_id` | `transaction id` | Prefixed as `f"UPI24_{transaction_id}"` |
| `user_id` | `NULL` | Source contains no user identifier |
| `transaction_timestamp` | `timestamp` | Parsed `%Y-%m-%d %H:%M:%S`, tagged IST `+05:30` (explicit assumption) |
| `amount` | `amount (INR)` | Cast to `NUMERIC(14,2)` |
| `currency` | Constant | `'INR'` (explicit in column name `amount (INR)`) |
| `transaction_type` | `transaction type` | Upper snake_case: `P2P`, `P2M`, `BILL_PAYMENT`, `RECHARGE` |
| `transaction_direction` | `NULL` | Sender-perspective implied, but income vs expense credits are absent |
| `transaction_status` | `transaction_status` | Direct: `SUCCESS`, `FAILED` |
| `sender_id` | `NULL` | Not present in source |
| `recipient_id` | `NULL` | Not present in source |
| `recipient_type` | *Derived* conservatively | `P2M` → `MERCHANT`, `P2P` → `PERSON`, `BILL_PAYMENT`/`RECHARGE` → `BILLER` |
| `payment_channel` | Constant | `'UPI'` (per dataset provenance) |
| `reference_number` | `NULL` | Synthetic `TXN0000000001` is a row ID, **not** a bank RRN/UTR |
| `fraud_label` | `fraud_flag` | Preserved for audit only; flagged in metadata as `label_reliability: "independent_random_noise"` |
| `source_metadata_json` | Original columns | `{"merchant_category", "sender_age_group", "receiver_age_group", "sender_state", "sender_bank", "receiver_bank", "device_type", "network_type", "fraud_flag"}` |
| `verification_level` | Constant | `'SIMULATED'` |
| `status_source` | Constant | `'SYNTHETIC'` |

### C. Paytm Saathi Gig-Worker Synthetic Dataset (`data/synthetic/gig_worker_transactions.csv` → `paytm_saathi_synthetic`)

**Best Use:** Primary longitudinal demo feed, worker baselines, daily/weekly/monthly earnings & expenses, explainable risk-engine evaluation, multilingual assistant queries, and grievance demo workflow.

| Canonical Field | Source Column | Notes |
|---|---|---|
| `transaction_id` | `transaction_id` | Prefixed `GWT_*` |
| `user_id` | `worker_id` | Foreign key to `worker_profiles` (`WK0001`..`WK1000`, incl. demo worker `WK0001` Ravi Kumar) |
| `transaction_timestamp` | `transaction_timestamp` | Timezone-aware ISO-8601 IST (`+05:30`) |
| `amount` | `amount` | `NUMERIC(14,2)` with realistic paise decimals where appropriate |
| `currency` | `currency` | `'INR'` |
| `transaction_type` | `transaction_type` | Gig-worker categories (`DELIVERY_PAYOUT`, `RIDE_FARE`, `TIP_INCOME`, `FUEL`, `FOOD`, `UTILITY`, `RENT`, `RECHARGE`, `REPAIR`, `P2P_TRANSFER`, `MERCHANT_PAYMENT`, `SUBSCRIPTION`, `ATM_WITHDRAWAL`, `REFUND`) |
| `transaction_direction` | `transaction_direction` | `CREDIT` or `DEBIT` |
| `transaction_status` | `transaction_status` | `SUCCESS`, `PENDING`, `FAILED`, `REVERSED` |
| `sender_id` | `sender_id` | Fictional masked handle |
| `recipient_id` | `recipient_id` | Fictional masked handle |
| `recipient_type` | `recipient_type` | `MERCHANT`, `PERSON`, `PLATFORM`, `BILLER`, `UNKNOWN` |
| `payment_channel` | `payment_channel` | `UPI`, `IMPS`, `BANK_TRANSFER`, `WALLET` |
| `reference_number` | `reference_number` | Fictional 12-digit-style synthetic UTR prefixed `SIMUTR` (clearly non-real) |
| `fraud_label` | `fraud_suspicion_label` | Rule-documented suspicion label (kept distinct from `anomaly_label` and **never** called confirmed fraud) |
| `source_metadata_json` | Extra synthetic columns | `{"scenario_type", "anomaly_label", "fraud_suspicion_label", "expected_action", "merchant_category", "note"}` |
| `verification_level` | Constant | `'SIMULATED'` |
| `status_source` | Constant | `'SYNTHETIC'` |

---

## 3. Non-Negotiable Provenance & Trust Rules

1. **Never mix unlabelled synthetic and user-uploaded records** — `source_dataset`, `source_type`, and `verification_level` are always persisted and returned in APIs/UI.
2. **Never treat OCR screenshot output as proof of settlement** — `verification_level = 'USER_PROVIDED'`, `source_type = 'SCREENSHOT_OCR'`, `status_source = 'OCR'`.
3. **Never silently overwrite** a provider or CSV record with screenshot-extracted data.
4. **Never conflate `PENDING`, `FAILED`, `REVERSED`, or `ANOMALY` with confirmed fraud.**
5. **Original datasets remain untouched** at `D:\Paytym_saathi\PS_20174392719_1491204439457_log.csv` and `D:\Paytym_saathi\upi_transactions_2024.csv`.
