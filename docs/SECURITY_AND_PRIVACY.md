# Paytm Saathi — Security, Privacy & Responsible AI

- **Zero Secrets in Code:** All credentials loaded via environment variables (`.env.example` template provided; `.env` ignored by Git).
- **No Sensitive Payment Credentials:** Never collects, accepts, or stores UPI PINs, OTPs, CVVs, or banking passwords.
- **Identifier Masking:** Account/sender/recipient identifiers masked via `mask_identifier()` before UI/API output.
- **Provenance Separation:** Every transaction explicitly records `source_dataset`, `source_type`, `verification_level`, and `status_source`.
- **Upload Safety:** Extension whitelist, size limit (`UPLOAD_MAX_MB=10`), sanitized filenames, SHA-256 checksums, UTF-8 validation.
- **Non-Deceptive AI Guardrails:**
  - Risk score is explicitly documented as a rule-based anomaly indicator (0–100), not fraud probability.
  - `is_confirmed_fraud` is always `false`.
  - Screenshots are always `USER_PROVIDED` and `proof_of_settlement: false`.
  - Grievance drafts always set `submitted_externally: false`.
- **Production Auth Gap (Explicit):** Current demo uses `X-User-Id` header scoping (`WK0001` default). Production **must** enforce OAuth2/JWT authentication, HTTPS, RBAC, Postgres encryption-at-rest, and regulated Account Aggregator / PSP consent flows.
