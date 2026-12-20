"""
Sarvam AI Voice & Translation Integration Service (Replaces BHASHINI).

Uses official Sarvam AI REST APIs with `api-subscription-key` loaded from SARVAM_API_KEY:
  - Speech-to-Text (STT): POST {SARVAM_BASE_URL}/speech-to-text (model: saaras:v3, mode: codemix/transcribe)
  - Text-to-Speech (TTS): POST {SARVAM_BASE_URL}/text-to-speech (model: bulbul:v3, speaker: ritu)
  - Translation:          POST {SARVAM_BASE_URL}/translate

Never fabricates audio or transcripts when unavailable or unconfigured.
"""

from __future__ import annotations

import hashlib
from pathlib import Path
from typing import Any

import httpx

from app.core.config import PROJECT_ROOT, get_settings

TTS_CACHE_DIR = PROJECT_ROOT / "data" / "tts_cache"

LANG_TO_BCP47 = {
    "te": "te-IN",
    "en": "en-IN",
    "hi": "hi-IN",
    "ta": "ta-IN",
    "kn": "kn-IN",
}

DEFAULT_TTS_SPEAKER = "ritu"
TTS_MODEL = "bulbul:v3"
STT_MODEL = "saaras:v3"


def voice_status() -> dict[str, Any]:
    s = get_settings()
    return {
        "sarvam_configured": s.sarvam_configured,
        "groq_configured": s.groq_configured,
        "groq_model": s.groq_model if s.groq_configured else None,
        "provider": "SARVAM_AI" if s.sarvam_configured else "UNCONFIGURED_TEXT_FALLBACK",
        "stt_model": STT_MODEL,
        "tts_model": TTS_MODEL,
        "tts_speaker": DEFAULT_TTS_SPEAKER,
        "supported_languages": list(LANG_TO_BCP47.keys()),
        "message": (
            "Sarvam AI STT/TTS voice service is configured and ready."
            if s.sarvam_configured
            else "SARVAM_API_KEY not set in environment. Text chat remains fully active."
        ),
    }


def _to_bcp47(lang: str) -> str:
    l = (lang or "te").strip()
    if "-" in l:
        return l
    return LANG_TO_BCP47.get(l.lower(), "te-IN")


async def transcribe_audio(
    audio_bytes: bytes,
    language: str = "te",
    filename: str = "recording.webm",
    content_type: str = "audio/webm",
    mode: str = "codemix",
) -> dict[str, Any]:
    s = get_settings()
    bcp47 = _to_bcp47(language)
    if not s.sarvam_configured:
        return {
            "success": False,
            "configured": False,
            "language": language,
            "language_code": bcp47,
            "transcript": None,
            "provider": "UNCONFIGURED_TEXT_FALLBACK",
            "message": "SARVAM_API_KEY is not set. Please type your query instead.",
        }

    url = f"{s.sarvam_base_url.rstrip('/')}/speech-to-text"
    headers = {"api-subscription-key": s.sarvam_api_key}
    # Strip MIME parameters like ";codecs=opus" which Sarvam rejects with HTTP 400
    clean_mime = (content_type or "audio/webm").split(";", 1)[0].strip().lower()
    if clean_mime == "audio/webm":
        clean_mime = "audio/webm"
    if not clean_mime or "/" not in clean_mime:
        clean_mime = "audio/wav"
    ext_map = {
        "audio/webm": ".webm",
        "audio/wav": ".wav",
        "audio/x-wav": ".wav",
        "audio/ogg": ".ogg",
        "audio/mp4": ".m4a",
        "audio/mpeg": ".mp3",
    }
    safe_name = filename or f"recording{ext_map.get(clean_mime, '.webm')}"
    files = {"file": (safe_name, audio_bytes, clean_mime)}
    data = {"model": STT_MODEL, "mode": mode, "language_code": bcp47}

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, headers=headers, files=files, data=data)
            if resp.status_code != 200:
                return {
                    "success": False,
                    "configured": True,
                    "language": language,
                    "language_code": bcp47,
                    "transcript": None,
                    "provider": "SARVAM_AI",
                    "status_code": resp.status_code,
                    "message": f"Sarvam STT returned HTTP {resp.status_code}: {resp.text[:300]}",
                }
            body = resp.json()
        transcript = body.get("transcript") or ""
        return {
            "success": True,
            "configured": True,
            "language": language,
            "language_code": body.get("language_code") or bcp47,
            "transcript": transcript.strip(),
            "provider": "SARVAM_AI",
            "model": STT_MODEL,
        }
    except Exception as exc:
        return {
            "success": False,
            "configured": True,
            "language": language,
            "language_code": bcp47,
            "transcript": None,
            "provider": "SARVAM_AI",
            "message": f"Sarvam STT call failed: {exc}",
        }


async def synthesize_speech(
    text: str,
    language: str = "te",
    speaker: str = DEFAULT_TTS_SPEAKER,
    pace: float = 1.0,
) -> dict[str, Any]:
    s = get_settings()
    bcp47 = _to_bcp47(language)
    if not s.sarvam_configured:
        return {
            "success": False,
            "configured": False,
            "language": language,
            "language_code": bcp47,
            "audio_base64": None,
            "mime_type": "audio/wav",
            "provider": "UNCONFIGURED_TEXT_FALLBACK",
            "message": "SARVAM_API_KEY is not set. Displaying text response.",
        }

    # Sarvam TTS supports up to 2,500 characters per request
    clean_text = (text or "").strip()[:2400]
    cache_key = hashlib.sha256(f"{TTS_MODEL}|{speaker or DEFAULT_TTS_SPEAKER}|{bcp47}|{pace}|{clean_text}".encode("utf-8")).hexdigest()
    TTS_CACHE_DIR.mkdir(parents=True, exist_ok=True)
    cache_file = TTS_CACHE_DIR / f"{cache_key}.b64"
    if cache_file.exists():
        return {
            "success": True,
            "configured": True,
            "cached": True,
            "language": language,
            "language_code": bcp47,
            "audio_base64": cache_file.read_text(encoding="ascii"),
            "mime_type": "audio/wav",
            "provider": "SARVAM_AI_CACHE",
            "model": TTS_MODEL,
            "speaker": speaker or DEFAULT_TTS_SPEAKER,
        }

    url = f"{s.sarvam_base_url.rstrip('/')}/text-to-speech"
    headers = {"api-subscription-key": s.sarvam_api_key, "Content-Type": "application/json"}
    payload = {
        "text": clean_text,
        "language_code": bcp47,
        "model": TTS_MODEL,
        "speaker": speaker or DEFAULT_TTS_SPEAKER,
        "pace": pace,
        "speech_sample_rate": 22050,
    }

    try:
        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(url, headers=headers, json=payload)
            if resp.status_code != 200:
                return {
                    "success": False,
                    "configured": True,
                    "language": language,
                    "language_code": bcp47,
                    "audio_base64": None,
                    "mime_type": "audio/wav",
                    "provider": "SARVAM_AI",
                    "status_code": resp.status_code,
                    "message": f"Sarvam TTS returned HTTP {resp.status_code}: {resp.text[:300]}",
                }
            body = resp.json()
        audios = body.get("audios") or []
        audio_b64 = audios[0] if audios else None
        if audio_b64:
            cache_file.write_text(audio_b64, encoding="ascii")
        return {
            "success": bool(audio_b64),
            "configured": True,
            "cached": False,
            "language": language,
            "language_code": bcp47,
            "audio_base64": audio_b64,
            "mime_type": "audio/wav",
            "provider": "SARVAM_AI",
            "model": TTS_MODEL,
            "speaker": speaker or DEFAULT_TTS_SPEAKER,
            "request_id": body.get("request_id"),
        }
    except Exception as exc:
        return {
            "success": False,
            "configured": True,
            "language": language,
            "language_code": bcp47,
            "audio_base64": None,
            "mime_type": "audio/wav",
            "provider": "SARVAM_AI",
            "message": f"Sarvam TTS call failed: {exc}",
        }
