import re
import subprocess
import shutil
from collections.abc import Callable
from pathlib import Path

from app.config import settings

SHORTS_WIDTH = 1080
SHORTS_HEIGHT = 1920

# Presets: (width, height) for 9:16 vertical short
RESOLUTION_PRESETS = {
    "540p": (540, 960),
    "720p": (720, 1280),
    "1080p": (1080, 1920),
    "1440p": (1440, 2560),
}

# FFmpeg stderr line: time=00:00:12.34
TIME_RE = re.compile(r"time=(\d+):(\d+):(\d+)\.(\d+)")


def get_ffmpeg_path() -> str:
    return shutil.which("ffmpeg") or "ffmpeg"


def get_audio_duration_sec(audio_path: Path) -> float:
    """Return duration in seconds of an audio/video file via ffprobe. Returns 0 on failure."""
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    cmd = [
        ffprobe, "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(audio_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=10)
        if result.returncode == 0 and result.stdout.strip():
            return float(result.stdout.strip())
    except (ValueError, subprocess.TimeoutExpired):
        pass
    return 0.0


def _parse_time_ms(match) -> int:
    h, m, s, cs = (int(match.group(i)) for i in range(1, 5))
    return (h * 3600 + m * 60 + s) * 1000 + cs * 10


def convert_to_short(
    input_path: Path,
    output_path: Path,
    start_sec: float = 0,
    duration_sec: float | None = None,
    use_blur_background: bool = True,
    progress_callback: Callable[[str, float], None] | None = None,
    width: int = 1080,
    height: int = 1920,
    fps: int | None = None,
) -> Path:
    duration_sec = duration_sec or settings.max_short_duration_sec
    duration_sec = min(duration_sec, settings.max_short_duration_sec)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    duration_ms = int(duration_sec * 1000)

    # Crystal-clear HD: low CRF and slow preset for 1080p+
    crf = 23 if width <= 720 else (15 if width >= 1080 else 20)
    preset = "slow" if width >= 1080 else "fast"

    # Lanczos scaling + subtle sharpening to keep output crisp (counteracts scaling/encode softness)
    scale_filter = f"scale=-1:{height}:flags=lanczos"
    sharp = "unsharp=5:5:0.7:5:5:0"  # mild luma sharpening for HD clarity
    if use_blur_background:
        filter_complex = (
            f"[0:v]{scale_filter}[full];[full]split=2[blur_in][fg_in];"
            f"[blur_in]boxblur=10:5,crop={width}:{height}:(iw-{width})/2:0[bg];"
            f"[fg_in]crop={width}:{height}:(iw-{width})/2:0[fg];"
            f"[bg][fg]overlay,{sharp}[out]"
        )
    else:
        filter_complex = (
            f"[0:v]{scale_filter},crop={width}:{height}:(iw-{width})/2:0,{sharp}[out]"
        )

    cmd = [
        get_ffmpeg_path(),
        "-y",
        "-ss",
        str(start_sec),
        "-t",
        str(duration_sec),
        "-i",
        str(input_path),
        "-filter_complex",
        filter_complex,
        "-map",
        "[out]",
        "-map",
        "0:a?",
        "-c:v",
        "libx264",
        "-profile:v",
        "high",
        "-level",
        "4.2",
        "-preset",
        preset,
        "-crf",
        str(crf),
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-movflags",
        "+faststart",
    ]
    if fps is not None and fps > 0:
        cmd.extend(["-r", str(fps)])
    cmd.append(str(output_path))

    if progress_callback and duration_ms > 0:
        proc = subprocess.Popen(
            cmd,
            stderr=subprocess.PIPE,
            text=True,
            universal_newlines=True,
        )
        stderr_lines = []
        for line in proc.stderr:
            stderr_lines.append(line)
            m = TIME_RE.search(line)
            if m:
                current_ms = _parse_time_ms(m)
                pct = min(100, round(100 * current_ms / duration_ms, 1))
                progress_callback(f"Encoding... {pct:.0f}%", pct)
        proc.wait()
        stderr_text = "".join(stderr_lines)
        if proc.returncode != 0:
            err_snippet = (stderr_text.strip() or "No stderr")[-1500:]
            raise RuntimeError(f"FFmpeg failed: {err_snippet}")
    else:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
        if result.returncode != 0:
            err_snippet = (result.stderr or result.stdout or "No output").strip()[-1500:]
            raise RuntimeError(f"FFmpeg failed: {err_snippet}")

    return output_path


def extract_audio_to_wav(video_path: Path, output_wav: Path, duration_sec: float | None = None) -> Path:
    """Extract audio from video to 16kHz mono WAV for Whisper."""
    output_wav.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        get_ffmpeg_path(),
        "-y",
        "-i", str(video_path),
        "-vn",
        "-acodec", "pcm_s16le",
        "-ar", "16000",
        "-ac", "1",
    ]
    if duration_sec:
        cmd.extend(["-t", str(duration_sec)])
    cmd.append(str(output_wav))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg extract audio failed: {(result.stderr or '')[-500:]}")
    return output_wav


def burn_subtitles_into_video(video_path: Path, srt_path: Path, output_path: Path) -> Path:
    """Burn SRT subtitles into video. Escapes path for FFmpeg filter on Windows."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    # FFmpeg subtitles filter: escape backslashes, colons, single quotes
    raw = str(srt_path.resolve())
    srt_escaped = raw.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    filter_arg = f"subtitles='{srt_escaped}'"
    cmd = [
        get_ffmpeg_path(),
        "-y",
        "-i", str(video_path),
        "-vf", filter_arg,
        "-c:a", "copy",
        "-c:v", "libx264",
        "-preset", "fast",
        "-crf", "23",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg burn subtitles failed: {(result.stderr or '')[-500:]}")
    return output_path


def replace_video_audio(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    duration_sec: float | None = None,
    audio_start_sec: float | None = None,
) -> Path:
    """
    Replace video's audio with the given audio file.
    - duration_sec: trim audio to this length (for batch).
    - audio_start_sec: start reading audio from this position (for splitting one file across N clips).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    cmd = [get_ffmpeg_path(), "-y", "-i", str(video_path)]
    # Optional: use a segment of the audio (start + duration) for batch part i
    if audio_start_sec is not None and audio_start_sec > 0:
        cmd.extend(["-ss", str(audio_start_sec)])
    if duration_sec is not None and duration_sec > 0:
        cmd.extend(["-t", str(duration_sec)])
    cmd.extend(["-i", str(audio_path)])
    cmd.extend([
        "-map", "0:v", "-map", "1:a",
        "-shortest",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "128k",
        str(output_path),
    ])
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg replace audio failed: {(result.stderr or '')[-500:]}")
    return output_path
