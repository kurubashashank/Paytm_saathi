# Paytm Saathi — Trust-First Conversational Financial Safety Assistant

> **"You focus on earning. Paytm Saathi helps you stay financially aware and protected."**

**Paytm Saathi** is a full-stack AI financial safety companion designed for **Indian gig workers** (delivery partners, cab/auto drivers, independent service providers, freelancers) as well as **personal / salaried users**. It turns transaction histories into proactive financial summaries, explainable anomaly alerts, multilingual conversational investigation (Telugu, English, Hindi, Tamil, Kannada), structured grievance drafts, and RBI/IRDAI guideline-aligned insurance suitability guidance.

> **Important Trust, Security & MVP Notice**  
> This application is a **hackathon MVP** powered by **synthetic/simulated datasets** and **user-uploaded CSV files**. It:
> - Does **not** connect to live bank, NPCI, or UPI infrastructure.
> - Does **not** automatically reverse payments or guarantee refunds.
> - Does **not** submit complaints externally to banks, NPCI, or cybercrime portals (it only prepares organized drafts).
> - Never labels a transaction anomaly or 0–100 risk score as **"confirmed fraud"** or a calibrated fraud probability.
> - Never acts as a licensed insurance broker, underwriter, or source of binding quotes (insurance guidance is educational and need-based only).
> - Never collects UPI PINs, OTPs for banking, ATM PINs, or bank passwords.

---

## Key Features

### 1. Separate Account Types & Secure Authentication
- Distinct **`GIG_WORKER`** and **`PERSON`** (Normal / Personal User) login & registration flows.
- `@gmail.com` **6-digit email OTP verification** via Gmail SMTP (`smtp.gmail.com`).
- Permanent, **immutable 4-digit Paytm Saathi App Safety PIN** stored as a salted PBKDF2-HMAC-SHA256 hash (distinct from UPI PIN/bank passwords).
- Signed HMAC-SHA256 **Bearer session tokens** (`iss`, `aud`, `iat`, `exp`) with strict backend ownership enforcement (`HTTP 401`/`403`) — `X-User-Id` headers are never trusted.
- **Persistent Logout** button in the sticky header, mobile menu, and desktop sidebar (clears all cached client state).

### 2. Gig Worker & Personal Dashboard
- Real backend-computed **Today / Weekly / Monthly** earnings, expenses, recorded net cash flow, pending payouts, fuel/food/work-related expenses, and spending trends.
- Clear provenance badges (`SYNTHETIC`, `USER_UPLOAD`, `OCR_EXTRACTED`) distinguishing simulated data from user-provided evidence.
- One-click **Simulate ₹4,500 Debit** (for live hackathon demos) and **Re-analyze Risk** buttons.

### 3. Explainable Risk Engine & Trust Centre
- Deterministic, versioned rule engine (**`rules-v1.0`**) evaluating amount deviation, new recipients, rapid transaction velocity, duplicate debit candidates, and odd-hour (IST) activity.
- Life-cycle states (`PENDING`, `FAILED`, `REVERSED`) are treated as **informational**, never as fraud.
- Repeat high-value recipients (e.g., regular monthly rent) are distinguished from first-time unknown debits.
- Full **Investigation Modal** and **Trust Centre** with acknowledge/review/escalate actions and audit trail.

### 4. Multilingual Conversational AI Assistant (11-Node LangGraph)
- Native **LangGraph** workflow grounding every answer directly in SQLAlchemy database queries — never inventing amounts, UTRs, statuses, or dates.
- **Groq LLM** (`openai/gpt-oss-120b`) structured JSON intent classification + grounded response generation, paired with deterministic safety & phishing guardrails (`OTP`, `UPI PIN`, QR scan scams, `AnyDesk`, lottery/KYC links).
- **Telugu-script, Tanglish, and English support** across food/fuel/category expenses, duplicate candidates, pending/failed/reversed payments, largest transactions, multi-transaction comparisons, grievance status, and insurance suitability.
- **Sarvam AI Voice Integration** (replaces BHASHINI):
  - Speech-to-Text (`saaras:v3`, `codemix` mode, handles browser `audio/webm;codecs=opus` cleanly).
  - Text-to-Speech (`bulbul:v3`, `ritu` speaker, `22050 Hz` WAV with SHA-256 disk cache in `data/tts_cache/` to minimize API credit usage).
- Multi-turn session memory with strict per-user isolation.

### 5. Grievance & Dispute Resolution Centre
- Structured complaint drafting across dispute categories (unauthorized debit, duplicate payment, debited-but-not-credited, pending/failed/reversed UPI, unknown recipient, suspicious activity, etc.).
- Copyable draft text, policy-based guidance, evidence notes, case reference IDs, and status tracking.
- Always states clearly that drafts are **not** submitted externally.

### 6. Insurance Fit (RBI & IRDAI Guideline-Aligned)
- Dedicated **Insurance Fit** screen (`GET /api/v1/insurance/recommendations`) and assistant intent (`INSURANCE_FIT`).
- Uses recorded monthly earnings, expenses, fuel spend, and worker category — plus optional user-entered monthly savings, age (`18–80`), and dependents.
- Caps indicative affordability at a **conservative 5% of monthly surplus**, activating an **Emergency Cash Buffer** guardrail when savings < ₹1,500/month.
- Maps eligible options honestly:
  - **Govt. Micro-Insurance:** `PMSBY` (₹20/yr, ages 18–70) & `PMJJBY` (₹436/yr, ages 18–50).
  - **Statutory / Road Worker Cover:** `Motor Third-Party / Own-Damage` (when road worker or fuel spend > 0).
  - **IRDAI Standardized Products:** `Arogya Sanjeevani` (health) & `Saral Jeevan Bima` (pure term life, ages 18–65).
- Displays a 4-point **RBI & IRDAI Consumer Protection Checklist** (*Right to Suitability*, *No Forced Bundling & Explicit Consent*, *Right to Transparency*, *30-Day Free-Look Period*) and non-brokerage disclaimer.

### 7. Settings & Account Type Switcher
- Switch between **Normal / Personal User** (`PERSON`) and **Gig Worker** (`GIG_WORKER`) directly in **Settings** (`PUT /api/v1/worker/profile`).
- Validates uniqueness against `(mobile_number, role)` (`HTTP 409` on conflict), auto-aligns `worker_category`, logs a `ROLE_CHANGED` security audit entry, and returns a refreshed signed Bearer token so the UI updates immediately without logout.
- Language preference, daily briefing schedule, upload/OCR consent toggles, provider status, and recent audit trail.

---

## Tech Stack

| Layer | Technologies |
| --- | --- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Recharts, Lucide Icons (lazy-loaded routes) |
| **Backend** | Python 3.13, FastAPI, SQLAlchemy 2.0, Pydantic v2, Uvicorn |
| **AI & Voice** | LangGraph, Groq API (`openai/gpt-oss-120b`), Sarvam AI (`saaras:v3` STT / `bulbul:v3` TTS) |
| **Database** | PostgreSQL (Docker / production via `DATABASE_URL`) or SQLite (`data/paytm_saathi.db` zero-config dev default) |
| **ML / Data** | Pandas, Scikit-learn, XGBoost (offline evaluation benchmarks), deterministic `rules-v1.0` risk engine |
| **Email** | Gmail SMTP (`smtplib` with TLS) for OTP & login alerts |

---

## Repository Structure

```text
Paytym_Saathi/
├── backend/
│   ├── app/
│   │   ├── agents/          # 11-node LangGraph workflow & state
│   │   ├── api/routes/      # Auth, transactions, analytics, alerts, assistant, grievances, insurance, uploads, language, worker, demo
│   │   ├── core/            # Config & Bearer auth/security helpers
│   │   ├── db/              # SQLAlchemy 2.0 engine & 12-table ORM models
│   │   └── services/        # Risk engine, feature engineering, Groq, Sarvam, insurance, analytics, email, policy RAG
│   ├── scripts/             # Personal user synthetic seeder (seed_shashank_personal.py)
│   ├── tests/               # Backend unit & live verification tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/      # Badges, InvestigationModal
│   │   ├── pages/           # Login, Dashboard, Transactions, TrustCentre, Assistant, Grievance, Insights, Insurance, Settings
│   │   ├── api.ts           # Typed REST client
│   │   ├── types.ts         # Shared TypeScript interfaces
│   │   └── App.tsx          # Lazy-loaded shell, role badge & persistent Logout
│   └── package.json
├── data/
│   ├── reports/             # Dataset profiling, mapping, quality & ML benchmark reports
│   └── synthetic/           # Profiles, scenarios & data dictionary (large CSV gitignored & reproducible)
├── scripts/                 # Synthetic dataset generator, validator, importer & model evaluator
├── docs/                    # Architecture, risk engine, AI workflow, security, API & demo guides
├── docker-compose.yml
└── .env.example
```

---

## Quick Start

### 1. Configure Environment Variables
Copy `.env.example` to `.env` and fill in your own credentials (**never commit `.env`**):

```powershell
copy .env.example .env
```

Key variables:
- `APP_SECRET_KEY` — secure random string for signing Bearer tokens
- `DATABASE_URL` — optional PostgreSQL connection URI (omit to use local SQLite `data/paytm_saathi.db`)
- `GROQ_API_KEY` & `GROQ_MODEL=openai/gpt-oss-120b` — Groq LLM explanations & intent classification
- `SARVAM_API_KEY` — Sarvam AI STT/TTS voice features
- `SMTP_EMAIL` & `SMTP_APP_PASSWORD` — Gmail SMTP app password for `@gmail.com` OTP emails

### 2. Datasets & Reproducible Synthetic Generation
Original large datasets are excluded from Git (see `.gitignore`) and kept untouched locally:
- `PS_20174392719_1491204439457_log.csv` (PaySim, ~470 MB, simulated mobile-money)
- `upi_transactions_2024.csv` (~28 MB, synthetic UPI-style)

Regenerate the third synthetic gig-worker dataset (1,000 profiles, 100,000 transactions, 18 scenarios, fixed seed `20261220`), validate, and benchmark:

```powershell
python scripts/generate_synthetic_dataset.py
python scripts/validate_all_datasets.py
python scripts/evaluate_risk_models.py
```

### 3. Database Setup (Optional PostgreSQL via Docker)
```powershell
docker compose up -d postgres
```
*(Skip this step to run locally with SQLite at `data/paytm_saathi.db`.)*

### 4. Import Data & Start Backend
```powershell
python scripts/import_datasets.py
cd backend
python -m pip install -r requirements.txt
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```
Interactive API docs: http://127.0.0.1:8000/docs

### 5. Start Frontend
```powershell
cd frontend
npm install
npm run dev
```
Open: http://localhost:5173

---

## Testing & Build Verification

```powershell
# Backend tests
python -m pytest backend/tests/test_paytm_saathi.py -v

# Frontend typecheck & production build
cd frontend
npm run typecheck
npm run build
```

---

## Demo Walkthrough Highlights
1. **Register / Sign In** as either a **Gig Worker** or **Personal User** using a valid `@gmail.com` OTP and a permanent 4-digit Saathi App Safety PIN.
2. Inspect the **Dashboard** for backend-calculated daily, weekly, and monthly summaries, pending payments, and work-related vs everyday expenses.
3. Click **Simulate ₹4,500 Debit** to test live ingestion and explainable risk scoring in the **Trust Centre**.
4. Open **AI Assistant** and try Telugu/English queries:
   - `"నేను ఈ week లో ఎంత ఖర్చు చేశాను food కి"`
   - `"Naa account lo duplicate transactions emaina unnaya?"`
   - `"What insurance fits me?"` / `"Naaku ye insurance correct?"`
   - `"Ee transaction endhuku flag ayyindi?"`
5. Open **Insurance Fit** to personalize protection guidance using your savings, age, and dependents under the RBI & IRDAI suitability checklist.
6. Draft a complaint in the **Grievance Centre** with organized evidence (draft-only; never submitted externally).
7. Switch account role anytime between **Normal / Personal User** and **Gig Worker** in **Settings**.

---

## Documentation Index
- [Dataset Analysis Report](data/reports/dataset_analysis_report.md)
- [Canonical Schema & Mapping](data/reports/dataset_mapping.md)
- [Data Quality Report](data/reports/data_quality_report.md)
- [Risk Engine & ML Benchmark](data/reports/model_evaluation_report.md)
- [Synthetic Data Dictionary](data/synthetic/data_dictionary.md)
- [System Architecture](docs/SYSTEM_ARCHITECTURE.md)
- [Implementation Progress](docs/IMPLEMENTATION_PROGRESS.md)
- [Risk Engine Methodology](docs/RISK_ENGINE.md)
- [AI Agent & Multilingual Architecture](docs/AI_AGENT_WORKFLOW.md)
- [Security & Privacy](docs/SECURITY_AND_PRIVACY.md)
- [API Documentation](docs/API_DOCUMENTATION.md)
- [Demo Guide](docs/DEMO_GUIDE.md)
- [Testing Report](docs/TESTING_REPORT.md)
