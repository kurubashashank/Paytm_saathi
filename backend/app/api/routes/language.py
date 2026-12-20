from __future__ import annotations

from fastapi import APIRouter, File, Form, UploadFile

from app.schemas import SpeakRequest
from app.services.language_service import SUPPORTED_LANGUAGES
from app.services.speech_service import synthesize_speech, transcribe_audio, voice_status

router = APIRouter(tags=["Language & Voice"])


@router.get("/languages")
def get_languages():
    return {"languages": SUPPORTED_LANGUAGES, "voice": voice_status()}


@router.post("/language/transcribe")
async def transcribe(
    file: UploadFile = File(...),
    language: str = Form(default="te"),
    mode: str = Form(default="codemix"),
):
    audio = await file.read()
    return await transcribe_audio(
        audio_bytes=audio,
        language=language,
        filename=file.filename or "recording.webm",
        content_type=file.content_type or "audio/webm",
        mode=mode,
    )


@router.post("/language/speak")
async def speak(payload: SpeakRequest):
    return await synthesize_speech(text=payload.text, language=payload.language)
