"""
Behaviour Detection Module — MediaPipe Tasks API (0.10.x)
==========================================================
Uses FaceLandmarker Tasks API with auto model download.
Computes:
  - Eye Aspect Ratio (EAR) → drowsiness
  - PERCLOS (% eye closure over time window)
  - Head roll angle → instability
  - Blink rate → alertness proxy

Outputs BehaviourScore (0–100) and flag string.
"""

import time
import math
import os
import urllib.request
import numpy as np
import cv2

try:
    import mediapipe as mp
    from mediapipe.tasks import python as mp_python
    from mediapipe.tasks.python import vision as mp_vision
    from mediapipe.tasks.python.core.base_options import BaseOptions
    _MP_AVAILABLE = True
except ImportError:
    _MP_AVAILABLE = False
    print("[Behaviour] MediaPipe not installed — running in DEMO mode.")

# ------------------------------------------------------------------ #
#  Model path (auto-downloaded if missing)
# ------------------------------------------------------------------ #
_MODEL_DIR  = os.path.join(os.path.dirname(__file__), "..", "models")
_MODEL_PATH = os.path.join(_MODEL_DIR, "face_landmarker.task")
_MODEL_URL  = (
    "https://storage.googleapis.com/mediapipe-models/"
    "face_landmarker/face_landmarker/float16/1/face_landmarker.task"
)


def _ensure_model():
    """Download the face landmarker model if not already present."""
    os.makedirs(_MODEL_DIR, exist_ok=True)
    if not os.path.exists(_MODEL_PATH):
        print(f"[Behaviour] Downloading face_landmarker model (~8 MB)…")
        try:
            urllib.request.urlretrieve(_MODEL_URL, _MODEL_PATH)
            print(f"[Behaviour] Model saved → {_MODEL_PATH}")
        except Exception as e:
            print(f"[Behaviour] Download failed: {e}")
            return False
    return True


# ------------------------------------------------------------------ #
#  FaceLandmarker landmark indices (same as FaceMesh)
# ------------------------------------------------------------------ #
LEFT_EYE_IDX  = [362, 385, 387, 263, 373, 380]
RIGHT_EYE_IDX = [33,  160, 158, 133, 153, 144]
FACE_LEFT_EAR  = 234
FACE_RIGHT_EAR = 454
NOSE_TIP       = 1

# Thresholds
EAR_THRESHOLD      = 0.22
BLINK_MIN_FRAMES   = 2
DROWSY_FRAMES      = 25
PERCLOS_WINDOW_SEC = 60
TILT_MAX_DEGREES   = 25


def _euclidean(p1, p2) -> float:
    return math.sqrt((p1[0] - p2[0]) ** 2 + (p1[1] - p2[1]) ** 2)


def _eye_aspect_ratio(landmarks, eye_idx, w, h) -> float:
    pts = [(landmarks[i].x * w, landmarks[i].y * h) for i in eye_idx]
    A = _euclidean(pts[1], pts[5])
    B = _euclidean(pts[2], pts[4])
    C = _euclidean(pts[0], pts[3])
    return (A + B) / (2.0 * C + 1e-6)


def _head_roll_angle(landmarks, w, h) -> float:
    l = landmarks[FACE_LEFT_EAR]
    r = landmarks[FACE_RIGHT_EAR]
    dx = (r.x - l.x) * w
    dy = (r.y - l.y) * h
    return math.degrees(math.atan2(dy, dx))


# ------------------------------------------------------------------ #
class BehaviourResult:
    def __init__(self):
        self.score: int = 100
        self.flag: str = "NORMAL"
        self.ear: float = 0.0
        self.blink_rate: float = 0.0
        self.perclos: float = 0.0
        self.tilt_angle: float = 0.0
        self.consecutive_closed: int = 0
        self.face_detected: bool = False


# ------------------------------------------------------------------ #
class BehaviourDetector:
    def __init__(self):
        self._mp_ready = False
        self._landmarker = None

        # State
        self._closed_frames: int = 0
        self._blink_count: int = 0
        self._blink_session_start = time.time()
        self._perclos_history: list[tuple[float, int]] = []
        self._in_blink = False

        if _MP_AVAILABLE:
            self._init_mediapipe()

    # ------------------------------------------------------------------ #
    def _init_mediapipe(self):
        if not _ensure_model():
            print("[Behaviour] Model unavailable — using DEMO mode.")
            return
        try:
            options = mp_vision.FaceLandmarkerOptions(
                base_options=BaseOptions(model_asset_path=_MODEL_PATH),
                output_face_blendshapes=False,
                output_facial_transformation_matrixes=False,
                num_faces=1,
                min_face_detection_confidence=0.5,
                min_face_presence_confidence=0.5,
                min_tracking_confidence=0.5,
            )
            self._landmarker = mp_vision.FaceLandmarker.create_from_options(options)
            self._mp_ready = True
            print("[Behaviour] FaceLandmarker ready ✓")
        except Exception as e:
            print(f"[Behaviour] Init failed: {e}")
            self._mp_ready = False

    # ------------------------------------------------------------------ #
    def _update_perclos(self, closed: bool, now: float) -> float:
        self._perclos_history.append((now, 1 if closed else 0))
        cutoff = now - PERCLOS_WINDOW_SEC
        self._perclos_history = [
            (t, v) for t, v in self._perclos_history if t >= cutoff
        ]
        if not self._perclos_history:
            return 0.0
        return sum(v for _, v in self._perclos_history) / len(self._perclos_history)

    def _update_blink(self, eye_closed: bool):
        if eye_closed:
            self._closed_frames += 1
            self._in_blink = True
        else:
            if self._in_blink and self._closed_frames >= BLINK_MIN_FRAMES:
                self._blink_count += 1
            self._closed_frames = 0
            self._in_blink = False

    def _blink_rate(self) -> float:
        elapsed = time.time() - self._blink_session_start
        if elapsed < 5:
            return 0.0
        return self._blink_count / elapsed * 60.0

    # ------------------------------------------------------------------ #
    def process_frame(self, frame: np.ndarray) -> tuple["BehaviourResult", np.ndarray]:
        result = BehaviourResult()
        annotated = frame.copy()

        # ── DEMO mode fallback ──────────────────────────────────────────
        if not self._mp_ready:
            result.score = int(np.clip(85 + np.random.normal(0, 4), 60, 100))
            result.flag = "NORMAL"
            result.face_detected = True
            cv2.putText(annotated, "DEMO MODE — MediaPipe model loading/unavailable",
                        (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (0, 165, 255), 2)
            return result, annotated

        # ── Real detection ──────────────────────────────────────────────
        h, w = frame.shape[:2]
        rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)

        detection = self._landmarker.detect(mp_image)

        if not detection.face_landmarks:
            result.score = 30
            result.flag = "NO_FACE"
            result.face_detected = False
            cv2.putText(annotated, "NO FACE DETECTED", (w // 6, h // 2),
                        cv2.FONT_HERSHEY_SIMPLEX, 1.1, (0, 0, 255), 3)
            return result, annotated

        lm = detection.face_landmarks[0]     # list of NormalizedLandmark
        result.face_detected = True
        now = time.time()

        # EAR
        left_ear  = _eye_aspect_ratio(lm, LEFT_EYE_IDX,  w, h)
        right_ear = _eye_aspect_ratio(lm, RIGHT_EYE_IDX, w, h)
        avg_ear   = (left_ear + right_ear) / 2.0
        result.ear = avg_ear
        eye_closed = avg_ear < EAR_THRESHOLD

        # Blinks & PERCLOS
        self._update_blink(eye_closed)
        result.consecutive_closed = self._closed_frames
        result.perclos = self._update_perclos(eye_closed, now)
        result.blink_rate = self._blink_rate()

        # Head tilt
        roll = _head_roll_angle(lm, w, h)
        result.tilt_angle = roll

        # Score
        if self._closed_frames >= DROWSY_FRAMES:
            ear_penalty = 55
        elif self._closed_frames >= DROWSY_FRAMES // 2:
            ear_penalty = 30
        elif eye_closed:
            ear_penalty = 15
        else:
            ear_penalty = 0

        perclos_penalty = min(result.perclos * 60, 30)
        tilt_penalty    = min((abs(roll) / TILT_MAX_DEGREES) * 20, 20)

        blink_penalty = 0
        br = result.blink_rate
        if time.time() - self._blink_session_start > 30:
            if br <= 5:
                blink_penalty = 10
            elif br < 8:
                blink_penalty = 5

        result.score = int(max(0, 100 - ear_penalty - perclos_penalty
                               - tilt_penalty - blink_penalty))

        result.flag = ("NORMAL"  if result.score >= 70 else
                       "WARNING" if result.score >= 50 else "DROWSY")

        # Annotate
        self._annotate(annotated, lm, result, w, h)
        return result, annotated

    # ------------------------------------------------------------------ #
    def _annotate(self, frame, landmarks, result: BehaviourResult, w, h):
        """Draw landmark dots + metric overlay."""
        # Draw key eye landmarks as small circles
        col = ((0, 230, 118) if result.score >= 70 else
               (0, 210, 255) if result.score >= 50 else
               (60, 60, 255))

        for idx in LEFT_EYE_IDX + RIGHT_EYE_IDX:
            lm = landmarks[idx]
            cx, cy = int(lm.x * w), int(lm.y * h)
            cv2.circle(frame, (cx, cy), 2, col, -1)

        # Draw ear landmarks
        for idx in [FACE_LEFT_EAR, FACE_RIGHT_EAR, NOSE_TIP]:
            lm = landmarks[idx]
            cv2.circle(frame, (int(lm.x * w), int(lm.y * h)), 3, (100, 100, 255), -1)

        # Metric text (top-left)
        lines = [
            f"Score   : {result.score}",
            f"EAR     : {result.ear:.3f}",
            f"Tilt    : {result.tilt_angle:+.1f} deg",
            f"Blinks  : {result.blink_rate:.1f}/min",
            f"PERCLOS : {result.perclos*100:.1f}%",
            f"Status  : {result.flag}",
        ]
        y0 = 28
        for i, txt in enumerate(lines):
            cv2.putText(frame, txt, (10, y0 + i * 24),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, col, 2, cv2.LINE_AA)

    # ------------------------------------------------------------------ #
    def close(self):
        if self._landmarker:
            try:
                self._landmarker.close()
            except Exception:
                pass
