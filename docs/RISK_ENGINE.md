# Paytm Saathi — Risk Engine Methodology

## Design Philosophy
Paytm Saathi prioritizes **explainability, trust, and low false positives** over opaque ML scores.

- Primary engine: **Deterministic Rules (`rules-v1.0`)**
- Every score (`0–100`) is a **rule-based anomaly indicator**, **never** a calibrated probability of fraud.
- `is_confirmed_fraud` is **always `false`**.
- `PENDING`, `FAILED`, and `REVERSED` transactions **never** trigger fraud suspicion.
- Legitimate high-value debits to known repeat recipients reduce score points (`+15` instead of `+35`) to curb false positives.

## Rules Table (`rules-v1.0`)

| Rule Code | Condition | Points |
|---|---|---:|
| `HIGH_AMOUNT` | Debit ≥ 4× worker average AND ≥ ₹1,500 AND new recipient | +35 |
| `HIGH_AMOUNT_KNOWN_RECIPIENT` | Debit ≥ 4× average AND ≥ ₹1,500 AND known repeat recipient | +15 |
| `ELEVATED_AMOUNT` | Debit ≥ 2.5× average AND ≥ ₹1,000 AND new recipient | +20 |
| `NEW_RECIPIENT` | Recipient never seen in prior debit history | +25 |
| `DUPLICATE_CANDIDATE` | Same amount & recipient within prior 5 minutes | +30 |
| `HIGH_FREQUENCY_BURST` | 2+ prior debits within 10 minutes (3+ total burst) | +25 |
| `UNUSUAL_TIME` (deep night) | Debit between 01:00–04:59 IST | +15 |
| `UNUSUAL_TIME` (off-shift) | Debit outside declared active hours | +10 |
| `STATUS_PENDING` / `FAILED` / `REVERSED` | Informational lifecycle state only | 10 / 5 (no suspicion) |

## Alert Tiers
- `0–14`: `NORMAL`
- `15–34`: `INFORMATIONAL`
- `35–59`: `REQUIRES_ATTENTION`
- `60–100`: `HIGH_PRIORITY`

See [`data/reports/model_evaluation_report.md`](../data/reports/model_evaluation_report.md) for the exact worker-disjoint 100k synthetic benchmark comparing `rules-v1.0` vs Isolation Forest, Random Forest, and XGBoost.
