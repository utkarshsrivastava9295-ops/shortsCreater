"""Optional AI-powered clip suggestion: OpenAI or local (Ollama-compatible) LLM."""
import logging
import re

from app.config import settings

logger = logging.getLogger(__name__)


def _get_client(provider: str):
    """
    Return (OpenAI-compatible client, model_name) for 'openai' or 'local'.
    Returns (None, None) if provider not configured.
    """
    from openai import OpenAI

    if provider == "local":
        if not settings.local_ai_base_url:
            return None, None
        return (
            OpenAI(base_url=settings.local_ai_base_url.rstrip("/"), api_key="ollama"),
            settings.local_ai_model,
        )
    if provider == "openai":
        if not settings.openai_api_key:
            return None, None
        return OpenAI(api_key=settings.openai_api_key), "gpt-4o-mini"
    return None, None


def suggest_clip_timestamps(
    video_title: str,
    duration_sec: float,
    transcript: str | None = None,
    provider: str = "openai",
) -> tuple[float, float] | None:
    """
    Suggest (start_sec, duration_sec) for the best short clip.
    provider: 'openai' or 'local' (Ollama). Returns None if not configured.
    """
    if duration_sec <= 60:
        return None
    client, model = _get_client(provider)
    if not client or not model:
        return None
    try:
        prompt = (
            f"Video title: {video_title}. Total duration: {duration_sec} seconds. "
            "Suggest the single best contiguous segment for a 60-second short (reel/shorts). "
            "Reply with exactly two numbers: start_seconds and duration_seconds, separated by a comma, e.g. 120,60"
        )
        if transcript:
            prompt += f"\nTranscript (excerpt): {transcript[:3000]}"
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=50,
        )
        text = (resp.choices[0].message.content or "").strip()
        parts = text.replace(" ", "").split(",")
        if len(parts) >= 2:
            start = float(parts[0])
            dur = float(parts[1])
            dur = min(dur, 60.0)
            if start >= 0 and dur > 0 and start + dur <= duration_sec:
                return (start, dur)
    except Exception:
        pass
    return None


def suggest_best_segments(
    video_title: str,
    duration_sec: float,
    num_clips: int,
    seconds_per_clip: float,
    transcript: str | None = None,
    provider: str = "openai",
) -> list[tuple[float, float]] | None:
    """
    Suggest N best non-overlapping (start_sec, duration_sec) segments for shorts.
    provider: 'openai' or 'local' (Ollama). Returns None if not configured or parse failure.
    """
    if duration_sec <= 0 or num_clips < 1:
        return None
    client, model = _get_client(provider)
    if not client or not model:
        logger.warning(
            "Best-segments AI not available: provider=%s local_url=%s model=%s",
            provider,
            getattr(settings, "local_ai_base_url", None) and "set" or "not set",
            model or "?",
        )
        return None
    try:
        max_dur = min(seconds_per_clip, 60)
        prompt = (
            f"Video title: {video_title}. Total duration: {duration_sec} seconds.\n\n"
            f"Suggest exactly {num_clips} non-overlapping segments for short-form clips. "
            f"Each segment should be about {seconds_per_clip} seconds (max {max_dur}). "
            "Pick the BEST moments for viral shorts: hooks, key insights, climaxes, punchlines, or high-impact parts. "
            f"Avoid dull intros/outros unless they are strong. Segments must not overlap and must fit within 0 to {duration_sec}.\n\n"
            "Reply with ONE line per segment: start_seconds,duration_seconds\n"
            "Example for 3 segments:\n"
            "0,30\n120,25\n300,30"
        )
        if transcript:
            prompt += f"\n\nTranscript (excerpt): {transcript[:4000]}"
        resp = client.chat.completions.create(
            model=model,
            messages=[{"role": "user", "content": prompt}],
            max_tokens=200,
        )
        text = (resp.choices[0].message.content or "").strip()
        # Strip markdown code blocks (Ollama sometimes wraps in ```)
        if "```" in text:
            text = re.sub(r"```\w*\n?", "", text)
        segments = []
        # Match lines that contain two numbers (start,duration or start duration)
        num_re = re.compile(r"(\d+(?:\.\d+)?)\s*[, \t]+\s*(\d+(?:\.\d+)?)")
        for line in text.splitlines():
            line = line.strip()
            if not line:
                continue
            m = num_re.search(line)
            if not m:
                continue
            try:
                start = float(m.group(1))
                dur = float(m.group(2))
                dur = min(max(dur, 5), max_dur)
                if start >= 0 and dur > 0 and start + dur <= duration_sec + 1:
                    segments.append((start, dur))
            except ValueError:
                continue
        if len(segments) >= num_clips:
            return segments[:num_clips]
        if segments:
            return segments
        logger.warning("Best-segments AI returned no valid segments (provider=%s). Response excerpt: %s", provider, text[:200])
    except Exception as e:
        logger.warning("Best-segments AI failed: provider=%s error=%s", provider, e)
    return None
