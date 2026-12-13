import cv2
import numpy as np

CANVAS_W, CANVAS_H = 1280, 720
BRIGHTNESS_THRESHOLD = 220
SMOOTHING_ALPHA = 0.35

cal_points = []
homography = None
canvas = np.zeros((CANVAS_H, CANVAS_W, 3), dtype=np.uint8)
prev_pt = None
smooth_pt = None
drawing_enabled = True


def mouse_callback(event, x, y, flags, param):
    global cal_points, homography
    if event == cv2.EVENT_LBUTTONDOWN and len(cal_points) < 4:
        cal_points.append([x, y])
        if len(cal_points) == 4:
            src = np.array(cal_points, dtype=np.float32)
            dst = np.array(
                [[0, 0], [CANVAS_W, 0], [CANVAS_W, CANVAS_H], [0, CANVAS_H]],
                dtype=np.float32,
            )
            homography, _ = cv2.findHomography(src, dst)


def find_ir_dot(frame):
    gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
    gray = cv2.GaussianBlur(gray, (7, 7), 0)
    _, thresh = cv2.threshold(gray, BRIGHTNESS_THRESHOLD, 255, cv2.THRESH_BINARY)
    contours, _ = cv2.findContours(thresh, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    largest = max(contours, key=cv2.contourArea)
    if cv2.contourArea(largest) < 4:
        return None
    m = cv2.moments(largest)
    if m["m00"] == 0:
        return None
    return (int(m["m10"] / m["m00"]), int(m["m01"] / m["m00"]))


def main():
    global cal_points, homography, canvas, prev_pt, smooth_pt, drawing_enabled

    cap = cv2.VideoCapture(0)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, 1280)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
    # Lower exposure so only the bright IR dot stands out
    cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
    cap.set(cv2.CAP_PROP_EXPOSURE, -8)

    cv2.namedWindow("Camera View")
    cv2.setMouseCallback("Camera View", mouse_callback)

    while True:
        ret, frame = cap.read()
        if not ret:
            break

        dot = find_ir_dot(frame)
        if dot is not None:
            cv2.circle(frame, dot, 8, (0, 255, 0), 2)

        for i, pt in enumerate(cal_points):
            cv2.circle(frame, tuple(pt), 6, (0, 200, 255), -1)
            cv2.putText(frame, str(i + 1), (pt[0] + 8, pt[1]),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 200, 255), 2)

        display_canvas = canvas.copy()

        if homography is not None and dot is not None:
            pts = np.array([[dot]], dtype=np.float32)
            mapped = cv2.perspectiveTransform(pts, homography)[0][0]
            mx, my = float(mapped[0]), float(mapped[1])

            if 0 <= mx < CANVAS_W and 0 <= my < CANVAS_H:
                if smooth_pt is None:
                    smooth_pt = (mx, my)
                else:
                    smooth_pt = (
                        SMOOTHING_ALPHA * mx + (1 - SMOOTHING_ALPHA) * smooth_pt[0],
                        SMOOTHING_ALPHA * my + (1 - SMOOTHING_ALPHA) * smooth_pt[1],
                    )
                cur = (int(smooth_pt[0]), int(smooth_pt[1]))
                cv2.circle(display_canvas, cur, 6, (0, 255, 180), 2)

                if drawing_enabled:
                    if prev_pt is not None:
                        cv2.line(canvas, prev_pt, cur, (255, 255, 255), 4, cv2.LINE_AA)
                    prev_pt = cur
                else:
                    prev_pt = None
        else:
            prev_pt = None
            smooth_pt = None

        if homography is None:
            cv2.putText(frame, f"Click 4 corners ({len(cal_points)}/4)", (20, 35),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 200, 255), 2)

        cv2.imshow("Camera View", frame)
        cv2.imshow("AirPen Canvas", display_canvas)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key == ord("r"):
            canvas[:] = 0
        elif key in (ord("d"), ord(" ")):
            drawing_enabled = not drawing_enabled
            prev_pt = None
        elif key == ord("c"):
            cal_points.clear()
            homography = None
            prev_pt = None

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
