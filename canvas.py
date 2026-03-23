"""
canvas.py — Drawing Canvas
===========================
Manages the whiteboard canvas: drawing, erasing, undo/redo, colors, brush.
"""

import cv2
import numpy as np
from collections import deque
from datetime import datetime


# ── Palette ───────────────────────────────────────────────────────────────────
COLORS = {
    "white":   (255, 255, 255),
    "red":     (  0,  60, 255),
    "green":   ( 50, 220,  80),
    "blue":    (255, 100,  50),
    "yellow":  (  0, 230, 255),
    "cyan":    (255, 220,   0),
    "magenta": (220,   0, 220),
    "orange":  (  0, 165, 255),
}

COLOR_LIST  = list(COLORS.values())
COLOR_NAMES = list(COLORS.keys())

BRUSH_SIZES = [2, 4, 8, 14, 22, 36]
ERASER_SIZE = 60


class Canvas:
    def __init__(self, width, height):
        self.w = width
        self.h = height
        self.reset()
        self.color_idx  = 0
        self.brush_idx  = 2          # default: 8px
        self.eraser_on  = False
        self.prev_point = None
        self._history   = deque(maxlen=40)  # undo stack

    # ── Canvas State ──────────────────────────────────────────────────────────

    def reset(self):
        """Blank black canvas."""
        self._canvas = np.zeros((self.h, self.w, 3), dtype=np.uint8)
        self.prev_point = None

    def clear(self):
        """Save state then clear."""
        self._push_history()
        self.reset()

    # ── History ───────────────────────────────────────────────────────────────

    def _push_history(self):
        self._history.append(self._canvas.copy())

    def undo(self):
        if self._history:
            self._canvas = self._history.pop()
            self.prev_point = None

    # ── Drawing ───────────────────────────────────────────────────────────────

    @property
    def color(self):
        return COLOR_LIST[self.color_idx % len(COLOR_LIST)]

    @property
    def brush_size(self):
        return BRUSH_SIZES[self.brush_idx % len(BRUSH_SIZES)]

    def draw(self, pt):
        """Draw a stroke from prev_point to pt."""
        if self.prev_point is None:
            self.prev_point = pt
            self._push_history()
            return

        if self.eraser_on:
            cv2.circle(self._canvas, pt, ERASER_SIZE, (0, 0, 0), cv2.FILLED)
        else:
            cv2.line(self._canvas, self.prev_point, pt,
                     self.color, self.brush_size, cv2.LINE_AA)
            cv2.circle(self._canvas, pt, self.brush_size // 2,
                       self.color, cv2.FILLED)

        self.prev_point = pt

    def lift(self):
        """Stop current stroke."""
        self.prev_point = None

    def erase_at(self, pt):
        """Eraser circle at point."""
        self._push_history()
        cv2.circle(self._canvas, pt, ERASER_SIZE, (0, 0, 0), cv2.FILLED)

    def draw_dot(self, pt):
        """Single dot (tap)."""
        self._push_history()
        cv2.circle(self._canvas, pt, max(self.brush_size, 3),
                   self.color, cv2.FILLED)

    # ── Text ──────────────────────────────────────────────────────────────────

    def put_text(self, text, position, scale=1.2, thickness=2):
        """Write text string onto canvas at pixel position."""
        self._push_history()
        cv2.putText(self._canvas, text, position,
                    cv2.FONT_HERSHEY_SIMPLEX, scale,
                    self.color, thickness, cv2.LINE_AA)

    # ── Color / Brush ─────────────────────────────────────────────────────────

    def next_color(self):
        self.color_idx = (self.color_idx + 1) % len(COLOR_LIST)

    def prev_color(self):
        self.color_idx = (self.color_idx - 1) % len(COLOR_LIST)

    def set_color_idx(self, idx):
        self.color_idx = idx % len(COLOR_LIST)

    def brush_up(self):
        self.brush_idx = min(self.brush_idx + 1, len(BRUSH_SIZES) - 1)

    def brush_down(self):
        self.brush_idx = max(self.brush_idx - 1, 0)

    # ── Composite ─────────────────────────────────────────────────────────────

    def composite(self, camera_frame, alpha=0.35):
        """
        Overlay canvas on camera frame.
        Canvas black pixels = transparent; colored pixels = opaque.
        """
        out = camera_frame.copy()
        mask = cv2.cvtColor(self._canvas, cv2.COLOR_BGR2GRAY)
        _, mask = cv2.threshold(mask, 10, 255, cv2.THRESH_BINARY)
        mask_inv = cv2.bitwise_not(mask)

        # Dim camera where canvas has no drawing
        cam_bg = cv2.addWeighted(camera_frame, 1 - alpha * 0.3,
                                 np.zeros_like(camera_frame), alpha * 0.3, 0)

        # Apply canvas on top
        bg = cv2.bitwise_and(cam_bg, cam_bg, mask=mask_inv)
        fg = cv2.bitwise_and(self._canvas, self._canvas, mask=mask)
        out = cv2.add(bg, fg)
        return out

    # ── Save ─────────────────────────────────────────────────────────────────

    def save(self, path=None):
        if path is None:
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = f"whiteboard_{ts}.png"
        cv2.imwrite(path, self._canvas)
        return path

    # ── Raw ──────────────────────────────────────────────────────────────────

    @property
    def image(self):
        return self._canvas
