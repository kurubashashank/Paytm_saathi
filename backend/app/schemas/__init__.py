from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from pydantic import BaseModel, ConfigDict, Field


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    transaction_id: str
    user_id: str | None = None
    amount: Decimal
    currency: str | None = "INR"
    transaction_type: str
    transaction_direction: str | None = None
    transaction_status: str
    merchant_category: str | None = None
    sender_id: str | None = None
    recipient_id: str | None = None
    recipient_type: str | None = None
    payment_channel: str | None = None
    transaction_timestamp: datetime | None = None
    reference_number: str | None = None
    note: str | None = None
    source_dataset: str
    source_record_id: str
    source_type: str
    verification_level: str
    status_source: str
    data_quality: str
    scenario_type: str | None = None
    risk_score: Decimal = Decimal("0.00")
    risk_level: str = "NORMAL"
    risk_reasons: list[dict[str, Any]] | list[str] | None = None


class TransactionListResponse(BaseModel):
    items: list[TransactionOut]
    total: int
    page: int
    page_size: int
    data_notice: str = "Synthetic/user-provided records only — not live bank data."


class RiskReason(BaseModel):
    code: str
    label: str
    points: int
    detail: str


class RiskAssessmentOut(BaseModel):
    transaction_id: str
    risk_score: float
    risk_level: str  # NORMAL | INFORMATIONAL | REQUIRES_ATTENTION | HIGH_PRIORITY
    anomaly_detected: bool
    fraud_suspicion: bool
    is_confirmed_fraud: bool = False
    risk_reasons: list[RiskReason]
    explanation: str
    recommended_action: str
    detection_method: str
    model_version: str
    disclaimer: str = (
        "An unusual transaction alert is not confirmation of fraud. "
        "This score is a rule-based risk indicator, not a fraud probability."
    )


class RiskAnalyzeRequest(BaseModel):
    transaction_id: str | None = None
    re_evaluate_all_for_user: bool = False


class AlertOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    alert_id: str
    transaction_id: str
    user_id: str
    risk_score: Decimal
    risk_level: str
    title: str
    summary: str
    reasons_json: list[dict[str, Any]]
    recommended_action: str
    status: str
    user_note: str | None = None
    model_version: str
    acknowledged_at: datetime | None = None
    created_at: datetime
    transaction: TransactionOut | None = None


class AlertAcknowledgeRequest(BaseModel):
    status: str = Field(default="ACKNOWLEDGED", pattern="^(ACKNOWLEDGED|DISMISSED|ESCALATED|OPEN)$")
    user_note: str | None = Field(default=None, max_length=1000)


class GrievanceCreateRequest(BaseModel):
    transaction_id: str | None = None
    category: str = Field(..., min_length=3, max_length=64)
    user_statement: str = Field(..., min_length=5, max_length=3000)
    evidence_notes: list[str] = Field(default_factory=list)


class GrievanceUpdateRequest(BaseModel):
    status: str | None = Field(default=None, pattern="^(DRAFT|READY_TO_SUBMIT|RESOLVED_DEMO)$")
    user_statement: str | None = Field(default=None, max_length=3000)
    note: str | None = Field(default=None, max_length=1000)


class GrievanceEvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    evidence_type: str
    reference_id: str | None = None
    description: str
    verification_level: str
    metadata_json: dict[str, Any] | None = None
    created_at: datetime


class GrievanceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    case_id: str
    user_id: str
    transaction_id: str | None = None
    category: str
    user_statement: str
    complaint_draft: str
    policy_guidance: str
    next_steps_json: list[str]
    status: str
    submitted_externally: bool = False
    created_at: datetime
    updated_at: datetime
    evidence_items: list[GrievanceEvidenceOut] = []


class AssistantQueryRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="te", max_length=10)
    session_id: str | None = Field(default=None, max_length=64)


class AssistantSource(BaseModel):
    type: str
    id: str
    verification_level: str | None = None
    label: str | None = None


class AssistantQueryResponse(BaseModel):
    session_id: str
    intent: str
    detected_language: str
    response_language: str
    response_text: str
    data: dict[str, Any] = Field(default_factory=dict)
    sources: list[AssistantSource] = Field(default_factory=list)
    requires_confirmation: bool = False
    agent_trace: list[str] = Field(default_factory=list)
    orchestrator: str = "langgraph_compatible_state_graph"


class SpeakRequest(BaseModel):
    text: str = Field(..., min_length=1, max_length=2000)
    language: str = Field(default="te", max_length=10)


class ImportDatasetRequest(BaseModel):
    dataset: str = Field(..., pattern="^(synthetic|upi_2024|paysim)$")
    limit: int = Field(default=1000, ge=1, le=200000)


class SimulateIncomingRequest(BaseModel):
    scenario: str = Field(default="UNUSUAL_DEBIT_4500")
    amount: float = Field(default=4500.0, gt=0, le=500000)
    recipient_id: str = Field(default="SIM_UNK_NEW_LIVE")
    note: str = Field(default="Simulated incoming alert event for demo")
