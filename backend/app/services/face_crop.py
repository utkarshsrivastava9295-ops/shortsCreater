"""AI face detection for centering face area in shorts video."""

import logging
from pathlib import Path

try:
    import cv2
    import mediapipe as mp
    _HAS_FACE_DEPS = True
except ImportError:
    _HAS_FACE_DEPS = False

logger = logging.getLogger(__name__)


def detect_face_crop_x(
    video_path: Path,
    start_sec: float,
    duration_sec: float,
    out_width: int,
    out_height: int,
    sample_interval: float = 0.5,
) -> float | None:
    """
    Sample frames from video, detect face(s), return crop x-offset so face is centered.
    Returns None if no face detected (caller should use center crop).
    Crop x is for FFmpeg: crop=W:H:x:y where x positions the window.
    After scale to height, video has width scaled_w. We need crop_x so face_center_x
    ends up at out_width/2 in output: crop_x = face_center_x_scaled - out_width/2.
    """
    if not _HAS_FACE_DEPS:
        logger.warning("opencv-python-headless and mediapipe required for face center")
        return None

    try:
        cap = cv2.VideoCapture(str(video_path))
        if not cap.isOpened():
            return None
        fps = cap.get(cv2.CAP_PROP_FPS) or 25.0
        frame_w = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
        frame_h = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
        if frame_w <= 0 or frame_h <= 0:
            cap.release()
            return None

        # Scaled video dimensions (FFmpeg: scale=-1:height)
        scaled_w = int(frame_w * out_height / frame_h)

        # Sample frames
        centers: list[float] = []
        t = start_sec
        end_t = start_sec + duration_sec

        with mp.solutions.face_detection.FaceDetection(
            model_selection=1,  # full-range for YouTube videos
            min_detection_confidence=0.5,
        ) as face_detection:
            while t < end_t:
                cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
                ret, frame = cap.read()
                if not ret:
                    break
                rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
                results = face_detection.process(rgb)
                if results.detections:
                    det = results.detections[0]
                    bbox = det.location_data.relative_bounding_box
                    cx = bbox.xmin + bbox.width / 2
                    # Convert to pixel coords in scaled space
                    cx_scaled = cx * scaled_w
                    crop_x = cx_scaled - out_width / 2
                    centers.append(crop_x)
                t += sample_interval

        cap.release()
        if not centers:
            return None
        avg_crop_x = sum(centers) / len(centers)
        return max(0.0, min(float(scaled_w - out_width), avg_crop_x))
    except Exception as e:
        logger.warning("Face detection failed: %s", e)
        return None
