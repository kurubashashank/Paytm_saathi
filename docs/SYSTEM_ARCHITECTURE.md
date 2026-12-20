# Paytm Saathi — System Architecture

```text
React + TypeScript + Tailwind + Recharts (Vite :5173)
  │  Dashboard | Transactions | Trust Centre | Assistant | Grievances | Insights | Settings
  ▼  HTTPS / REST (/api/v1/*) with X-User-Id demo scope
FastAPI Application (backend/app/main.py :8000)
  ├── Routes: transactions, alerts, risk, assistant, grievances, analytics, language, uploads, demo
  ├── Services:
  │     ├── ingestion_service.py      (chunked PaySim/UPI24/Synthetic + CSV + Screenshot OCR hook)
  │     ├── normalization_service.py  (canonical transaction schema + provenance)
  │     ├── feature_engineering.py    (strictly leak-free point-in-time features)
  │     ├── risk_engine.py            (deterministic rules-v1.0; non-fraud disclaimers)
  │     ├── transaction_service.py    (CRUD, masking, alert creation, audit logging)
  │     ├── analytics_service.py      (daily/weekly/monthly summaries + daily briefing)
  │     ├── grievance_service.py      (drafts, evidence, policy guidance, no external submission)
  │     ├── policy_rag.py             (cited approved reference passages)
  │     ├── language_service.py       (te, en, hi, ta, kn + code-switching preservation)
  │     └── speech_service.py         (BHASHINI Dhruva ASR/TTS adapter + explicit fallback)
  ├── Agent Orchestrator (backend/app/agents/):
  │     └── 11-node StateGraph (native LangGraph when installed, compatible runner fallback)
  └── Persistence (SQLAlchemy 2.0 ORM — 12 tables):
        PostgreSQL (primary via DATABASE_URL / docker-compose.yml) or local SQLite (dev default)
```

## Database Tables (12)
1. `users`
2. `worker_profiles`
3. `transaction_sources`
4. `transactions` (canonical schema + provenance + denormalized risk snapshot)
5. `risk_assessments` (versioned scoring + features snapshot)
6. `alerts` (deduplicated per `transaction_id` + `model_version`)
7. `grievances` (`submitted_externally = false` always in MVP)
8. `grievance_evidence`
9. `conversations`
10. `conversation_messages`
11. `user_preferences`
12. `audit_logs`
