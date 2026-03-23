"""
app.py — GestureWhiteboard Application
========================================
Main application class. Orchestrates camera, gesture engine,
canvas, keyboard, and HUD. Implements the full state machine.

Modes:
  IDLE     → hand detected, no recognized gesture
  POINTER  → index finger pointer mode
  DRAW     → pinch drawing
  ERASE    → open palm eraser
  TYPE     → virtual keyboard active

Two-hand gestures:
  Both hands spread wide → clear canvas
"""

import cv2
import numpy as np
import mediapipe as mp
import time
import os

from gesture_engine import (
    classify, tip_position, two_hand_spread, draw_landmarks,
    create_landmarker,
    GESTURE_META,
    INDEX_TIP, THUMB_TIP, MIDDLE_TIP, WRIST,
)
from canvas   import Canvas, COLOR_LIST
from keyboard import VirtualKeyboard
from hud      import HUD


# ── Config ────────────────────────────────────────────────────────────────────
CAM_W, CAM_H = 1280, 720
WIN_TITLE     = "Gesture Whiteboard — Press Q to Quit"
SMOOTHING     = 0.4    # 0 = raw, 1 = frozen — lower = more responsive


class GestureWhiteboard:
    def __init__(self):
        self.cap  = cv2.VideoCapture(0)
        # Attempt to set, then read actual
        self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  CAM_W)
        self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, CAM_H)
        
        ret, frame = self.cap.read()
        self.w, self.h = CAM_W, CAM_H
        if ret:
            self.h, self.w, _ = frame.shape
            print(f"[INFO] Camera Resolution: {self.w}x{self.h}")

        self.canvas   = Canvas(self.w, self.h)
        self.keyboard = VirtualKeyboard(self.w, self.h)
        self.hud      = HUD(self.w, self.h)

        self.mode        = "IDLE"
        self._smooth_pts = {}      # hand_id → smoothed (x, y)
        self._last_clear_gesture = False

        self._landmarker = create_landmarker()

    # ── Smoothing ─────────────────────────────────────────────────────────────

    def _smooth(self, hand_id, pt):
        if hand_id not in self._smooth_pts:
            self._smooth_pts[hand_id] = pt
            return pt
        sx, sy = self._smooth_pts[hand_id]
        nx = int(sx * SMOOTHING + pt[0] * (1 - SMOOTHING))
        ny = int(sy * SMOOTHING + pt[1] * (1 - SMOOTHING))
        self._smooth_pts[hand_id] = (nx, ny)
        return (nx, ny)

    # ── Keyboard Commit ───────────────────────────────────────────────────────

    def _commit_keyboard_text(self):
        text = self.keyboard.commit_text()
        if text.strip():
            # Place typed text in centre of canvas
            cx, cy = self.w // 2 - 100, self.h // 2
            self.canvas.put_text(text.replace("\n", " "), (cx, cy))
            self.hud.flash(f"Text placed: '{text[:30]}'")

    # ── Main Loop ─────────────────────────────────────────────────────────────

    def run(self):
        print("[INFO] Gesture Whiteboard started. Press Q or ESC to quit.")

        while True:
            ret, frame = self.cap.read()
            if not ret:
                print("[ERROR] Camera read failed.")
                break

            frame = cv2.flip(frame, 1)
            rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            mp_image = mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb)
            result = self._landmarker.detect_for_video(mp_image, int(time.time() * 1000))

            gesture_info  = []
            all_landmarks = []
            pinch_pt      = None     # for keyboard
            mode          = "IDLE"

            # ── Process Each Hand ─────────────────────────────────────────────
            if result.hand_landmarks and result.handedness:
                for idx, (hand_lm, hand_info) in enumerate(zip(
                    result.hand_landmarks,
                    result.handedness
                )):
                    lm         = hand_lm
                    handedness = hand_info[0].category_name
                    gesture    = classify(lm, handedness)
                    all_landmarks.append(lm)

                    gesture_info.append({
                        "gesture":    gesture,
                        "handedness": handedness,
                    })

                    # Draw skeleton
                    draw_landmarks(frame, hand_lm)

                    # Primary hand logic (first detected or right hand preferred)
                    index_pt = tip_position(lm, INDEX_TIP, self.w, self.h)
                    thumb_pt = tip_position(lm, THUMB_TIP, self.w, self.h)
                    mid_x    = (index_pt[0] + thumb_pt[0]) // 2
                    mid_y    = (index_pt[1] + thumb_pt[1]) // 2
                    pinch_mid = (mid_x, mid_y)

                    smooth_index = self._smooth(f"index_{idx}", index_pt)
                    smooth_pinch = self._smooth(f"pinch_{idx}", pinch_mid)

                    # ── Gesture → Action ──────────────────────────────────────
                    if gesture == "OPEN_PALM":
                        mode = "ERASE"
                        self.canvas.lift()
                        self.canvas.erase_at(smooth_index)
                        self.hud.draw_eraser_circle(frame, smooth_index)

                    elif gesture == "PINCH_DRAW":
                        # Check "Keyboard" button in HUD
                        if self.hud.is_kb_btn_clicked(pinch_mid):
                            if not self._last_clear_gesture: # using this as a toggle guard
                                self.keyboard.toggle()
                                self.hud.flash("Keyboard Toggle")
                            self._last_clear_gesture = True
                        elif not self.keyboard.visible:
                            mode = "DRAW"
                            self.canvas.eraser_on = False
                            self.canvas.draw(smooth_pinch)
                            self.hud.draw_draw_cursor(
                                frame, smooth_pinch,
                                self.canvas.color, self.canvas.brush_size
                            )
                            self._last_clear_gesture = False
                        pinch_pt = smooth_pinch

                    elif gesture == "PINCH_TYPE":
                        if self.keyboard.visible:
                            mode = "TYPE"
                        self.canvas.lift()
                        pinch_pt = smooth_pinch
                        self._last_clear_gesture = False

                    elif gesture == "INDEX_POINTER":
                        mode = "POINTER"
                        self.canvas.lift()
                        self.hud.draw_pointer_cursor(frame, smooth_index)

                        # Check toolbar color swatches
                        self._check_toolbar_click(smooth_index)

                    elif gesture == "FIST":
                        mode = "IDLE"
                        self.canvas.lift()
                        # Fist no longer used for pen lift, but keeps keyboard commit
                        if self.keyboard.visible:
                            self._commit_keyboard_text()
                            self.keyboard.hide()

                    elif gesture == "OK":
                        mode = "IDLE"
                        self.canvas.lift()

                    # Fingertip highlight dots
                    meta_color = GESTURE_META.get(gesture, GESTURE_META["UNKNOWN"])["color"]
                    for tip_id in [INDEX_TIP, THUMB_TIP, MIDDLE_TIP]:
                        tx, ty = tip_position(lm, tip_id, self.w, self.h)
                        cv2.circle(frame, (tx, ty), 8, meta_color, cv2.FILLED)
                        cv2.circle(frame, (tx, ty), 9, (255,255,255), 1)

            # ── Two-hand Clear Gesture ────────────────────────────────────────
            if len(all_landmarks) >= 2:
                if two_hand_spread(all_landmarks):
                    if not self._last_clear_gesture:
                        self.canvas.clear()
                        self.hud.flash("Canvas Cleared!", 1.5)
                    self._last_clear_gesture = True
                else:
                    self._last_clear_gesture = False
            else:
                self._last_clear_gesture = False

            # ── No hands or no drawing pinch → lift pen ───────────────────────
            if not gesture_info or (mode != "DRAW" and self.mode == "DRAW"):
                self.canvas.lift()
            
            if not gesture_info:
                mode = "IDLE"

            self.mode = mode

            # ── Keyboard Update ───────────────────────────────────────────────
            is_pinching_type = (mode == "TYPE")
            kp = pinch_pt if (mode == "TYPE" or mode == "DRAW") else None
            self.keyboard.update(kp, is_pinching=is_pinching_type)

            # ── Composite layers ──────────────────────────────────────────────
            # 1. Camera + canvas overlay
            frame = self.canvas.composite(frame, alpha=0.4)

            # 2. Keyboard
            if self.keyboard.visible:
                frame = self.keyboard.draw(frame, pinch_pt)

            # 3. HUD
            frame = self.hud.draw(
                frame, self.canvas, gesture_info, mode,
                self.keyboard.visible
            )

            cv2.imshow(WIN_TITLE, frame)

            # ── Keyboard Shortcuts ────────────────────────────────────────────
            key = cv2.waitKey(1) & 0xFF
            if key in (ord('q'), 27):          # Q or ESC
                break
            elif key == ord('s'):
                path = self.canvas.save()
                self.hud.flash(f"Saved: {path}")
                print(f"[INFO] Canvas saved: {path}")
            elif key == ord('z'):
                self.canvas.undo()
                self.hud.flash("Undo")
            elif key == ord('c'):
                self.canvas.clear()
                self.hud.flash("Canvas Cleared")
            elif key == ord('e'):
                self.canvas.eraser_on = not self.canvas.eraser_on
                self.hud.flash("Eraser ON" if self.canvas.eraser_on else "Eraser OFF")
            elif key == ord('+') or key == ord('='):
                self.canvas.brush_up()
                self.hud.flash(f"Brush: {self.canvas.brush_size}px")
            elif key == ord('-'):
                self.canvas.brush_down()
                self.hud.flash(f"Brush: {self.canvas.brush_size}px")
            elif ord('1') <= key <= ord('8'):
                self.canvas.set_color_idx(key - ord('1'))
                from canvas import COLOR_NAMES
                self.hud.flash(f"Color: {COLOR_NAMES[self.canvas.color_idx]}")
            elif key == ord('k'):
                self.keyboard.toggle()

        self._cleanup()

    # ── Toolbar Click Detection ───────────────────────────────────────────────

    def _check_toolbar_click(self, pt):
        """Let index finger click color swatches in toolbar."""
        px, py = pt
        if py > 70:   # outside toolbar
            return
        cx = 240
        for i, col in enumerate(COLOR_LIST):
            x1, y1, x2, y2 = cx + i * 44, 10, cx + i * 44 + 36, 46
            if x1 <= px <= x2 and y1 <= py <= y2:
                self.canvas.set_color_idx(i)
                from canvas import COLOR_NAMES
                self.hud.flash(f"Color: {COLOR_NAMES[i]}")
                break

    # ── Cleanup ───────────────────────────────────────────────────────────────

    def _cleanup(self):
        self.cap.release()
        self._landmarker.close()
        cv2.destroyAllWindows()
        print("[INFO] Whiteboard closed.")
