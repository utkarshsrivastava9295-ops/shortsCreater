import re
from collections.abc import Callable
from pathlib import Path

import yt_dlp

from app.config import settings

# Match youtu.be/VIDEO_ID or youtube.com/watch?v=VIDEO_ID
YT_VIDEO_ID_RE = re.compile(
    r"(?:youtu\.be/|youtube\.com/watch\?v=)([a-zA-Z0-9_-]{11})",
    re.IGNORECASE,
)


def _normalize_video_url(url: str) -> str:
    """Strip playlist params and use a clean single-video URL to avoid yt-dlp resolving playlists."""
    url = (url or "").strip()
    if not url:
        return url
    m = YT_VIDEO_ID_RE.search(url)
    if m:
        video_id = m.group(1)
        return f"https://www.youtube.com/watch?v={video_id}"
    return url


def get_video_info(url: str) -> dict:
    """Extract video metadata without downloading."""
    ydl_opts = {
        "quiet": True,
        "no_warnings": True,
        "extract_flat": False,
        # Treat URLs with playlist params (e.g. youtu.be/VIDEO_ID?list=...) as single video only
        "noplaylist": True,
        # Avoid hanging on slow or unresponsive requests
        "socket_timeout": 30,
    }
    url = _normalize_video_url(url)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=False)
        if info is None:
            raise ValueError("Could not extract video info")
        return {
            "id": info.get("id"),
            "title": info.get("title", "Unknown"),
            "duration": info.get("duration") or 0,
            "thumbnail": info.get("thumbnail"),
        }


def _progress_hook(d, progress_callback):
    if progress_callback is None:
        return
    status = d.get("status")
    if status == "downloading":
        total = d.get("total_bytes") or d.get("total_bytes_estimate")
        downloaded = d.get("downloaded_bytes") or 0
        if total and total > 0:
            pct = min(100, round(100 * downloaded / total, 1))
            msg = f"Downloading... {pct:.0f}%"
        else:
            msg = "Downloading..."
            pct = None
        progress_callback(msg, pct)
    elif status == "finished":
        progress_callback("Download complete, processing...", 100)


def download_youtube_video(
    url: str,
    out_dir: Path,
    progress_callback: Callable[[str, float | None], None] | None = None,
    max_height: int = 1080,
) -> Path:
    """Download YouTube video to out_dir in selected quality (default 1080p), return path to the video file."""
    out_dir.mkdir(parents=True, exist_ok=True)
    out_template = str(out_dir / "%(id)s.%(ext)s")

    def hook(d):
        _progress_hook(d, progress_callback)

    # Prefer video up to max_height (e.g. 1080), merge with best audio; fallback to best single format
    format_str = (
        f"bestvideo[height<=?{max_height}][ext=mp4]+bestaudio[ext=m4a]/"
        f"bestvideo[height<=?{max_height}]+bestaudio/"
        f"best[height<=?{max_height}][ext=mp4]/best[height<=?{max_height}]/best"
    )
    ydl_opts = {
        "format": format_str,
        "outtmpl": out_template,
        "merge_output_format": "mp4",
        "quiet": False,
        "no_warnings": False,
        "progress_hooks": [hook] if progress_callback else [],
        "noplaylist": True,
        "socket_timeout": 60,
    }
    url = _normalize_video_url(url)
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if info is None:
            raise ValueError("Download failed")
        ext = info.get("ext", "mp4")
        vid = info.get("id", "video")
        path = out_dir / f"{vid}.{ext}"
        if not path.exists():
            for f in out_dir.iterdir():
                if f.suffix in (".mp4", ".webm", ".mkv"):
                    return f
            raise FileNotFoundError(f"Downloaded file not found: {path}")
        return path
