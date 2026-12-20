# Paytm Saathi — 11-Node AI Agent & Multilingual Architecture

## LangGraph Workflow (`backend/app/agents/`)
Nodes executed sequentially on every `/api/v1/assistant/query`:
1. `input_validation` — sanitizes input & extracts transaction IDs (`GWT*`, `UPI24_*`, `PS_*`) and amounts
2. `language_identification` — Unicode script + Telugu/Hindi Latin code-switch detection (`te`, `en`, `hi`, `ta`, `kn`)
3. `intent_classification` — routes suspicious summary/investigation, unauthorized report, income, expense, velocity, duplicate, pending, failed, grievance, or general safety
4. `user_context_retrieval` — fetches worker profile & baseline
5. `transaction_retrieval` — runs SQLAlchemy queries against real DB rows (zero invented figures)
6. `risk_assessment` — attaches rule score, reasons, and `is_confirmed_fraud=False`
7. `policy_retrieval` — pulls approved cited reference guidance (`policy_rag.py`)
8. `response_generation` — formats localized answer keeping IDs, amounts, dates, and references verbatim
9. `evidence_verification` — attaches structured `sources[]` with `verification_level`
10. `response_validation` — guardrail check blocking confirmed-fraud or fake external-submission claims
11. `final_response` — persists conversation history & audit log

Uses native `langgraph.graph.StateGraph` (`langgraph 1.3.5` installed) and **Groq LLM (`openai/gpt-oss-120b`)** strictly grounded on retrieved database JSON facts, with automatic fallback to deterministic multilingual templates if Groq is unavailable.

## Multilingual & Voice (`language_service.py`, `speech_service.py`)
- Supported languages: Telugu (`te` / `te-IN`), English (`en` / `en-IN`), Hindi (`hi` / `hi-IN`), Tamil (`ta` / `ta-IN`), Kannada (`kn` / `kn-IN`)
- Voice provider: **Sarvam AI** (replaces BHASHINI) configured via `SARVAM_API_KEY` & `SARVAM_BASE_URL` in `.env`
  - **STT:** `POST /speech-to-text` (`model: saaras:v3`, `mode: codemix`)
  - **TTS:** `POST /text-to-speech` (`model: bulbul:v3`, `speaker: ritu`, returns base64 WAV)
- Without credentials, text chat remains 100% functional and voice endpoints return explicit `configured: false` fallbacks.
