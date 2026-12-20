# Paytm Saathi — Testing & Build Report

**Date:** 2026-12-20

## 1. Backend Tests (`pytest`)
- **Command:** `python -m pytest backend/tests/test_paytm_saathi.py -v`
- **Result:** **15 passed in 3.61s**
- **Coverage:**
  - PaySim & UPI 2024 canonical normalization + provenance preservation
  - User CSV validation (rejects negative amount & invalid timestamp)
  - Risk engine credit / `PENDING` / `FAILED` / `REVERSED` non-fraud rules
  - `NORMAL_HIGH_VALUE` known-recipient guardrail
  - High-debit + new-recipient + burst + duplicate + unusual-timing detection
  - Leak-free feature engineering (ignores future transactions)
  - Health, demo users, Ravi (`WK0001`) exact daily summary (`₹2,850.00`, 12 txns, 1 pending)
  - Cross-user authorization boundary (`403`)
  - Alert listing & acknowledgment
  - 11-node Telugu & English assistant queries + missing-transaction anti-hallucination
  - Grievance draft lifecycle (`submitted_externally=False`)
  - CSV upload & screenshot OCR fallback (`proof_of_settlement=False`)
  - Multilingual language list & BHASHINI unconfigured fallback

## 2. Frontend Typecheck & Production Build
- **Commands:** `npm run typecheck` && `npm run build` (inside `frontend/`)
- **Result:** **Exited 0**
  - `tsc --noEmit`: 0 errors
  - `vite build`: `dist/index.html` (`0.77 kB`), `dist/assets/index-8PWn4eWD.css` (`21.62 kB`), `dist/assets/index-CWTne1SY.js` (`649.68 kB`, gzip `180.61 kB`) in `17.31s`

## 3. Data Quality & ML Benchmark
- **Synthetic validation:** `scripts/validate_all_datasets.py` → `passed_all_integrity_checks=True`
- **Model benchmark:** `scripts/evaluate_risk_models.py` (worker-disjoint 75/25 split over 100,000 rows):
  - Deterministic Rules (`rules-v1.0`): **P=0.651, R=0.545, F1=0.594, FPR=0.0173**
  - Isolation Forest: P=0.309, R=0.326, F1=0.317, FPR=0.0430
  - Random Forest (balanced): P=0.352, R=0.976, F1=0.517, FPR=0.1062
  - XGBoost (`scale_pos_weight`): P=0.360, R=0.979, F1=0.527, FPR=0.1027
