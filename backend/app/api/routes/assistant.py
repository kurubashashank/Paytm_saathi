from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pymongo import ASCENDING, DESCENDING
from pymongo.database import Database

from app.agents.graph import run_assistant_graph
from app.core.security import get_demo_user_id
from app.db.database import get_db, next_sequence
from app.db.models import ensure_utc, make_conversation_doc, make_conversation_message_doc, utcnow
from app.schemas import AssistantQueryRequest, AssistantQueryResponse, AssistantSource
from app.services.transaction_service import log_audit

router = APIRouter(prefix="/assistant", tags=["AI Assistant"])


@router.post("/query", response_model=AssistantQueryResponse)
def query_assistant(
    payload: AssistantQueryRequest,
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    session_id = payload.session_id or f"SES_{uuid.uuid4().hex[:10].upper()}"
    conv = db["conversations"].find_one({"session_id": session_id})
    if conv is not None:
        # SEC-2: Strictly enforce conversation ownership before reading or writing!
        if conv.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied to this conversation session.")
        db["conversations"].update_one({"session_id": session_id}, {"$set": {"updated_at": utcnow()}})
    else:
        db["conversations"].insert_one(
            make_conversation_doc(session_id=session_id, user_id=user_id, language=payload.language)
        )

    db["conversation_messages"].insert_one(
        make_conversation_message_doc(
            id=next_sequence(db, "conversation_messages"),
            session_id=session_id,
            role="user",
            content=payload.message,
            language=payload.language,
        )
    )

    state, engine_name = run_assistant_graph(db, {
        "user_id": user_id,
        "session_id": session_id,
        "message": payload.message,
        "preferred_language": payload.language,
        "agent_trace": [],
    })

    resp_text = state.get("final_response", "")
    sources = [AssistantSource(**s) for s in state.get("verified_sources", [])]
    db["conversation_messages"].insert_one(
        make_conversation_message_doc(
            id=next_sequence(db, "conversation_messages"),
            session_id=session_id,
            role="assistant",
            content=resp_text,
            language=state.get("detected_language", payload.language),
            intent=state.get("intent"),
            sources_json=[s.model_dump() for s in sources],
            data_json=state.get("data_payload", {}),
        )
    )
    log_audit(db, user_id, "ASSISTANT_QUERY", "conversation", session_id, {"intent": state.get("intent"), "engine": engine_name})

    return AssistantQueryResponse(
        session_id=session_id,
        intent=state.get("intent", "GENERAL_SAFETY"),
        detected_language=state.get("detected_language", payload.language),
        response_language=state.get("detected_language", payload.language),
        response_text=resp_text,
        data=state.get("data_payload", {}),
        sources=sources,
        requires_confirmation=bool(state.get("requires_confirmation", False)),
        agent_trace=state.get("agent_trace", []),
        orchestrator=engine_name,
    )


@router.get("/history")
def get_assistant_history(
    session_id: str | None = Query(default=None),
    db: Database = Depends(get_db),
    user_id: str = Depends(get_demo_user_id),
):
    query: dict = {"user_id": user_id}
    if session_id:
        existing = db["conversations"].find_one({"session_id": session_id})
        if existing is not None and existing.get("user_id") != user_id:
            raise HTTPException(status_code=403, detail="Access denied to this conversation session.")
        query["session_id"] = session_id
    convs = list(db["conversations"].find(query).sort([("updated_at", DESCENDING)]).limit(10))
    out = []
    for c in convs:
        msgs = list(
            db["conversation_messages"]
            .find({"session_id": c["session_id"]})
            .sort([("id", ASCENDING)])
        )
        out.append({
            "session_id": c["session_id"],
            "language": c.get("language", "te"),
            "updated_at": ensure_utc(c.get("updated_at")),
            "messages": [
                {
                    "id": m["id"],
                    "role": m["role"],
                    "content": m["content"],
                    "language": m.get("language", "te"),
                    "intent": m.get("intent"),
                    "sources": m.get("sources_json") or [],
                    "created_at": ensure_utc(m.get("created_at")),
                }
                for m in msgs
            ],
        })
    return {"sessions": out}
