"""
main.py — Virtual Gesture Whiteboard
=====================================
Entry point. Launches the full application.

Run:
    python main.py

Controls (gesture-based):
    ☝  Index Pointer  → Move cursor
    🤏 Pinch          → Draw / Write
    ✌  Two-Finger     → Type on virtual keyboard
    🖐  Open Palm      → Erase (eraser mode)
    ✊  Fist           → Lift pen (stop drawing)
    👌  OK gesture     → Confirm / Select
    🤙  Two-hand spread→ Clear canvas

Keyboard shortcuts:
    Q / ESC  → Quit
    S        → Save canvas as PNG
    Z        → Undo
    C        → Clear canvas
    1-5      → Switch colors
    +/-      → Brush size up/down
"""

from app import GestureWhiteboard

if __name__ == "__main__":
    board = GestureWhiteboard()
    board.run()
