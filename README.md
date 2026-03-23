# ✏️ Gesture Whiteboard

A real-time hand-gesture-based virtual whiteboard for teachers, students, and meetings.
Draw, write, erase, and type — all using your hands and a webcam. No mouse or keyboard needed.

---

## 📁 Project Structure

```
gesture_whiteboard/
├── main.py              ← Run this
├── app.py               ← Application orchestrator
├── gesture_engine.py    ← Hand landmark & gesture classification
├── canvas.py            ← Drawing canvas (draw, erase, undo, colors)
├── keyboard.py          ← Virtual QWERTY keyboard
├── hud.py               ← HUD, toolbar, status bar
├── requirements.txt
└── README.md
```

---

## ⚙️ Installation

```bash
# 1. Create and activate virtual environment (recommended)
python -m venv venv
source venv/bin/activate        # macOS/Linux
venv\Scripts\activate           # Windows

# 2. Install dependencies
pip install -r requirements.txt

# 3. Run
python main.py
```

---

## 🤚 Gesture Controls

| Gesture | Action |
|---|---|
| ☝️ Index finger up | **Pointer / Cursor** — also clicks toolbar colors |
| 🤏 Pinch (thumb + index) | **Draw** — drag to draw lines |
| ✌️ 3-Pinch (thumb + index + middle) | **Type** — opens virtual keyboard |
| 🖐️ Open palm | **Erase** — sweeps eraser over canvas |
| ✊ Fist | **Lift pen / Stop** — also commits typed text |
| 👐 Both hands spread wide | **Clear canvas** |

---

## ⌨️ Keyboard Shortcuts

| Key | Action |
|---|---|
| `Q` / `ESC` | Quit |
| `S` | Save canvas as PNG |
| `Z` | Undo last stroke |
| `C` | Clear canvas |
| `E` | Toggle eraser mode |
| `K` | Toggle virtual keyboard |
| `1`–`8` | Switch colors |
| `+` / `-` | Brush size up / down |

---

## 🎨 Color Palette

Press keys `1`–`8` or point at color swatches in the toolbar:

`1` White · `2` Red · `3` Green · `4` Blue · `5` Yellow · `6` Cyan · `7` Magenta · `8` Orange

---

## 💡 Tips

- **Lighting**: Good, even front lighting gives best hand detection
- **Background**: Plain background behind your hand helps MediaPipe
- **Distance**: Keep hand 30–70cm from camera
- **Pinch threshold**: Adjust `PINCH_DRAW_THRESHOLD` in `gesture_engine.py` if gestures feel off
- **Smoothing**: Adjust `SMOOTHING` in `app.py` (0 = raw, 0.6 = smoother but laggy)
- **Virtual keyboard**: Hover pinch over a key for ~0.55s to trigger it (dwell typing)

---

## 🔮 Planned Features

- [ ] Shape recognition (draw circle / rectangle gesture)
- [ ] Sticky notes mode
- [ ] Screen capture & share
- [ ] Multi-page canvas
- [ ] Voice + gesture combo

---

## 📦 Dependencies

- `opencv-python` — Camera feed and drawing
- `mediapipe` — Real-time hand landmark detection
- `numpy` — Canvas array operations
