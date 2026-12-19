
from ultralytics import YOLO
from pathlib import Path
from collections import defaultdict
import cv2
import numpy as np
import csv
import time

# ==========================================
# CONFIGURATION
# ==========================================

MODEL = "models/roundabout_yolo26n_v1.pt"

VIDEO = (
    "data/raw/RoundaboutHD/"
    "imagesc002/video.mp4"
)

OUTPUT = Path("outputs/tracking")
OUTPUT.mkdir(parents=True, exist_ok=True)

MAX_SECONDS = 60
CONFIDENCE = 0.10
IMAGE_SIZE = 960
SAVE_WIDTH = 1280
TRAIL_LENGTH = 30

CLASSES = [2, 3, 5, 7]

# ==========================================
# LOAD MODEL AND VIDEO
# ==========================================

model = YOLO(MODEL)

cap = cv2.VideoCapture(VIDEO)

if not cap.isOpened():
    raise RuntimeError("Cannot open input video")

fps = cap.get(cv2.CAP_PROP_FPS)
width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

if fps <= 0:
    raise RuntimeError("Invalid video FPS")

save_height = round(height * SAVE_WIDTH / width)

max_frames = min(
    int(fps * MAX_SECONDS),
    int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
)

video_path = OUTPUT / "camera02_optimized.mp4"
csv_path = OUTPUT / "camera02_optimized_tracks.csv"

writer = cv2.VideoWriter(
    str(video_path),
    cv2.VideoWriter_fourcc(*"mp4v"),
    fps,
    (SAVE_WIDTH, save_height)
)

if not writer.isOpened():
    cap.release()
    raise RuntimeError("Cannot create output video")

track_history = defaultdict(list)
unique_ids = set()

frame_id = 0
total_detections = 0
start_time = time.time()

print("=" * 60)
print("BLIND CORNER AI - VEHICLE TRACKING")
print("=" * 60)

print("Model:", MODEL)
print("Video FPS:", fps)
print("Frames to process:", max_frames)
print("Tracker: ByteTrack")
print("Processing started...\n", flush=True)

# ==========================================
# PROCESS VIDEO
# ==========================================

with csv_path.open(
    "w", newline="", encoding="utf-8"
) as csv_file:

    csv_writer = csv.writer(csv_file)

    csv_writer.writerow([
        "camera_id",
        "frame_id",
        "timestamp_seconds",
        "track_id",
        "class_id",
        "class_name",
        "confidence",
        "x1",
        "y1",
        "x2",
        "y2",
        "ground_x_px",
        "ground_y_px"
    ])

    try:

        while frame_id < max_frames:

            success, frame = cap.read()

            if not success:
                break

            result = model.track(
                frame,
                persist=True,
                tracker="configs/bytetrack_custom.yaml",
                device=0,
                half=True,
                imgsz=IMAGE_SIZE,
                conf=CONFIDENCE,
                classes=CLASSES,
                verbose=False
            )[0]

            annotated = cv2.resize(
                frame,
                (SAVE_WIDTH, save_height)
            )

            sx = SAVE_WIDTH / width
            sy = save_height / height

            active_ids = set()

            if (
                result.boxes is not None
                and result.boxes.id is not None
            ):

                boxes = result.boxes.xyxy.cpu().numpy()

                ids = (
                    result.boxes.id
                    .int().cpu().tolist()
                )

                classes = (
                    result.boxes.cls
                    .int().cpu().tolist()
                )

                scores = (
                    result.boxes.conf
                    .cpu().tolist()
                )

                for box, track_id, cls, score in zip(
                    boxes, ids, classes, scores
                ):

                    x1, y1, x2, y2 = map(float, box)

                    # Approximate road contact point
                    gx = (x1 + x2) / 2
                    gy = y2

                    unique_ids.add(track_id)
                    active_ids.add(track_id)

                    total_detections += 1

                    csv_writer.writerow([
                        "camera02",
                        frame_id,
                        round(frame_id / fps, 4),
                        track_id,
                        cls,
                        model.names[cls],
                        round(score, 4),
                        round(x1, 2),
                        round(y1, 2),
                        round(x2, 2),
                        round(y2, 2),
                        round(gx, 2),
                        round(gy, 2)
                    ])

                    point = (
                        int(gx * sx),
                        int(gy * sy)
                    )

                    history = track_history[track_id]
                    history.append(point)

                    if len(history) > TRAIL_LENGTH:
                        history.pop(0)

                    color = (
                        int(track_id * 37 % 200 + 55),
                        int(track_id * 67 % 200 + 55),
                        int(track_id * 97 % 200 + 55)
                    )

                    p1 = (
                        int(x1 * sx),
                        int(y1 * sy)
                    )

                    p2 = (
                        int(x2 * sx),
                        int(y2 * sy)
                    )

                    cv2.rectangle(
                        annotated, p1, p2, color, 2
                    )

                    label = (
                        f"ID {track_id} "
                        f"{model.names[cls]} "
                        f"{score:.2f}"
                    )

                    cv2.putText(
                        annotated,
                        label,
                        (p1[0], max(15, p1[1] - 7)),
                        cv2.FONT_HERSHEY_SIMPLEX,
                        0.45,
                        color,
                        2
                    )

                    cv2.circle(
                        annotated, point,
                        4, (0, 0, 255), -1
                    )

                    if len(history) > 1:

                        points = np.array(
                            history, dtype=np.int32
                        ).reshape((-1, 1, 2))

                        cv2.polylines(
                            annotated,
                            [points],
                            False,
                            color,
                            2
                        )

            cv2.rectangle(
                annotated,
                (10, 10), (460, 110),
                (20, 20, 20), -1
            )

            status = [
                "BLIND CORNER AI - CAMERA 02",
                f"Active tracks: {len(active_ids)}",
                f"Total track IDs: {len(unique_ids)}",
                f"Time: {frame_id / fps:.1f}s"
            ]

            for i, text in enumerate(status):

                cv2.putText(
                    annotated,
                    text,
                    (20, 30 + i * 22),
                    cv2.FONT_HERSHEY_SIMPLEX,
                    0.5,
                    (255, 255, 255),
                    1
                )

            writer.write(annotated)

            frame_id += 1

            if frame_id % 100 == 0:

                elapsed = time.time() - start_time

                print(
                    f"Frame {frame_id}/{max_frames} | "
                    f"Track IDs: {len(unique_ids)} | "
                    f"Processing FPS: "
                    f"{frame_id / elapsed:.1f}",
                    flush=True
                )

    finally:
        cap.release()
        writer.release()

# ==========================================
# FINAL RESULTS
# ==========================================

elapsed = time.time() - start_time

print("\n" + "=" * 60)
print("VEHICLE TRACKING COMPLETED")
print("=" * 60)

print("Frames processed:", frame_id)
print("Unique track IDs:", len(unique_ids))
print("Tracked observations:", total_detections)
print("Processing time:", round(elapsed, 2), "seconds")
print("Average processing FPS:", round(frame_id / elapsed, 2))
print("Output video:", video_path.resolve())
print("Tracking CSV:", csv_path.resolve())


