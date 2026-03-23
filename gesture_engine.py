"""
gesture_engine.py — Hand Gesture Detection & Classification
============================================================
Detects and classifies gestures from MediaPipe hand landmarks.
Supports two-hand tracking.
"""

import math
import mediapipe as mp
from mediapipe.tasks import python
from mediapipe.tasks.python import vision

# Global landmarker instance can be initialized here or in app.py
# For simplicity with the existing structure, we'll provide a way to create it.

def create_landmarker(model_path='hand_landmarker.task'):
    base_options = python.BaseOptions(model_asset_path=model_path)
    options = vision.HandLandmarkerOptions(
        base_options=base_options,
        running_mode=vision.RunningMode.VIDEO,
        num_hands=2
    )
    return vision.HandLandmarker.create_from_options(options)

# ── Landmark Connections ───────────────────────────────────────────────────────
HAND_CONNECTIONS = [
    (0, 1), (1, 2), (2, 3), (3, 4),
    (0, 5), (5, 6), (6, 7), (7, 8),
    (5, 9), (9, 10), (10, 11), (11, 12),
    (9, 13), (13, 14), (14, 15), (15, 16),
    (13, 17), (17, 18), (18, 19), (19, 20),
    (0, 17)
]

def draw_landmarks(image, landmarks, color=(200, 200, 200)):
    """Custom landmark drawing to replace missing mp.solutions.drawing_utils"""
    import cv2
    h, w, _ = image.shape
    for start_idx, end_idx in HAND_CONNECTIONS:
        p1 = landmarks[start_idx]
        p2 = landmarks[end_idx]
        cv2.line(image, (int(p1.x * w), int(p1.y * h)), 
                 (int(p2.x * w), int(p2.y * h)), color, 2)
    for lm in landmarks:
        cv2.circle(image, (int(lm.x * w), int(lm.y * h)), 5, (255, 255, 255), -1)
        cv2.circle(image, (int(lm.x * w), int(lm.y * h)), 6, color, 1)

# ── Landmark Indices ───────────────────────────────────────────────────────────
# These remain the same for the hand landmark model
WRIST        = 0
THUMB_CMC    = 1;  THUMB_MCP   = 2;  THUMB_IP    = 3;  THUMB_TIP   = 4
INDEX_MCP    = 5;  INDEX_PIP   = 6;  INDEX_DIP   = 7;  INDEX_TIP   = 8
MIDDLE_MCP   = 9;  MIDDLE_PIP  = 10; MIDDLE_DIP  = 11; MIDDLE_TIP  = 12
RING_MCP     = 13; RING_PIP    = 14; RING_DIP    = 15; RING_TIP    = 16
PINKY_MCP    = 17; PINKY_PIP   = 18; PINKY_DIP   = 19; PINKY_TIP   = 20

PINCH_DRAW_THRESHOLD  = 0.055
PINCH_TYPE_THRESHOLD  = 0.060
PINCH_OK_THRESHOLD    = 0.055


def dist(p1, p2):
    return math.hypot(p1.x - p2.x, p1.y - p2.y)


def finger_up(lm, tip, pip):
    """Finger is extended if tip is above PIP joint (lower y = higher on screen)."""
    return lm[tip].y < lm[pip].y


def get_fingers(lm, handedness="Right"):
    """Returns dict of which fingers are extended."""
    # Thumb: use x-axis, flip for left hand
    if handedness == "Right":
        thumb = lm[THUMB_TIP].x < lm[THUMB_IP].x
    else:
        thumb = lm[THUMB_TIP].x > lm[THUMB_IP].x

    return {
        "thumb":  thumb,
        "index":  finger_up(lm, INDEX_TIP,  INDEX_PIP),
        "middle": finger_up(lm, MIDDLE_TIP, MIDDLE_PIP),
        "ring":   finger_up(lm, RING_TIP,   RING_PIP),
        "pinky":  finger_up(lm, PINKY_TIP,  PINKY_PIP),
    }


def classify(lm, handedness="Right"):
    """
    Classify gesture from landmarks.
    Returns: gesture string
    """
    f = get_fingers(lm, handedness)

    d_ti  = dist(lm[THUMB_TIP], lm[INDEX_TIP])   # thumb-index
    d_tm  = dist(lm[THUMB_TIP], lm[MIDDLE_TIP])  # thumb-middle
    d_tr  = dist(lm[THUMB_TIP], lm[RING_TIP])    # thumb-ring (OK gesture)

    pinch_draw = d_ti < PINCH_DRAW_THRESHOLD and f["middle"]
    pinch_type = d_ti < PINCH_TYPE_THRESHOLD and d_tm < PINCH_TYPE_THRESHOLD
    pinch_ok   = d_ti < PINCH_OK_THRESHOLD   and d_tr < PINCH_OK_THRESHOLD

    # Priority order matters
    if all([f["index"], f["middle"], f["ring"], f["pinky"]]):
        return "OPEN_PALM"

    if not any([f["index"], f["middle"], f["ring"], f["pinky"]]):
        return "FIST"

    if pinch_type:
        return "PINCH_TYPE"

    if pinch_draw:
        return "PINCH_DRAW"

    if pinch_ok:
        return "OK"

    if f["index"] and f["middle"] and not f["ring"] and not f["pinky"]:
        return "PEACE"

    if f["index"] and not f["middle"] and not f["ring"] and not f["pinky"]:
        return "INDEX_POINTER"

    return "UNKNOWN"


def tip_position(lm, tip_id, w, h):
    """Returns pixel position of a landmark."""
    return int(lm[tip_id].x * w), int(lm[tip_id].y * h)


def hand_span(lm):
    """Distance between wrist and middle finger tip — used for scale."""
    return dist(lm[WRIST], lm[MIDDLE_TIP])


def two_hand_spread(hands_landmarks):
    """
    Returns True if two hands are far apart (clear canvas gesture).
    hands_landmarks: list of landmark lists (from Tasks API result)
    """
    if len(hands_landmarks) < 2:
        return False
    w0 = hands_landmarks[0][WRIST]
    w1 = hands_landmarks[1][WRIST]
    return dist(w0, w1) > 0.45


# ── Gesture Info Registry ─────────────────────────────────────────────────────
GESTURE_META = {
    "INDEX_POINTER": {"label": "Pointer",      "icon": "☝",  "color": (255, 230,  50), "desc": "Move cursor"},
    "PINCH_DRAW":    {"label": "Draw",          "icon": "🤏", "color": ( 50, 220, 120), "desc": "Draw / write"},
    "PINCH_TYPE":    {"label": "Type",          "icon": "✌",  "color": (255, 140,  50), "desc": "Virtual keyboard"},
    "OPEN_PALM":     {"label": "Erase",         "icon": "🖐",  "color": ( 80, 150, 255), "desc": "Erase area"},
    "FIST":          {"label": "Lift Pen",      "icon": "✊",  "color": (180,  60, 255), "desc": "Stop drawing"},
    "OK":            {"label": "Confirm / OK",  "icon": "👌", "color": ( 50, 255, 200), "desc": "Select / confirm"},
    "PEACE":         {"label": "Scroll",        "icon": "✌",  "color": (200, 200,  50), "desc": "Scroll mode"},
    "UNKNOWN":       {"label": "Unknown",       "icon": "?",  "color": ( 90,  90,  90), "desc": ""},
}
