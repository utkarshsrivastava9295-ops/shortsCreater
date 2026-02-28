"""AI captions via OpenAI Whisper API."""
from pathlib import Path

from app.config import settings


def transcribe_to_srt(audio_path: Path) -> str | None:
    """
    Transcribe audio file with OpenAI Whisper API; return SRT content or None if no API key.
    """
    if not settings.openai_api_key:
        return None
    if not audio_path.exists():
        return None
    try:
        from openai import OpenAI
        client = OpenAI(api_key=settings.openai_api_key)
        with open(audio_path, "rb") as f:
            transcript = client.audio.transcriptions.create(
                model="whisper-1",
                file=f,
                response_format="srt",
            )
        if isinstance(transcript, str):
            return transcript
        return None
    except Exception:
        return None
