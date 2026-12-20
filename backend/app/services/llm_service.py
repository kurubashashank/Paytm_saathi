"""
Grounded Groq LLM Service for Paytm Saathi.

CRITICAL TRUST RULE:
The LLM NEVER invents transaction amounts, dates, IDs, statuses, or balances.
It ONLY rewrites/explains the exact structured JSON facts returned by MongoDB services.
If Groq is unconfigured or fails, the caller uses the deterministic template response.
"""

from __future__ import annotations

import json
from typing import Any

from app.core.config import get_settings

LANG_NAMES = {
    "te": "Telugu (natural Telugu-English code-switching in Latin script OR clear Telugu as matches the user's question)",
    "en": "clear simple English",
    "hi": "natural Hindi (or Hinglish matching the user's question)",
    "ta": "natural Tamil",
    "kn": "natural Kannada",
}

ALLOWED_INTENTS = {
    "GRIEVANCE_STATUS",
    "GRIEVANCE_GUIDANCE",
    "DISPUTE_DEBITED_NOT_CREDITED",
    "FAILED_QUERY",
    "PENDING_QUERY",
    "DUPLICATE_QUERY",
    "PHISHING_SAFETY",
    "UNAUTHORIZED_REPORT",
    "SUSPICIOUS_SUMMARY",
    "SUSPICIOUS_INVESTIGATION",
    "BIGGEST_TRANSACTIONS",
    "MULTI_TXN_COMPARE",
    "VELOCITY_QUERY",
    "INCOME_SUMMARY",
    "EXPENSE_SUMMARY",
    "GIG_ANALYTICS",
    "INSURANCE_FIT",
    "TRANSACTION_HISTORY",
    "FOLLOW_UP_WHY",
    "FOLLOW_UP_DETAIL",
    "FOLLOW_UP_NEXT",
    "GENERAL_SAFETY",
}


def classify_intent_with_groq(
    user_message: str,
    recent_history: list[dict[str, str]] | None = None,
) -> str | None:
    """
    Structured JSON intent classifier using Groq.
    - Handles misspellings, Telugu-English code-switching, ambiguous follow-ups, and social-engineering scams.
    - Strictly validated against ALLOWED_INTENTS.
    - Returns None on any failure so caller falls back cleanly to deterministic rules.
    - NEVER authorizes any financial action.
    """
    s = get_settings()
    if not s.groq_configured:
        return None
    try:
        from groq import Groq

        client = Groq(api_key=s.groq_api_key, timeout=8.0)
        hist_str = json.dumps((recent_history or [])[-4:], ensure_ascii=False)[:600]
        intents_list = ", ".join(sorted(ALLOWED_INTENTS))
        sys_p = (
            "You are a strict intent classifier for Paytm Saathi (Indian gig-worker financial safety app). "
            "Users write English (often misspelled), Telugu, Hindi, Tamil, Kannada, or Telugu-English code-switching. "
            f"Choose EXACTLY ONE intent from: [{intents_list}].\n"
            "Rules:\n"
            "- ANY phishing/social-engineering/scam (OTP ask, UPI PIN ask, QR code scan to receive/prize money, AnyDesk/TeamViewer/remote access, lottery link, fake bank/Paytm support call) => PHISHING_SAFETY.\n"
            "- Unrecognized/unauthorized charge ('didn't make', 'don't recognize', 'not me', 'unauthrized', 'cheyyaledhu') => UNAUTHORIZED_REPORT.\n"
            "- Debited but not credited/received => DISPUTE_DEBITED_NOT_CREDITED.\n"
            "- Refund/reversed/failed/money back => FAILED_QUERY.\n"
            "- Pending/stuck ('pendng') => PENDING_QUERY.\n"
            "- Grievance/complaint status => GRIEVANCE_STATUS.\n"
            "- Create/help raise complaint ('complint') => GRIEVANCE_GUIDANCE.\n"
            "- Biggest/largest/highest ('pedda', 'highesst') => BIGGEST_TRANSACTIONS.\n"
            "- Comparing 2+ transaction IDs => MULTI_TXN_COMPARE.\n"
            "- Follow-up asking why/more/explain again/safe? => FOLLOW_UP_WHY or FOLLOW_UP_DETAIL or FOLLOW_UP_NEXT.\n"
            "- Suspicious/flagged ('suspecious') => SUSPICIOUS_SUMMARY or SUSPICIOUS_INVESTIGATION.\n"
            "- Bare rupee amount like '4500' => SUSPICIOUS_INVESTIGATION.\n"
            "- Earned/income/received ('recived', 'ninna earn') => INCOME_SUMMARY.\n"
            "- Spent/expenses/category spend ('expences', 'kharchu', 'ఖర్చు', food/grocery/rent/recharge spend today or this week) => EXPENSE_SUMMARY.\n"
            "- Insurance suitability / which insurance fits me / PMSBY / PMJJBY / health / term / motor cover ('ye insurance', 'బీమా') => INSURANCE_FIT.\n"
            "- Duplicate transactions / paid twice ('డూప్లికేట్', 'rendu sarlu') => DUPLICATE_QUERY.\n"
            "- Gig-worker analytics (fuel spend, food spend this week/month, highest earning day, delivery payments, why expenses increasing, compare this month with last month, work-related spending, weekly financial summary, pending payouts, 'ఇంధనం', 'ఆహారం') => GIG_ANALYTICS.\n"
            'Return ONLY valid JSON: {"intent": "<ONE_ALLOWED_INTENT>"}'
        )
        completion = client.chat.completions.create(
            model=s.groq_model,
            messages=[
                {"role": "system", "content": sys_p},
                {"role": "user", "content": f"HISTORY: {hist_str}\nMESSAGE: {user_message}"},
            ],
            temperature=0.0,
            max_tokens=200,
            response_format={"type": "json_object"},
        )
        raw = (completion.choices[0].message.content or "").strip()
        parsed = json.loads(raw)
        intent = str(parsed.get("intent", "")).strip().upper()
        if intent in ALLOWED_INTENTS:
            return intent
        return None
    except Exception:
        return None


def generate_grounded_reply(
    user_message: str,
    intent: str,
    language: str,
    facts: dict[str, Any],
    fallback_text: str,
) -> tuple[str, bool]:
    """
    Ask Groq to compose a warm, concise, trust-first response strictly grounded on `facts`.
    Returns (response_text, used_groq_bool).
    """
    s = get_settings()
    if not s.groq_configured:
        return fallback_text, False

    try:
        from groq import Groq

        client = Groq(api_key=s.groq_api_key, timeout=15.0)
        lang_desc = LANG_NAMES.get(language, "simple English")
        facts_json = json.dumps(facts, default=str, ensure_ascii=False)[:3500]

        system_prompt = (
            "You are Paytm Saathi, a trust-first financial safety assistant for busy Indian gig workers.\n"
            "STRICT RULES:\n"
            "1. Use ONLY the exact numbers, transaction IDs, statuses, dates, IST timestamps, references, grievances, and reasons in VERIFIED_FACTS JSON.\n"
            "2. Use `recent_conversation` ONLY to understand follow-up references like 'why?', 'that transaction', or 'this'.\n"
            "3. NEVER invent any amount, balance, UTR, transaction, refund guess, or policy timeline.\n"
            "4. Copy rupee amounts (₹...), transaction IDs (GWT...), and statuses EXACTLY verbatim.\n"
            "5. NEVER declare a transaction as 'confirmed fraud'. Always say it is an unusual alert/anomaly that should be verified in the official banking app.\n"
            "6. Pending, failed, or reversed transactions are NOT fraud.\n"
            "7. NEVER claim a complaint was submitted to a bank or NPCI — Paytm Saathi only prepares drafts.\n"
            "8. Keep the answer concise (2–4 short sentences), calm, respectful, and easy to scan while working.\n"
            f"9. Respond in {lang_desc}."
        )

        user_prompt = (
            f"USER_QUESTION: {user_message}\n"
            f"DETECTED_INTENT: {intent}\n"
            f"VERIFIED_FACTS: {facts_json}\n"
            f"DETERMINISTIC_BASELINE_FACTS_TEXT: {fallback_text}\n\n"
            "Write the final helpful reply strictly grounded in VERIFIED_FACTS:"
        )

        completion = client.chat.completions.create(
            model=s.groq_model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.15,
            max_tokens=500,
        )
        content = (completion.choices[0].message.content or "").strip()
        if not content:
            return fallback_text, False
        return content, True
    except Exception:
        return fallback_text, False
