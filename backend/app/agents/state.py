from __future__ import annotations

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    user_id: str
    session_id: str
    message: str
    preferred_language: str
    detected_language: str
    intent: str
    extracted_amount: float | None
    extracted_txn_id: str | None
    user_context: dict[str, Any]
    retrieved_transactions: list[dict[str, Any]]
    retrieved_alerts: list[dict[str, Any]]
    analytics_data: dict[str, Any]
    risk_data: dict[str, Any]
    policy_data: dict[str, Any]
    draft_response: str
    verified_sources: list[dict[str, Any]]
    response_valid: bool
    requires_confirmation: bool
    final_response: str
    data_payload: dict[str, Any]
    agent_trace: list[str]
    error: str | None
