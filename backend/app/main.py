import json
import logging
import uuid
import asyncio
import zipfile
from pathlib import Path
from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.config import settings
from app.services import (
    get_video_info,
    download_youtube_video,
    suggest_clip_timestamps,
    suggest_best_segments,
)
from app.services.captions import transcribe_to_srt
from app.services.music_card import (
    CARD_ANIMATIONS,
    CARD_STYLES,
    TEXT_ANIMATIONS,
    VIZ_STYLES,
    generate_music_card_frames,
    generate_music_card_png,
    get_audio_rms_per_frame,
    frames_to_video,
    overlay_music_card,
    overlay_music_card_video,
)
from app.services.converter import (
    RESOLUTION_PRESETS,
    OverlayTextStyle,
    extract_audio_to_wav,
    burn_subtitles_into_video,
    convert_to_short,
    get_audio_duration_sec,
    overlay_style_from_options,
    overlay_text_on_video,
    replace_video_audio,
)
from app.services.face_crop import detect_face_crop_x

# Structured logging with timestamps
logging.basicConfig(
    level=logging.INFO,
    format="[%(asctime)s] %(levelname)s | %(message)s",
    datefmt="%H:%M:%S",
)
logger = logging.getLogger(__name__)

# Ensure dirs exist
settings.upload_dir.mkdir(parents=True, exist_ok=True)
settings.output_dir.mkdir(parents=True, exist_ok=True)

# In-memory job store (use Redis/DB in production)
jobs: dict[str, dict] = {}

JOBS_FILE = settings.output_dir / "jobs.json"


def _persist_jobs() -> None:
    """Save completed/failed jobs to disk so they survive server reload."""
    try:
        to_save = {
            jid: dict(data)
            for jid, data in jobs.items()
            if data.get("status") in ("completed", "failed")
        }
        if to_save:
            with open(JOBS_FILE, "w", encoding="utf-8") as f:
                json.dump(to_save, f, indent=0)
    except (OSError, TypeError) as e:
        logger.warning("Could not persist jobs: %s", e)


def _load_jobs() -> None:
    """Restore completed/failed jobs from disk after server reload."""
    if not JOBS_FILE.exists():
        return
    try:
        with open(JOBS_FILE, encoding="utf-8") as f:
            loaded = json.load(f)
        for jid, data in loaded.items():
            if jid not in jobs and data.get("status") in ("completed", "failed"):
                jobs[jid] = data
        logger.info("Restored %d jobs from %s", len(loaded), JOBS_FILE)
    except (OSError, json.JSONDecodeError) as e:
        logger.warning("Could not load jobs: %s", e)


# Stage order for progress stepper
STAGES = ["queued", "downloading", "converting", "completed", "failed"]


def job_stage_index(status: str) -> int:
    return STAGES.index(status) + 1 if status in STAGES else 0


def _resolution_dims(resolution: str) -> tuple[int, int]:
    return RESOLUTION_PRESETS.get(resolution, RESOLUTION_PRESETS["1080p"])


def run_sync_convert(
    job_id: str,
    url: str,
    start_sec: float,
    duration_sec: float,
    use_blur: bool,
    use_face_center: bool = False,
    resolution: str = "1080p",
    fps: int | None = 30,
    music_card_song: str | None = None,
    music_card_album: str | None = None,
    music_card_animation: str = "none",
    music_card_style: str = "default",
    music_card_text_animation: str = "none",
    music_card_viz_style: str = "bars",
    music_card_viz_sync_audio: bool = False,
    audio_path: Path | None = None,
    input_path: Path | None = None,
    replace_audio_start_sec: float = 0,
    replace_audio_end_sec: float | None = None,
    loop_video_to_replace_audio: bool = False,
    mix_original_video_audio: bool = False,
    original_video_audio_volume_percent: float = 20.0,
    overlay_text: str | None = None,
    overlay_style: OverlayTextStyle | None = None,
):
    def update(stage: str, message: str, progress: int | None = None, skip_log: bool = False):
        jobs[job_id]["status"] = stage
        jobs[job_id]["message"] = message
        if progress is not None:
            jobs[job_id]["progress"] = progress
        jobs[job_id]["stage_index"] = job_stage_index(stage)
        if not skip_log:
            entry = f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {message}"
            jobs[job_id].setdefault("logs", []).append(entry)
        logger.info("job_id=%s stage=%s progress=%s | %s", job_id[:8], stage, progress, message)

    width, height = _resolution_dims(resolution)
    download_height = width  # 1080p -> 1080, 720p -> 720, etc.
    try:
        if input_path is None:
            update("downloading", "Starting YouTube download...", 5)
            input_path = download_youtube_video(
                url,
                settings.upload_dir,
                progress_callback=lambda msg, pct: update(
                    "downloading",
                    msg,
                    min(5 + int((pct or 0) * 0.45), 49),
                    skip_log=True,
                ),
                max_height=download_height,
            )
        else:
            update("downloading", "Using uploaded video...", 5)
        face_crop_x = None
        if use_face_center:
            update("converting", "Detecting face for centering...", 48)
            face_crop_x = detect_face_crop_x(
                input_path, start_sec, duration_sec or 60,
                width, height, sample_interval=0.5,
            )
            if face_crop_x is not None:
                jobs[job_id].setdefault("logs", []).append(
                    f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] Face detected, centering crop"
                )
        update("converting", "Converting to vertical 9:16 short...", 50)
        out_name = f"{job_id}.mp4"
        output_path = settings.output_dir / out_name
        convert_to_short(
            input_path,
            output_path,
            start_sec=start_sec,
            duration_sec=duration_sec,
            use_blur_background=use_blur,
            face_crop_x=face_crop_x,
            progress_callback=lambda msg, pct: update("converting", msg, 50 + int((pct or 0) * 0.49), skip_log=True),
            width=width,
            height=height,
            fps=fps,
        )
        if music_card_song and music_card_album:
            update("converting", "Adding music card...", 92)
            card_anim = music_card_animation if music_card_animation in CARD_ANIMATIONS else "none"
            text_anim = music_card_text_animation if music_card_text_animation in TEXT_ANIMATIONS else "none"
            card_style = music_card_style if music_card_style in CARD_STYLES else "default"
            viz_style = music_card_viz_style if music_card_viz_style in VIZ_STYLES else "bars"
            overlay_path = settings.output_dir / f"{job_id}_with_card.mp4"
            if music_card_viz_sync_audio:
                update("converting", "Syncing visualizer to audio...", 93)
                audio_for_viz = audio_path if audio_path and audio_path.exists() else None
                if not audio_for_viz:
                    audio_wav = settings.output_dir / f"{job_id}_viz_audio.wav"
                    extract_audio_to_wav(output_path, audio_wav, duration_sec=min(duration_sec or 60, 60))
                    audio_for_viz = audio_wav
                dur = min(duration_sec or 60, settings.max_short_duration_sec)
                num_frames = max(1, int(dur * (fps or 30)))
                rms_list = get_audio_rms_per_frame(
                    audio_for_viz, fps=fps or 30, duration_sec=dur, num_frames=num_frames
                )
                if not rms_list:
                    rms_list = [0.5] * num_frames
                frames_dir = settings.output_dir / f"{job_id}_card_frames"
                frame_paths = generate_music_card_frames(
                    frames_dir, music_card_song, music_card_album, rms_list,
                    viz_style, card_style, 1000, 220, 180,
                )
                card_video = settings.output_dir / f"{job_id}_card_viz.mp4"
                frames_to_video(frame_paths, card_video, fps=fps or 30)
                for p in frame_paths:
                    p.unlink(missing_ok=True)
                try:
                    frames_dir.rmdir()
                except OSError:
                    pass
                if audio_for_viz == settings.output_dir / f"{job_id}_viz_audio.wav":
                    audio_for_viz.unlink(missing_ok=True)
                overlay_music_card_video(output_path, overlay_path, card_video, width, height, card_anim)
                card_video.unlink(missing_ok=True)
            else:
                card_png = settings.output_dir / f"{job_id}_card.png"
                generate_music_card_png(
                    card_png, music_card_song, music_card_album,
                    card_width=1000, card_height=220, box_size=180,
                    viz_style=viz_style, card_style=card_style, phase_or_heights=0,
                )
                overlay_music_card(
                    output_path, overlay_path, card_png, width, height, card_anim, text_anim,
                    duration_sec=min(duration_sec or 60, settings.max_short_duration_sec), fps=fps or 30,
                )
                card_png.unlink(missing_ok=True)
            overlay_path.replace(output_path)
        ot = (overlay_text or "").strip()
        if ot:
            update("converting", "Drawing text on video...", 96)
            text_out = settings.output_dir / f"{job_id}_overlay_text.mp4"
            st = overlay_style or overlay_style_from_options()
            overlay_text_on_video(output_path, text_out, ot, width, height, style=st, fps=fps or 30)
            text_out.replace(output_path)
        if audio_path and audio_path.exists():
            update(
                "converting",
                "Mixing with original video sound..."
                if mix_original_video_audio
                else "Replacing with selected audio...",
                97,
            )
            replace_path = settings.output_dir / f"{job_id}_final.mp4"
            ra_start = max(0.0, float(replace_audio_start_sec or 0))
            ra_end = replace_audio_end_sec
            replace_video_audio(
                output_path,
                audio_path,
                replace_path,
                duration_sec=None,
                audio_start_sec=ra_start if ra_start > 0 else None,
                audio_end_sec=ra_end if ra_end is not None and ra_end > ra_start else None,
                loop_video=loop_video_to_replace_audio,
                mix_original_video_audio=mix_original_video_audio,
                original_video_audio_volume_percent=original_video_audio_volume_percent,
            )
            replace_path.replace(output_path)
            audio_path.unlink(missing_ok=True)
        update("completed", "Short ready to download.", 100)
        jobs[job_id]["output_file"] = str(output_path)
        _persist_jobs()
    except Exception as e:
        update("failed", str(e), None)
        logger.exception("job_id=%s failed: %s", job_id[:8], e)
        _persist_jobs()


def run_sync_batch(
    job_id: str,
    url: str,
    num_clips: int,
    seconds_per_clip: float,
    use_blur: bool,
    use_face_center: bool = False,
    resolution: str = "1080p",
    fps: int | None = 30,
    use_ai_best_clips: bool = False,
    clip_selection_ai: str = "openai",
    clip_timestamps: list[list[float]] | None = None,
    music_card_song: str | None = None,
    music_card_album: str | None = None,
    music_card_animation: str = "none",
    music_card_style: str = "default",
    music_card_text_animation: str = "none",
    music_card_viz_style: str = "bars",
    music_card_viz_sync_audio: bool = False,
    audio_path: Path | None = None,
    input_path: Path | None = None,
    replace_audio_start_sec: float = 0,
    replace_audio_end_sec: float | None = None,
    loop_video_to_replace_audio: bool = False,
    mix_original_video_audio: bool = False,
    original_video_audio_volume_percent: float = 20.0,
    overlay_text: str | None = None,
    overlay_style: OverlayTextStyle | None = None,
):
    """Create N short clips of X seconds each, AI caption each, pack into ZIP."""
    def update(stage: str, message: str, progress: int | None = None, skip_log: bool = False):
        jobs[job_id]["status"] = stage
        jobs[job_id]["message"] = message
        if progress is not None:
            jobs[job_id]["progress"] = progress
        jobs[job_id]["stage_index"] = job_stage_index(stage)
        if not skip_log:
            entry = f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] {message}"
            jobs[job_id].setdefault("logs", []).append(entry)
        logger.info("job_id=%s stage=%s progress=%s | %s", job_id[:8], stage, progress, message)

    work_dir = settings.output_dir / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    zip_path = settings.output_dir / f"{job_id}.zip"

    width, height = _resolution_dims(resolution)
    download_height = width  # 1080p -> 1080, 720p -> 720, etc.
    try:
        if input_path is None:
            update("downloading", "Downloading video...", 3)
            input_path = download_youtube_video(
                url,
                settings.upload_dir,
                progress_callback=lambda msg, pct: update(
                    "downloading",
                    msg,
                    min(3 + int((pct or 0) * 0.25), 27),
                    skip_log=True,
                ),
                max_height=download_height,
            )
        else:
            update("downloading", "Using uploaded video...", 3)
        video_info = jobs[job_id].get("video_info") or {}
        video_title = video_info.get("title", "Video")
        total_duration = float(video_info.get("duration") or 0)

        # Get segment list: custom timestamps, AI best moments, or sequential
        segments: list[tuple[float, float]] = []
        custom_timestamps = clip_timestamps and any(
            (len(ts) >= 2 and ts[1] > ts[0] and ts[0] >= 0) for ts in clip_timestamps
        )
        if custom_timestamps and clip_timestamps:
            segments = [
                (ts[0], min(ts[1] - ts[0], settings.max_short_duration_sec))
                for ts in clip_timestamps
                if len(ts) >= 2 and ts[1] > ts[0] and ts[0] >= 0
            ]
            if segments:
                jobs[job_id].setdefault("logs", []).append(
                    f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] Using {len(segments)} custom clip timestamps"
                )
        if not segments:
            use_local = clip_selection_ai == "local" and settings.local_ai_base_url
            use_openai = clip_selection_ai == "openai" and settings.openai_api_key
            if use_ai_best_clips and (use_openai or use_local) and total_duration > 0:
                update("converting", "AI selecting best moments...", 27)
                suggested = suggest_best_segments(
                    video_title,
                    total_duration,
                    num_clips,
                    seconds_per_clip,
                    transcript=None,
                    provider=clip_selection_ai,
                )
                if suggested:
                    segments = suggested
                    jobs[job_id].setdefault("logs", []).append(
                        f"[{datetime.now(timezone.utc).strftime('%H:%M:%S')}] AI picked {len(segments)} best segments ({clip_selection_ai})"
                    )
        if not segments:
            if use_ai_best_clips:
                jobs[job_id].setdefault("logs", []).append(
                    "[{}] AI best-clips not available or returned no segments; using sequential clips. "
                    "For local AI set LOCAL_AI_BASE_URL (e.g. http://localhost:11434/v1) and run Ollama.".format(
                        datetime.now(timezone.utc).strftime("%H:%M:%S")
                    )
                )
            for i in range(num_clips):
                start = i * seconds_per_clip
                dur = min(seconds_per_clip, settings.max_short_duration_sec, total_duration - start)
                if dur > 0:
                    segments.append((start, dur))
            if len(segments) < num_clips:
                segments = [(i * seconds_per_clip, min(seconds_per_clip, settings.max_short_duration_sec)) for i in range(num_clips)]

        num_to_process = len(segments)
        total_steps = num_to_process * 3 + 1
        step_progress = 28
        step_delta = (99 - 28) / max(1, total_steps)

        card_anim = music_card_animation if music_card_animation in CARD_ANIMATIONS else "none"
        text_anim = music_card_text_animation if music_card_text_animation in TEXT_ANIMATIONS else "none"
        card_style = music_card_style if music_card_style in CARD_STYLES else "default"
        viz_style = music_card_viz_style if music_card_viz_style in VIZ_STYLES else "bars"
        card_png = work_dir / "music_card.png" if (music_card_song and music_card_album) else None
        if card_png is not None:
            update("converting", "Generating music card...", int(step_progress), skip_log=True)
            logger.info("job_id=%s generating music card for %s clips", job_id[:8], num_to_process)
            generate_music_card_png(
                card_png, music_card_song, music_card_album,
                card_width=1000, card_height=220, box_size=180,
                viz_style=viz_style, card_style=card_style, phase_or_heights=0,
            )

        for i, (start_sec, duration_sec) in enumerate(segments):
            clip_mp4 = work_dir / f"short_{i + 1}.mp4"
            clip_mp4_raw = work_dir / f"short_{i + 1}_raw.mp4"

            width, height = _resolution_dims(resolution)
            face_crop_x = None
            if use_face_center:
                update("converting", f"Detecting face for clip {i + 1}...", int(step_progress))
                face_crop_x = detect_face_crop_x(
                    input_path, start_sec, min(duration_sec, settings.max_short_duration_sec),
                    width, height, sample_interval=0.5,
                )
            update("converting", f"Converting clip {i + 1} of {num_to_process}...", int(step_progress))
            convert_to_short(
                input_path,
                clip_mp4_raw,
                start_sec=start_sec,
                duration_sec=min(duration_sec, settings.max_short_duration_sec),
                use_blur_background=use_blur,
                face_crop_x=face_crop_x,
                width=width,
                height=height,
                fps=fps,
            )
            step_progress += step_delta

            srt_content = None
            if settings.openai_api_key:
                update("converting", f"Captioning clip {i + 1} of {num_to_process}...", int(step_progress))
                audio_wav = work_dir / f"clip_{i + 1}.wav"
                extract_audio_to_wav(clip_mp4_raw, audio_wav, duration_sec=min(duration_sec, 60))
                srt_content = transcribe_to_srt(audio_wav)
                audio_wav.unlink(missing_ok=True)
                step_progress += step_delta

            if srt_content and srt_content.strip():
                srt_file = work_dir / f"clip_{i + 1}.srt"
                srt_file.write_text(srt_content, encoding="utf-8")
                burn_subtitles_into_video(clip_mp4_raw, srt_file, clip_mp4)
                srt_file.unlink(missing_ok=True)
            else:
                clip_mp4_raw.rename(clip_mp4)
            clip_mp4_raw.unlink(missing_ok=True)
            if card_png is not None and (music_card_song and music_card_album):
                update("converting", f"Adding music card to clip {i + 1} of {num_to_process}...", int(step_progress), skip_log=True)
                logger.info("job_id=%s adding music card to clip %s", job_id[:8], i + 1)
                overlay_path = work_dir / f"short_{i + 1}_tmp.mp4"
                dur_clip = min(duration_sec, settings.max_short_duration_sec)
                if music_card_viz_sync_audio:
                    audio_wav = work_dir / f"clip_{i + 1}_viz.wav"
                    extract_audio_to_wav(clip_mp4, audio_wav, duration_sec=min(dur_clip, 60))
                    num_frames = max(1, int(dur_clip * (fps or 30)))
                    rms_list = get_audio_rms_per_frame(audio_wav, fps=fps or 30, duration_sec=dur_clip, num_frames=num_frames)
                    audio_wav.unlink(missing_ok=True)
                    if not rms_list:
                        rms_list = [0.5] * num_frames
                    frames_dir = work_dir / f"card_frames_{i + 1}"
                    frame_paths = generate_music_card_frames(
                        frames_dir, music_card_song, music_card_album, rms_list,
                        viz_style, card_style, 1000, 220, 180,
                    )
                    card_video = work_dir / f"card_viz_{i + 1}.mp4"
                    frames_to_video(frame_paths, card_video, fps=fps or 30)
                    for p in frame_paths:
                        p.unlink(missing_ok=True)
                    try:
                        frames_dir.rmdir()
                    except OSError:
                        pass
                    overlay_music_card_video(clip_mp4, overlay_path, card_video, width, height, card_anim)
                    card_video.unlink(missing_ok=True)
                else:
                    overlay_music_card(
                        clip_mp4, overlay_path, card_png, width, height, card_anim, text_anim,
                        duration_sec=dur_clip, fps=fps or 30,
                    )
                overlay_path.replace(clip_mp4)
            ot = (overlay_text or "").strip()
            if ot:
                text_clip = work_dir / f"short_{i + 1}_ot.mp4"
                st = overlay_style or overlay_style_from_options()
                overlay_text_on_video(clip_mp4, text_clip, ot, width, height, style=st, fps=fps or 30)
                text_clip.replace(clip_mp4)
            if audio_path and audio_path.exists():
                replace_path = work_dir / f"short_{i + 1}_with_audio.mp4"
                dur_clip = min(duration_sec, settings.max_short_duration_sec)
                total_audio_sec = get_audio_duration_sec(audio_path)
                a_begin = max(0.0, float(replace_audio_start_sec or 0))
                a_finish = (
                    float(replace_audio_end_sec)
                    if replace_audio_end_sec is not None and replace_audio_end_sec > a_begin
                    else total_audio_sec
                )
                usable = max(a_finish - a_begin, 0.001)
                if total_audio_sec > 0 and num_to_process > 0:
                    segment_len = usable / num_to_process
                    audio_start = a_begin + i * segment_len
                    replace_video_audio(
                        clip_mp4,
                        audio_path,
                        replace_path,
                        duration_sec=segment_len,
                        audio_start_sec=audio_start if audio_start > 0 else None,
                        audio_end_sec=None,
                        loop_video=loop_video_to_replace_audio,
                        mix_original_video_audio=mix_original_video_audio,
                        original_video_audio_volume_percent=original_video_audio_volume_percent,
                    )
                else:
                    replace_video_audio(
                        clip_mp4,
                        audio_path,
                        replace_path,
                        duration_sec=dur_clip,
                        loop_video=loop_video_to_replace_audio,
                        mix_original_video_audio=mix_original_video_audio,
                        original_video_audio_volume_percent=original_video_audio_volume_percent,
                    )
                replace_path.replace(clip_mp4)
            step_progress += step_delta

        update("converting", "Packing ZIP...", 95)
        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
            for i in range(num_to_process):
                p = work_dir / f"short_{i + 1}.mp4"
                if p.exists():
                    zf.write(p, p.name)
        for f in work_dir.iterdir():
            f.unlink(missing_ok=True)
        work_dir.rmdir()

        update("completed", f"Ready: {num_to_process} clips in ZIP.", 100)
        jobs[job_id]["output_file"] = str(zip_path)
        jobs[job_id]["is_batch"] = True
        _persist_jobs()
    except Exception as e:
        update("failed", str(e), None)
        logger.exception("job_id=%s batch failed: %s", job_id[:8], e)
        _persist_jobs()
        for f in work_dir.iterdir():
            f.unlink(missing_ok=True)
        if work_dir.exists():
            work_dir.rmdir()
        zip_path.unlink(missing_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    _load_jobs()
    yield


app = FastAPI(title="YouTube to Shorts", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CreateShortRequest(BaseModel):
    url: str
    start_sec: float = 0
    duration_sec: float | None = 60
    use_blur_background: bool = True
    use_face_center: bool = False
    use_ai_suggestion: bool = False
    # Output quality: resolution preset (540p, 720p, 1080p, 1440p) and fps (24, 30, 60)
    resolution: str = "1080p"
    fps: int | None = 30
    # Optional batch: N clips of X seconds each, AI captioned, packed in ZIP
    num_clips: int | None = None
    seconds_per_clip: float | None = None
    # Optional: explicit start/end (sec) per clip. When provided and valid (end > start),
    # uses these instead of seconds_per_clip. Default (0, 0) per slot means use sec/clip.
    clip_timestamps: list[list[float]] | None = None
    # When True, AI picks best moments instead of sequential cuts
    use_ai_best_clips: bool = False
    # Which AI to use for best-clip selection: "openai" or "local" (Ollama)
    clip_selection_ai: str = "openai"
    # Optional music card overlay (bottom center): song name + album; left side = visualizer box
    music_card_song: str | None = None
    music_card_album: str | None = None
    music_card_animation: str = "none"  # none, slide_up, fade_in, bounce_in
    music_card_style: str = "default"    # default, minimal, glass
    music_card_text_animation: str = "none"  # none, fade_in
    music_card_viz_style: str = "bars"   # bars, bars_3d, circle, circle_3d, waveform, waveform_3d
    music_card_viz_sync_audio: bool = False  # sync visualizer to audio
    # Replace video audio (used when client uploads audio file with create-with-audio / create-upload)
    replace_audio_start_sec: float = 0
    replace_audio_end_sec: float | None = None  # None = use audio until end of file
    loop_video_to_replace_audio: bool = False  # loop video to match selected audio length
    mix_original_video_audio: bool = False  # mix short's original audio with replacement (if short has audio)
    original_video_audio_volume_percent: float = Field(
        20, ge=0, le=100
    )  # loudness share for original video sound; remainder is the custom track
    # Optional text burned onto video (styled via Pillow + overlay)
    overlay_text: str | None = Field(None, max_length=500)
    overlay_text_color: str | None = None  # #RRGGBB
    overlay_text_stroke_color: str | None = None
    overlay_text_stroke_width: int = -1  # -1 auto, 0 none, 1–10
    overlay_bg_color: str | None = None
    overlay_bg_opacity: float | None = Field(None, ge=0, le=1)
    overlay_box_enabled: bool = True
    overlay_text_position: str = "bottom"  # top, center, bottom
    overlay_text_align: str = "center"  # left, center, right
    overlay_text_size_preset: str = "medium"  # small, medium, large, xlarge
    overlay_font_family: str = "sans"  # sans, serif, bold, rounded, mono
    overlay_text_shadow: bool = True


def _req_overlay_style(req: CreateShortRequest) -> OverlayTextStyle:
    return overlay_style_from_options(
        text_color=req.overlay_text_color,
        stroke_color=req.overlay_text_stroke_color,
        stroke_width=req.overlay_text_stroke_width,
        bg_color=req.overlay_bg_color,
        bg_opacity=req.overlay_bg_opacity,
        box_enabled=req.overlay_box_enabled,
        position=req.overlay_text_position,
        align=req.overlay_text_align,
        size_preset=req.overlay_text_size_preset,
        font_family=req.overlay_font_family,
        shadow=req.overlay_text_shadow,
    )


class JobResponse(BaseModel):
    job_id: str
    status: str
    message: str | None = None
    video_info: dict | None = None
    download_url: str | None = None
    started_at: str | None = None
    progress: int | None = None
    stage_index: int | None = None
    logs: list[str] | None = None
    is_batch: bool | None = None


@app.post("/api/info", response_model=dict)
async def video_info(url: str):
    """Get video metadata for the given YouTube URL."""
    logger.info("Fetching video info: %s", url[:60] + "..." if len(url) > 60 else url)
    try:
        info = get_video_info(url)
        logger.info("Got info: title=%s duration=%ss", info.get("title", "?")[:40], info.get("duration"))
        return info
    except Exception as e:
        logger.warning("Video info failed: %s", e)
        raise HTTPException(status_code=400, detail=str(e))


def _run_create_task(
    req: CreateShortRequest,
    job_id: str,
    info: dict,
    is_batch: bool,
    res: str,
    fps_val: int,
    duration: float,
    start_sec: float,
    audio_path: Path | None = None,
    input_path: Path | None = None,
):
    """Shared task runner for create and create_with_audio."""
    ostyle = _req_overlay_style(req)

    def task():
        if is_batch:
            run_sync_batch(
                job_id,
                req.url,
                num_clips=min(req.num_clips or 1, 20),
                seconds_per_clip=min(req.seconds_per_clip or 60, settings.max_short_duration_sec),
                use_blur=req.use_blur_background,
                use_face_center=bool(req.use_face_center),
                resolution=res,
                fps=fps_val,
                use_ai_best_clips=bool(req.use_ai_best_clips),
                clip_selection_ai=req.clip_selection_ai if req.clip_selection_ai in ("openai", "local") else "openai",
                clip_timestamps=req.clip_timestamps,
                music_card_song=req.music_card_song or None,
                music_card_album=req.music_card_album or None,
                music_card_animation=req.music_card_animation or "none",
                music_card_style=req.music_card_style or "default",
                music_card_text_animation=req.music_card_text_animation or "none",
                music_card_viz_style=req.music_card_viz_style or "bars",
                music_card_viz_sync_audio=bool(req.music_card_viz_sync_audio),
                audio_path=audio_path,
                input_path=input_path,
                replace_audio_start_sec=float(req.replace_audio_start_sec or 0),
                replace_audio_end_sec=req.replace_audio_end_sec,
                loop_video_to_replace_audio=bool(req.loop_video_to_replace_audio),
                mix_original_video_audio=bool(req.mix_original_video_audio),
                original_video_audio_volume_percent=float(req.original_video_audio_volume_percent),
                overlay_text=req.overlay_text,
                overlay_style=ostyle,
            )
        else:
            run_sync_convert(
                job_id,
                req.url,
                start_sec,
                min(duration, settings.max_short_duration_sec),
                req.use_blur_background,
                use_face_center=bool(req.use_face_center),
                resolution=res,
                fps=fps_val,
                music_card_song=req.music_card_song or None,
                music_card_album=req.music_card_album or None,
                music_card_animation=req.music_card_animation or "none",
                music_card_style=req.music_card_style or "default",
                music_card_text_animation=req.music_card_text_animation or "none",
                music_card_viz_style=req.music_card_viz_style or "bars",
                music_card_viz_sync_audio=bool(req.music_card_viz_sync_audio),
                audio_path=audio_path,
                input_path=input_path,
                replace_audio_start_sec=float(req.replace_audio_start_sec or 0),
                replace_audio_end_sec=req.replace_audio_end_sec,
                loop_video_to_replace_audio=bool(req.loop_video_to_replace_audio),
                mix_original_video_audio=bool(req.mix_original_video_audio),
                original_video_audio_volume_percent=float(req.original_video_audio_volume_percent),
                overlay_text=req.overlay_text,
                overlay_style=ostyle,
            )
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, task)


@app.post("/api/create", response_model=JobResponse)
async def create_short(req: CreateShortRequest):
    """Start creating a short from a YouTube URL."""
    logger.info("Create short request: url=%s", req.url[:50] + "..." if len(req.url) > 50 else req.url)
    try:
        info = get_video_info(req.url)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Invalid URL or video: {e}")

    duration = req.duration_sec or 60
    start_sec = req.start_sec
    if req.use_ai_suggestion and (info.get("duration") or 0) > 60:
        provider = "openai" if req.clip_selection_ai != "local" else "local"
        suggested = suggest_clip_timestamps(
            info.get("title", ""),
            float(info.get("duration", 0)),
            None,
            provider=provider,
        )
        if suggested:
            start_sec, duration = suggested

    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    has_sec_per_clip = (
        req.num_clips is not None and req.num_clips >= 1
        and req.seconds_per_clip is not None and req.seconds_per_clip > 0
    )
    has_custom_timestamps = req.clip_timestamps and any(
        len(ts) >= 2 and ts[1] > ts[0] and ts[0] >= 0 for ts in req.clip_timestamps
    )
    is_batch = has_sec_per_clip or has_custom_timestamps
    jobs[job_id] = {
        "status": "queued",
        "message": "Job queued",
        "video_info": info,
        "output_file": None,
        "started_at": now,
        "progress": 0,
        "stage_index": 1,
        "logs": [f"[{now[11:19]}] Job queued"],
        "is_batch": is_batch,
    }
    logger.info("Job created: job_id=%s batch=%s", job_id[:8], is_batch)

    res = req.resolution if req.resolution in RESOLUTION_PRESETS else "1080p"
    fps_val = req.fps if req.fps in (24, 25, 30, 60) else 30
    _run_create_task(
        req,
        job_id,
        info,
        is_batch,
        res,
        fps_val,
        duration,
        start_sec,
        audio_path=None,
        input_path=None,
    )

    return JobResponse(
        job_id=job_id,
        status=jobs[job_id]["status"],
        message=jobs[job_id]["message"],
        video_info=info,
        started_at=now,
        progress=jobs[job_id].get("progress"),
        stage_index=jobs[job_id].get("stage_index"),
        logs=jobs[job_id].get("logs"),
        is_batch=is_batch,
    )


@app.post("/api/create-with-audio", response_model=JobResponse)
async def create_short_with_audio(
    url: str = Form(...),
    start_sec: float = Form(0),
    duration_sec: float | None = Form(60),
    use_blur_background: bool = Form(True),
    use_face_center: bool = Form(False),
    use_ai_suggestion: bool = Form(False),
    resolution: str = Form("1080p"),
    fps: int | None = Form(30),
    num_clips: int | None = Form(None),
    seconds_per_clip: float | None = Form(None),
    clip_timestamps: str | None = Form(None),
    use_ai_best_clips: bool = Form(False),
    clip_selection_ai: str = Form("openai"),
    music_card_song: str | None = Form(None),
    music_card_album: str | None = Form(None),
    music_card_animation: str = Form("none"),
    music_card_style: str = Form("default"),
    music_card_text_animation: str = Form("none"),
    music_card_viz_style: str = Form("bars"),
    music_card_viz_sync_audio: bool = Form(False),
    replace_audio_start_sec: float = Form(0),
    replace_audio_end_sec: float | None = Form(None),
    loop_video_to_replace_audio: bool = Form(False),
    mix_original_video_audio: bool = Form(False),
    original_video_audio_volume_percent: float = Form(20),
    overlay_text: str | None = Form(None),
    overlay_text_color: str | None = Form(None),
    overlay_text_stroke_color: str | None = Form(None),
    overlay_text_stroke_width: int = Form(-1),
    overlay_bg_color: str | None = Form(None),
    overlay_bg_opacity: float | None = Form(None),
    overlay_box_enabled: bool = Form(True),
    overlay_text_position: str = Form("bottom"),
    overlay_text_align: str = Form("center"),
    overlay_text_size_preset: str = Form("medium"),
    overlay_font_family: str = Form("sans"),
    overlay_text_shadow: bool = Form(True),
    audio: UploadFile | None = File(None),
):
    """Create a short; if audio file is provided, it replaces (or mixes with) the video audio."""
    parsed_clip_timestamps = None
    if clip_timestamps and clip_timestamps.strip():
        try:
            parsed = json.loads(clip_timestamps)
            if isinstance(parsed, list) and parsed:
                parsed_clip_timestamps = [list(ts) if isinstance(ts, (list, tuple)) else [0, 0] for ts in parsed]
        except json.JSONDecodeError:
            pass
    req = CreateShortRequest(
        url=url,
        start_sec=start_sec,
        duration_sec=duration_sec,
        use_blur_background=use_blur_background,
        use_face_center=use_face_center,
        use_ai_suggestion=use_ai_suggestion,
        resolution=resolution,
        fps=fps,
        num_clips=num_clips,
        seconds_per_clip=seconds_per_clip,
        clip_timestamps=parsed_clip_timestamps,
        use_ai_best_clips=use_ai_best_clips,
        clip_selection_ai=clip_selection_ai,
        music_card_song=music_card_song or None,
        music_card_album=music_card_album or None,
        music_card_animation=music_card_animation,
        music_card_style=music_card_style,
        music_card_text_animation=music_card_text_animation,
        music_card_viz_style=music_card_viz_style,
        music_card_viz_sync_audio=music_card_viz_sync_audio,
        replace_audio_start_sec=replace_audio_start_sec,
        replace_audio_end_sec=replace_audio_end_sec,
        loop_video_to_replace_audio=loop_video_to_replace_audio,
        mix_original_video_audio=mix_original_video_audio,
        original_video_audio_volume_percent=max(0, min(100, float(original_video_audio_volume_percent))),
        overlay_text=(overlay_text.strip() or None) if overlay_text else None,
        overlay_text_color=overlay_text_color,
        overlay_text_stroke_color=overlay_text_stroke_color,
        overlay_text_stroke_width=overlay_text_stroke_width,
        overlay_bg_color=overlay_bg_color,
        overlay_bg_opacity=overlay_bg_opacity,
        overlay_box_enabled=overlay_box_enabled,
        overlay_text_position=overlay_text_position,
        overlay_text_align=overlay_text_align,
        overlay_text_size_preset=overlay_text_size_preset,
        overlay_font_family=overlay_font_family,
        overlay_text_shadow=overlay_text_shadow,
    )
    audio_path: Path | None = None
    if audio and audio.filename:
        contents = await audio.read()
        if contents:
            ext = Path(audio.filename).suffix or ".mp3"
            audio_path = settings.upload_dir / f"{uuid.uuid4()!s}_replace_audio{ext}"
            audio_path.write_bytes(contents)
    try:
        info = get_video_info(req.url)
    except Exception as e:
        if audio_path and audio_path.exists():
            audio_path.unlink(missing_ok=True)
        raise HTTPException(status_code=400, detail=f"Invalid URL or video: {e}")
    duration = req.duration_sec or 60
    start_sec = req.start_sec
    if req.use_ai_suggestion and (info.get("duration") or 0) > 60:
        provider = "openai" if req.clip_selection_ai != "local" else "local"
        suggested = suggest_clip_timestamps(
            info.get("title", ""), float(info.get("duration", 0)), None, provider=provider
        )
        if suggested:
            start_sec, duration = suggested
    job_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    has_sec_per_clip = (
        req.num_clips is not None and req.num_clips >= 1
        and req.seconds_per_clip is not None and req.seconds_per_clip > 0
    )
    has_custom_timestamps = req.clip_timestamps and any(
        len(ts) >= 2 and ts[1] > ts[0] and ts[0] >= 0 for ts in req.clip_timestamps
    )
    is_batch = has_sec_per_clip or has_custom_timestamps
    jobs[job_id] = {
        "status": "queued",
        "message": "Job queued",
        "video_info": info,
        "output_file": None,
        "started_at": now,
        "progress": 0,
        "stage_index": 1,
        "logs": [f"[{now[11:19]}] Job queued"],
        "is_batch": is_batch,
    }
    res = req.resolution if req.resolution in RESOLUTION_PRESETS else "1080p"
    fps_val = req.fps if req.fps in (24, 25, 30, 60) else 30
    _run_create_task(
        req,
        job_id,
        info,
        is_batch,
        res,
        fps_val,
        duration,
        start_sec,
        audio_path=audio_path,
        input_path=None,
    )
    return JobResponse(
        job_id=job_id,
        status=jobs[job_id]["status"],
        message=jobs[job_id]["message"],
        video_info=info,
        started_at=now,
        progress=jobs[job_id].get("progress"),
        stage_index=jobs[job_id].get("stage_index"),
        logs=jobs[job_id].get("logs"),
        is_batch=is_batch,
    )


@app.post("/api/create-upload", response_model=JobResponse)
async def create_short_from_upload(
    video: UploadFile = File(...),
    start_sec: float = Form(0),
    duration_sec: float | None = Form(60),
    use_blur_background: bool = Form(True),
    use_face_center: bool = Form(False),
    use_ai_suggestion: bool = Form(False),
    resolution: str = Form("1080p"),
    fps: int | None = Form(30),
    num_clips: int | None = Form(None),
    seconds_per_clip: float | None = Form(None),
    clip_timestamps: str | None = Form(None),
    use_ai_best_clips: bool = Form(False),
    clip_selection_ai: str = Form("openai"),
    music_card_song: str | None = Form(None),
    music_card_album: str | None = Form(None),
    music_card_animation: str = Form("none"),
    music_card_style: str = Form("default"),
    music_card_text_animation: str = Form("none"),
    music_card_viz_style: str = Form("bars"),
    music_card_viz_sync_audio: bool = Form(False),
    replace_audio_start_sec: float = Form(0),
    replace_audio_end_sec: float | None = Form(None),
    loop_video_to_replace_audio: bool = Form(False),
    mix_original_video_audio: bool = Form(False),
    original_video_audio_volume_percent: float = Form(20),
    overlay_text: str | None = Form(None),
    overlay_text_color: str | None = Form(None),
    overlay_text_stroke_color: str | None = Form(None),
    overlay_text_stroke_width: int = Form(-1),
    overlay_bg_color: str | None = Form(None),
    overlay_bg_opacity: float | None = Form(None),
    overlay_box_enabled: bool = Form(True),
    overlay_text_position: str = Form("bottom"),
    overlay_text_align: str = Form("center"),
    overlay_text_size_preset: str = Form("medium"),
    overlay_font_family: str = Form("sans"),
    overlay_text_shadow: bool = Form(True),
    audio: UploadFile | None = File(None),
):
    """Create a short (or batch) from a locally uploaded video."""
    contents = await video.read()
    if not contents:
        raise HTTPException(status_code=400, detail="Empty video upload")
    ext = Path(video.filename or "").suffix or ".mp4"
    input_path = settings.upload_dir / f"{uuid.uuid4()!s}_upload{ext}"
    input_path.write_bytes(contents)

    audio_path: Path | None = None
    if audio and audio.filename:
        audio_bytes = await audio.read()
        if audio_bytes:
            audio_ext = Path(audio.filename).suffix or ".mp3"
            audio_path = settings.upload_dir / f"{uuid.uuid4()!s}_replace_audio{audio_ext}"
            audio_path.write_bytes(audio_bytes)

    try:
        total_duration = get_audio_duration_sec(input_path)
        info = {
            "id": None,
            "title": video.filename or "Local video",
            "duration": total_duration,
            "thumbnail": None,
        }

        parsed_clip_timestamps = None
        if clip_timestamps and clip_timestamps.strip():
            try:
                parsed = json.loads(clip_timestamps)
                if isinstance(parsed, list) and parsed:
                    parsed_clip_timestamps = [list(ts) if isinstance(ts, (list, tuple)) else [0, 0] for ts in parsed]
            except json.JSONDecodeError:
                pass
        req = CreateShortRequest(
            url="uploaded",
            start_sec=start_sec,
            duration_sec=duration_sec,
            use_blur_background=use_blur_background,
            use_face_center=use_face_center,
            use_ai_suggestion=use_ai_suggestion,
            resolution=resolution,
            fps=fps,
            num_clips=num_clips,
            seconds_per_clip=seconds_per_clip,
            clip_timestamps=parsed_clip_timestamps,
            use_ai_best_clips=use_ai_best_clips,
            clip_selection_ai=clip_selection_ai,
            music_card_song=music_card_song or None,
            music_card_album=music_card_album or None,
            music_card_animation=music_card_animation,
            music_card_style=music_card_style,
            music_card_text_animation=music_card_text_animation,
            music_card_viz_style=music_card_viz_style,
            music_card_viz_sync_audio=music_card_viz_sync_audio,
            replace_audio_start_sec=replace_audio_start_sec,
            replace_audio_end_sec=replace_audio_end_sec,
            loop_video_to_replace_audio=loop_video_to_replace_audio,
            mix_original_video_audio=mix_original_video_audio,
            original_video_audio_volume_percent=max(0, min(100, float(original_video_audio_volume_percent))),
            overlay_text=(overlay_text.strip() or None) if overlay_text else None,
            overlay_text_color=overlay_text_color,
            overlay_text_stroke_color=overlay_text_stroke_color,
            overlay_text_stroke_width=overlay_text_stroke_width,
            overlay_bg_color=overlay_bg_color,
            overlay_bg_opacity=overlay_bg_opacity,
            overlay_box_enabled=overlay_box_enabled,
            overlay_text_position=overlay_text_position,
            overlay_text_align=overlay_text_align,
            overlay_text_size_preset=overlay_text_size_preset,
            overlay_font_family=overlay_font_family,
            overlay_text_shadow=overlay_text_shadow,
        )

        duration = req.duration_sec or 60
        start = req.start_sec
        if req.use_ai_suggestion and (info.get("duration") or 0) > 60:
            provider = "openai" if req.clip_selection_ai != "local" else "local"
            suggested = suggest_clip_timestamps(
                info.get("title", ""),
                float(info.get("duration", 0) or 0),
                None,
                provider=provider,
            )
            if suggested:
                start, duration = suggested

        job_id = str(uuid.uuid4())
        now = datetime.now(timezone.utc).isoformat()
        has_sec_per_clip = (
            req.num_clips is not None and req.num_clips >= 1
            and req.seconds_per_clip is not None and req.seconds_per_clip > 0
        )
        has_custom_timestamps = req.clip_timestamps and any(
            len(ts) >= 2 and ts[1] > ts[0] and ts[0] >= 0 for ts in req.clip_timestamps
        )
        is_batch = has_sec_per_clip or has_custom_timestamps
        jobs[job_id] = {
            "status": "queued",
            "message": "Job queued",
            "video_info": info,
            "output_file": None,
            "started_at": now,
            "progress": 0,
            "stage_index": 1,
            "logs": [f"[{now[11:19]}] Job queued"],
            "is_batch": is_batch,
        }

        res = req.resolution if req.resolution in RESOLUTION_PRESETS else "1080p"
        fps_val = req.fps if req.fps in (24, 25, 30, 60) else 30
        _run_create_task(
            req,
            job_id,
            info,
            is_batch,
            res,
            fps_val,
            duration,
            start,
            audio_path=audio_path,
            input_path=input_path,
        )

        return JobResponse(
            job_id=job_id,
            status=jobs[job_id]["status"],
            message=jobs[job_id]["message"],
            video_info=info,
            started_at=now,
            progress=jobs[job_id].get("progress"),
            stage_index=jobs[job_id].get("stage_index"),
            logs=jobs[job_id].get("logs"),
            is_batch=is_batch,
        )
    except Exception:
        if input_path.exists():
            input_path.unlink(missing_ok=True)
        if audio_path and audio_path.exists():
            audio_path.unlink(missing_ok=True)
        raise


@app.get("/api/job/{job_id}", response_model=JobResponse)
async def get_job(job_id: str):
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="Job not found")
    j = jobs[job_id]
    download_url = None
    if j["status"] == "completed" and j.get("output_file"):
        download_url = f"/api/download/{job_id}"
    return JobResponse(
        job_id=job_id,
        status=j["status"],
        message=j.get("message"),
        video_info=j.get("video_info"),
        download_url=download_url,
        started_at=j.get("started_at"),
        progress=j.get("progress"),
        stage_index=j.get("stage_index"),
        logs=j.get("logs"),
        is_batch=j.get("is_batch"),
    )


@app.get("/api/download/{job_id}")
async def download_short(job_id: str):
    if job_id not in jobs or jobs[job_id]["status"] != "completed":
        raise HTTPException(status_code=404, detail="Not found or not ready")
    path = jobs[job_id].get("output_file")
    if not path or not Path(path).exists():
        raise HTTPException(status_code=404, detail="File not found")
    is_batch = jobs[job_id].get("is_batch")
    if is_batch:
        return FileResponse(
            path,
            media_type="application/zip",
            filename=f"shorts_batch_{job_id}.zip",
        )
    return FileResponse(
        path,
        media_type="video/mp4",
        filename=f"short_{job_id}.mp4",
    )
