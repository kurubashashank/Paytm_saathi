# Paytm Saathi — Phase 1 Dataset Analysis & Profiling Report

> **Scope & Status:** Phase 1 inspection only. Neither original dataset was modified, renamed, moved, or overwritten.  
> **Workspace Path Note:** The actual workspace directory on disk is `D:\Paytym_saathi` (spelled with `y`, not `D:\Paytm_saathi`). Currently, the workspace contains **only** the two original CSV files below — no existing `backend/`, `frontend/`, `tests/`, or configuration code scaffold is present yet.  
> **Machine-Readable Outputs:**
> - Full JSON profile: [`data/reports/dataset_profile.json`](./dataset_profile.json)
> - Column summary CSV: [`data/reports/dataset_columns_summary.csv`](./dataset_columns_summary.csv)

---

## Executive Summary

| Property | Dataset 1: PaySim | Dataset 2: UPI Transactions 2024 |
|---|---|---|
| **File Name** | `PS_20174392719_1491204439457_log.csv` | `upi_transactions_2024.csv` |
| **File Format** | CSV (UTF-8, LF, no BOM) | CSV (UTF-8, LF, no BOM) |
| **File Size** | 493,534,783 bytes (493.53 MB / 470.67 MiB) | 29,811,789 bytes (29.81 MB / 28.43 MiB) |
| **Shape** | **6,362,620 rows × 11 columns** | **250,000 rows × 17 columns** |
| **Provenance** | **Simulated** mobile-money log (PaySim simulator; NOT Indian UPI) | **Synthetic / simulated** UPI-style dataset (strongly evidenced by sequential IDs, exact round priors, integer amounts, and near-independent random fraud label) |
| **Missing Values** | 0 (0.00%) | 0 (0.00%) |
| **Exact Duplicates** | 0 (chunked 64-bit hash check) | 0 (exact check) |
| **Fraud Label** | `isFraud`: 8,213 positives (**0.1291%**); `isFlaggedFraud`: 16 (**0.00025%**) | `fraud_flag`: 480 positives (**0.1920%**) |
| **Repeat User History?** | **No** (99.85% of senders appear only once; max 3 txns) | **No** (no user, sender, or recipient IDs at all) |
| **Real Timestamps?** | **No** (hourly integer `step` 1..743 ≈ 30.96 days) | **Yes** (`2024-01-01 00:05:10` to `2024-12-30 23:55:40`, 365 days; Dec 31 missing) |
| **Status Coverage** | None (`PENDING`/`FAILED`/`REVERSED` absent) | `SUCCESS` (95.05%) and `FAILED` (4.95%) only; no `PENDING`/`REVERSED` |
| **Suitability for Supervised ML** | **Caution — severe simulator leakage** (97.70% of fraud rows exact-drain sender to 0 vs. 0% of non-fraud) | **Not recommended** (`fraud_flag` is statistically independent of nearly all features) |

**Bottom Line:** Neither dataset alone provides longitudinal, gig-worker-specific, multi-status UPI transaction histories needed for Paytm Saathi. Dataset 1 is useful as a **simulated balance/transfer fraud experiment**, Dataset 2 is useful for **realistic Indian INR amount ranges, merchant categories, device/network context, and hour-of-day priors**, and **Phase 3's purpose-built synthetic gig-worker dataset is essential** for user baselines, velocity, duplicates, new recipients, `PENDING`/`REVERSED` states, and explainable risk evaluation.

---

## Dataset 1 — `PS_20174392719_1491204439457_log.csv` (PaySim)

### 1. File Metadata & Provenance
- **File Name:** `PS_20174392719_1491204439457_log.csv`
- **Full Path:** `D:\Paytym_saathi\PS_20174392719_1491204439457_log.csv`
- **File Size:** 493,534,783 bytes (493.53 MB decimal / 470.67 MiB binary)
- **File Format:** CSV, UTF-8 encoding (no BOM), LF line endings
- **Provenance Assessment:** **Simulated.** This is the standard PaySim synthetic mobile-money simulator log (referenced in the Paytm Saathi blueprint as `ealexi/paysim1` / `EdgarLopezPhD/PaySim`). It models simulated mobile-money agents/customers/merchants — **not** real Indian UPI transactions and not confirmed INR amounts.
- **Processing Method:** Scanned in chunks of 500,000 rows (`pandas 2.3.0`, `numpy 2.2.6`) with explicit dtypes (`int32`, `int8`, `float64`, `str`) to avoid loading the full file into memory.

### 2. Shape, Columns & Data Types
- **Rows:** 6,362,620
- **Columns:** 11

| # | Column Name | Raw Inferred Dtype | Recommended Dtype | Missing Count | Missing % |
|---|---|---|---|---:|---:|
| 1 | `step` | `int64` | `int32` | 0 | 0.00% |
| 2 | `type` | `object` | `category` | 0 | 0.00% |
| 3 | `amount` | `float64` | `float64` (ingest as `NUMERIC/DECIMAL`) | 0 | 0.00% |
| 4 | `nameOrig` | `object` | `str` (masked on display) | 0 | 0.00% |
| 5 | `oldbalanceOrg` | `float64` | `float64` | 0 | 0.00% |
| 6 | `newbalanceOrig` | `float64` | `float64` | 0 | 0.00% |
| 7 | `nameDest` | `object` | `str` (masked on display) | 0 | 0.00% |
| 8 | `oldbalanceDest` | `float64` | `float64` | 0 | 0.00% |
| 9 | `newbalanceDest` | `float64` | `float64` | 0 | 0.00% |
| 10 | `isFraud` | `int64` | `int8` | 0 | 0.00% |
| 11 | `isFlaggedFraud` | `int64` | `int8` | 0 | 0.00% |

### 3. Missing Values & Duplicate Records
- **Missing Values:** 0 across all 11 columns.
- **Empty / Whitespace-Only Strings:** 0 across `type`, `nameOrig`, `nameDest`.
- **Leading / Trailing Whitespace:** 0 detected.
- **Duplicate Records** *(chunked 64-bit `pandas.util.hash_pandas_object`)*:
  - Exact full-row duplicates: **0** (estimated via 64-bit hashes)
  - Duplicate core key `(step, type, amount, nameOrig, nameDest)`: **0** (estimated via 64-bit hashes)

### 4. Categorical & Identifier Distributions
- **`type` (5 unique values):**

| `type` | Count | % of Dataset | `isFraud = 1` | Fraud Rate % | `isFlaggedFraud = 1` |
|---|---:|---:|---:|---:|---:|
| `CASH_OUT` | 2,237,500 | 35.1663% | 4,116 | 0.1840% | 0 |
| `PAYMENT` | 2,151,495 | 33.8146% | 0 | 0.0000% | 0 |
| `CASH_IN` | 1,399,284 | 21.9923% | 0 | 0.0000% | 0 |
| `TRANSFER` | 532,909 | 8.3756% | 4,097 | 0.7688% | 16 |
| `DEBIT` | 41,432 | 0.6512% | 0 | 0.0000% | 0 |

- **`nameOrig` (Originator Account IDs):**
  - Unique IDs (hash): **6,353,307**
  - Prefix distribution: **100% `C`** (6,362,620 customer accounts)
  - Repeat accounts (>1 txn): **9,298** (0.15% of unique accounts)
  - Frequency breakdown: 1 txn = 6,344,009 | 2 txns = 9,283 | 3+ txns = 15 (**max = 3 txns/account**)
- **`nameDest` (Destination Account IDs):**
  - Unique IDs (hash): **2,722,362**
  - Prefix distribution: `C` = **4,211,125** (66.19%) | `M` = **2,151,495** (33.81%, exact match to `PAYMENT` rows)
  - Repeat accounts (>1 txn): **459,658** (16.88%)
  - Frequency breakdown: 1 txn = 2,262,704 | 2–5 txns = 216,279 | 6–20 txns = 200,052 | 21+ txns = 43,327 (**max = 113 txns/account**)

### 5. Numerical Distributions
*(Mean, std, min, max, zero count, and negative count are exact over all 6,362,620 rows. Quantiles for `step` are exact via histogram; quantiles for `amount` and balances are computed on a seeded random sample of n = 317,851 rows, ~5%.)*

| Column | Mean | Std | Min | P25 | Median (P50) | P75 | P95 | P99 | Max | Zeros | Negatives |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `step` | 243.40 | 142.33 | 1 | 156 | 239 | 335 | 490 | 681 | 743 | 0 | 0 |
| `amount` | 179,861.90 | 603,858.18 | 0.00 | 13,354.70 | 75,343.67 | 208,922.94 | 521,335.44 | 1,615,331.43 | 92,445,516.64 | 16 | 0 |
| `oldbalanceOrg` | 833,883.10 | 2,888,242.45 | 0.00 | 0.00 | 14,207.63 | 107,288.07 | 5,846,333.44 | 16,078,036.84 | 59,585,040.37 | 2,102,449 | 0 |
| `newbalanceOrig` | 855,113.67 | 2,924,048.27 | 0.00 | 0.00 | 0.00 | 143,595.50 | 6,002,043.66 | 16,251,516.49 | 49,585,040.37 | 3,609,566 | 0 |
| `oldbalanceDest` | 1,100,701.67 | 3,399,179.85 | 0.00 | 0.00 | 132,712.19 | 946,610.67 | 5,139,277.30 | 12,420,122.60 | 356,015,889.35 | 2,704,388 | 0 |
| `newbalanceDest` | 1,224,996.40 | 3,674,128.65 | 0.00 | 0.00 | 214,558.03 | 1,115,502.69 | 5,511,934.66 | 13,236,994.38 | 356,179,278.92 | 2,439,433 | 0 |

- **`step` Coverage:** Min = 1, Max = 743, Unique steps = 743 (**0 missing hourly steps**, ≈30.96 simulated days).

### 6. Class Distribution (Fraud Labels)
- **`isFraud`:**
  - `0` (non-fraud): **6,354,407** (99.870918%)
  - `1` (fraud): **8,213** (0.129082%) — severe imbalance (~**1 : 774**)
- **`isFlaggedFraud`:**
  - `0`: **6,362,604** (99.999749%)
  - `1`: **16** (0.000251%)
- **Cross-Tab (`isFraud` × `isFlaggedFraud`):**
  - `isFraud=0, isFlaggedFraud=0`: 6,354,407
  - `isFraud=1, isFlaggedFraud=0`: 8,197
  - `isFraud=1, isFlaggedFraud=1`: **16** (all 16 are `TRANSFER` with `amount > 200,000`; out of 409,110 total `TRANSFER` rows > 200,000)
- **Exact `amount` Distribution by Label:**
  - `isFraud = 1` (n = 8,213): mean = **1,467,967.30**, std = 2,404,106.57, min = **0.00** (16 zero-amount rows), p25 = 127,091.33, **median = 441,423.44**, p75 = 1,517,771.48, p95 = 8,006,429.04, **max = 10,000,000.00** (287 rows capped at exact 10M).
  - `isFraud = 0` (n = 6,354,407): mean = **178,197.04**, std = 596,236.93, min = 0.01, max = **92,445,516.64** (2,443 rows > 10M).
  - `isFlaggedFraud = 1` (n = 16): mean = **4,861,597.73**, min = 353,874.22, max = 10,000,000.00.

### 7. Data Quality Problems & Simulator Artifacts
1. **Severe Target Leakage / Full-Drain Artifact:** **8,024 of 8,213 (97.70%)** `isFraud=1` rows have `oldbalanceOrg ≈ amount` and `newbalanceOrig == 0.0`, versus **0 of 6,354,407 (0.00%)** non-fraud rows. Any supervised model trained on `oldbalanceOrg`/`newbalanceOrig` will largely memorize this PaySim artifact instead of real fraud patterns.
2. **All 16 Zero-Amount Rows Are Fraud:** Every single `amount == 0.0` row (16 total) has `isFraud == 1` — a simulator edge case.
3. **Origin Balance Equation Discrepancies:** **3,779,503 rows (59.40%)** fail `|expected_newbalanceOrig - newbalanceOrig| <= 0.01` (`old+amt` for `CASH_IN`, `old-amt` otherwise). Cause: **3,601,543** non-`CASH_IN` rows have `amount > oldbalanceOrg` (3,601,541 floored to `newbalanceOrig = 0.0`), and **2,088,969** rows have both origin balances equal to `0.0` despite `amount > 0`. Among fraud rows, **45** have an origin balance mismatch (including the `isFlaggedFraud=1` rows where `oldbalanceOrg == newbalanceOrig` — simulator blocked settlement).
4. **Merchant Destination Balances Always Zero:** All **2,151,495** `M`-prefixed destinations (100% of `PAYMENT`) have `oldbalanceDest == 0` and `newbalanceDest == 0` — confirmed 0 non-zero merchant balances.
5. **Non-Merchant Destination Balance Gaps:** Across 4,211,125 `C`-prefixed destinations, **165,781** have both destination balances = 0 despite `amount > 0` (**4,076 of 8,213 fraud rows** have both destination balances = 0). Note: For `CASH_IN`, PaySim subtracts `amount` from destination balance (in a 200k-row check, 10,755/41,579 `CASH_IN` rows matched `old-amt=new`, 0 matched `old+amt=new`; non-`CASH_IN` non-`M` matched `old+amt=new` in 25,795/84,994 rows).
6. **Hard 10M Cap on Fraud Amounts:** 0 fraud rows exceed 10,000,000.00 (287 sit exactly at 10,000,000.00), while 2,443 non-fraud rows exceed 10M (up to 92.45M).
7. **Zero Longitudinal Sender History:** 99.85% of `nameOrig` accounts appear once (max 3 txns), so per-user spending baselines, velocity windows, and repeat-recipient familiarity **cannot** be computed.
8. **Missing Real-World Context:** No calendar date, timezone, minute/second timestamp, currency code, payment channel (UPI/IMPS/card), transaction status (`PENDING`/`FAILED`/`REVERSED`), or reference number (UTR/RRN).
9. **Fraud Restricted to Two Types:** 100% of `isFraud=1` occurs in `TRANSFER` and `CASH_OUT` (0% in `PAYMENT`, `CASH_IN`, `DEBIT`).

### 8. Feature Suitability for Paytm Saathi
- **Potentially Useful:** `type` (transaction category signal), `amount` (skewed transaction-size modeling, rescaled carefully), `nameDest` prefix (`M` vs `C` for recipient-type distinction), `step` (hourly ordering / time-series batching), `isFraud` (ONLY for offline simulated model-pipeline experiments with explicit leakage caveats).
- **Cannot Be Directly Used:**
  - `oldbalanceOrg`, `newbalanceOrig`, `oldbalanceDest`, `newbalanceDest`: unavailable in standard UPI history exports and heavily contaminated with PaySim simulator artifacts / leakage.
  - `isFlaggedFraud`: only 16 positives (hardcoded simulator rule `TRANSFER > 200,000`).
  - `nameOrig` for behavioral profiling (no repeat history).
  - Raw `amount` scale (median 75,343 is ~120× higher than typical INR UPI txns).

---

## Dataset 2 — `upi_transactions_2024.csv`

### 1. File Metadata & Provenance
- **File Name:** `upi_transactions_2024.csv`
- **Full Path:** `D:\Paytym_saathi\upi_transactions_2024.csv`
- **File Size:** 29,811,789 bytes (29.81 MB decimal / 28.43 MiB binary)
- **File Format:** CSV, UTF-8 encoding (no BOM), LF line endings
- **Provenance Assessment:** **Synthetic / simulated** (high confidence from internal data evidence; referenced in the project blueprint as Kaggle `skullagos5246/upi-transactions-2024-dataset`). Evidence:
  1. Strictly sequential IDs `TXN0000000001` through `TXN0000250000` (zero gaps).
  2. Near-exact round probability priors across every categorical column (e.g., P2P 44.98%, P2M 35.06%, Bill Payment 14.95%, Recharge 5.01%; SUCCESS 95.05%, FAILED 4.95%; Android 75.11%, iOS 19.85%, Web 5.04%; 4G 59.93%, 5G 25.03%, WiFi 10.05%, 3G 4.99%).
  3. 100% integer INR amounts (no paise decimals).
  4. Semantic impossibility: 100% of `P2P`, `Bill Payment`, and `Recharge` transactions carry non-null `merchant_category` and `receiver_age_group`.
  5. `fraud_flag` is statistically independent of amount, hour, weekend, status, type, merchant category, device, and network (see Section 6).
  - **Do NOT claim this is real NPCI or bank transaction data.**

### 2. Shape, Columns & Data Types
- **Rows:** 250,000
- **Columns:** 17
- **Column Naming Issues:** 3 columns contain spaces and/or parentheses (`transaction id`, `transaction type`, `amount (INR)`) and must be normalized to snake_case during ingestion.

| # | Column Name | Raw Inferred Dtype | Missing Count | Missing % | Naming Issue? |
|---|---|---|---:|---:|---|
| 1 | `transaction id` | `object` | 0 | 0.00% | Yes (space) |
| 2 | `timestamp` | `object` (parse to datetime) | 0 | 0.00% | No |
| 3 | `transaction type` | `object` | 0 | 0.00% | Yes (space) |
| 4 | `merchant_category` | `object` | 0 | 0.00% | No |
| 5 | `amount (INR)` | `int64` | 0 | 0.00% | Yes (space + parens) |
| 6 | `transaction_status` | `object` | 0 | 0.00% | No |
| 7 | `sender_age_group` | `object` | 0 | 0.00% | No |
| 8 | `receiver_age_group` | `object` | 0 | 0.00% | No |
| 9 | `sender_state` | `object` | 0 | 0.00% | No |
| 10 | `sender_bank` | `object` | 0 | 0.00% | No |
| 11 | `receiver_bank` | `object` | 0 | 0.00% | No |
| 12 | `device_type` | `object` | 0 | 0.00% | No |
| 13 | `network_type` | `object` | 0 | 0.00% | No |
| 14 | `fraud_flag` | `int64` | 0 | 0.00% | No |
| 15 | `hour_of_day` | `int64` | 0 | 0.00% | No |
| 16 | `day_of_week` | `object` | 0 | 0.00% | No |
| 17 | `is_weekend` | `int64` | 0 | 0.00% | No |

### 3. Missing Values, Duplicates & Timestamp Validation
- **Missing Values:** 0 across all 17 columns.
- **Empty / Whitespace Strings:** 0; leading/trailing whitespace: 0.
- **Duplicates:**
  - Exact duplicate rows: **0**
  - Duplicate `transaction id`: **0**
  - Duplicate core fields `(timestamp, transaction type, amount (INR), sender_state, sender_bank, receiver_bank, merchant_category)`: **0**
- **ID Pattern:** 250,000 / 250,000 match `^TXN\d{10}$`, strictly sequential `TXN0000000001` → `TXN0000250000`.
- **Timestamp Range & Consistency:**
  - Parse errors: **0**
  - Span: `2024-01-01 00:05:10` to `2024-12-30 23:55:40` (365 unique calendar dates — **missing `2024-12-31`**, as 2024 was a 366-day leap year).
  - Monthly volume: uniform by month length (~19,759 in Feb to ~21,333 in May).
  - Derived-column mismatches: `hour_of_day` = **0**, `day_of_week` = **0**, `is_weekend` = **0**.

### 4. Categorical Distributions
| Column | Unique | Distribution (Top / All Values) |
|---|---:|---|
| `transaction type` | 4 | `P2P` 112,445 (44.98%), `P2M` 87,660 (35.06%), `Bill Payment` 37,368 (14.95%), `Recharge` 12,527 (5.01%) |
| `merchant_category` | 10 | `Grocery` 49,966 (19.99%), `Food` 37,464 (14.99%), `Shopping` 29,872 (11.95%), `Fuel` 25,063 (10.03%), `Other` 24,828 (9.93%), `Utilities` 22,338 (8.94%), `Transport` 20,105 (8.04%), `Entertainment` 20,103 (8.04%), `Healthcare` 12,663 (5.07%), `Education` 7,598 (3.04%) |
| `transaction_status` | 2 | `SUCCESS` 237,624 (95.05%), `FAILED` 12,376 (4.95%) — **no `PENDING` or `REVERSED`** |
| `sender_age_group` | 5 | `26-35` (34.97%), `36-45` (25.15%), `18-25` (24.94%), `46-55` (9.94%), `56+` (5.00%) |
| `receiver_age_group` | 5 | `26-35` (35.15%), `18-25` (25.04%), `36-45` (24.86%), `46-55` (9.93%), `56+` (5.02%) |
| `sender_state` | 10 | `Maharashtra` (14.97%), `Uttar Pradesh` (12.05%), `Karnataka` (11.90%), `Tamil Nadu` (10.15%), `Delhi` (9.95%), `Telangana` (8.97%), `Gujarat` (8.02%), `Andhra Pradesh` (8.00%), `Rajasthan` (7.99%), `West Bengal` (7.99%) |
| `sender_bank` | 8 | `SBI` (25.08%), `HDFC` (14.99%), `ICICI` (11.91%), `IndusInd` (10.07%), `Axis` (10.02%), `PNB` (9.98%), `Yes Bank` (9.94%), `Kotak` (8.01%) |
| `receiver_bank` | 8 | `SBI` (24.95%), `HDFC` (15.06%), `ICICI` (11.98%), `IndusInd` (10.03%), `Yes Bank` (10.00%), `Axis` (10.00%), `PNB` (9.92%), `Kotak` (8.06%) |
| `device_type` | 3 | `Android` (75.11%), `iOS` (19.85%), `Web` (5.04%) |
| `network_type` | 4 | `4G` (59.93%), `5G` (25.03%), `WiFi` (10.05%), `3G` (4.99%) |
| `day_of_week` | 7 | Nearly uniform: Monday 14.60% down to Saturday 14.13% |
| `is_weekend` | 2 | `0` (71.47%), `1` (28.53%) |
| `hour_of_day` | 24 | Realistic diurnal curve: trough 03:00–04:00 (0.50–0.53%), peaks 12:00 (7.01%) and 19:00 (8.49%) |

*Cross-bank note:* `sender_bank == receiver_bank` in 36,321 rows (**14.53%**), matching independent draws from the bank weights.

### 5. Numerical Distributions *(exact over all 250,000 rows)*
| Column | Mean | Std | Min | P1 | P5 | P25 | Median | P75 | P95 | P99 | Max | Zeros | Negatives |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `amount (INR)` | 1,311.76 | 1,848.06 | 10 | 48 | 97 | 288 | 629 | 1,596 | 4,687.05 | 9,003.01 | 42,099 | 0 | 0 |
| `hour_of_day` | 14.68 | 5.19 | 0 | 0 | 6 | 11 | 15 | 19 | 22 | 23 | 23 | 3,388 | 0 |
| `is_weekend` | 0.29 | 0.45 | 0 | 0 | 0 | 0 | 0 | 1 | 1 | 1 | 1 | 178,663 | 0 |
| `fraud_flag` | 0.0019 | 0.0438 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 1 | 249,520 | 0 |

**Realistic `amount (INR)` Differentiation by `merchant_category` (useful prior for Phase 3!):**
- `Education`: mean ₹5,094 (median ₹3,670, max ₹42,099)
- `Shopping`: mean ₹2,573 (median ₹1,564, max ₹27,259)
- `Utilities`: mean ₹2,361 (median ₹1,864, max ₹30,351)
- `Fuel`: mean ₹1,555 (median ₹1,037, max ₹8,468)
- `Grocery`: mean ₹1,166 (median ₹821, max ₹9,611)
- `Other`: mean ₹849 (median ₹615, max ₹19,289)
- `Healthcare`: mean ₹543 (median ₹384, max ₹8,485)
- `Food`: mean ₹532 (median ₹332, max ₹6,409)
- `Entertainment`: mean ₹413 (median ₹294, max ₹5,289)
- `Transport`: mean ₹308 (median ₹189, max ₹5,171)

*Note:* Interestingly, `amount (INR)` by `transaction type` is nearly identical across `P2P`, `P2M`, `Bill Payment`, and `Recharge` (mean ₹1,291–₹1,320, median ₹618–₹632), meaning the synthetic generator sampled amount conditional on `merchant_category`, **not** `transaction type`.

### 6. Class Distribution & Label Quality (`fraud_flag`)
- **`fraud_flag = 0`:** 249,520 (**99.808%**)
- **`fraud_flag = 1`:** 480 (**0.192%**) — severe imbalance (~**1 : 520**)
- **Amount comparison:**
  - `fraud_flag = 1`: mean ₹1,499.23, median **₹618.50**, min ₹28, max ₹17,718
  - `fraud_flag = 0`: mean ₹1,311.40, median **₹629.00**, min ₹10, max ₹42,099
- **Pearson Correlations with `fraud_flag`:**
  - `amount (INR)`: `r = 0.00445`
  - `hour_of_day`: `r = 0.00132`
  - `is_weekend`: `r = 0.00122`
- **Monthly `fraud_flag=1` counts:** range `30` to `52` (mean `40.0/month` — consistent with random sampling at p ≈ 0.00192).
- **Hourly fraud rate range:** `0.057%` to `0.304%`.
- **Chi-Square Independence Tests (`fraud_flag` vs. every categorical column):**

| Feature | χ² | dof | p-value | Interpretation |
|---|---:|---:|---:|---|
| `transaction type` | 2.324 | 3 | 0.5080 | Independent |
| `merchant_category` | 3.973 | 9 | 0.9132 | Independent |
| `transaction_status` | 0.338 | 1 | 0.5608 | Independent (`FAILED` 0.17% vs `SUCCESS` 0.19%) |
| `sender_age_group` | 11.095 | 4 | **0.0255** | Mildly lower in `46-55` (0.125%) vs `18-25` (0.229%); **not significant** after Bonferroni correction (α = 0.05/12 = 0.0042) |
| `receiver_age_group` | 7.352 | 4 | 0.1184 | Independent |
| `sender_state` | 7.764 | 9 | 0.5580 | Independent |
| `sender_bank` | 9.203 | 7 | 0.2384 | Independent |
| `receiver_bank` | 1.821 | 7 | 0.9691 | Independent |
| `device_type` | 0.457 | 2 | 0.7959 | Independent |
| `network_type` | 2.729 | 3 | 0.4353 | Independent |
| `day_of_week` | 3.645 | 6 | 0.7246 | Independent |
| `is_weekend` | 0.373 | 1 | 0.5416 | Independent |

> **Critical Engineering Takeaway:** `fraud_flag` in `upi_transactions_2024.csv` exhibits no strong relationship with transaction features. **Training a supervised fraud classifier on this column would yield misleading / near-random generalization.**

### 7. Data Quality Problems
1. **No User, Sender, or Recipient IDs:** Each row is isolated; impossible to compute user baselines, new recipients, duplicate payments, or sliding-window velocity.
2. **No Debit/Credit Direction:** Cannot tell if a transaction is income (credit) or expense (debit).
3. **Semantic Category Mismatch:** 100% of `P2P` (112,445), `Bill Payment` (37,368), and `Recharge` (12,527) rows have non-null `merchant_category` and `receiver_age_group` (e.g., `P2P` tagged `Fuel`/`Entertainment`, `Recharge` tagged `Healthcare`).
4. **Missing Final Day of 2024:** `2024-12-31` is absent (365 dates instead of 366).
5. **Missing Critical Statuses:** No `PENDING` or `REVERSED` rows (only `SUCCESS` and `FAILED`).
6. **Integer-Only Amounts:** No paise decimals (unlike real UPI payments such as ₹149.50 or ₹23.75).
7. **Synthetic Random Fraud Label:** Near-zero signal between features and `fraud_flag`.
8. **Non-Standard Column Names:** Spaces and parentheses (`transaction id`, `transaction type`, `amount (INR)`).
9. **No Timezone Offset:** Naive local timestamps (assume IST only if documented as an assumption).

### 8. Feature Suitability for Paytm Saathi
- **Potentially Useful:** `transaction id` (as `source_record_id`), `timestamp` (full-year diurnal curve prior for Phase 3), `amount (INR)` + `merchant_category` (empirical Indian spend distribution priors), `transaction type` (`P2P`/`P2M`/`Bill Payment`/`Recharge`), `transaction_status` (`SUCCESS`/`FAILED` baseline ~5% failure rate), `sender_state` / `sender_bank` / `receiver_bank` / `device_type` / `network_type` (realistic contextual distributions for gig-worker simulation).
- **Cannot Be Directly Used:**
  - `fraud_flag` for supervised fraud model training (near-independent noise).
  - `sender_age_group` / `receiver_age_group` (not available in transaction statements and ethically sensitive).
  - `hour_of_day`, `day_of_week`, `is_weekend` as raw stored columns (redundant — derive canonically from normalized `transaction_timestamp`).

---

## Preliminary Recommended Mapping to Canonical Schema *(Preview for Phase 2)*

*(Subject to your approval before creating `data/reports/dataset_mapping.md`.)*

| Canonical Field | PaySim (`PS_2017...log.csv`) | UPI 2024 (`upi_transactions_2024.csv`) | Notes |
|---|---|---|---|
| `transaction_id` | *Derived*: `PS_` + row index | `transaction id` (prefixed `UPI24_` for global uniqueness) | Keep original ID in `source_record_id` |
| `user_id` | `nameOrig` | `NULL` (not in source) | PaySim has no repeat user profiles |
| `transaction_timestamp` | `NULL` *(keep `step` in source metadata)* | `timestamp` (note: naive; tag timezone assumption) | Never fabricate calendar dates for PaySim |
| `amount` | `amount` *(cast to `NUMERIC/DECIMAL`)* | `amount (INR)` *(cast to `NUMERIC/DECIMAL`)* | Preserve currency ambiguity in PaySim |
| `currency` | `NULL` (unspecified in simulator) | `'INR'` (explicit in column header) | — |
| `transaction_type` | `type` (`CASH_OUT`, `PAYMENT`, `CASH_IN`, `TRANSFER`, `DEBIT`) | `transaction type` (`P2P`, `P2M`, `Bill Payment`, `Recharge`) | Retain source taxonomy + optional mapped category |
| `transaction_direction` | *Derived*: `CASH_IN` → `CREDIT`; others → `DEBIT` (origin perspective) | `NULL` (sender-perspective implied, not explicit for income vs expense) | Document perspective clearly |
| `transaction_status` | `NULL` (not provided) | `transaction_status` (`SUCCESS`, `FAILED`) | Never infer `PENDING`/`REVERSED` |
| `sender_id` | `nameOrig` (masked for display) | `NULL` | — |
| `recipient_id` | `nameDest` (masked for display) | `NULL` | — |
| `recipient_type` | *Derived*: `M*` → `MERCHANT`, `C*` → `CUSTOMER` | *Derived conservatively*: `P2M` → `MERCHANT`, `P2P` → `PERSON`, else `BILLER/UNKNOWN` | Mark as derived |
| `payment_channel` | `NULL` (mobile money simulator) | `'UPI'` (per dataset provenance) | — |
| `reference_number` | `NULL` | `NULL` (synthetic `TXN...` is not a real RRN/UTR) | — |
| `fraud_label` | `isFraud` *(simulator label — NOT confirmed real fraud)* | `fraud_flag` *(synthetic random label — NOT reliable for ML)* | Keep provenance flag |
| `source_dataset` | `'paysim_simulated'` | `'upi_2024_synthetic'` | Mandatory provenance |
| `source_record_id` | Row number (1-indexed) | `transaction id` | Exact traceability |
| `verification_level` | `'SIMULATED'` | `'SIMULATED'` | Consistent with Paytm Saathi trust model |

---

## Key Gaps Requiring Phase 3 Synthetic Gig-Worker Dataset

Because neither original dataset covers these core Paytm Saathi requirements, our Phase 3 generator (`data/synthetic/`) must explicitly supply:
1. **Longitudinal per-worker histories** (~1,000 gig workers × ~100 txns each = ~100,000 records) for baselines, spending deviations, and repeat-recipient tracking.
2. **True gig-worker cash flow:** Income credits (platform payouts, delivery tips, ride fares) **and** daily expense debits (fuel, food, rent, mobile recharge, repairs).
3. **Full status lifecycle:** `SUCCESS`, `PENDING`, `FAILED`, and `REVERSED` (kept distinct from fraud!).
4. **Core safety scenarios:** High-value unusual debits, new recipients, rapid-burst frequency (10-min / 1-hr windows), potential duplicate transactions, unusual active-hour timing, unrecognized debit reports, and **legitimate high-value transactions** (false-positive guardrails!).
5. **Explainable rule-documented labels:** Distinct `anomaly_label`, `fraud_suspicion_label`, and `expected_action` (never conflating anomaly or pending/failed with confirmed fraud).
6. **Multilingual profile metadata:** `preferred_language` (e.g., Telugu, English, Hindi, Tamil, Kannada) and `worker_category`.

---

## Next Step
Awaiting your approval to proceed to **Phase 2** (`data/reports/dataset_mapping.md` with finalized canonical schema, derived-field logic, and mapping rules).
