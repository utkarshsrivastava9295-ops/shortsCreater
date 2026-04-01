"""Generate music card overlay (visualizer + song/album), optional animation and audio-synced viz."""
import math
import random
import struct
import subprocess
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

# Card position: higher from bottom (was 0.06)
CARD_MARGIN_BOTTOM_RATIO = 0.14

# Animation presets
CARD_ANIMATIONS = ("none", "slide_up", "fade_in", "bounce_in")
TEXT_ANIMATIONS = ("none", "fade_in")
CARD_STYLES = ("default", "minimal", "glass")
VIZ_STYLES = ("bars", "bars_3d", "circle", "circle_3d", "waveform", "waveform_3d")


def _draw_rounded_rect(draw, xy, radius, fill, outline=None):
    x1, y1, x2, y2 = xy
    draw.rectangle([x1 + radius, y1, x2 - radius, y2], fill=fill, outline=outline)
    draw.rectangle([x1, y1 + radius, x2, y2 - radius], fill=fill, outline=outline)
    draw.pieslice([x1, y1, x1 + 2 * radius, y1 + 2 * radius], 180, 270, fill=fill, outline=outline)
    draw.pieslice([x2 - 2 * radius, y1, x2, y1 + 2 * radius], 270, 360, fill=fill, outline=outline)
    draw.pieslice([x1, y2 - 2 * radius, x1 + 2 * radius, y2], 90, 180, fill=fill, outline=outline)
    draw.pieslice([x2 - 2 * radius, y2 - 2 * radius, x2, y2], 0, 90, fill=fill, outline=outline)


def _get_fonts(sample_text: str = "") -> tuple[ImageFont.ImageFont, ImageFont.ImageFont]:
    from app.services.converter import overlay_font_path_for_text

    fp = overlay_font_path_for_text(sample_text, "sans")
    if fp:
        try:
            return ImageFont.truetype(fp, 36), ImageFont.truetype(fp, 22)
        except OSError:
            pass
    font_paths = [
        "arial.ttf",
        "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in font_paths:
        try:
            return ImageFont.truetype(path, 36), ImageFont.truetype(path, 22)
        except OSError:
            continue
    f = ImageFont.load_default()
    return f, f


def _draw_viz_bars(draw, box_x, box_y, box_size, heights, style="bars", rng=None):
    rng = rng or random.Random(42)
    num_bars = 12
    bar_gap = 4
    bar_total_w = box_size - 2 * 16
    bar_w = (bar_total_w - (num_bars - 1) * bar_gap) // num_bars
    bar_x0, bar_y0 = box_x + 16, box_y + 16
    bar_max_h = box_size - 32
    is_3d = "3d" in style
    for i in range(num_bars):
        h = heights[i] if i < len(heights) else int(bar_max_h * (0.3 + 0.7 * rng.random()))
        h = max(4, min(h, bar_max_h))
        x = bar_x0 + i * (bar_w + bar_gap)
        y1 = bar_y0 + bar_max_h - h
        y2 = bar_y0 + bar_max_h
        if is_3d:
            # 3D: dark side, main fill, highlight
            draw.rounded_rectangle((x + 2, y1 + 2, x + bar_w + 2, y2 + 2), radius=2, fill=(60, 60, 90, 255))
            draw.rounded_rectangle((x, y1, x + bar_w, y2), radius=2, fill=(99, 102, 241, 255))
            draw.rounded_rectangle(
                (x, y1, x + bar_w, y1 + max(4, h // 2)), radius=2, fill=(167, 139, 250, 255)
            )
        else:
            draw.rounded_rectangle((x, y1, x + bar_w, y2), radius=2, fill=(99, 102, 241, 255))
            draw.rounded_rectangle(
                (x, y1, x + bar_w, y1 + max(4, h // 2)), radius=2, fill=(167, 139, 250, 255)
            )


def _draw_viz_circle(draw, box_x, box_y, box_size, level, style="circle"):
    cx = box_x + box_size // 2
    cy = box_y + box_size // 2
    r_max = min(box_size, box_size) // 2 - 16
    r = int(r_max * (0.2 + 0.8 * level))
    is_3d = "3d" in style
    if is_3d:
        draw.ellipse((cx - r - 2, cy - r - 2, cx + r + 2, cy + r + 2), fill=(60, 60, 90, 255))
    draw.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(99, 102, 241, 255))
    draw.ellipse((cx - r, cy - r, cx + r, cy - r + max(8, r // 2)), fill=(167, 139, 250, 255))


def _draw_viz_waveform(draw, box_x, box_y, box_size, heights, style="waveform"):
    # heights: list of vertical offsets for a line across the box
    pad = 16
    w = box_size - 2 * pad
    h = box_size - 2 * pad
    n = len(heights) if heights else 24
    step = max(1, w // n)
    pts = []
    for i in range(n + 1):
        x = box_x + pad + min(i * step, w)
        lvl = heights[i % len(heights)] if heights else 0.5
        y = box_y + pad + h // 2 - int((lvl - 0.5) * (h - 20))
        pts.append((x, y))
    if len(pts) < 2:
        return
    is_3d = "3d" in style
    for i in range(len(pts) - 1):
        x1, y1 = pts[i]
        x2, y2 = pts[i + 1]
        if is_3d:
            draw.line([(x1 + 1, y1 + 1), (x2 + 1, y2 + 1)], fill=(60, 60, 90, 255), width=4)
        draw.line([(x1, y1), (x2, y2)], fill=(99, 102, 241, 255), width=3)
    # center line
    draw.line([(box_x + pad, box_y + pad + h // 2), (box_x + box_size - pad, box_y + pad + h // 2)], fill=(80, 80, 120, 200), width=1)


def _draw_visualizer(draw, box_x, box_y, box_size, viz_style, phase_or_heights, rng=None):
    rng = rng or random.Random(42)
    if isinstance(phase_or_heights, (list, tuple)):
        heights = list(phase_or_heights)
    else:
        phase = float(phase_or_heights or 0)
        # Idle animation: bar heights from phase
        heights = [0.3 + 0.7 * (0.5 + 0.5 * math.sin(phase + i * 0.5)) for i in range(12)]
        heights = [int((box_size - 32) * v) for v in heights]

    if viz_style in ("bars", "bars_3d"):
        _draw_viz_bars(draw, box_x, box_y, box_size, heights, viz_style, rng)
    elif viz_style in ("circle", "circle_3d"):
        level = heights[0] / (box_size - 32) if heights else 0.5
        _draw_viz_circle(draw, box_x, box_y, box_size, level, viz_style)
    elif viz_style in ("waveform", "waveform_3d"):
        norm = [h / (box_size - 32) for h in heights] if heights else None
        _draw_viz_waveform(draw, box_x, box_y, box_size, norm, viz_style)


def _card_style_colors(card_style):
    # Use fully opaque (255) so overlay is always visible; no alpha blending issues
    if card_style == "minimal":
        return (30, 30, 40, 255), (100, 100, 120, 255), (45, 45, 60, 255)
    if card_style == "glass":
        return (25, 25, 45, 255), (120, 120, 180, 255), (50, 50, 80, 255)
    return (20, 20, 28, 255), (80, 80, 100, 255), (40, 40, 55, 255)


def generate_music_card_png(
    output_path: Path,
    song: str,
    album: str,
    card_width: int = 1000,
    card_height: int = 220,
    box_size: int = 180,
    viz_style: str = "bars",
    card_style: str = "default",
    phase_or_heights=None,
) -> Path:
    """Generate one music card PNG. phase_or_heights: float (phase for idle) or list of bar heights for audio sync."""
    output_path.parent.mkdir(parents=True, exist_ok=True)
    img = Image.new("RGBA", (card_width, card_height), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    radius = 24
    bg_fill, outline_fill, box_fill = _card_style_colors(card_style)

    _draw_rounded_rect(draw, (0, 0, card_width, card_height), radius, fill=bg_fill, outline=outline_fill)

    margin = 20
    box_x, box_y = margin, (card_height - box_size) // 2
    _draw_rounded_rect(draw, (box_x, box_y, box_x + box_size, box_y + box_size), 12, fill=box_fill)

    _draw_visualizer(draw, box_x, box_y, box_size, viz_style or "bars", phase_or_heights)

    text_x = box_x + box_size + margin + 24
    song = (song or "Song").strip() or "Song"
    album = (album or "Album").strip() or "Album"
    font_large, font_small = _get_fonts(f"{song}\n{album}")
    draw.text((text_x, card_height // 2 - 44), song, fill=(255, 255, 255, 255), font=font_large)
    draw.text((text_x, card_height // 2 + 4), album, fill=(180, 180, 200, 255), font=font_small)

    img.save(output_path, "PNG")
    return output_path


def get_audio_rms_per_frame(audio_path: Path, fps: int = 30, duration_sec: float | None = None, num_frames: int | None = None) -> list[float]:
    """Extract audio and return per-frame RMS (0..1) for visualization sync. Uses FFmpeg raw f32le."""
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    cmd = [ffmpeg, "-y", "-i", str(audio_path), "-vn", "-acodec", "pcm_f32le", "-ar", "44100", "-ac", "1", "-f", "f32le", "pipe:1"]
    if duration_sec is not None:
        cmd.insert(-1, str(duration_sec))
        cmd.insert(-1, "-t")
    proc = subprocess.run(cmd, capture_output=True, timeout=60)
    if proc.returncode != 0:
        return []
    raw = proc.stdout
    sample_rate = 44100
    samples_per_frame = sample_rate / fps
    n_frames = num_frames or max(1, int(len(raw) / 4 / samples_per_frame))
    if n_frames <= 0:
        return [0.5] * 30
    chunk = len(raw) // 4 // n_frames
    if chunk < 1:
        return [0.5] * n_frames
    rms_list = []
    for i in range(n_frames):
        start = i * chunk * 4
        end = min((i + 1) * chunk * 4, len(raw))
        count = (end - start) // 4
        if count <= 0:
            rms_list.append(0.5)
            continue
        vals = struct.unpack(f"{count}f", raw[start:end])
        rms = math.sqrt(sum(x * x for x in vals) / count) if count else 0
        # Normalize to 0..1 (typical speech/music RMS ~0.01-0.3)
        rms_list.append(min(1.0, rms * 4))
    return rms_list


def generate_music_card_frames(
    output_dir: Path,
    song: str,
    album: str,
    rms_per_frame: list[float],
    viz_style: str,
    card_style: str,
    card_width: int = 1000,
    card_height: int = 220,
    box_size: int = 180,
) -> list[Path]:
    """Generate one PNG per frame with viz heights from rms_per_frame. Returns list of paths."""
    output_dir.mkdir(parents=True, exist_ok=True)
    bar_max = box_size - 32
    paths = []
    for i, rms in enumerate(rms_per_frame):
        # Scale RMS to bar heights (all bars get same base + variation)
        base = 0.2 + 0.8 * rms
        heights = [int(bar_max * (base * (0.7 + 0.3 * math.sin(i * 0.3 + j * 0.4)))) for j in range(12)]
        p = output_dir / f"card_{i:04d}.png"
        generate_music_card_png(p, song, album, card_width, card_height, box_size, viz_style, card_style, heights)
        paths.append(p)
    return paths


def overlay_music_card(
    video_path: Path,
    output_path: Path,
    card_png_path: Path,
    width: int,
    height: int,
    card_animation: str = "none",
    text_animation: str = "none",
    duration_sec: float | None = None,
    fps: int = 30,
) -> Path:
    """Overlay the music card at bottom-center. duration_sec+fps used to loop image so overlay lasts full video."""
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    margin_bottom = int(height * CARD_MARGIN_BOTTOM_RATIO)
    overlay_w = min(int(width * 0.92), 1000)
    overlay_h = int(220 * overlay_w / 1000)
    x_pos = (width - overlay_w) // 2
    y_base = height - overlay_h - margin_bottom

    # Loop the single image for N frames so overlay stream is at least as long as main video
    # (avoids single-frame overlay not being drawn on all frames in some FFmpeg builds)
    n_frames = max(1, int((duration_sec or 60) * fps) + 10)
    loop_f = f"loop=loop={n_frames}:size=1:start=0"
    scale_f = f"scale={overlay_w}:{overlay_h}"
    if text_animation == "fade_in":
        card_filter = f"[1:v]{loop_f},fade=t=in:st=0.2:d=0.4:alpha=1,{scale_f}[card]"
    else:
        card_filter = f"[1:v]{loop_f},{scale_f}[card]"

    # Escape commas in expressions so overlay filter doesn't split options (use \ in filter)
    if card_animation == "slide_up":
        y_expr = f"y='{y_base}+200*if(lt(t\\,0.5)\\,(1-t/0.5)*(1-t/0.5)\\,0)':eval=frame"
    elif card_animation == "bounce_in":
        y_expr = f"y='{y_base}+250*if(lt(t\\,0.6)\\,(1-t/0.6)*sin(3.14159*t/0.6)\\,0)':eval=frame"
    else:
        y_expr = f"y={y_base}"

    overlay_f = f"[0:v][card]overlay=x={x_pos}:{y_expr}:format=auto[outv]"
    filter_complex = f"{card_filter};{overlay_f}"

    # Absolute paths; use forward slashes so FFmpeg on Windows doesn't misparse backslashes
    def path_ffmpeg(p: Path) -> str:
        return p.resolve().as_posix()

    cmd = [
        ffmpeg, "-y",
        "-i", path_ffmpeg(video_path),
        "-framerate", str(fps), "-i", path_ffmpeg(card_png_path),
        "-filter_complex", filter_complex,
        "-map", "[outv]", "-map", "0:a?",
        "-shortest",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "23",
        "-movflags", "+faststart", "-c:a", "copy",
        path_ffmpeg(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
    if result.returncode != 0:
        err = (result.stderr or result.stdout or "")[-800:]
        raise RuntimeError(f"FFmpeg overlay failed: {err}\nCommand: {' '.join(cmd)}")
    return output_path


def overlay_music_card_video(
    video_path: Path,
    output_path: Path,
    card_video_path: Path,
    width: int,
    height: int,
    card_animation: str = "none",
) -> Path:
    """Overlay a looping card video (e.g. from audio-synced frames) at bottom-center."""
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    margin_bottom = int(height * CARD_MARGIN_BOTTOM_RATIO)
    overlay_w = min(int(width * 0.92), 1000)
    overlay_h = int(220 * overlay_w / 1000)
    x_pos = (width - overlay_w) // 2
    y_base = height - overlay_h - margin_bottom
    # Card video is already full length when audio-synced; scale only (no loop)
    card_filter = f"[1:v]scale={overlay_w}:{overlay_h}[card]"
    y_expr = f"y={y_base}"
    if card_animation == "slide_up":
        y_expr = f"y='{y_base}+200*if(lt(t\\,0.5)\\,(1-t/0.5)*(1-t/0.5)\\,0)':eval=frame"
    elif card_animation == "bounce_in":
        y_expr = f"y='{y_base}+250*if(lt(t\\,0.6)\\,(1-t/0.6)*sin(3.14159*t/0.6)\\,0)':eval=frame"
    overlay_f = f"[0:v][card]overlay=x={x_pos}:{y_expr}:format=auto[outv]"
    filter_complex = f"{card_filter};{overlay_f}"
    def path_ffmpeg(p: Path) -> str:
        return p.resolve().as_posix()
    cmd = [
        ffmpeg, "-y", "-i", path_ffmpeg(video_path), "-i", path_ffmpeg(card_video_path),
        "-filter_complex", filter_complex,
        "-map", "[outv]", "-map", "0:a?",
        "-shortest",
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "23",
        "-movflags", "+faststart", "-c:a", "copy", path_ffmpeg(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg card video overlay failed: {(result.stderr or '')[-500:]}")
    return output_path


def frames_to_video(frame_paths: list[Path], output_video: Path, fps: int = 30) -> Path:
    """Create a video from a list of PNG paths (same order = frame order)."""
    if not frame_paths:
        raise ValueError("No frames")
    ffmpeg = shutil.which("ffmpeg") or "ffmpeg"
    # concat demuxer
    list_file = output_video.parent / "frames_list.txt"
    list_file.write_text("\n".join(f"file '{p.resolve().as_posix()}'" for p in frame_paths) + "\n", encoding="utf-8")
    cmd = [ffmpeg, "-y", "-f", "concat", "-safe", "0", "-r", str(fps), "-i", str(list_file), "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "fast", "-crf", "18", str(output_video)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
    list_file.unlink(missing_ok=True)
    if result.returncode != 0:
        raise RuntimeError(f"FFmpeg frames to video failed: {(result.stderr or '')[-500:]}")
    return output_video
