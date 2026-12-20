# Paytm Saathi — API Documentation

Base prefix: `/api/v1` (plus `GET /health`). Demo user scoping uses header `X-User-Id` (defaults to `WK0001`).

| Group | Method & Path | Purpose |
|---|---|---|
| Health | `GET /health` | Service status, DB engine, Sarvam AI / Groq / LangGraph flags |
| Transactions | `GET /api/v1/transactions` | Filtered/paginated transactions (date, direction, status, risk, search) |
| Transactions | `GET /api/v1/transactions/{id}` | Detail view with ownership check (403 on cross-user) |
| Transactions | `GET /api/v1/transactions/summary` | Today's summary + global source dataset counts |
| Transactions | `POST /api/v1/transactions/upload` | UTF-8 CSV upload with validation & risk scoring |
| Transactions | `POST /api/v1/transactions/import` | Import `synthetic`, `upi_2024`, or `paysim` sample |
| Alerts | `GET /api/v1/alerts` | List explainable alerts |
| Alerts | `GET /api/v1/alerts/{id}` | Single alert with linked transaction |
| Alerts | `POST /api/v1/alerts/{id}/acknowledge` | Review (`ACKNOWLEDGED`, `DISMISSED`, `ESCALATED`, `OPEN`) |
| Risk | `POST /api/v1/risk/analyze` | Score single transaction or re-evaluate user history |
| Risk | `GET /api/v1/risk/transactions/{id}` | Full risk breakdown, features, and disclaimer |
| Assistant | `POST /api/v1/assistant/query` | 11-node multilingual DB-grounded assistant |
| Assistant | `GET /api/v1/assistant/history` | Saved conversation sessions & messages |
| Grievances | `POST /api/v1/grievances` | Create draft (`submitted_externally=false`) |
| Grievances | `GET /api/v1/grievances` | List user's cases & evidence |
| Grievances | `GET /api/v1/grievances/{case_id}` | Case detail |
| Grievances | `POST /api/v1/grievances/{case_id}/update` | Update status/statement/evidence note |
| Analytics | `GET /api/v1/analytics/daily\|weekly\|monthly\|range` | Income, expenses, categories, status distribution, briefing |
| Language | `GET /api/v1/languages` | Supported languages (`te`, `en`, `hi`, `ta`, `kn`) + voice status |
| Language | `POST /api/v1/language/transcribe` | Sarvam AI STT (`saaras:v3`, `codemix`) |
| Language | `POST /api/v1/language/speak` | Sarvam AI TTS (`bulbul:v3`, `ritu`, WAV base64) |
| Uploads | `POST /api/v1/uploads/statement` | CSV statement upload |
| Uploads | `POST /api/v1/uploads/screenshot` | Image validation + optional OCR (`USER_PROVIDED`, never proof) |
| Demo | `GET /api/v1/demo/users` | Demo worker profiles |
| Demo | `GET\|POST /api/v1/demo/preferences` | Language & consent settings |
| Demo | `POST /api/v1/demo/simulate-incoming` | Inject synthetic ₹4,500 event for live monitoring demo |
| Demo | `GET /api/v1/demo/audit-logs` | Audit trail |
| Demo | `POST /api/v1/demo/reset` | Reset demo state cleanly |
