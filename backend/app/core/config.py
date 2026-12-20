from __future__ import annotations

import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=str(PROJECT_ROOT / ".env"), env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Paytm Saathi API"
    app_env: str = "development"
    app_version: str = "1.2.0"
    api_prefix: str = "/api/v1"

    # Primary database is MongoDB (Atlas or local MongoDB via MONGODB_URI).
    # When MONGODB_URI is empty in local/test mode, falls back to in-memory mongomock.
    mongodb_uri: str = ""
    mongodb_db_name: str = "paytm_saathi"

    # Security / demo config
    app_secret_key: str = "LOCAL_DEV_DEMO_ONLY_CHANGE_IN_PRODUCTION"
    upload_max_mb: int = 10
    allowed_origins: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Groq LLM API (grounded conversational explanation layer)
    groq_api_key: str = ""
    groq_model: str = "openai/gpt-oss-120b"

    # Sarvam AI API (Indian-language STT, TTS, Translation — replaces BHASHINI)
    sarvam_api_key: str = ""
    sarvam_base_url: str = "https://api.sarvam.ai"

    # Gmail SMTP Email Automation (for welcome & login safety alerts)
    smtp_host: str = "smtp.gmail.com"
    smtp_port: int = 587
    smtp_email: str = ""
    smtp_app_password: str = ""
    resend_api_key: str = ""
    resend_from_email: str = "Paytm Saathi <onboarding@resend.dev>"

    # Dataset locations
    paysim_csv_path: str = str(PROJECT_ROOT / "PS_20174392719_1491204439457_log.csv")
    upi_2024_csv_path: str = str(PROJECT_ROOT / "upi_transactions_2024.csv")
    synthetic_dir: str = str(PROJECT_ROOT / "data" / "synthetic")
    uploads_dir: str = str(PROJECT_ROOT / "data" / "uploads")

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]

    @property
    def is_mongodb_configured(self) -> bool:
        return bool(self.mongodb_uri.strip())

    @property
    def sarvam_configured(self) -> bool:
        return bool(self.sarvam_api_key.strip())

    @property
    def groq_configured(self) -> bool:
        return bool(self.groq_api_key.strip())

    @property
    def smtp_configured(self) -> bool:
        return bool(self.smtp_email.strip() and self.smtp_app_password.strip())

    @property
    def demo_anchor_date(self) -> str:
        return os.getenv("DEMO_ANCHOR_DATE", "2026-12-20")


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
