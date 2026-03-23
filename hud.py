"""
hud.py — Heads-Up Display & Toolbar
=====================================
Draws the toolbar, color palette, status bar, brush preview,
gesture label, and all UI overlays on the frame.
"""

import cv2
import numpy as np
import time
from canvas import COLOR_LIST, COLOR_NAMES, BRUSH_SIZES, ERASER_SIZE
from gesture_engine import GESTURE_META


# ── Colors ────────────────────────────────────────────────────────────────────
UI_BG       = (15, 15, 22)
UI_BORDER   = (70, 70, 110)
UI_TEXT     = (210, 210, 230)
UI_DIM      = (90, 90, 110)
ACCENT      = (80, 200, 255)
TOOLBAR_H   = 70
STATUS_H    = 36


class HUD:
    def __init__(self, w, h):
        self.w = w
        self.h = h
        self._msg       = ""
        self._msg_until = 0
        self._fps_buf   = []
        self._last_t    = time.time()
        self._kb_btn_rect = (0, 0, 0, 0)

    # ── FPS ───────────────────────────────────────────────────────────────────

    def tick(self):
        now = time.time()
        dt  = now - self._last_t
        self._last_t = now
        self._fps_buf.append(1.0 / max(dt, 0.001))
        if len(self._fps_buf) > 30:
            self._fps_buf.pop(0)

    @property
    def fps(self):
        return int(sum(self._fps_buf) / max(len(self._fps_buf), 1))

    # ── Flash Message ─────────────────────────────────────────────────────────

    def flash(self, msg, duration=2.0):
        self._msg       = msg
        self._msg_until = time.time() + duration

    # ── Main Draw ─────────────────────────────────────────────────────────────

    def draw(self, frame, canvas, gesture_info, mode, kb_visible):
        """
        Draw all HUD elements onto frame (in-place).
        gesture_info: dict per hand {"gesture":..., "handedness":...}
        mode: current app mode string
        """
        self.tick()
        self._draw_toolbar(frame, canvas, mode, kb_visible)
        self._draw_status(frame, gesture_info, mode)
        self._draw_brush_cursor(frame, canvas)
        self._draw_flash(frame)
        self._draw_help(frame)
        return frame

    # ── Toolbar (top) ─────────────────────────────────────────────────────────

    def _draw_toolbar(self, frame, canvas, mode, kb_visible):
        # Background
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, 0), (self.w, TOOLBAR_H), UI_BG, cv2.FILLED)
        cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
        cv2.line(frame, (0, TOOLBAR_H), (self.w, TOOLBAR_H), UI_BORDER, 1)

        # App title
        cv2.putText(frame, "✏  Gesture Whiteboard", (14, 26),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, ACCENT, 2, cv2.LINE_AA)
        cv2.putText(frame, "by hand & gesture", (16, 48),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, UI_DIM, 1)

        # Color palette
        cx = 240
        for i, (col, name) in enumerate(zip(COLOR_LIST, COLOR_NAMES)):
            x1, y1, x2, y2 = cx + i * 44, 10, cx + i * 44 + 36, 46
            selected = (i == canvas.color_idx)

            cv2.rectangle(frame, (x1, y1), (x2, y2), col, cv2.FILLED)
            if selected:
                cv2.rectangle(frame, (x1 - 2, y1 - 2), (x2 + 2, y2 + 2), (255, 255, 255), 2)
            else:
                cv2.rectangle(frame, (x1, y1), (x2, y2), UI_BORDER, 1)

            # Color name tiny
            cv2.putText(frame, name[:3], (x1 + 2, y2 + 12),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.28, UI_DIM, 1)

        # Brush size display
        bx = cx + len(COLOR_LIST) * 44 + 20
        cv2.putText(frame, "Brush", (bx, 22),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.42, UI_DIM, 1)
        bs = canvas.brush_size
        center = (bx + 30, 38)
        col = canvas.color if not canvas.eraser_on else (80, 80, 80)
        cv2.circle(frame, center, min(bs, 18), col, cv2.FILLED)
        cv2.putText(frame, f"{bs}px", (bx + 52, 42),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.4, UI_TEXT, 1)

        # Mode badge
        mx = self.w - 200
        mode_colors = {
            "DRAW":    (50, 220, 120),
            "ERASE":   (80, 150, 255),
            "POINTER": (255, 230,  50),
            "TYPE":    (255, 140,  50),
            "IDLE":    (90,  90, 110),
        }
        mc = mode_colors.get(mode, UI_DIM)
        cv2.rectangle(frame, (mx, 14), (mx + 120, 50), mc, cv2.FILLED)
        cv2.putText(frame, mode, (mx + 10, 38),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.65, (10, 10, 10), 2)

        # KB indicator & Toggle Button Area
        kx = self.w - 110
        self._kb_btn_rect = (kx, 14, kx + 80, 50)
        btn_bg = (60, 180, 255) if kb_visible else (40, 40, 60)
        cv2.rectangle(frame, (kx, 14), (kx + 80, 50), btn_bg, cv2.FILLED)
        cv2.rectangle(frame, (kx, 14), (kx + 80, 50), UI_BORDER, 1)
        cv2.putText(frame, "KB", (kx + 25, 38),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (255, 255, 255), 2)

        # FPS
        cv2.putText(frame, f"FPS {self.fps}", (self.w - 54, 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.32, UI_DIM, 1)

    # ── Status Bar (bottom) ───────────────────────────────────────────────────

    def _draw_status(self, frame, gesture_info, mode):
        y0 = self.h - STATUS_H
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, y0), (self.w, self.h), UI_BG, cv2.FILLED)
        cv2.addWeighted(overlay, 0.80, frame, 0.20, 0, frame)
        cv2.line(frame, (0, y0), (self.w, y0), UI_BORDER, 1)

        # Per-hand gesture label
        for i, hand in enumerate(gesture_info):
            g    = hand.get("gesture", "UNKNOWN")
            meta = GESTURE_META.get(g, GESTURE_META["UNKNOWN"])
            side = hand.get("handedness", "")
            col  = meta["color"]

            label = f"{meta['icon']}  {side}: {meta['label']}"
            cv2.putText(frame, label,
                        (14 + i * 320, self.h - 10),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.52, col, 1, cv2.LINE_AA)

        # Right side hints
        hints = "S=Save  Z=Undo  C=Clear  Q=Quit"
        tw = cv2.getTextSize(hints, cv2.FONT_HERSHEY_SIMPLEX, 0.38, 1)[0][0]
        cv2.putText(frame, hints, (self.w - tw - 10, self.h - 10),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.38, UI_DIM, 1)

    # ── Brush Cursor ──────────────────────────────────────────────────────────

    def _draw_brush_cursor(self, frame, canvas):
        """Draw a soft cursor ring — actual position drawn by app.py."""
        pass   # cursor drawn in app with actual hand position

    # ── Flash Message ─────────────────────────────────────────────────────────

    def _draw_flash(self, frame):
        if time.time() < self._msg_until and self._msg:
            # Centered toast
            scale  = 0.8
            tw, th = cv2.getTextSize(self._msg, cv2.FONT_HERSHEY_SIMPLEX, scale, 2)[0]
            x = (self.w - tw) // 2
            y = self.h // 2

            overlay = frame.copy()
            cv2.rectangle(overlay, (x - 20, y - th - 14),
                          (x + tw + 20, y + 14), (20, 20, 30), cv2.FILLED)
            cv2.addWeighted(overlay, 0.85, frame, 0.15, 0, frame)
            cv2.rectangle(frame, (x - 20, y - th - 14),
                          (x + tw + 20, y + 14), ACCENT, 2)
            cv2.putText(frame, self._msg, (x, y),
                        cv2.FONT_HERSHEY_SIMPLEX, scale, (255, 255, 255), 2, cv2.LINE_AA)

    # ── Help Panel ────────────────────────────────────────────────────────────

    def _draw_help(self, frame):
        """Small gesture legend on the right side."""
        legends = [
            ("☝ Index",   "Pointer",  (255, 230,  50)),
            ("🤏 Pinch",  "Draw",     ( 50, 220, 120)),
            ("✌ 3-Pinch", "Type",     (255, 140,  50)),
            ("🖐 Palm",   "Erase",    ( 80, 150, 255)),
            ("✊ Fist",   "Lift pen", (180,  60, 255)),
        ]
        x0 = self.w - 175
        for i, (icon, label, col) in enumerate(legends):
            y = TOOLBAR_H + 16 + i * 22
            cv2.putText(frame, f"{icon} {label}", (x0, y),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.38, col, 1, cv2.LINE_AA)

    # ── Eraser Circle ─────────────────────────────────────────────────────────

    def draw_eraser_circle(self, frame, pt):
        cv2.circle(frame, pt, ERASER_SIZE, (80, 150, 255), 2)
        cv2.circle(frame, pt, 4, (80, 150, 255), cv2.FILLED)

    def draw_draw_cursor(self, frame, pt, color, size):
        cv2.circle(frame, pt, max(size // 2, 3), color, 2)
        cv2.circle(frame, pt, 3, color, cv2.FILLED)

    def draw_pointer_cursor(self, frame, pt):
        cv2.drawMarker(frame, pt, ACCENT, cv2.MARKER_CROSS, 20, 2)
        cv2.circle(frame, pt, 8, ACCENT, 1)

    # ── Input Helpers ─────────────────────────────────────────────────────────

    def is_kb_btn_clicked(self, pt):
        """Check if a pinch point is over the KB toggle button."""
        if not hasattr(self, '_kb_btn_rect'): return False
        x1, y1, x2, y2 = self._kb_btn_rect
        return x1 <= pt[0] <= x2 and y1 <= pt[1] <= y2
