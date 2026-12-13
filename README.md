# AirPen v1 — Optical IR & IMU Finger-Mounted Air Stylus

AirPen turns any flat surface (a monitor, TV, or blank wall) into a wireless digital drawing canvas using a finger-mounted **940nm IR LED**, an **ESP32-C3 + MPU-6050** smart ring, and a **720p USB webcam** running OpenCV 4-point homography tracking.

## How It Works

```mermaid
flowchart LR
  Ring["Finger Ring (ESP32-C3 + MPU-6050 + 940nm IR LED)"] -->|"940nm IR Dot"| Cam["USB Webcam (Low Exposure)"]
  Ring -->|"BLE (Click & Gestures)"| PC["Host PC (Python + OpenCV)"]
  Cam -->|"Video Frames"| PC
  PC -->|"4-Point Homography + Canvas"| Display["Monitor / Wall / Projector"]
```

## Features
- **Drift-free 2D tracking:** Optical IR blob tracking avoids the positional drift of pure IMU integration.
- **4-point homography calibration:** Maps any tilted camera angle onto a flat digital canvas.
- **Smart ring controls:** Thumb button toggles drawing, wrist tilt adjusts brush thickness, and a quick wrist flick clears the canvas.
- **Zero-film low-exposure mode:** Software exposure tuning isolates the IR dot without needing physical 35mm camera film.

## Repository Structure
- `hardware/BOM.md` — Bill of materials and pinout wiring table
- `firmware/airpen_v1.ino` — ESP32-C3 + MPU-6050 Bluetooth LE firmware
- `vision/tracker.py` — OpenCV IR tracker, homography calibration, and drawing canvas
- `vision/requirements.txt` — Python dependencies

## Quick Start

1. **Flash the ring:** Open `firmware/airpen_v1.ino` in Arduino IDE (board: *ESP32C3 Dev Module*) and upload via USB-C.
2. **Install Python dependencies:**
   ```bash
   cd vision
   pip install -r requirements.txt
   ```
3. **Run the tracker:**
   ```bash
   python tracker.py
   ```
4. **Calibrate:** Click the 4 corners of your drawing area in the camera window (`Top-Left → Top-Right → Bottom-Right → Bottom-Left`), then start drawing.
   - `d` or `Space`: Toggle draw/hover manually (for testing without BLE)
   - `r`: Clear canvas
   - `c`: Recalibrate 4 corners
   - `q`: Quit
