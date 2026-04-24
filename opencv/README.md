# 🚗 Driver Safety System

AI-powered driver monitoring system using webcam, MediaPipe, and decision logic to detect drowsiness, alcohol impairment, and alertness.

---

## 📁 Project Structure

```
opencv/
├── main.py                  ← Entry point
├── requirements.txt
├── modules/
│   ├── camera.py            ← Webcam capture (OpenCV)
│   ├── behaviour.py         ← AI detection (MediaPipe FaceMesh)
│   ├── bac_simulator.py     ← Simulated BAC
│   ├── password_test.py     ← Pre-start alertness test
│   ├── decision_logic.py    ← Command engine
│   ├── hardware_sim.py      ← Console/GUI output simulation
│   └── logger.py            ← CSV session logger
├── gui/
│   └── dashboard.py         ← Tkinter premium dashboard
└── logs/
    └── session_log.csv      ← Auto-created on first run
```

---

## ⚡ Quick Start

### 1. Install dependencies
```bash
pip install opencv-python mediapipe numpy Pillow scipy pyserial
```

### 2. Run GUI mode (recommended)
```bash
python main.py
```

### 3. Run headless (console) mode
```bash
python main.py --headless
```

### 4. Use a different camera
```bash
python main.py --camera 1
```

---

## 🧠 How It Works

### Behaviour Detection (AI)
| Metric | What it detects |
|--------|----------------|
| **Eye Aspect Ratio (EAR)** | Eyes closing → drowsiness |
| **PERCLOS** | % of time eyes closed over 60s window |
| **Consecutive closed frames** | Sustained eye closure → severe drowsiness |
| **Head roll angle** | Head tilting sideways → instability |
| **Blink rate** | Too low (<8/min) → fatigue indicator |

### Behaviour Score (0–100)
| Score | Status |
|-------|--------|
| 70–100 | 🟢 NORMAL |
| 50–69  | 🟡 WARNING |
| 0–49   | 🔴 DROWSY |

### Decision Logic
| Condition | Threshold | Command |
|-----------|-----------|---------|
| BAC level | > 0.03 | `ENGINE_BLOCK` |
| Behaviour Score | < 50 | `SPEED_LIMIT` |
| Password test | FAIL | `ENGINE_BLOCK` |
| All OK | — | `ENGINE_OK` |

---

## 🖥️ GUI Dashboard Features
- 📷 Live webcam feed with face mesh overlay
- 🧠 Animated behaviour score gauge (arc)
- 🍺 BAC level bar with manual slider for testing
- ⚡ Colour-coded status panel (green/yellow/red)
- 🔑 Password test modal dialog
- 📋 Scrolling session log panel
- 🎮 Start / Stop session controls

---

## 🔌 Hardware Integration (Future)
Replace these simulated modules with real hardware:

| Module | Replace with |
|--------|-------------|
| `bac_simulator.py` | ESP32 MQ-3 alcohol sensor via `pyserial` |
| `hardware_sim.py` | Motor controller / buzzer / LED via ESP32 |

The `camera.py` `source` parameter accepts any OpenCV-compatible device index or RTSP stream URL.

---

## 📊 Session Logs
Logs are saved to `logs/session_log.csv` with columns:
`timestamp, behaviour_score, behaviour_flag, bac, bac_status, password_result, command, reason`
