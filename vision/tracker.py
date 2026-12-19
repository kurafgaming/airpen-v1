"""
AirPen v1 - Optical IR Tracker + Bluetooth LE Receiver
-------------------------------------------------------
Tracks the 940nm IR LED on your finger ring with a 720p USB webcam,
maps 4 calibrated corners onto a flat drawing canvas (OpenCV homography),
and receives thumb-button clicks, tilt brush size, and shake-to-clear
from the ESP32-C3 SuperMini over Bluetooth LE (bleak).

Install dependencies:
    pip install opencv-python numpy bleak

Run:
    python tracker.py

Controls (keyboard fallback works even without Bluetooth connected):
    Click 4 corners : Calibrate screen/wall (Top-Left, Top-Right, Bottom-Right, Bottom-Left)
    Space / d       : Toggle drawing ON/OFF (manual fallback)
    r               : Clear canvas
    c               : Recalibrate 4 corners
    [  /  ]         : Lower / raise IR brightness threshold
    q               : Quit
"""

import asyncio
import threading
import time
from dataclasses import dataclass, field

import cv2
import numpy as np
from bleak import BleakClient, BleakScanner

# --- Bluetooth LE settings (must match firmware/airpen_v1.ino) ---
DEVICE_NAME = "AirPen-v1"
TX_CHAR_UUID = "6E400003-B5A3-F393-E0A9-E50E24DCCA9E"

# --- Camera & tracking settings ---
CAMERA_INDEX = 0          # Change to 1 if you have another camera plugged in
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
EXPOSURE = -7             # Lower value = darker room, IR dot pops out more
BRIGHTNESS_THRESHOLD = 210
MIN_BLOB_AREA = 8         # Ignore tiny 1-2 pixel sensor noise specks

# --- Canvas settings ---
CANVAS_W = 1280
CANVAS_H = 720
DRAW_COLOR = (0, 255, 180)   # BGR (bright teal-green)
HOVER_COLOR = (0, 140, 255)  # BGR (orange hover ring)


@dataclass
class AirPenState:
    """Shared state updated by the Bluetooth thread and read by OpenCV."""
    lock: threading.Lock = field(default_factory=threading.Lock)
    connected: bool = False
    drawing: bool = False
    manual_draw: bool = False
    brush_size: int = 6
    clear_requested: bool = False

    def apply_packet(self, text: str) -> None:
        msg = text.strip().upper()
        with self.lock:
            if msg == "CLEAR":
                self.clear_requested = True
                return
            parts = msg.split(",")
            if len(parts) == 2:
                try:
                    self.drawing = (int(parts[0]) == 1)
                    self.brush_size = max(2, min(24, int(parts[1])))
                except ValueError:
                    pass

    def snapshot(self):
        with self.lock:
            clear = self.clear_requested
            self.clear_requested = False
            is_drawing = self.drawing or self.manual_draw
            return self.connected, is_drawing, self.brush_size, clear

    def set_connected(self, value: bool) -> None:
        with self.lock:
            self.connected = value
            if not value:
                self.drawing = False


def start_ble_thread(state: AirPenState, stop_event: threading.Event) -> threading.Thread:
    """Runs bleak's asyncio loop in a background thread so OpenCV stays smooth."""

    def on_notify(_sender, data: bytearray) -> None:
        try:
            state.apply_packet(data.decode("utf-8", errors="ignore"))
        except Exception:
            pass

    async def ble_loop() -> None:
        while not stop_event.is_set():
            try:
                print(f"[BLE] Scanning for '{DEVICE_NAME}'...")
                device = await BleakScanner.find_device_by_name(DEVICE_NAME, timeout=5.0)
                if device is None:
                    await asyncio.sleep(1.5)
                    continue

                print(f"[BLE] Found {device.name} ({device.address}). Connecting...")
                async with BleakClient(device, timeout=10.0) as client:
                    if not client.is_connected:
                        continue
                    state.set_connected(True)
                    print("[BLE] Connected! Listening for button, tilt, and shake.")
                    await client.start_notify(TX_CHAR_UUID, on_notify)

                    while client.is_connected and not stop_event.is_set():
                        await asyncio.sleep(0.1)

                    try:
                        await client.stop_notify(TX_CHAR_UUID)
                    except Exception:
                        pass
            except Exception as err:
                print(f"[BLE] Reconnecting after error: {err}")
            finally:
                state.set_connected(False)

            await asyncio.sleep(2.0)

    def runner() -> None:
        asyncio.run(ble_loop())

    thread = threading.Thread(target=runner, daemon=True)
    thread.start()
    return thread


def find_ir_dot(frame: np.ndarray, threshold: int):
    """Returns (x, y) of the brightest IR LED blob, or None if not seen."""
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    blurred = cv2.GaussianBlur(gray, (5, 5), 0)
    _, mask = cv2.threshold(blurred, threshold, 255, cv2.THRESH_BINARY)

    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None

    largest = max(contours, key=cv2.contourArea)
    if cv2.contourArea(largest) < MIN_BLOB_AREA:
        return None

    moments = cv2.moments(largest)
    if moments["m00"] == 0:
        return None

    cx = int(moments["m10"] / moments["m00"])
    cy = int(moments["m01"] / moments["m00"])
    return (cx, cy)


def compute_homography(corner_points):
    """Maps 4 clicked webcam corners onto the full (CANVAS_W x CANVAS_H) canvas."""
    src = np.array(corner_points, dtype=np.float32)
    dst = np.array(
        [[0, 0], [CANVAS_W - 1, 0], [CANVAS_W - 1, CANVAS_H - 1], [0, CANVAS_H - 1]],
        dtype=np.float32,
    )
    matrix, _ = cv2.findHomography(src, dst)
    return matrix


def map_point(pt, homography: np.ndarray):
    """Projects a webcam (x, y) point onto the calibrated drawing canvas."""
    vec = np.array([[[pt[0], pt[1]]]], dtype=np.float32)
    projected = cv2.perspectiveTransform(vec, homography)[0][0]
    x = int(np.clip(projected[0], 0, CANVAS_W - 1))
    y = int(np.clip(projected[1], 0, CANVAS_H - 1))
    return (x, y)


def main() -> None:
    state = AirPenState()
    stop_event = threading.Event()
    start_ble_thread(state, stop_event)

    cap = cv2.VideoCapture(CAMERA_INDEX, cv2.CAP_DSHOW)
    if not cap.isOpened():
        cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError(f"Could not open webcam at index {CAMERA_INDEX}.")

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, FRAME_HEIGHT)
    # Try low-exposure mode so ambient light fades out and the IR dot stands out
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
    cap.set(cv2.CAP_PROP_EXPOSURE, EXPOSURE)

    corners = []
    homography = None
    threshold = BRIGHTNESS_THRESHOLD
    canvas = np.zeros((CANVAS_H, CANVAS_W, 3), dtype=np.uint8)
    prev_canvas_pt = None

    def on_mouse(event, x, y, _flags, _param) -> None:
        nonlocal corners, homography
        if event == cv2.EVENT_LBUTTONDOWN and len(corners) < 4:
            corners.append((x, y))
            print(f"[CAL] Corner {len(corners)}/4 set at ({x}, {y})")
            if len(corners) == 4:
                homography = compute_homography(corners)
                print("[CAL] Calibration complete!")

    cam_win = "AirPen - Camera View"
    draw_win = "AirPen - Canvas"
    cv2.namedWindow(cam_win)
    cv2.setMouseCallback(cam_win, on_mouse)
    cv2.namedWindow(draw_win)

    print("AirPen started. Click 4 corners on the Camera View (TL, TR, BR, BL).")
    try:
        while True:
            ok, frame = cap.read()
            if not ok:
                time.sleep(0.02)
                continue

            ble_connected, is_drawing, brush_size, clear_req = state.snapshot()
            if clear_req:
                canvas[:] = 0
                prev_canvas_pt = None
                print("[AIRPEN] Canvas cleared (wrist shake).")

            dot = find_ir_dot(frame, threshold)

            # Draw calibration markers on the camera preview
            cam_preview = frame.copy()
            for idx, pt in enumerate(corners):
                cv2.circle(cam_preview, pt, 6, (0, 255, 255), -1)
                cv2.putText(
                    cam_preview,
                    str(idx + 1),
                    (pt[0] + 8, pt[1] - 8),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.6,
                    (0, 255, 255),
                    2,
                )
            if len(corners) == 4:
                poly = np.array(corners, dtype=np.int32).reshape((-1, 1, 2))
                cv2.polylines(cam_preview, [poly], True, (0, 255, 0), 2)

            if dot is not None:
                cv2.circle(cam_preview, dot, 10, (0, 0, 255), 2)

            # Status bar on camera preview
            ble_text = "BLE: CONNECTED" if ble_connected else "BLE: SEARCHING"
            draw_text = "DRAW" if is_drawing else "HOVER"
            status = f"{ble_text} | {draw_text} | Brush: {brush_size} | Thr: {threshold}"
            cv2.putText(cam_preview, status, (15, 32), cv2.FONT_HERSHEY_SIMPLEX, 0.75, (255, 255, 255), 2)

            if homography is None:
                prompt = f"Click corner {len(corners) + 1}/4: TL -> TR -> BR -> BL"
                cv2.putText(cam_preview, prompt, (15, 65), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 255, 255), 2)

            # Project IR dot onto canvas and draw line if drawing is active
            display_canvas = canvas.copy()
            if homography is not None and dot is not None:
                canvas_pt = map_point(dot, homography)
                if is_drawing:
                    if prev_canvas_pt is not None:
                        cv2.line(canvas, prev_canvas_pt, canvas_pt, DRAW_COLOR, brush_size, cv2.LINE_AA)
                        cv2.line(display_canvas, prev_canvas_pt, canvas_pt, DRAW_COLOR, brush_size, cv2.LINE_AA)
                    prev_canvas_pt = canvas_pt
                    cv2.circle(display_canvas, canvas_pt, max(3, brush_size // 2), DRAW_COLOR, -1)
                else:
                    prev_canvas_pt = None
                    cv2.circle(display_canvas, canvas_pt, max(5, brush_size), HOVER_COLOR, 2)
            else:
                prev_canvas_pt = None

            cv2.imshow(cam_win, cam_preview)
            cv2.imshow(draw_win, display_canvas)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord("r"):
                canvas[:] = 0
                prev_canvas_pt = None
                print("[KEY] Canvas cleared.")
            elif key == ord("c"):
                corners = []
                homography = None
                prev_canvas_pt = None
                print("[KEY] Recalibrating — click 4 corners again.")
            elif key in (ord("d"), ord(" ")):
                with state.lock:
                    state.manual_draw = not state.manual_draw
                print(f"[KEY] Manual draw: {'ON' if state.manual_draw else 'OFF'}")
            elif key == ord("["):
                threshold = max(50, threshold - 10)
                print(f"[KEY] Brightness threshold: {threshold}")
            elif key == ord("]"):
                threshold = min(250, threshold + 10)
                print(f"[KEY] Brightness threshold: {threshold}")
    finally:
        stop_event.set()
        cap.release()
        cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
