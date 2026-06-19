# CLAUDE.md — Real-Time Fire & Smoke Detection System

## What this is
Real-time fire and smoke detection using YOLOv26-S (`SalahALHaismawi/yolov26-fire-detection` on HuggingFace, 3 classes: `fire / smoke / other`). Alerts fire on `fire` and `smoke` only.

Two deployment targets:
- **Phase 1 (now):** laptop + USB webcam, for testing
- **Phase 2 (next):** Unitree G1 EDU robot (Jetson Orin NX) + USB webcam on the robot's head

---

## Structure
```
fire-detection/
├── main.py                    # entrypoint: load config, run loop
├── config/
│   ├── base.yaml              # defaults (laptop + webcam)
│   └── g1.yaml                # robot overrides (headless, cuda, correct cam index)
├── detection/
│   ├── camera.py              # BaseCamera + OpenCVCamera + RealSenseCamera + CameraFactory
│   ├── model.py               # model loading, inference, annotation
│   ├── alert.py               # AlertManager + pluggable handlers
│   └── detector.py            # main detection loop
└── scripts/
    ├── find_cameras.py        # scans cv2 indexes 0-9, prints which open
    └── export_tensorrt.py     # exports best.pt -> best.engine (run once on Jetson)
```

---

## Key decisions (non-negotiable)

**Config:** everything lives in YAML (`config/base.yaml`), overridden by `-c config/g1.yaml` and optional `--source`, `--no-display` CLI flags. Zero magic numbers in code.

**Model weights:** always loaded via `hf_hub_download(repo_id, filename)` at runtime. Never hardcoded paths, never committed to repo (add `*.pt`, `*.engine` to `.gitignore`).

**Camera backends:** `OpenCVCamera` (USB/RTSP/file via `cv2.VideoCapture`) and `RealSenseCamera` (D435i via `pyrealsense2`). The `pyrealsense2` import must be **lazy** (inside the class only) so the codebase works on non-Jetson machines. A `CameraFactory` picks the right one from config.

**Two alert managers:** `detector.py` runs two independent `AlertManager` instances — one for `fire`, one for `smoke` — each with its own config sub-block (`alert.fire` / `alert.smoke`). `fire` uses a tight threshold (2 frames, long cooldown); `smoke` uses a loose threshold (5 frames, shorter cooldown). `other` detections are logged only. `AlertManager` itself is a generic sliding-window class — it does not know about fire or smoke.

**Alert system:** `AlertManager` owns the sliding window (`deque(maxlen=N)`), the `min_trigger_frames` threshold, and the cooldown. It calls a pluggable `AlertHandler`. Implement `ConsoleAlertHandler` (print + optional image save) now, and stub `WebhookAlertHandler` and `AgentToolHandler` (raise `NotImplementedError`) for later. **The `AgentToolHandler` stub is the future integration point for the AI agent tool call** — no other code should change when it gets wired up.

**Display:** `cv2.imshow` only when `display.show_window: true`. G1 config sets this to `false` (headless).

**On reconnect:** if `camera.read()` fails, log a warning and call `camera.reconnect()` — don't crash.

---

## Build order
1. Config loading (YAML merge + CLI args)
2. `camera.py` — `OpenCVCamera` first, `RealSenseCamera` second
3. `model.py`
4. `alert.py` — `ConsoleAlertHandler` + `AlertManager` + stubs
5. `detector.py` — main loop with two `AlertManager` instances
6. `main.py` — entrypoint
7. `scripts/find_cameras.py`
8. Tests + `.gitignore`

---

## config/base.yaml
```yaml
model:
  repo_id: SalahALHaismawi/yolov26-fire-detection
  filename: best.pt
  confidence: 0.25
  device: cpu

camera:
  backend: opencv
  source: 0
  width: 640
  height: 640
  fps: 30

alert:
  fire:
    handler: console         # console | webhook | agent
    min_trigger_frames: 2
    cooldown_seconds: 30
    save_image: true
    save_dir: alerts/fire/
  smoke:
    handler: console
    min_trigger_frames: 5
    cooldown_seconds: 15
    save_image: true
    save_dir: alerts/smoke/

display:
  show_window: true
  window_title: "Fire Detection"

logging:
  level: INFO
```

## config/g1.yaml
```yaml
# Unitree G1 EDU robot overrides (Jetson Orin NX, headless)
camera:
  source: 2
  backend: opencv

model:
  device: cuda

display:
  show_window: false

logging:
  level: WARNING
```

---

## Dependencies
```
uv add ultralytics huggingface-hub opencv-python pyyaml
```
`pyrealsense2` is a lazy import — do not add to `pyproject.toml` for laptop target. Install manually on Jetson only.
