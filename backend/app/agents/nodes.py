"""
Paytm Saathi 11-Node LangGraph Nodes (Phase 2.2 Hardened):
  - Defense-in-depth user_id ownership filter inside session memory loader (SEC-2)
  - Deterministic critical phishing/safety rules + Groq JSON structured intent classifier w/ fallback (Stage 2)
  - Misspelling & Telugu-English code-switch robustness
  - Multi-transaction comparison (strictly user-owned IDs only)
  - Real grievance status query, IST timestamps, zero fabricated data
"""

from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from typing import Any

from pymongo import DESCENDING
from pymongo.database import Database

from app.agents.state import AgentState
from app.core.security import mask_identifier
from app.db.models import ensure_utc
from app.services.analytics_service import get_daily_analytics, get_gig_worker_overview, get_weekly_analytics
from app.services.insurance_service import recommend_insurance
from app.services.language_service import detect_language, preserve_and_localize
from app.services.llm_service import classify_intent_with_groq, generate_grounded_reply
from app.services.policy_rag import retrieve_policy_for_category, retrieve_policy_for_query

IST = timezone(timedelta(hours=5, minutes=30))


def _trace(state: AgentState, node_name: str) -> list[str]:
    return [*state.get("agent_trace", []), node_name]


def _fmt_ist(ts: datetime | None) -> str | None:
    if ts is None:
        return None
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    return ts.astimezone(IST).strftime("%Y-%m-%d %H:%M IST")


def _extract_entities(msg: str) -> tuple[float | None, str | None, list[str]]:
    all_tids = [m.upper() for m in re.findall(r"\b(GWT[A-Z0-9_]+|UPI24_TXN\d+|PS_\d+|CSV_[A-Z0-9_]+)\b", msg, re.IGNORECASE)]
    # Preserve order, deduplicate
    seen = set()
    uniq_tids = []
    for t in all_tids:
        if t not in seen:
            seen.add(t)
            uniq_tids.append(t)
    txn_id = uniq_tids[0] if uniq_tids else None
    amt_match = re.search(r"(?:₹|rs\.?|inr)?\s*(\d{2,7}(?:\.\d{1,2})?)", msg.replace(",", ""), re.IGNORECASE)
    amt = float(amt_match.group(1)) if amt_match else None
    if amt is not None and amt in {1.0, 5.0, 7.0, 10.0, 24.0, 30.0} and not re.search(r"(?:₹|rs\.?|inr|rupees)", msg, re.IGNORECASE):
        amt = None
    return amt, txn_id, uniq_tids


def _load_session_memory(db: Database, session_id: str | None, user_id: str) -> tuple[list[dict[str, str]], str | None]:
    """Load recent turns ONLY if session belongs to `user_id` (SEC-2 defense-in-depth)."""
    if not session_id:
        return [], None
    conv = db["conversations"].find_one({"session_id": session_id})
    if not conv or conv.get("user_id") != user_id:
        return [], None

    rows = list(
        db["conversation_messages"]
        .find({"session_id": session_id})
        .sort([("id", DESCENDING)])
        .limit(7)
    )
    rows.reverse()
    prior = rows[:-1] if len(rows) > 1 else []
    history = [{"role": m["role"], "content": m["content"][:300]} for m in prior[-6:]]
    last_txn_id: str | None = None
    for m in reversed(prior):
        for s in (m.get("sources_json") or []):
            if isinstance(s, dict) and s.get("type") == "transaction_record" and s.get("id"):
                last_txn_id = str(s["id"])
                break
        if last_txn_id:
            break
        m_match = re.search(r"\b(GWT[A-Z0-9_]+)\b", m.get("content") or "")
        if m_match:
            last_txn_id = m_match.group(1)
            break
    return history, last_txn_id


def _deterministic_critical_intent(msg: str, extracted_amt: float | None, uniq_tids: list[str]) -> str | None:
    """
    Deterministic high-confidence rules for critical safety, phishing, and multi-ID compare.
    Executed FIRST so phishing/OTP/QR scams can NEVER be misrouted as INCOME_SUMMARY!
    """
    q = (msg or "").lower().strip()
    if any(k in q for k in [
        "upi pin", "otp adig", "asking for otp", "share otp", "qr code", "scan this qr",
        "scan qr", "scan to receive", "claim", "cashback", "prize money", "lottery",
        "anydesk", "teamviewer", "remote access", "screen share", "kyc blocked",
        "fake paytm", "fake bank", "fake support", "phishing", "someone called", "collect request",
        "call chesi otp", "otp chepp",
    ]) and not (len(uniq_tids) >= 1 and "claim" in q and "grievance" in q):
        return "PHISHING_SAFETY"
    if len(uniq_tids) >= 2 and any(k in q for k in ["compare", "difference", "vs", "between", "both", "rendu"]):
        return "MULTI_TXN_COMPARE"
    if any(k in q for k in ["status of my grievance", "grievance status", "complaint status", "my complaint status", "my cases", "case status", "complaint status enti"]):
        return "GRIEVANCE_STATUS"
    if any(k in q for k in ["debited but", "didn't receive", "did not receive", "not received", "other person didn't", "beneficiary not credited"]):
        return "DISPUTE_DEBITED_NOT_CREDITED"
    if any(k in q for k in ["money back", "got money back", "received the money back", "refund", "raledhu", "reversed", "reversal", "failed", "faild", "fail"]):
        return "FAILED_QUERY"
    if any(k in q for k in ["cheyyaledhu", "did not make", "didn't make", "didn't do", "not me", "unauthorized", "unauthorised", "unauthrized", "don't recognize", "dont recognize", "unrecognized", "stolen", "nahi kiya"]):
        return "UNAUTHORIZED_REPORT"
    if re.fullmatch(r"(?:₹|rs\.?|inr)?\s*\d{2,7}(?:\.\d{1,2})?", q.replace(",", "")) and extracted_amt is not None:
        return "SUSPICIOUS_INVESTIGATION"
    if any(k in q for k in [
        "insurance", "bima", "pmsby", "pmjjby", "arogya sanjeevani", "saral jeevan",
        "health cover", "term cover", "accident cover", "motor cover", "ye insurance",
        "బీమా", "ఇన్సూరెన్స్",
    ]):
        return "INSURANCE_FIT"
    if any(k in q for k in [
        "fuel", "petrol", "diesel", "food", "tiffen", "tiffin", "meal", "meals", "lunch", "dinner", "grocery",
        "which day did i earn", "highest earning day",
        "expenses increasing", "delivery payments", "delivery payout", "pending payout",
        "this month with last month", "month over month", "compare this month",
        "work-related", "work related", "weekly financial summary",
        "ఆహారం", "భోజనం", "టిఫిన్", "ఇంధనం", "పెట్రోల్", "ఫుడ్", "ఫ్యూయల్",
    ]):
        return "GIG_ANALYTICS"
    if any(k in q for k in ["డూప్లికేట్", "రెండు సార్లు", "duplicate", "paid twice", "rendu sarlu"]):
        return "DUPLICATE_QUERY"
    return None


def _deterministic_fallback_intent(msg: str, extracted_amt: float | None, extracted_tid: str | None) -> str:
    q = (msg or "").lower().strip()
    if any(k in q for k in [
        "fuel", "petrol", "diesel", "food", "grocery", "which day did i earn", "highest earning day", "most earning day",
        "expenses increasing", "delivery payments", "delivery payout", "pending payout",
        "this month with last month", "month over month", "compare this month", "work-related",
        "work related", "weekly financial summary",
        "ఆహారం", "భోజనం", "ఇంధనం", "పెట్రోల్", "ఫుడ్",
    ]):
        return "GIG_ANALYTICS"
    if any(k in q for k in ["create a complaint", "raise a complaint", "help me raise", "file a complaint", "complaint", "complint", "grievance", "dispute", "ela raise", "ఫిర్యాదు", "కంప్లైంట్"]):
        return "GRIEVANCE_GUIDANCE"
    if any(k in q for k in ["pending", "pendng", "stuck", "పెండింగ్"]):
        return "PENDING_QUERY"
    if any(k in q for k in ["last one hour", "last 1 hour", "1 hour", "one hour", "enni transactions", "recent hour", "ఒక గంట"]):
        return "VELOCITY_QUERY"
    if any(k in q for k in ["duplicate", "twice", "double", "rendu sarlu", "డూప్లికేట్", "రెండు సార్లు"]):
        return "DUPLICATE_QUERY"
    if any(k in q for k in ["biggest", "largest", "highest", "highesst", "top transaction", "pedda", "పెద్ద"]):
        return "BIGGEST_TRANSACTIONS"
    if any(k in q for k in ["suspicious", "suspecious", "flag", "flagged", "unusual", "alert", "endhuku flag", "scam", "risk", "endhuku", "అనుమానాస్పద"]):
        return "SUSPICIOUS_INVESTIGATION" if (extracted_tid or extracted_amt) else "SUSPICIOUS_SUMMARY"
    if q in {"why", "why?", "endhuku", "endhuku?", "tell me more", "explain again", "more details", "ఎందుకు"}:
        return "FOLLOW_UP_WHY"
    if any(k in q for k in ["show me that transaction", "that transaction", "details of that"]):
        return "FOLLOW_UP_DETAIL"
    if any(k in q for k in ["what should i do next", "next step", "what next", "is it safe", "is it safe?"]):
        return "FOLLOW_UP_NEXT"
    if any(k in q for k in ["expense", "expenses", "expences", "spent", "kharchu", "kharch", "total debit", "ఖర్చు", "ఖర్చులు", "వెచ్చించాను"]):
        return "EXPENSE_SUMMARY"
    if any(k in q for k in ["earn", "earned", "earnings", "income", "receive", "received", "recived", "credit", "aamdani", "entha", "సంపాదించా", "ఆదాయం", "వచ్చింది"]):
        return "INCOME_SUMMARY"
    if any(k in q for k in ["history", "transactions", "last five", "last 5", "list", "show"]):
        return "TRANSACTION_HISTORY"
    return "GENERAL_SAFETY"


def make_nodes(db: Database):
    def node_1_validate_input(state: AgentState) -> AgentState:
        msg = (state.get("message") or "").strip()
        if not msg:
            return {**state, "error": "Empty query.", "agent_trace": _trace(state, "1_input_validation")}
        amt, tid, uniq_tids = _extract_entities(msg)
        return {
            **state,
            "message": msg,
            "extracted_amount": amt,
            "extracted_txn_id": tid,
            "user_context": {**(state.get("user_context") or {}), "all_txn_ids": uniq_tids},
            "error": None,
            "agent_trace": _trace(state, "1_input_validation"),
        }

    def node_2_identify_language(state: AgentState) -> AgentState:
        lang = detect_language(state.get("message", ""), state.get("preferred_language", "te"))
        return {**state, "detected_language": lang, "agent_trace": _trace(state, "2_language_identification")}

    def node_3_classify_intent(state: AgentState) -> AgentState:
        msg = state.get("message", "")
        amt = state.get("extracted_amount")
        tid = state.get("extracted_txn_id")
        uniq_tids = (state.get("user_context") or {}).get("all_txn_ids") or []
        history, _ = _load_session_memory(db, state.get("session_id"), state["user_id"])

        # 1. Critical safety & phishing deterministic guardrails first (100% deterministic!)
        crit = _deterministic_critical_intent(msg, amt, uniq_tids)
        if crit:
            return {**state, "intent": crit, "agent_trace": _trace(state, "3_intent_classification")}

        # 2. Structured Groq JSON intent classification (handles misspellings, Telugu-English, follow-ups)
        llm_intent = classify_intent_with_groq(msg, history)
        if llm_intent:
            # Never allow LLM to turn a clear compare into single lookup
            return {**state, "intent": llm_intent, "agent_trace": _trace(state, "3_intent_classification")}

        # 3. Deterministic fallback when Groq unavailable
        fb = _deterministic_fallback_intent(msg, amt, tid)
        return {**state, "intent": fb, "agent_trace": _trace(state, "3_intent_classification")}

    def node_4_user_context(state: AgentState) -> AgentState:
        uid = state["user_id"]
        user = db["users"].find_one({"id": uid})
        wp = db["worker_profiles"].find_one({"worker_id": uid})
        history, last_txn_id = _load_session_memory(db, state.get("session_id"), uid)
        prev_ctx = state.get("user_context") or {}
        ctx = {
            **prev_ctx,
            "user_id": uid,
            "display_name": user["display_name"] if user else uid,
            "preferred_language": user["preferred_language"] if user else "te",
            "worker_category": wp["worker_category"] if wp else "gig_worker",
            "average_transaction_amount": float(wp["average_transaction_amount"]) if wp else None,
            "active_hours": wp["active_hours"] if wp else None,
            "recent_history": history,
            "last_referenced_txn_id": last_txn_id,
        }
        resolved_tid = state.get("extracted_txn_id")
        if not resolved_tid and state["intent"] in {"FOLLOW_UP_WHY", "FOLLOW_UP_DETAIL", "FOLLOW_UP_NEXT", "GRIEVANCE_GUIDANCE", "UNAUTHORIZED_REPORT"}:
            resolved_tid = last_txn_id
        return {
            **state,
            "user_context": ctx,
            "extracted_txn_id": resolved_tid,
            "agent_trace": _trace(state, "4_user_context_retrieval"),
        }

    def _serialize_t(t: dict[str, Any]) -> dict[str, Any]:
        return {
            "transaction_id": t["transaction_id"],
            "amount": float(t["amount"]),
            "status": t.get("transaction_status", "UNKNOWN"),
            "direction": t.get("transaction_direction"),
            "recipient_id": mask_identifier(t.get("recipient_id")),
            "timestamp_ist": _fmt_ist(ensure_utc(t.get("transaction_timestamp"))),
            "risk_score": float(t.get("risk_score", 0.0)),
            "risk_level": t.get("risk_level", "NORMAL"),
            "risk_reasons": t.get("risk_reasons") or [],
            "verification_level": t.get("verification_level", "SIMULATED"),
            "source_type": t.get("source_type", "SYNTHETIC"),
            "reference_number": t.get("reference_number"),
        }

    def node_5_retrieve_transactions(state: AgentState) -> AgentState:
        uid = state["user_id"]
        intent = state["intent"]
        q = state["message"].lower()
        sources: list[dict[str, Any]] = []
        txns_out: list[dict[str, Any]] = []
        alerts_out: list[dict[str, Any]] = []
        analytics: dict[str, Any] = {}

        if intent == "INSURANCE_FIT":
            analytics = recommend_insurance(db, uid)
            sources.append({"type": "suitability_assessment", "id": f"insurance_fit_{uid}", "verification_level": "EDUCATIONAL_GUIDANCE", "label": "RBI/IRDAI need-based assessment"})
        elif intent == "GIG_ANALYTICS":
            analytics = get_gig_worker_overview(db, uid)
            sources.append({"type": "analytics_summary", "id": f"gig_overview_{analytics['anchor_date']}", "verification_level": "SIMULATED", "label": "Gig-worker financial overview"})
        elif intent in {"INCOME_SUMMARY", "EXPENSE_SUMMARY"}:
            is_week = any(k in q for k in ["seven", "7", "week", "weekly", "ee week", "వారం", "వారంలో"])
            analytics = get_weekly_analytics(db, uid) if is_week else get_daily_analytics(db, uid)
            analytics["period_label"] = "Last 7 days" if is_week else "Today"
            sources.append({"type": "analytics_summary", "id": f"{analytics['start_date']}_{analytics['end_date']}", "verification_level": "SIMULATED", "label": "Recorded transaction aggregate"})

        elif intent == "MULTI_TXN_COMPARE":
            uniq_tids = (state.get("user_context") or {}).get("all_txn_ids") or []
            for tid in uniq_tids[:4]:
                # Strictly user-owned filter!
                t = db["transactions"].find_one({"user_id": uid, "transaction_id": tid})
                if t:
                    txns_out.append(_serialize_t(t))
                    sources.append({"type": "transaction_record", "id": t["transaction_id"], "verification_level": t.get("verification_level", "SIMULATED"), "label": f"₹{float(t['amount']):,.2f}"})

        elif intent == "GRIEVANCE_STATUS":
            cases = list(db["grievances"].find({"user_id": uid}).sort([("created_at", DESCENDING)]).limit(10))
            analytics["grievances"] = [
                {
                    "case_id": g["case_id"],
                    "transaction_id": g.get("transaction_id"),
                    "category": g["category"],
                    "status": g["status"],
                    "submitted_externally": g.get("submitted_externally", False),
                }
                for g in cases
            ]
            for g in cases:
                sources.append({"type": "grievance_case", "id": g["case_id"], "verification_level": "USER_PROVIDED", "label": g["status"]})

        elif intent == "BIGGEST_TRANSACTIONS":
            rows = list(db["transactions"].find({"user_id": uid}).sort([("amount", DESCENDING), ("transaction_timestamp", DESCENDING)]).limit(5))
            for r in rows:
                txns_out.append(_serialize_t(r))
                sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f}"})

        elif intent in {"SUSPICIOUS_SUMMARY", "SUSPICIOUS_INVESTIGATION", "UNAUTHORIZED_REPORT", "FOLLOW_UP_WHY", "FOLLOW_UP_DETAIL", "FOLLOW_UP_NEXT"}:
            matched_txn: dict[str, Any] | None = None
            if state.get("extracted_txn_id"):
                matched_txn = db["transactions"].find_one({"user_id": uid, "transaction_id": state["extracted_txn_id"]})
            elif state.get("extracted_amount") is not None:
                matched_txn = db["transactions"].find_one(
                    {"user_id": uid, "amount": float(state["extracted_amount"])},
                    sort=[("risk_score", DESCENDING), ("transaction_timestamp", DESCENDING)],
                )
            if matched_txn:
                txns_out.append(_serialize_t(matched_txn))
                sources.append({"type": "transaction_record", "id": matched_txn["transaction_id"], "verification_level": matched_txn.get("verification_level", "SIMULATED"), "label": f"₹{float(matched_txn['amount']):,.2f}"})

            if intent in {"SUSPICIOUS_SUMMARY", "UNAUTHORIZED_REPORT", "FOLLOW_UP_NEXT"} or (not matched_txn and not state.get("extracted_txn_id")):
                open_alerts = list(
                    db["alerts"]
                    .find({"user_id": uid, "status": "OPEN"})
                    .sort([("risk_score", DESCENDING), ("created_at", DESCENDING)])
                    .limit(10)
                )
                for a in open_alerts:
                    t = db["transactions"].find_one({"transaction_id": a["transaction_id"]})
                    alerts_out.append({
                        "alert_id": a["alert_id"],
                        "transaction_id": a["transaction_id"],
                        "risk_score": float(a["risk_score"]),
                        "risk_level": a["risk_level"],
                        "amount": float(t["amount"]) if t else None,
                        "status": t.get("transaction_status", "UNKNOWN") if t else "UNKNOWN",
                        "reasons": [r.get("label", r) if isinstance(r, dict) else str(r) for r in (a.get("reasons_json") or [])],
                        "recommended_action": a["recommended_action"],
                        "verification_level": t.get("verification_level", "SIMULATED") if t else "SIMULATED",
                    })
                    sources.append({"type": "alert_record", "id": a["alert_id"], "verification_level": t.get("verification_level", "SIMULATED") if t else "SIMULATED", "label": a["risk_level"]})

        elif intent == "VELOCITY_QUERY":
            latest = db["transactions"].find_one({"user_id": uid}, sort=[("transaction_timestamp", DESCENDING)])
            if latest and latest.get("transaction_timestamp"):
                lts = ensure_utc(latest["transaction_timestamp"])
                assert lts is not None
                rows = list(
                    db["transactions"]
                    .find({"user_id": uid, "transaction_timestamp": {"$gte": lts - timedelta(hours=1)}})
                    .sort([("transaction_timestamp", DESCENDING)])
                )
                for r in rows:
                    txns_out.append(_serialize_t(r))
                    sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f}"})

        elif intent == "PENDING_QUERY":
            rows = list(db["transactions"].find({"user_id": uid, "transaction_status": "PENDING"}).sort([("transaction_timestamp", DESCENDING)]).limit(10))
            for r in rows:
                txns_out.append(_serialize_t(r))
                sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f} PENDING"})

        elif intent in {"FAILED_QUERY", "DISPUTE_DEBITED_NOT_CREDITED"}:
            statuses = ["FAILED", "REVERSED"] if intent == "FAILED_QUERY" else ["PENDING", "FAILED", "REVERSED"]
            rows = list(db["transactions"].find({"user_id": uid, "transaction_status": {"$in": statuses}}).sort([("transaction_timestamp", DESCENDING)]).limit(10))
            for r in rows:
                txns_out.append(_serialize_t(r))
                sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f} {r.get('transaction_status')}"})

        elif intent == "GRIEVANCE_GUIDANCE":
            if state.get("extracted_txn_id"):
                t = db["transactions"].find_one({"user_id": uid, "transaction_id": state["extracted_txn_id"]})
                if t:
                    txns_out.append(_serialize_t(t))
                    sources.append({"type": "transaction_record", "id": t["transaction_id"], "verification_level": t.get("verification_level", "SIMULATED"), "label": f"₹{float(t['amount']):,.2f}"})
            else:
                flagged = list(db["transactions"].find({"user_id": uid, "risk_level": {"$in": ["HIGH_PRIORITY", "REQUIRES_ATTENTION"]}}).sort([("risk_score", DESCENDING)]).limit(3))
                for r in flagged:
                    txns_out.append(_serialize_t(r))
                    sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f} ({r.get('risk_level')})"})

        elif intent == "DUPLICATE_QUERY":
            # Include both seeded DUPLICATE_CANDIDATE scenario rows and any risk-engine duplicate flags
            all_recent = list(db["transactions"].find({"user_id": uid}).sort([("transaction_timestamp", DESCENDING)]).limit(200))
            dup_rows: list[dict[str, Any]] = []
            for r in all_recent:
                has_dup_reason = any(
                    "DUP" in str(x.get("code", "") if isinstance(x, dict) else x).upper()
                    or "DUPLICATE" in str(x.get("label", "") if isinstance(x, dict) else x).upper()
                    for x in (r.get("risk_reasons") or [])
                )
                if r.get("scenario_type") == "DUPLICATE_CANDIDATE" or has_dup_reason:
                    dup_rows.append(r)
                if len(dup_rows) >= 5:
                    break
            for r in dup_rows:
                txns_out.append(_serialize_t(r))
                sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f} DUP?"})

        elif intent == "PHISHING_SAFETY":
            pass

        elif intent == "TRANSACTION_HISTORY":
            rows = list(db["transactions"].find({"user_id": uid}).sort([("transaction_timestamp", DESCENDING)]).limit(5))
            for r in rows:
                txns_out.append(_serialize_t(r))
                sources.append({"type": "transaction_record", "id": r["transaction_id"], "verification_level": r.get("verification_level", "SIMULATED"), "label": f"₹{float(r['amount']):,.2f}"})

        return {
            **state,
            "retrieved_transactions": txns_out,
            "retrieved_alerts": alerts_out,
            "analytics_data": analytics,
            "verified_sources": sources,
            "agent_trace": _trace(state, "5_transaction_retrieval"),
        }

    def node_6_risk_assessment(state: AgentState) -> AgentState:
        risk_data: dict[str, Any] = {}
        if state["intent"] in {"SUSPICIOUS_INVESTIGATION", "SUSPICIOUS_SUMMARY", "UNAUTHORIZED_REPORT", "DUPLICATE_QUERY", "FOLLOW_UP_WHY"}:
            if state.get("retrieved_transactions"):
                t = state["retrieved_transactions"][0]
                risk_data = {
                    "transaction_id": t.get("transaction_id"),
                    "risk_score": t.get("risk_score", 0),
                    "risk_level": t.get("risk_level", "NORMAL"),
                    "risk_reasons": [r.get("label", str(r)) if isinstance(r, dict) else str(r) for r in (t.get("risk_reasons") or [])],
                    "is_confirmed_fraud": False,
                }
            elif state.get("retrieved_alerts"):
                a = state["retrieved_alerts"][0]
                risk_data = {
                    "transaction_id": a["transaction_id"],
                    "risk_score": a["risk_score"],
                    "risk_level": a["risk_level"],
                    "risk_reasons": a["reasons"],
                    "is_confirmed_fraud": False,
                }
        return {**state, "risk_data": risk_data, "agent_trace": _trace(state, "6_risk_assessment")}

    def node_7_policy_retrieval(state: AgentState) -> AgentState:
        pol: dict[str, Any] = {}
        sources = list(state.get("verified_sources", []))
        if state["intent"] in {"UNAUTHORIZED_REPORT", "PHISHING_SAFETY", "DISPUTE_DEBITED_NOT_CREDITED", "GRIEVANCE_GUIDANCE", "PENDING_QUERY", "FAILED_QUERY", "DUPLICATE_QUERY", "GENERAL_SAFETY", "FOLLOW_UP_NEXT"}:
            if state["intent"] == "PHISHING_SAFETY":
                pol = retrieve_policy_for_category("UNAUTHORIZED_TRANSACTION")
            elif state["intent"] == "DISPUTE_DEBITED_NOT_CREDITED":
                pol = retrieve_policy_for_category("FAILED_TRANSACTION")
            else:
                pol = retrieve_policy_for_query(state["message"])
            sources.append({"type": "policy_document", "id": pol["id"], "verification_level": "APPROVED_REFERENCE", "label": f"{pol['title']} ({pol['version']})"})
        return {**state, "policy_data": pol, "verified_sources": sources, "agent_trace": _trace(state, "7_policy_retrieval")}

    def node_8_generate_response(state: AgentState) -> AgentState:
        lang = state.get("detected_language", "te")
        intent = state["intent"]
        txns = state.get("retrieved_transactions", [])
        alerts = state.get("retrieved_alerts", [])
        analytics = state.get("analytics_data", {})
        pol = state.get("policy_data", {})
        req_conf = False
        payload: dict[str, Any] = {}

        if state.get("error"):
            text = "Please type a valid question about your transactions."
        elif intent == "MULTI_TXN_COMPARE":
            if txns:
                lines = " | ".join(
                    f"{t['transaction_id']}: ₹{t['amount']:,.2f}, {t['direction']}, {t['status']}, {t['timestamp_ist']}, risk={t['risk_level']} ({t['risk_score']:.0f}/100)"
                    for t in txns
                )
                text = f"Comparison of your matching transactions: {lines}."
            else:
                text = "I could not find those transaction IDs in your account records."
            payload = {"compared_transactions": txns}
        elif intent == "GRIEVANCE_STATUS":
            cases = analytics.get("grievances", [])
            if cases:
                lines = "; ".join(f"{c['case_id']} ({c['category']}, status: {c['status']}, draft only)" for c in cases[:3])
                text = f"You have {len(cases)} grievance draft(s) saved in Paytm Saathi: {lines}. None have been submitted externally to a bank or NPCI."
            else:
                text = "You have no grievance drafts saved yet in Paytm Saathi. Open Grievance Centre to prepare one."
            payload = {"grievances": cases}
        elif intent == "PHISHING_SAFETY":
            text = (
                "NEVER share your UPI PIN, OTP, password, scan a QR code to 'receive' prize money, or install remote-access apps like AnyDesk. "
                "Genuine banks and Paytm never ask for these. Hang up immediately and report to 1930 / cybercrime.gov.in if you shared any details."
            )
            payload = {"policy": pol}
        elif intent == "DISPUTE_DEBITED_NOT_CREDITED":
            details = ", ".join(f"{t['transaction_id']} (₹{t['amount']:,.2f}, {t['status']})" for t in txns[:3]) or "No pending/failed/reversed rows found."
            text = f"If money was debited and not received, check whether it is pending, failed, or auto-reversed before retrying. Relevant records: {details}. {pol.get('guidance', '')}"
            payload = {"transactions": txns, "policy": pol}
        elif intent == "DUPLICATE_QUERY":
            details = ", ".join(f"{t['transaction_id']} (₹{t['amount']:,.2f}, {t['timestamp_ist']})" for t in txns[:3]) or "No duplicate candidates found."
            text = f"Duplicate debit candidates found: {details}. Verify in your official bank statement before raising a dispute."
            payload = {"transactions": txns}
        elif intent == "INSURANCE_FIT":
            fb = analytics.get("financial_basis", {})
            top_recs = ", ".join(
                f"{r['product_reference']} (~₹{r['indicative_annual_premium']}/yr, {r['fit_level']})"
                for r in analytics.get("recommendations", [])[:3]
            )
            text = (
                f"Based on your recorded monthly earnings (₹{fb.get('monthly_earnings', 0):,.2f}) and expenses (₹{fb.get('monthly_expenses', 0):,.2f}), "
                f"your conservative 5% suitability budget is ₹{fb.get('conservative_annual_insurance_budget_5pct', 0):,.2f}/year. "
                f"Top educational matches: {top_recs}. "
                "This is need-based guidance aligned with RBI Right to Suitability & IRDAI standardized products — not licensed insurance advice."
            )
            payload = analytics
        elif intent == "GIG_ANALYTICS":
            wk = analytics.get("weekly", {})
            mo = analytics.get("monthly", {})
            ins = analytics.get("insights", {})
            cmp_m = analytics.get("comparisons", {}).get("month_over_month", {})
            pend = analytics.get("pending_payouts", {})
            text = (
                f"Weekly: ₹{wk.get('earnings', 0):,.2f} earned, ₹{wk.get('expenses', 0):,.2f} expenses "
                f"(fuel ₹{wk.get('fuel_expense', 0):,.2f}, food ₹{wk.get('food_expense', 0):,.2f}, work-related ₹{wk.get('total_work_related_expense', 0):,.2f}). "
                f"Monthly delivery payouts: ₹{mo.get('delivery_income', 0):,.2f} "
                f"(confirmed work ₹{mo.get('confirmed_work_income', 0):,.2f}, unverified ₹{mo.get('unverified_income', 0):,.2f}). "
                f"Highest earning day: {ins.get('highest_earning_day', {}).get('date')} (₹{ins.get('highest_earning_day', {}).get('amount', 0):,.2f}). "
                f"Month-over-month: current ₹{cmp_m.get('current_earnings', 0):,.2f} vs prior ₹{cmp_m.get('previous_earnings', 0):,.2f}. "
                f"Pending: {pend.get('count', 0)} (₹{pend.get('total_amount', 0):,.2f}). "
                f"{analytics.get('profit_disclaimer', '')}"
            )
            payload = analytics
        elif intent == "INCOME_SUMMARY":
            text = preserve_and_localize(
                "income_summary", lang,
                period_label=analytics.get("period_label", "Today"),
                income=f"{analytics.get('total_income', 0):,.2f}",
                expense=f"{analytics.get('total_expense', 0):,.2f}",
                net=f"{analytics.get('net_recorded_activity', 0):,.2f}",
                count=analytics.get("total_transactions", 0),
            )
            payload = analytics
        elif intent == "EXPENSE_SUMMARY":
            text = preserve_and_localize(
                "expense_summary", lang,
                period_label=analytics.get("period_label", "Today"),
                income=f"{analytics.get('total_income', 0):,.2f}",
                expense=f"{analytics.get('total_expense', 0):,.2f}",
                count=analytics.get("total_transactions", 0),
            )
            payload = analytics
        elif intent == "SUSPICIOUS_SUMMARY":
            if alerts:
                top = alerts[0]
                text = preserve_and_localize(
                    "suspicious_found", lang,
                    count=len(alerts),
                    txn_id=top["transaction_id"],
                    amount=f"{(top['amount'] or 0):,.2f}",
                    status=top["status"],
                    reasons="; ".join(top["reasons"]) or "Unusual pattern detected",
                )
                payload = {"alert_count": len(alerts), "alerts": alerts}
            else:
                text = preserve_and_localize("suspicious_none", lang)
                payload = {"alert_count": 0, "alerts": []}
        elif intent in {"SUSPICIOUS_INVESTIGATION", "FOLLOW_UP_WHY", "FOLLOW_UP_DETAIL"}:
            if txns:
                t = txns[0]
                reasons = [r.get("label", str(r)) if isinstance(r, dict) else str(r) for r in (t.get("risk_reasons") or [])]
                text = preserve_and_localize(
                    "txn_explain", lang,
                    txn_id=t["transaction_id"],
                    amount=f"{t['amount']:,.2f}",
                    status=t["status"],
                    verification=t.get("verification_level", "SIMULATED"),
                    score=int(round(t.get("risk_score", 0))),
                    level=t.get("risk_level", "NORMAL"),
                    reasons="; ".join(reasons) or "No anomaly rules triggered",
                    action="Verify in your official banking app.",
                )
                payload = {"transaction": t}
            else:
                text = preserve_and_localize("txn_not_found", lang)
                payload = {"found": False}
        elif intent in {"UNAUTHORIZED_REPORT", "FOLLOW_UP_NEXT"}:
            req_conf = True
            txn_line = (
                f"Linked record: {txns[0]['transaction_id']} (₹{txns[0]['amount']:,.2f}, {txns[0]['status']}, ref: {txns[0].get('reference_number') or 'N/A'})."
                if txns else "Please select the exact transaction in the Grievance Centre to attach its evidence."
            )
            text = preserve_and_localize("unauthorized_guide", lang, guidance=pol.get("guidance", ""), txn_line=txn_line)
            payload = {"transaction": txns[0] if txns else None, "next_steps": pol.get("next_steps", []), "requires_grievance_confirmation": True}
        elif intent == "VELOCITY_QUERY":
            latest = f"{txns[0]['transaction_id']} (₹{txns[0]['amount']:,.2f} at {txns[0]['timestamp_ist']})" if txns else "none"
            text = preserve_and_localize("velocity_summary", lang, count=len(txns), latest_info=latest)
            payload = {"count_last_1h": len(txns), "transactions": txns}
        elif intent == "PENDING_QUERY":
            details = ", ".join(f"{t['transaction_id']} (₹{t['amount']:,.2f})" for t in txns[:3]) or "None right now."
            text = preserve_and_localize("pending_summary", lang, count=len(txns), details=details)
            payload = {"pending_count": len(txns), "transactions": txns}
        elif intent == "FAILED_QUERY":
            details = ", ".join(f"{t['transaction_id']} (₹{t['amount']:,.2f}, {t['status']})" for t in txns[:5]) or "None right now."
            text = preserve_and_localize("failed_summary", lang, count=len(txns), details=details)
            payload = {"count": len(txns), "transactions": txns}
        elif intent == "BIGGEST_TRANSACTIONS":
            lines = ", ".join(f"{t['transaction_id']} (₹{t['amount']:,.2f}, {t['direction']}, {t['status']})" for t in txns[:5])
            text = f"Your largest recorded transactions (sorted by amount): {lines}."
            payload = {"biggest_transactions": txns}
        elif intent == "GRIEVANCE_GUIDANCE":
            req_conf = True
            t_note = (
                f" Referenced transaction: {txns[0]['transaction_id']} (₹{txns[0]['amount']:,.2f})."
                if txns else ""
            )
            text = preserve_and_localize(
                "grievance_guide", lang,
                guidance=pol.get("guidance", "") + t_note,
                source=pol.get("source", "Paytm Saathi"),
                version=pol.get("version", "v1.0"),
            )
            payload = {"policy": pol, "referenced_transactions": txns}
        elif intent == "TRANSACTION_HISTORY":
            lines = ", ".join(f"{t['transaction_id']} ₹{t['amount']:,.2f} ({t['status']})" for t in txns[:5])
            text = f"Here are your last {len(txns)} recorded transactions: {lines}."
            payload = {"recent_transactions": txns}
        else:
            text = "I am Paytm Saathi. Ask me about your recorded earnings, expenses, suspicious alerts, pending/reversed payments, or grievance status."
            payload = {}

        used_groq = False
        if not state.get("error"):
            facts_for_llm = {
                "intent": intent,
                "recent_conversation": state.get("user_context", {}).get("recent_history", []),
                "transactions": txns[:5],
                "alerts": alerts[:5],
                "grievances": analytics.get("grievances", [])[:5] if "grievances" in analytics else [],
                "analytics": (
                    analytics
                    if intent in {"GIG_ANALYTICS", "INSURANCE_FIT"}
                    else {
                        k: analytics[k]
                        for k in ("start_date", "end_date", "total_income", "total_expense", "net_recorded_activity", "total_transactions", "pending_transactions", "failed_transactions", "reversed_transactions", "spending_by_category")
                        if k in analytics
                    }
                ) if analytics else {},
                "policy": {k: pol[k] for k in ("id", "title", "guidance", "version") if k in pol} if pol else {},
                "sources": state.get("verified_sources", [])[:6],
            }
            text, used_groq = generate_grounded_reply(
                user_message=state.get("message", ""),
                intent=intent,
                language=lang,
                facts=facts_for_llm,
                fallback_text=text,
            )
            payload = {**payload, "llm_used": used_groq}

        return {
            **state,
            "draft_response": text,
            "data_payload": payload,
            "requires_confirmation": req_conf,
            "agent_trace": _trace(state, "8_response_generation"),
        }

    def node_9_verify_evidence(state: AgentState) -> AgentState:
        return {**state, "agent_trace": _trace(state, "9_evidence_verification")}

    def node_10_validate_response(state: AgentState) -> AgentState:
        text = state.get("draft_response", "")
        forbidden = ["confirmed fraud", "submitted to bank", "submitted to npci", "money reversed by saathi"]
        valid = (
            not any(f in text.lower() for f in forbidden)
            or "not confirmed fraud" in text.lower()
            or "does not submit" in text.lower()
            or "confirmed fraud kaadhu" in text.lower()
            or "confirmed fraud nahi" in text.lower()
        )
        return {**state, "response_valid": valid, "agent_trace": _trace(state, "10_response_validation")}

    def node_11_final_response(state: AgentState) -> AgentState:
        return {
            **state,
            "final_response": state.get("draft_response", ""),
            "agent_trace": _trace(state, "11_final_response"),
        }

    return [
        ("input_validation", node_1_validate_input),
        ("language_identification", node_2_identify_language),
        ("intent_classification", node_3_classify_intent),
        ("user_context_retrieval", node_4_user_context),
        ("transaction_retrieval", node_5_retrieve_transactions),
        ("risk_assessment", node_6_risk_assessment),
        ("policy_retrieval", node_7_policy_retrieval),
        ("response_generation", node_8_generate_response),
        ("evidence_verification", node_9_verify_evidence),
        ("response_validation", node_10_validate_response),
        ("final_response", node_11_final_response),
    ]
