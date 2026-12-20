from __future__ import annotations

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pymongo.errors import PyMongoError

from app.api.routes import alerts, analytics, assistant, auth, demo, grievances, insurance, language, risk, transactions, uploads, worker
from app.core.config import get_settings
from app.db.database import get_database, init_db
from app.services.ingestion_service import import_synthetic_dataset

settings = get_settings()


@asynccontextmanager
async def lifespan(_app: FastAPI):
    try:
        db = get_database()
        init_db(db)
        # Auto-seed demo workers & Ravi Kumar (WK0001) on first startup if empty
        user_cnt = int(db["users"].count_documents({}))
        if user_cnt == 0:
            try:
                import_synthetic_dataset(db, worker_limit=15, assess_worker_id="WK0001")
            except FileNotFoundError:
                pass
    except Exception as exc:
        logger.warning("Startup DB initialization skipped/deferred: %s", exc)
    yield


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description=(
        "Trust-First Conversational Financial Safety Assistant for Gig Workers. "
        "MVP uses synthetic/user-provided records only — NOT live bank/UPI integrations."
    ),
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_origin_regex=r"https://.*\.(vercel\.app|netlify\.app)",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

logger = logging.getLogger("paytm_saathi")


@app.exception_handler(PyMongoError)
async def database_unavailable_handler(_request: Request, exc: Exception):
    """Return controlled HTTP 503 on database disconnect without leaking credentials or stack traces."""
    logger.error("MongoDB connectivity error: %s", type(exc).__name__)
    return JSONResponse(
        status_code=503,
        content={"detail": "Database service temporarily unavailable. Please try again shortly."},
    )


prefix = settings.api_prefix
app.include_router(auth.router, prefix=prefix)
app.include_router(worker.router, prefix=prefix)
app.include_router(insurance.router, prefix=prefix)
app.include_router(transactions.router, prefix=prefix)
app.include_router(alerts.router, prefix=prefix)
app.include_router(risk.router, prefix=prefix)
app.include_router(assistant.router, prefix=prefix)
app.include_router(grievances.router, prefix=prefix)
app.include_router(analytics.router, prefix=prefix)
app.include_router(language.router, prefix=prefix)
app.include_router(uploads.router, prefix=prefix)
app.include_router(demo.router, prefix=prefix)


@app.get("/health")
def health():
    try:
        import langgraph  # noqa: F401
        lg_ok = True
    except ImportError:
        lg_ok = False
    return {
        "status": "ok",
        "app": settings.app_name,
        "version": settings.app_version,
        "database_engine": "mongodb" if settings.is_mongodb_configured else "mongodb_mock_dev",
        "voice_provider": "SARVAM_AI" if settings.sarvam_configured else "UNCONFIGURED",
        "sarvam_configured": settings.sarvam_configured,
        "groq_configured": settings.groq_configured,
        "groq_model": settings.groq_model if settings.groq_configured else None,
        "langgraph_installed": lg_ok,
        "notice": "Demo/MVP mode: synthetic & user-uploaded data only; no live bank APIs.",
    }
