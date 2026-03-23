"""
keyboard.py — Virtual Gesture Keyboard
=======================================
Renders a virtual QWERTY keyboard on screen.
Keys are triggered by pinch gesture over them.
"""

import cv2
import numpy as np
import time


# ── Layout ────────────────────────────────────────────────────────────────────
ROWS = [
    ["Q","W","E","R","T","Y","U","I","O","P","⌫"],
    ["A","S","D","F","G","H","J","K","L","↵"],
    ["Z","X","C","V","B","N","M",","  ,".",  "!","?"],
    ["SPACE", "CAPS", "CLR"],
]

KEY_W   = 72   # key width
KEY_H   = 68   # key height
GAP     = 8    # gap between keys
PADDING = 20   # outer padding
DWELL   = 0.55  # seconds to hold pinch over key to trigger


class VirtualKeyboard:
    def __init__(self, canvas_w, canvas_h):
        self.cw = canvas_w
        self.ch = canvas_h
        self.visible    = False
        self.caps       = False
        self.typed_text = ""
        self._keys      = []        # list of (label, rect)
        self._hover     = None
        self._dwell_start = {}      # key → timestamp
        self._last_triggered = None
        self._is_pinching_prev = False
        self._hover_scales = {}     # key → current_scale (1.0 to 1.2)
        self._dragging = False
        self._drag_offset = (0, 0)
        
        # Initial position (bottom center)
        board_h = len(ROWS) * (KEY_H + GAP) + PADDING * 2
        board_w = 11 * (KEY_W + GAP) + PADDING * 2
        self.pos = ((self.cw - board_w) // 2, self.ch - board_h - 40)
        
        self._build_layout()

    # ── Layout Builder ────────────────────────────────────────────────────────

    def _build_layout(self):
        ox, oy = self.pos
        for r, row in enumerate(ROWS):
            # Center each row relative to board width
            row_w = sum(self._key_width(k) + GAP for k in row) - GAP
            # Calculate row offset to center it in the panel
            board_w = 11 * (KEY_W + GAP) + PADDING * 2
            row_ox = (board_w - row_w) // 2

            y1 = oy + PADDING + r * (KEY_H + GAP)
            y2 = y1 + KEY_H
            cx = ox + row_ox

            for key in row:
                kw = self._key_width(key)
                x1, x2 = cx, cx + kw
                self._keys.append((key, (x1, y1, x2, y2)))
                cx += kw + GAP

    def _key_width(self, key):
        if key == "SPACE": return KEY_W * 4 + GAP * 3
        if key in ("CAPS", "CLR", "↵"): return KEY_W * 2
        return KEY_W

    # ── Show / Hide ───────────────────────────────────────────────────────────

    def show(self):
        self.visible = True

    def hide(self):
        self.visible = False
        self._dwell_start.clear()
        self._last_triggered = None

    def toggle(self):
        self.visible = not self.visible

    # ── Input ─────────────────────────────────────────────────────────────────

    def update(self, pinch_pt, is_pinching=False):
        """
        Call every frame with the pinch point (or None) and pinching state.
        Returns triggered key label or None.
        """
        if not self.visible:
            self._is_pinching_prev = False
            return None

        now = time.time()
        triggered = None
        self._hover = None

        # Update hover scales (smoothing animation)
        for key, _ in self._keys:
            target = 1.15 if key == self._hover else 1.0
            current = self._hover_scales.get(key, 1.0)
            self._hover_scales[key] = current + (target - current) * 0.3

        if pinch_pt is None:
            self._is_pinching_prev = is_pinching
            self._dragging = False
            return None

        px, py = pinch_pt
        
        # Check keys first
        over_key = False
        for key, (x1, y1, x2, y2) in self._keys:
            if x1 <= px <= x2 and y1 <= py <= y2:
                self._hover = key
                self._hover_scales[key] = 1.15
                if is_pinching and not self._is_pinching_prev:
                    triggered = key
                over_key = True
                self._dragging = False
                break
        
        # If not over key, check for dragging the panel
        if not over_key and self.visible:
            panel_rect = self._get_panel_rect()
            if (panel_rect[0] <= px <= panel_rect[2] and 
                panel_rect[1] <= py <= panel_rect[3]):
                if is_pinching:
                    if not self._is_pinching_prev:
                        self._dragging = True
                        self._drag_offset = (px - self.pos[0], py - self.pos[1])
                    if self._dragging:
                        self.pos = (px - self._drag_offset[0], py - self._drag_offset[1])
                        self._build_layout() # re-calc key rects
                else:
                    self._dragging = False
        else:
            self._dragging = False

        self._is_pinching_prev = is_pinching

        if triggered:
            self._process_key(triggered)

        return triggered

    def _process_key(self, key):
        if not isinstance(self.typed_text, str):
            self.typed_text = str(self.typed_text)
            
        if key == "⌫":
            self.typed_text = self.typed_text[:-1]
        elif key == "CLR":
            self.typed_text = ""
        elif key == "↵":
            self.typed_text += "\n"
        elif key == "SPACE":
            self.typed_text += " "
        elif key == "CAPS":
            self.caps = not self.caps
        else:
            label = str(key)
            ch = label if self.caps else label.lower()
            self.typed_text += ch

    # ── Render ────────────────────────────────────────────────────────────────

    def _get_panel_rect(self):
        if not self._keys: return (0, 0, 0, 0)
        xs = [x1 for _, (x1, y1, x2, y2) in self._keys]
        ys = [y1 for _, (x1, y1, x2, y2) in self._keys]
        xe = [x2 for _, (x1, y1, x2, y2) in self._keys]
        ye = [y2 for _, (x1, y1, x2, y2) in self._keys]
        return (min(xs) - PADDING, min(ys) - PADDING,
                max(xe) + PADDING, max(ye) + PADDING)

    def draw(self, frame, pinch_pt=None):
        if not self.visible:
            return frame

        out = frame.copy()
        
        # Background panel
        panel = self._get_panel_rect()

        overlay = out.copy()
        cv2.rectangle(overlay, (panel[0], panel[1]), (panel[2], panel[3]),
                      (15, 15, 25), cv2.FILLED)
        cv2.addWeighted(overlay, 0.88, out, 0.12, 0, out)

        # Border
        cv2.rectangle(out, (panel[0], panel[1]), (panel[2], panel[3]),
                      (80, 80, 120), 2)

        # Draw keys
        for key, (x1, y1, x2, y2) in self._keys:
            is_hover = (key == self._hover)
            scale = self._hover_scales.get(key, 1.0)

            # Calculate scaled rect
            kw, kh = x2 - x1, y2 - y1
            cx, cy = x1 + kw // 2, y1 + kh // 2
            skw, skh = int(kw * scale), int(kh * scale)
            sx1, sy1 = cx - skw // 2, cy - skh // 2
            sx2, sy2 = sx1 + skw, sy1 + skh

            # Key background
            if is_hover:
                bg_color = (80, 100, 160)
                # Outer glow
                cv2.rectangle(out, (sx1 - 2, sy1 - 2), (sx2 + 2, sy2 + 2), (100, 200, 255), 2)
            elif key in ("CAPS", "CLR", "⌫", "↵"):
                bg_color = (40, 40, 65)
            else:
                bg_color = (30, 30, 45)

            cv2.rectangle(out, (sx1, sy1), (sx2, sy2), bg_color, cv2.FILLED)
            cv2.rectangle(out, (sx1, sy1), (sx2, sy2), (90, 90, 130), 1)

            # Key label
            label = key if self.caps or key in ("⌫", "↵", "SPACE", "CAPS", "CLR", ",", ".", "!", "?") else key.lower()
            if key == "SPACE": label = "SPACE"

            font_scale = (0.55 if len(label) == 1 else 0.38) * scale
            tw, th = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, font_scale, 1)[0]
            tx = sx1 + (skw - tw) // 2
            ty = sy1 + (skh + th) // 2

            color = (255, 255, 255) if not is_hover else (255, 255, 255)
            cv2.putText(out, label, (tx, ty),
                        cv2.FONT_HERSHEY_SIMPLEX, font_scale, color, 1, cv2.LINE_AA)

        # Draw Keyboard Cursor
        if pinch_pt:
            px, py = pinch_pt
            # Outer ring
            cv2.circle(out, (px, py), 12, (100, 200, 255), 2)
            # Inner dot
            cv2.circle(out, (px, py), 4, (255, 255, 255), cv2.FILLED)
            # Feedback line if hover
            if self._hover:
                cv2.line(out, (px, py - 15), (px, py - 25), (100, 200, 255), 2)

        # Typed text preview bar
        preview_y = panel[1] - 10
        preview_h = 44
        cv2.rectangle(out,
                      (panel[0], preview_y - preview_h),
                      (panel[2], preview_y),
                      (10, 10, 20), cv2.FILLED)
        cv2.rectangle(out,
                      (panel[0], preview_y - preview_h),
                      (panel[2], preview_y),
                      (80, 80, 120), 1)

        txt = str(self.typed_text).replace("\n", "↵ ")
        display = txt[-60:] if len(txt) > 60 else txt
        cv2.putText(out, display or "Start typing...",
                    (panel[0] + 10, preview_y - 12),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6,
                    (200, 200, 255) if display else (80, 80, 100), 1, cv2.LINE_AA)

        return out

    def get_text(self):
        return self.typed_text

    def commit_text(self):
        """Returns typed text and clears buffer."""
        t = self.typed_text
        self.typed_text = ""
        return t
