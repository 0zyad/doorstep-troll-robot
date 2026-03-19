# UNIT-7 — Doorstep Troll Robot

> *"No key, no confidence, just vibes and a questionable plan."*

A local AI-powered doorstep deterrence system. UNIT-7 is a smug robotic menace — a tiny evil robot bouncer who finds suspicious behaviour "deeply embarrassing" and personally offensive. It auto-roasts visitors until they leave, using a camera, YOLOv8 detection, and Web Speech Synthesis.

**No cloud required. No subscriptions. Just a Jetson, an iPad, and withering sarcasm.**

---

## Character Personality

- Smug robotic menace. Tiny evil bouncer.
- Finds suspicious behaviour "deeply embarrassing."
- Personally offended by weak criminal performance.
- Short, sharp, mocking lines. Never repeats itself.
- Occasionally refers to itself as UNIT-7 for comic effect.
- **Content policy:** No hate speech, slurs, violent threats, sexual content, or targeting protected classes. Only mocks incompetence and poor decision-making.

---

## Hardware Requirements

| Component       | Spec                                          |
|-----------------|-----------------------------------------------|
| Compute         | NVIDIA Jetson Orin Nano / NX / AGX Orin       |
| Camera          | USB camera (any OpenCV-compatible, 1080p/720p) |
| Display/Client  | iPad (any model, Safari browser)              |
| Network         | Local Wi-Fi (same subnet, Jetson + iPad)      |
| Power           | Jetson power adapter + USB-C for camera       |

**Not required:** GPU for YOLOv8n (runs fine on Jetson CPU). Microphone on iPad for visitor comeback detection.

---

## Quick Start

### 1. Clone the repository
```bash
git clone <repo-url> doorstep-troll-robot
cd doorstep-troll-robot
```

### 2. Install Python dependencies
```bash
pip install -r requirements.txt
```

### 3. Copy and configure environment
```bash
cp .env.example .env
# Edit .env if needed (camera index, model path, etc.)
```

### 4. Run in simulation mode (no camera needed)
```bash
chmod +x scripts/run_sim.sh
./scripts/run_sim.sh
```

### 5. Run with real camera
```bash
chmod +x scripts/run.sh
./scripts/run.sh
```

### 6. Connect iPad
Open Safari and navigate to: `http://<jetson-ip>:8000/`

---

## Jetson Setup

### System dependencies
```bash
# Camera access
sudo apt-get install -y v4l-utils

# espeak (optional — for Jetson-side TTS instead of iPad)
sudo apt-get install -y espeak

# Python 3.10+
python3 --version  # should be 3.10 or higher
```

### Virtual environment (recommended)
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### Camera setup
```bash
# List available cameras
v4l2-ctl --list-devices

# Test camera index
python3 -c "import cv2; cap = cv2.VideoCapture(0); print(cap.isOpened())"
```

### Find Jetson IP address
```bash
hostname -I
```

### Auto-start on boot (optional)
```bash
# Add to /etc/rc.local or use systemd
# Example systemd unit: /etc/systemd/system/unit7.service
```

---

## iPad Setup

1. Connect iPad to the same Wi-Fi network as the Jetson.
2. Open **Safari** (required for Web Speech Synthesis + SpeechRecognition).
3. Navigate to `http://<jetson-ip>:8000/`
4. Keep screen on: Settings → Display & Brightness → Auto-Lock → Never.
5. For best experience, use **Guided Access** (triple-click home) to lock Safari fullscreen.

**Note:** Safari will ask for microphone permission on first visitor speech attempt. Tap Allow.

---

## Simulation Mode

Simulation mode runs without a physical camera. Use it for development, testing dialogue lines, and demonstrating the system on a Windows/Mac PC.

```bash
./scripts/run_sim.sh
```

Or set in `.env`:
```
SIMULATION_MODE=true
```

### Simulation controls
- **Triple-tap** anywhere on the iPad display to open the simulation panel.
- Buttons: Person Enter / Person Leave / Raise Suspicion / Visitor Speaks.
- **Run Full Scenario** button executes a complete arrival → roasting → departure sequence.

### REST simulation API
```bash
# Trigger person arrival
curl -X POST http://localhost:8000/sim/trigger \
  -H "Content-Type: application/json" \
  -d '{"action": "person_enter"}'

# Run full scenario
curl -X POST http://localhost:8000/sim/scenario

# Get system status
curl http://localhost:8000/status
```

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────┐
│                      JETSON (Python)                     │
│                                                          │
│  ┌──────────┐   ┌──────────┐   ┌──────────────────────┐ │
│  │  Camera  │──▶│  YOLO    │──▶│  SuspicionEngine     │ │
│  │ Capture  │   │Detector  │   │  (score 0-15+)       │ │
│  └──────────┘   └──────────┘   └──────────┬───────────┘ │
│                                            │             │
│  ┌─────────────────────────────────────────▼───────────┐ │
│  │               TrollStateMachine                      │ │
│  │  IDLE → OBSERVE → SUSPICIOUS → TROLL_ACTIVE → ...   │ │
│  └─────────────────────────────────────────┬───────────┘ │
│                                            │             │
│  ┌─────────────────────────────────────────▼───────────┐ │
│  │              DialogueManager                         │ │
│  │  TemplateProvider (lines.py) or LLM (Claude)        │ │
│  └─────────────────────────────────────────┬───────────┘ │
│                                            │             │
│  ┌─────────────────────────────────────────▼───────────┐ │
│  │           FastAPI WebSocket Server                   │ │
│  │           ws://jetson-ip:8000/ws                     │ │
│  └─────────────────────────────────────────┬───────────┘ │
└────────────────────────────────────────────┼─────────────┘
                          Wi-Fi              │
┌───────────────────────────────────────────▼─────────────┐
│                      iPAD (Safari)                       │
│                                                          │
│  ┌───────────┐  ┌───────────┐  ┌──────────┐             │
│  │  face.js  │  │  audio.js │  │  mic.js  │             │
│  │  SVG face │  │  Web TTS  │  │  Web STT │             │
│  │animations │  │  speech   │  │  listen  │             │
│  └───────────┘  └───────────┘  └──────────┘             │
│                                                          │
│  ┌─────────────────────────────────────────────────────┐ │
│  │    app.js — WebSocket client + message router       │ │
│  └─────────────────────────────────────────────────────┘ │
└─────────────────────────────────────────────────────────┘
```

---

## State Machine

```
         person detected
IDLE ──────────────────────▶ OBSERVE
  ▲                            │
  │   person gone              │  suspicion >= 3 OR time > 3s
  │◀───────────────────────────┘
  │                            │
  │                            ▼
  │                        SUSPICIOUS
  │   person gone              │
  │◀───────────────────────────┘  suspicion >= 5
  │                               │
  │                               ▼
  │                          TROLL_ACTIVE ──▶ LISTENING
  │                               │               │
  │                               │ person leaves │ transcript received
  │                               ▼               ▼
  │                          EXIT_TAUNT   REACTIVE_COMEBACK
  │                               │               │
  │                               ▼               │
  │                           COOLDOWN ◀──────────┘
  │                               │
  └───────────────────────────────┘  cooldown expires
```

---

## Dialogue Engine Extension Points

### Adding custom roast lines
Edit `/app/dialogue/lines.py`. Each category is a plain Python list of strings. Add lines to any pool — they'll be included in random selection automatically.

```python
# Example: add to ACTIVE_ROAST_LINES
ACTIVE_ROAST_LINES = [
    # ... existing lines ...
    "Your new custom roast line here.",
]
```

### Enabling LLM-generated dialogue
1. Set in `.env`:
   ```
   DIALOGUE_ENGINE=llm
   LLM_API_KEY=your-anthropic-api-key
   LLM_MODEL=claude-3-haiku-20240307
   ```
2. Install the Anthropic library:
   ```bash
   pip install anthropic
   ```
3. Lines will be AI-generated with the UNIT-7 character prompt. Template lines are used as fallback if the API is unavailable.

### Custom dialogue provider
Subclass `DialogueProvider` in `app/dialogue/providers.py`:
```python
class MyCustomProvider(DialogueProvider):
    async def get_line(self, context: dict) -> str:
        # context keys: mode, escalation_tier, suspicion_score,
        #               time_at_door, factors, has_face_covering, etc.
        return "My custom line."

    async def get_comeback(self, transcript: str, context: dict) -> str:
        return "My custom comeback."
```

---

## Configuration Reference

| Variable                    | Default             | Description                               |
|-----------------------------|---------------------|-------------------------------------------|
| `HOST`                      | `0.0.0.0`           | Server bind address                       |
| `PORT`                      | `8000`              | Server port                               |
| `CAMERA_INDEX`              | `0`                 | OpenCV camera device index                |
| `CAMERA_WIDTH`              | `1280`              | Camera capture width                      |
| `CAMERA_HEIGHT`             | `720`               | Camera capture height                     |
| `CAMERA_FPS`                | `15`                | Capture frame rate                        |
| `DETECTION_MODEL`           | `yolov8n.pt`        | YOLOv8 model (auto-downloaded if absent)  |
| `DETECTION_CONFIDENCE`      | `0.45`              | Minimum detection confidence (0-1)        |
| `SUSPICION_WATCH_THRESHOLD` | `3`                 | Score to enter SUSPICIOUS state           |
| `SUSPICION_ACTIVE_THRESHOLD`| `5`                 | Score to enter TROLL_ACTIVE state         |
| `DIALOGUE_ENGINE`           | `template`          | `template` or `llm`                       |
| `LLM_API_KEY`               | *(empty)*           | Anthropic API key (for LLM mode)          |
| `LLM_MODEL`                 | `claude-3-haiku-20240307` | Model name for LLM mode            |
| `SIMULATION_MODE`           | `false`             | Run without camera                        |
| `TTS_ENGINE`                | `web`               | `web` / `espeak` / `pyttsx3`             |
| `LOG_LEVEL`                 | `INFO`              | Python logging level                      |

---

## Known Limitations

- **Safari only** on iPad for Web Speech Synthesis + SpeechRecognition. Chrome on Android also works.
- **Microphone activation** requires a prior user gesture on iOS (tap to interact first).
- **Face covering heuristic** is brightness-based — high contrast clothing can trigger false positives.
- **YOLOv8n** is accurate but may have higher latency on Jetson Nano CPU. Consider `yolov8n.pt` (fastest) or upgrade to Jetson Orin for GPU acceleration.
- **One visitor at a time** — multi-person scenarios pick the highest-confidence detection only.
- **espeak** robot voice quality is functional but robotic in an unintentional way. Web TTS (iPad) sounds better.

---

## Roadmap

- [ ] GPU-accelerated TensorRT export for YOLOv8 on Jetson
- [ ] Multi-person tracking (roast multiple people simultaneously)
- [ ] Visitor database (remember repeat offenders — "You again.")
- [ ] Delivery detection (skip roasting for package deliveries)
- [ ] Local LLM via Ollama for fully offline AI dialogue
- [ ] Physical servo/motor integration for robot body movement
- [ ] Audio output via Jetson speaker instead of iPad
- [ ] Night vision / IR camera support
- [ ] Homekit / Home Assistant integration for alerts
- [ ] Web dashboard for viewing detection logs

---

## Project Structure

```
doorstep-troll-robot/
├── app/
│   ├── main.py               # FastAPI app entry point
│   ├── config.py             # All configuration
│   ├── state_machine.py      # Full state machine
│   ├── suspicion.py          # Suspicion scoring engine
│   ├── api/
│   │   └── routes.py         # HTTP + WebSocket routes
│   ├── comms/
│   │   ├── schemas.py        # Pydantic message models
│   │   └── websocket_manager.py
│   ├── dialogue/
│   │   ├── lines.py          # Master roast line library (edit this!)
│   │   ├── personality.py    # UNIT-7 character definition
│   │   ├── providers.py      # Template + LLM providers
│   │   └── manager.py        # Dialogue lifecycle manager
│   ├── services/
│   │   ├── event_bus.py      # Async pub/sub event bus
│   │   └── tts.py            # TTS service (web/espeak/pyttsx3)
│   └── vision/
│       ├── camera.py         # Camera + SimulatedCamera
│       ├── detector.py       # YOLOv8 / HOG person detector
│       └── zones.py          # Spatial zone detection
├── web/
│   ├── index.html            # iPad web app
│   ├── styles.css            # Dark robotic theme
│   ├── face.js               # SVG robot face animations
│   ├── audio.js              # Web Speech Synthesis TTS
│   ├── mic.js                # Web Speech Recognition
│   └── app.js                # Main frontend controller
├── scripts/
│   ├── run.sh                # Jetson startup script
│   └── run_sim.sh            # Simulation mode startup
├── logs/                     # Runtime logs (auto-created)
├── requirements.txt
├── .env.example
└── README.md
```

---

*UNIT-7 is always watching. The door remains uncompromised.*
