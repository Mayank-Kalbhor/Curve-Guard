import cv2
import json
import numpy as np
from pathlib import Path

CAMERA_ID = "camera02"

VIDEO_PATH = Path(
    "data/raw/RoundaboutHD/imagesc002/video.mp4"
)

OUTPUT_DIR = Path("configs/roi")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

PREVIEW_WIDTH = 1280
PREVIEW_HEIGHT = 720

points = []

cap = cv2.VideoCapture(str(VIDEO_PATH))
success, frame = cap.read()
cap.release()

if not success:
    raise RuntimeError("Cannot read video frame")

height, width = frame.shape[:2]

preview = cv2.resize(
    frame,
    (PREVIEW_WIDTH, PREVIEW_HEIGHT)
)

WINDOW = "Road ROI Selector"


def mouse_callback(event, x, y, flags, param):

    if event == cv2.EVENT_LBUTTONDOWN:
        points.append((x, y))
        print(f"Point added: {x}, {y}")

    elif event == cv2.EVENT_RBUTTONDOWN:
        if points:
            points.pop()


cv2.namedWindow(WINDOW, cv2.WINDOW_AUTOSIZE)
cv2.setMouseCallback(WINDOW, mouse_callback)

print("=" * 55)
print("ROAD ROI SELECTOR")
print("=" * 55)
print("Left click  : Add polygon point")
print("Right click : Undo last point")
print("R           : Reset polygon")
print("S           : Save polygon")
print("ESC         : Exit")
print("=" * 55)

while True:

    display = preview.copy()

    if len(points) >= 3:

        overlay = display.copy()

        polygon = np.array(
            points, dtype=np.int32
        )

        cv2.fillPoly(
            overlay, [polygon], (0, 255, 0)
        )

        display = cv2.addWeighted(
            overlay, 0.25,
            display, 0.75, 0
        )

    if len(points) >= 2:

        cv2.polylines(
            display,
            [np.array(points, dtype=np.int32)],
            len(points) >= 3,
            (0, 255, 0),
            2
        )

    for i, point in enumerate(points):

        cv2.circle(
            display, point, 5,
            (0, 0, 255), -1
        )

        cv2.putText(
            display,
            str(i + 1),
            (point[0] + 7, point[1] - 7),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.5, (255, 255, 255), 1
        )

    cv2.rectangle(
        display, (0, 0),
        (1280, 32), (0, 0, 0), -1
    )

    cv2.putText(
        display,
        "Click road boundary | S: Save | R: Reset | Right click: Undo",
        (10, 22),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.55, (255, 255, 255), 1
    )

    cv2.imshow(WINDOW, display)

    key = cv2.waitKey(20) & 0xFF

    if key == ord("r"):
        points.clear()

    elif key == ord("s"):

        if len(points) < 3:
            print("Select at least 3 points.")
            continue

        original_points = [
            [
                round(x * width / PREVIEW_WIDTH),
                round(y * height / PREVIEW_HEIGHT)
            ]
            for x, y in points
        ]

        config = {
            "camera_id": CAMERA_ID,
            "image_width": width,
            "image_height": height,
            "polygon": original_points
        }

        output = OUTPUT_DIR / f"{CAMERA_ID}.json"

        with open(output, "w") as f:
            json.dump(config, f, indent=4)

        cv2.imwrite(
            str(OUTPUT_DIR / f"{CAMERA_ID}_roi.jpg"),
            display
        )

        print("\nROI SAVED SUCCESSFULLY")
        print("Polygon points:", len(points))
        print("Configuration:", output.resolve())

        break

    elif key == 27:
        break

cv2.destroyAllWindows()
