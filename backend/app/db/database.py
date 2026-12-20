from __future__ import annotations

import os
from collections.abc import Generator
from typing import Any

from pymongo import ASCENDING, DESCENDING, MongoClient, ReturnDocument
from pymongo.database import Database

from app.core.config import get_settings

_client: Any = None


def _build_client(uri: str) -> Any:
    if not uri or uri.startswith("mongomock://") or os.getenv("USE_MONGOMOCK") == "1":
        import mongomock

        return mongomock.MongoClient(tz_aware=True)
    return MongoClient(
        uri,
        tz_aware=True,
        serverSelectionTimeoutMS=8000,
        connectTimeoutMS=8000,
        socketTimeoutMS=15000,
    )


def get_client() -> Any:
    global _client
    if _client is None:
        settings = get_settings()
        _client = _build_client(settings.mongodb_uri.strip())
    return _client


def reset_mongo_client() -> None:
    """Reset cached MongoClient (primarily for test isolation)."""
    global _client
    if _client is not None:
        try:
            _client.close()
        except Exception:
            pass
    _client = None


def get_database() -> Database:
    settings = get_settings()
    return get_client()[settings.mongodb_db_name]


def next_sequence(db: Database, seq_name: str) -> int:
    """Atomically increment and return an integer counter for numeric document IDs."""
    doc = db["counters"].find_one_and_update(
        {"_id": seq_name},
        {"$inc": {"seq": 1}},
        upsert=True,
        return_document=ReturnDocument.AFTER,
    )
    return int(doc["seq"])


def init_db(db: Database | None = None) -> None:
    """Idempotently create MongoDB indexes across all collections."""
    target = db if db is not None else get_database()

    target["users"].create_index([("id", ASCENDING)], unique=True)
    target["worker_profiles"].create_index([("worker_id", ASCENDING)], unique=True)

    target["transaction_sources"].create_index([("id", ASCENDING)], unique=True)
    target["transaction_sources"].create_index([("user_id", ASCENDING)])
    target["transaction_sources"].create_index([("source_dataset", ASCENDING)])

    target["transactions"].create_index([("transaction_id", ASCENDING)], unique=True)
    target["transactions"].create_index(
        [("source_dataset", ASCENDING), ("source_record_id", ASCENDING)],
        unique=True,
    )
    target["transactions"].create_index([("user_id", ASCENDING), ("transaction_timestamp", DESCENDING)])
    target["transactions"].create_index([("user_id", ASCENDING), ("transaction_status", ASCENDING)])
    target["transactions"].create_index([("user_id", ASCENDING), ("risk_level", ASCENDING)])

    target["risk_assessments"].create_index([("id", ASCENDING)], unique=True)
    target["risk_assessments"].create_index([("transaction_id", ASCENDING), ("created_at", DESCENDING)])
    target["risk_assessments"].create_index([("user_id", ASCENDING)])

    target["alerts"].create_index([("alert_id", ASCENDING)], unique=True)
    target["alerts"].create_index(
        [("transaction_id", ASCENDING), ("model_version", ASCENDING)],
        unique=True,
    )
    target["alerts"].create_index([("user_id", ASCENDING), ("status", ASCENDING)])

    target["grievances"].create_index([("case_id", ASCENDING)], unique=True)
    target["grievances"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    target["grievances"].create_index([("transaction_id", ASCENDING)])

    target["grievance_evidence"].create_index([("id", ASCENDING)], unique=True)
    target["grievance_evidence"].create_index([("case_id", ASCENDING)])

    target["conversations"].create_index([("session_id", ASCENDING)], unique=True)
    target["conversations"].create_index([("user_id", ASCENDING)])

    target["conversation_messages"].create_index([("id", ASCENDING)], unique=True)
    target["conversation_messages"].create_index([("session_id", ASCENDING), ("id", DESCENDING)])

    target["user_preferences"].create_index([("user_id", ASCENDING)], unique=True)

    target["audit_logs"].create_index([("id", ASCENDING)], unique=True)
    target["audit_logs"].create_index([("user_id", ASCENDING), ("created_at", DESCENDING)])
    target["audit_logs"].create_index([("action", ASCENDING)])

    target["auth_accounts"].create_index([("id", ASCENDING)], unique=True)
    target["auth_accounts"].create_index([("user_id", ASCENDING)], unique=True)
    target["auth_accounts"].create_index(
        [("mobile_number", ASCENDING), ("role", ASCENDING)],
        unique=True,
    )
    target["auth_accounts"].create_index([("email", ASCENDING)])

    target["email_otps"].create_index([("id", ASCENDING)], unique=True)
    target["email_otps"].create_index([("email", ASCENDING), ("role", ASCENDING), ("used", ASCENDING), ("id", DESCENDING)])


def get_db() -> Generator[Database, None, None]:
    yield get_database()
