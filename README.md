# AirPen v1 — Optical IR & IMU Finger-Mounted Air Stylus

AirPen turns any flat surface (a monitor, TV, or blank wall) into a wireless digital drawing canvas using a finger-mounted **940nm IR LED**, an **ESP32-C3 + MPU-6050** smart ring, and a **720p USB webcam** running OpenCV 4-point homography tracking.

## How It Works

```mermaid
flowchart LR
  Ring["Finger Ring (ESP32-C3 + MPU-6050 + 940nm IR LED)"] -->|"940nm IR Dot"| Cam["USB Webcam (Low Exposure)"]
  Ring -->|"BLE (Click & Gestures)"| PC["Host PC (Python + OpenCV)"]
  Cam -->|"Video Frames"| PC
  PC -->|"4-Point Homography + Canvas"| Display["Monitor / Wall / Projector"]
