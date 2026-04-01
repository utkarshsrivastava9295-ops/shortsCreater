import json
import os
import platform
import re
import subprocess
import shutil
import tempfile
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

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


def probe_video_stream_size(video_path: Path) -> tuple[int, int] | None:
    """Width×height of the first video stream; None if unknown."""
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-select_streams",
        "v:0",
        "-show_entries",
        "stream=width,height",
        "-of",
        "csv=p=0:s=x",
        str(video_path),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
        if result.returncode != 0 or not result.stdout.strip():
            return None
        line = result.stdout.strip().split("\n")[0].strip()
        parts = line.split("x")
        if len(parts) != 2:
            return None
        w, h = int(parts[0]), int(parts[1])
        if w > 0 and h > 0:
            return (w, h)
    except (ValueError, subprocess.TimeoutExpired, OSError, IndexError):
        pass
    return None


def ffprobe_streams_json(media_path: Path) -> list[dict]:
    """All streams as ffprobe JSON objects (index, codec_type, disposition, …)."""
    ffprobe = shutil.which("ffprobe") or "ffprobe"
    cmd = [
        ffprobe,
        "-v",
        "error",
        "-show_streams",
        "-of",
        "json",
        str(media_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
    if result.returncode != 0:
        raise RuntimeError(
            f"ffprobe failed ({media_path.name}): {(result.stderr or result.stdout or '').strip()[:500]}"
        )
    try:
        data = json.loads(result.stdout)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"ffprobe JSON invalid for {media_path}: {e}") from e
    streams = data.get("streams")
    return streams if isinstance(streams, list) else []


def pick_main_video_stream_index(streams: list[dict]) -> int | None:
    """First usable video stream index (skip album-art / attached_pic when possible)."""
    videos = [s for s in streams if s.get("codec_type") == "video"]
    if not videos:
        return None
    for s in videos:
        dispo = s.get("disposition") or {}
        if dispo.get("attached_pic") == 1:
            continue
        idx = s.get("index")
        if idx is not None:
            return int(idx)
    idx = videos[0].get("index")
    return int(idx) if idx is not None else None


def pick_main_audio_stream_index(streams: list[dict]) -> int | None:
    """First audio stream index in container."""
    for s in streams:
        if s.get("codec_type") == "audio":
            idx = s.get("index")
            if idx is not None:
                return int(idx)
    return None


def _looks_like_wav_or_raw_audio_file(path: Path) -> bool:
    try:
        with open(path, "rb") as f:
            head = f.read(16)
    except OSError:
        return False
    if len(head) >= 12 and head[:4] == b"RIFF" and head[8:12] == b"WAVE":
        return True
    if head[:3] == b"ID3" or head[:2] == b"\xff\xfb":
        return True
    return False


def _parse_time_ms(match) -> int:
    h, m, s, cs = (int(match.group(i)) for i in range(1, 5))
    return (h * 3600 + m * 60 + s) * 1000 + cs * 10


def convert_to_short(
    input_path: Path,
    output_path: Path,
    start_sec: float = 0,
    duration_sec: float | None = None,
    use_blur_background: bool = True,
    face_crop_x: float | None = None,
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
    crop_x_expr = f"{int(face_crop_x)}" if face_crop_x is not None else f"(iw-{width})/2"
    if use_blur_background:
        filter_complex = (
            f"[0:v]{scale_filter}[full];[full]split=2[blur_in][fg_in];"
            f"[blur_in]boxblur=10:5,crop={width}:{height}:{crop_x_expr}:0[bg];"
            f"[fg_in]crop={width}:{height}:{crop_x_expr}:0[fg];"
            f"[bg][fg]overlay,{sharp}[out]"
        )
    else:
        filter_complex = (
            f"[0:v]{scale_filter},crop={width}:{height}:{crop_x_expr}:0,{sharp}[out]"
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


def _escape_filter_path(path: str) -> str:
    raw = str(Path(path).resolve())
    return raw.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def _default_overlay_font_path() -> str | None:
    return _overlay_font_path_for_family("sans")


def _first_existing_font(candidates: list[str]) -> str | None:
    for name in candidates:
        p = Path(name)
        if p.is_file():
            return str(p.resolve())
    return None


def _contains_devanagari(text: str) -> bool:
    """True if text uses Devanagari script (Hindi, Marathi, Nepali, etc.)."""
    return any("\u0900" <= c <= "\u097f" for c in text)


def _bundled_devanagari_font_path() -> str | None:
    """Shipped Noto Sans Devanagari (OFL); works when OS has no Hindi fonts."""
    p = Path(__file__).resolve().parent.parent / "fonts" / "NotoSansDevanagari-Regular.ttf"
    return str(p) if p.is_file() else None


def _devanagari_truetype_face_index(font_path: str, family: str) -> int:
    """Pick subface in .ttc collections (e.g. Nirmala UI Regular vs Bold)."""
    fam = (family or "sans").lower().strip()
    low = font_path.replace("\\", "/").lower()
    if low.endswith("nirmala.ttc"):
        return 1 if fam == "bold" else 0
    return 0


def _overlay_win_font_paths() -> tuple[Path | None, Callable[..., list[str]]]:
    system = platform.system()
    windir = os.environ.get("WINDIR", r"C:\Windows")
    win_fonts = Path(windir) / "Fonts" if system == "Windows" else None

    def win(*names: str) -> list[str]:
        if not win_fonts:
            return []
        return [str((win_fonts / n).resolve()) for n in names]

    return win_fonts, win


def _devanagari_overlay_candidates(family: str) -> list[str]:
    """Font files that include Hindi / Devanagari glyphs (before Latin-only fallbacks)."""
    bundled = _bundled_devanagari_font_path()
    _, win = _overlay_win_font_paths()
    fam = (family or "sans").lower().strip()
    prefer_bold = fam == "bold"
    # Windows: Nirmala UI is usually Nirmala.ttc; .ttf names vary by edition.
    w = (
        win("Nirmalab.ttf", "NirmalaB.ttf", "mangalb.ttf", "Nirmala.ttc", "Nirmala.ttf")
        if prefer_bold
        else win("Nirmala.ttc", "Nirmala.ttf", "Nirmalas.ttf", "NirmalaUI.ttf", "mangal.ttf")
    )
    linux_regular = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Regular.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Regular.ttf",
        "/usr/share/fonts/truetype/lohit-devanagari/Lohit-Devanagari.ttf",
    ]
    linux_bold = [
        "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansDevanagariUI-Bold.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansDevanagari-Bold.ttf",
    ]
    mac = [
        "/System/Library/Fonts/Supplemental/Devanagari Sangam MN.ttc",
        "/System/Library/Fonts/Supplemental/DevanagariMT.ttc",
        "/Library/Fonts/Arial Unicode.ttf",
    ]
    rest = (w + linux_bold + linux_regular + mac) if prefer_bold else (w + linux_regular + linux_bold + mac)
    return ([bundled] if bundled else []) + rest


def _overlay_font_candidates_for_family(family: str) -> list[str]:
    _, win = _overlay_win_font_paths()
    fam = (family or "sans").lower().strip()
    if fam == "serif":
        return win("times.ttf", "timesbd.ttf", "georgia.ttf", "Georgia.ttf") + [
            "/System/Library/Fonts/Supplemental/Times New Roman.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf",
        ]
    if fam == "bold":
        return win("arialbd.ttf", "segoeuib.ttf", "calibrib.ttf") + [
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        ]
    if fam == "rounded":
        return win("comic.ttf", "comicbd.ttf", "segoepr.ttf", "calibri.ttf") + [
            "/System/Library/Fonts/Supplemental/Comic Sans MS.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
    if fam == "mono":
        return win("consola.ttf", "cour.ttf", "courbd.ttf") + [
            "/System/Library/Fonts/Supplemental/Courier New.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
        ]
    return win("segoeui.ttf", "arial.ttf", "calibri.ttf") + [
        "/System/Library/Fonts/Supplemental/Arial.ttf",
        "/System/Library/Fonts/Helvetica.ttc",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/TTF/DejaVuSans.ttf",
    ]


def overlay_font_path_for_text(text: str, family: str) -> str | None:
    """Resolve a .ttf/.ttc path; prefers Devanagari-capable fonts when the text needs them."""
    cands: list[str] = []
    if _contains_devanagari(text):
        cands.extend(_devanagari_overlay_candidates(family))
    cands.extend(_overlay_font_candidates_for_family(family))
    found = _first_existing_font(cands)
    if found:
        return found
    return _overlay_font_path_for_family(family)


def _overlay_font_path_for_family(family: str) -> str | None:
    fam = (family or "sans").lower().strip()
    found = _first_existing_font(_overlay_font_candidates_for_family(fam))
    if found:
        return found
    if fam != "sans":
        return _first_existing_font(_overlay_font_candidates_for_family("sans"))
    return None


def _parse_hex_rgb(s: str | None, default: tuple[int, int, int]) -> tuple[int, int, int]:
    if not s or not str(s).strip():
        return default
    h = str(s).strip().lstrip("#")
    try:
        if len(h) == 3:
            return int(h[0] + h[0], 16), int(h[1] + h[1], 16), int(h[2] + h[2], 16)
        if len(h) >= 6:
            return int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)
    except ValueError:
        pass
    return default


def _clamp_alpha_opacity(op: float | None, default: float = 0.72) -> int:
    try:
        v = float(op) if op is not None else default
    except (TypeError, ValueError):
        v = default
    v = max(0.0, min(1.0, v))
    return int(round(255 * v))


@dataclass
class OverlayTextStyle:
    text_rgb: tuple[int, int, int] = (255, 255, 255)
    text_alpha: int = 255
    stroke_rgb: tuple[int, int, int] = (16, 16, 24)
    stroke_alpha: int = 240
    stroke_width: int = -1  # -1 auto, 0 none
    bg_rgb: tuple[int, int, int] = (26, 26, 46)
    bg_alpha: int = 184
    box_enabled: bool = True
    position: str = "bottom"  # top, center, bottom
    align: str = "center"  # left, center, right
    size_preset: str = "medium"  # small, medium, large, xlarge
    font_family: str = "sans"
    shadow: bool = True


def overlay_style_from_options(
    *,
    text_color: str | None = None,
    stroke_color: str | None = None,
    stroke_width: int = -1,
    bg_color: str | None = None,
    bg_opacity: float | None = None,
    box_enabled: bool = True,
    position: str = "bottom",
    align: str = "center",
    size_preset: str = "medium",
    font_family: str = "sans",
    shadow: bool = True,
) -> OverlayTextStyle:
    pos = (position or "bottom").strip().lower()
    if pos in ("centre", "middle"):
        pos = "center"
    if pos not in ("top", "center", "bottom"):
        pos = "bottom"
    al = (align or "center").lower()
    if al not in ("left", "center", "right"):
        al = "center"
    sz = (size_preset or "medium").lower()
    if sz not in ("small", "medium", "large", "xlarge"):
        sz = "medium"
    ff = (font_family or "sans").lower()
    if ff not in ("sans", "serif", "bold", "rounded", "mono"):
        ff = "sans"
    tr, tg, tb = _parse_hex_rgb(text_color, (255, 255, 255))
    sr, sg, sb = _parse_hex_rgb(stroke_color, (16, 16, 24))
    br, bg, bb = _parse_hex_rgb(bg_color, (26, 26, 46))
    sw = int(stroke_width) if stroke_width is not None else -1
    if sw < -1:
        sw = -1
    if sw > 10:
        sw = 10
    return OverlayTextStyle(
        text_rgb=(tr, tg, tb),
        text_alpha=255,
        stroke_rgb=(sr, sg, sb),
        stroke_alpha=240,
        stroke_width=sw,
        bg_rgb=(br, bg, bb),
        bg_alpha=_clamp_alpha_opacity(bg_opacity, 0.72),
        box_enabled=bool(box_enabled),
        position=pos,
        align=al,
        size_preset=sz,
        font_family=ff,
        shadow=bool(shadow),
    )


def _draw_line_size(
    draw: ImageDraw.ImageDraw,
    font: ImageFont.ImageFont,
    text: str,
    stroke_w: int,
) -> tuple[int, int]:
    if not text:
        return 0, 0
    kw: dict = {"font": font}
    if stroke_w > 0:
        kw["stroke_width"] = stroke_w
    bbox = draw.textbbox((0, 0), text, **kw)
    return max(0, bbox[2] - bbox[0]), max(0, bbox[3] - bbox[1])


def _overlay_resolve_stroke_w(style: OverlayTextStyle, font_size: int) -> int:
    if style.stroke_width == -1:
        return max(1, font_size // 15) if style.box_enabled else max(2, font_size // 11)
    if style.stroke_width <= 0:
        return 0
    return min(10, style.stroke_width)


def _break_long_token_measure(measure, token: str, max_w: int) -> list[str]:
    if max_w < 4:
        return [token[:1]] if token else []
    out: list[str] = []
    buf = ""
    for ch in token:
        trial = buf + ch
        tw, _ = measure(trial)
        if tw <= max_w:
            buf = trial
        else:
            if buf:
                out.append(buf)
            buf = ch
    if buf:
        out.append(buf)
    return out


def _wrap_overlay_lines_measure(paragraph: str, max_w: int, measure) -> list[str]:
    words = paragraph.split()
    if not words:
        return []
    lines: list[str] = []
    current: list[str] = []
    for word in words:
        trial = " ".join(current + [word]) if current else word
        tw, _ = measure(trial)
        if tw <= max_w:
            current.append(word)
            continue
        if current:
            lines.append(" ".join(current))
            current = []
        ww, _ = measure(word)
        if ww <= max_w:
            current = [word]
        else:
            parts = _break_long_token_measure(measure, word, max_w)
            for j, p in enumerate(parts):
                if j < len(parts) - 1:
                    lines.append(p)
                else:
                    current = [p] if p else []
    if current:
        lines.append(" ".join(current))
    return lines


def _build_overlay_rgba(
    text: str,
    width: int,
    height: int,
    style: OverlayTextStyle,
) -> Image.Image:
    """Full-frame RGBA image with wrapped text, margins, and customizable look."""
    paragraph = " ".join(text.strip().split())
    if not paragraph:
        return Image.new("RGBA", (width, height), (0, 0, 0, 0))

    margin_x = max(48, int(width * 0.058))
    margin_bottom = max(64, int(height * 0.045))
    margin_top = max(40, int(height * 0.032))
    inner_pad_x = max(12, width // 72)
    inner_pad_y = max(10, height // 170)
    line_gap = max(3, height // 260)

    usable_top = margin_top
    usable_bottom = height - margin_bottom
    usable_h = max(1, usable_bottom - usable_top)
    max_box_outer_w = width - 2 * margin_x

    mult = {"small": 0.74, "medium": 1.0, "large": 1.22, "xlarge": 1.48}.get(style.size_preset, 1.0)
    base = max(18, min(56, width // 21))
    font_size = int(max(16, min(78, round(base * mult))))
    font_path = overlay_font_path_for_text(paragraph, style.font_family)

    use_shaper = _contains_devanagari(paragraph)
    render_shaped_line_rgba = None
    shaped_line_outer_size = None
    if use_shaper:
        try:
            from app.services.devanagari_shaper import (
                render_shaped_line_rgba as _rslr,
                shaped_line_outer_size as _slos,
            )

            render_shaped_line_rgba = _rslr
            shaped_line_outer_size = _slos
        except ImportError:
            use_shaper = False
        if use_shaper and not font_path:
            font_path = _bundled_devanagari_font_path()
        if use_shaper and not font_path:
            use_shaper = False
    deva_index = _devanagari_truetype_face_index(font_path or "", style.font_family) if use_shaper else 0

    scratch = Image.new("RGBA", (max(width, 8), max(height, 8)), (0, 0, 0, 0))
    draw_measure = ImageDraw.Draw(scratch)

    MIN_FS = 10
    lines: list[str] = []
    line_sizes: list[tuple[int, int]] = []
    font: ImageFont.ImageFont | None = None
    stroke_w = 0
    shadow_off = 0

    while font_size >= MIN_FS:
        stroke_w = _overlay_resolve_stroke_w(style, font_size)
        shadow_off = max(2, font_size // 13) if style.shadow else 0

        if use_shaper and font_path and shaped_line_outer_size is not None:
            fp = font_path
            idx = deva_index
            fs = font_size
            sw = stroke_w
            soff = shadow_off if style.shadow else 0

            def measure(s: str) -> tuple[int, int]:
                st = s.strip()
                if not st:
                    return 0, 0
                return shaped_line_outer_size(fp, idx, st, fs, stroke_width=sw, shadow_off=soff)

            font = None
        else:
            try:
                font = ImageFont.truetype(font_path, font_size) if font_path else ImageFont.load_default()
            except OSError:
                font = ImageFont.load_default()

            def measure(s: str) -> tuple[int, int]:
                assert font is not None
                w, h = _draw_line_size(draw_measure, font, s, stroke_w)
                if shadow_off:
                    w += shadow_off
                    h += shadow_off
                return w, h

        wrap_limit = max(32, max_box_outer_w - 2 * inner_pad_x - 4)
        lines = _wrap_overlay_lines_measure(paragraph, wrap_limit, measure)
        if not lines:
            return Image.new("RGBA", (width, height), (0, 0, 0, 0))

        line_sizes = [measure(ln) for ln in lines]
        max_line_visual_w = max(w for w, _ in line_sizes)
        text_block_h = sum(h for _, h in line_sizes) + line_gap * (len(lines) - 1)
        box_w = min(max_box_outer_w, max_line_visual_w + 2 * inner_pad_x)
        box_h = text_block_h + 2 * inner_pad_y

        if box_h <= usable_h and box_w <= max_box_outer_w:
            break

        step = max(1, int(font_size * 0.08))
        font_size -= step

    if not lines:
        return Image.new("RGBA", (width, height), (0, 0, 0, 0))

    max_line_visual_w = max(w for w, _ in line_sizes)
    text_block_h = sum(h for _, h in line_sizes) + line_gap * (len(lines) - 1)
    box_w = min(max_box_outer_w, max_line_visual_w + 2 * inner_pad_x)
    box_h = text_block_h + 2 * inner_pad_y
    box_x = (width - box_w) // 2

    if style.position == "top":
        box_y = usable_top
    elif style.position == "center":
        box_y = usable_top + max(0, (usable_h - box_h) // 2)
    else:
        box_y = usable_bottom - box_h
    box_y = max(usable_top, min(box_y, usable_bottom - min(box_h, usable_h)))

    img = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    radius = min(20, box_h // 3, max(8, box_w // 7))

    if style.box_enabled:
        br, bgc, bb = style.bg_rgb
        ba = max(0, min(255, style.bg_alpha))
        draw.rounded_rectangle(
            [box_x, box_y, box_x + box_w, box_y + box_h],
            radius=radius,
            fill=(br, bgc, bb, ba),
        )

    tr, tg, tb = style.text_rgb
    ta = max(0, min(255, style.text_alpha))
    sr, sg, sb = style.stroke_rgb
    sa = max(0, min(255, style.stroke_alpha))
    fill = (tr, tg, tb, ta)
    stroke_fill = (sr, sg, sb, sa)

    y = box_y + inner_pad_y

    for ln, (_lw_sz, vh) in zip(lines, line_sizes):
        if use_shaper and font_path and render_shaped_line_rgba is not None:
            line_img = render_shaped_line_rgba(
                font_path,
                deva_index,
                ln.strip(),
                font_size,
                fill=fill,
                stroke_width=stroke_w,
                stroke_fill=stroke_fill,
                shadow=style.shadow,
                shadow_offset=shadow_off,
            )
            lw, lh = line_img.size
            if style.align == "left":
                tx = box_x + inner_pad_x
            elif style.align == "right":
                tx = box_x + box_w - inner_pad_x - lw
            else:
                tx = box_x + (box_w - lw) // 2
            inner_content_w = box_w - 2 * inner_pad_x
            tx = max(box_x + inner_pad_x, min(tx, box_x + inner_pad_x + max(0, inner_content_w - lw)))
            img.alpha_composite(line_img, (tx, y))
            y += lh + line_gap
        else:
            assert font is not None
            lw, _ = _draw_line_size(draw, font, ln, stroke_w)
            if style.align == "left":
                tx = box_x + inner_pad_x
            elif style.align == "right":
                tx = box_x + box_w - inner_pad_x - lw
            else:
                tx = box_x + (box_w - lw) // 2
            inner_content_w = box_w - 2 * inner_pad_x
            tx = max(box_x + inner_pad_x, min(tx, box_x + inner_pad_x + max(0, inner_content_w - lw)))

            if style.shadow:
                draw.text(
                    (tx + shadow_off, y + shadow_off),
                    ln,
                    font=font,
                    fill=(0, 0, 0, 115),
                )

            t_kw: dict = {"font": font, "fill": fill}
            if stroke_w > 0:
                t_kw["stroke_width"] = stroke_w
                t_kw["stroke_fill"] = stroke_fill
            draw.text((tx, y), ln, **t_kw)
            y += vh + line_gap

    return img


def overlay_text_on_video(
    video_path: Path,
    output_path: Path,
    text: str,
    width: int,
    height: int,
    style: OverlayTextStyle | None = None,
    fps: int | None = None,
) -> Path:
    """Composite wrapped text (Pillow) with optional style; FFmpeg overlay."""
    paragraph = " ".join(text.strip().split())
    if not paragraph:
        shutil.copy2(video_path, output_path)
        return output_path
    if len(paragraph) > 500:
        paragraph = paragraph[:500]

    st = style or overlay_style_from_options()
    probed = probe_video_stream_size(video_path)
    if probed:
        width, height = probed
    output_path.parent.mkdir(parents=True, exist_ok=True)
    fd, png_path = tempfile.mkstemp(suffix=".png", prefix="shorts_overlay_")
    os.close(fd)
    try:
        rgba = _build_overlay_rgba(paragraph, width, height, st)
        rgba.save(png_path, "PNG")
        # Single-frame PNG has no duration; without -loop 1 the overlay graph can emit 0 frames.
        fr = fps if fps is not None and fps > 0 else 30
        # scale2ref: first input = layer to scale (PNG), second = reference (main video)
        fc = (
            "[1:v][0:v]scale2ref=iw:ih[ol_s][vmain];"
            "[ol_s]format=rgba[ol];[vmain][ol]overlay=0:0[outv]"
        )
        cmd = [
            get_ffmpeg_path(),
            "-y",
            "-i",
            str(video_path),
            "-loop",
            "1",
            "-framerate",
            str(fr),
            "-i",
            str(png_path),
            "-filter_complex",
            fc,
            "-map",
            "[outv]",
            "-map",
            "0:a?",
            "-shortest",
            "-c:a",
            "copy",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        if result.returncode != 0:
            raise RuntimeError(f"FFmpeg overlay text failed: {(result.stderr or '')[-800:]}")
        ostreams = ffprobe_streams_json(output_path)
        if pick_main_video_stream_index(ostreams) is None:
            summ = ",".join(f"{s.get('index')}:{s.get('codec_type')}" for s in ostreams) or "none"
            raise RuntimeError(
                "FFmpeg overlay text reported success but the output file has no video stream. "
                f"streams=[{summ}] stderr={(result.stderr or '')[-600:]}"
            )
    finally:
        Path(png_path).unlink(missing_ok=True)
    return output_path


def replace_video_audio(
    video_path: Path,
    audio_path: Path,
    output_path: Path,
    duration_sec: float | None = None,
    audio_start_sec: float | None = None,
    audio_end_sec: float | None = None,
    loop_video: bool = False,
    mix_original_video_audio: bool = False,
    original_video_audio_volume_percent: float = 20.0,
) -> Path:
    """
    Replace video's audio with the given audio file, or mix it with the video's original audio.
    - audio_start_sec: start position in the audio file (seconds).
    - audio_end_sec: if set and > start, use audio segment [start, end); overrides duration_sec for trim.
    - duration_sec: length of audio to use (after start) when end not set; for batch clip length.
    - loop_video: if True, loop video until the selected audio segment ends (video shorter than audio).
    - mix_original_video_audio: if True and the short has an audio stream, mix original + replacement.
    - original_video_audio_volume_percent: share of original video sound in the mix (0–100); the rest is the
      replacement track. Ignored when not mixing or when the short has no audio (replacement only).
    """
    output_path.parent.mkdir(parents=True, exist_ok=True)
    vp = Path(video_path)
    if not vp.is_file():
        raise RuntimeError(f"replace_video_audio: short file not found: {vp}")
    if vp.stat().st_size < 64:
        raise RuntimeError(f"replace_video_audio: short file too small / empty: {vp}")
    if _looks_like_wav_or_raw_audio_file(vp):
        raise RuntimeError(
            "replace_video_audio: the first path looks like a WAV/audio file, not the rendered MP4 short. "
            "Check that the job passes (video_mp4, replacement_audio) in that order."
        )

    streams = ffprobe_streams_json(vp)
    v_idx = pick_main_video_stream_index(streams)
    if v_idx is None:
        summary = ", ".join(
            f"{s.get('index')}:{s.get('codec_type')}" for s in streams
        ) or "none"
        raise RuntimeError(
            "replace_video_audio: the short file has no video stream (only audio or empty container). "
            f"Streams: [{summary}]. Restart the API after code updates; if this persists, text-overlay encode may be failing silently."
        )

    ap = Path(audio_path)
    if not ap.is_file():
        raise RuntimeError(f"replace_video_audio: replacement audio not found: {ap}")
    astreams = ffprobe_streams_json(ap)
    a_idx = pick_main_audio_stream_index(astreams)
    if a_idx is None:
        raise RuntimeError(f"replace_video_audio: no audio stream in {ap.name}")

    va_idx = pick_main_audio_stream_index(streams)
    pct = max(0.0, min(100.0, float(original_video_audio_volume_percent)))
    v_gain = pct / 100.0
    r_gain = (100.0 - pct) / 100.0
    do_mix = bool(mix_original_video_audio) and va_idx is not None and v_gain > 0

    a_start = max(0.0, float(audio_start_sec or 0))
    if audio_end_sec is not None and float(audio_end_sec) > a_start:
        a_dur = float(audio_end_sec) - a_start
    elif duration_sec is not None and duration_sec > 0:
        a_dur = float(duration_sec)
    else:
        a_dur = None

    # Windows FFmpeg builds often misparse -map 0:0 (treat as -map 0 only → "Invalid argument").
    # Route streams through filter_complex and map only [labels] — no colon in -map argv.
    if do_mix:
        fc = (
            f"[0:{v_idx}]format=yuv420p,setsar=1[vout];"
            f"[0:{va_idx}]volume={v_gain}[aorig];"
            f"[1:{a_idx}]volume={r_gain}[arepl];"
            f"[aorig][arepl]amix=inputs=2:duration=shortest:normalize=0[aout]"
        )
    else:
        fc = f"[0:{v_idx}]format=yuv420p,setsar=1[vout];[1:{a_idx}]anull[aout]"

    cmd = [get_ffmpeg_path(), "-y"]
    if loop_video:
        cmd.extend(["-stream_loop", "-1"])
    cmd.extend(["-i", str(vp)])
    if a_start > 0:
        cmd.extend(["-ss", str(a_start)])
    if a_dur is not None and a_dur > 0:
        cmd.extend(["-t", str(a_dur)])
    cmd.extend(["-i", str(ap)])
    cmd.extend(
        [
            "-filter_complex",
            fc,
            "-map",
            "[vout]",
            "-map",
            "[aout]",
            "-shortest",
            "-c:v",
            "libx264",
            "-preset",
            "fast",
            "-crf",
            "23",
            "-c:a",
            "aac",
            "-b:a",
            "128k",
            "-movflags",
            "+faststart",
            str(output_path),
        ]
    )
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg replace audio failed: {(result.stderr or '')[-500:]}")
    return output_path
