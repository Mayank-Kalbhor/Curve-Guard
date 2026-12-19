
from pathlib import Path
from zipfile import ZipFile
from collections import Counter
import cv2
import yaml
import time

# ==========================================
# CONFIGURATION
# ==========================================

ROOT = Path("data/raw/RoundaboutHD")
OUTPUT = Path("data/processed/roundabout_yolo")

FRAME_STEP = 10
SAVE_WIDTH = 1280

VEHICLE_CLASSES = {2, 3, 5, 7}

START_TIME = time.time()

# ==========================================
# CREATE OUTPUT DIRECTORIES
# ==========================================

for split in ["train", "val", "test"]:
    (OUTPUT / "images" / split).mkdir(
        parents=True, exist_ok=True
    )
    (OUTPUT / "labels" / split).mkdir(
        parents=True, exist_ok=True
    )

image_counts = Counter()
class_counts = Counter()

# ==========================================
# DATASET SPLITTING
# ==========================================

def get_split(frame_id, total_frames):

    ratio = frame_id / total_frames

    if ratio < 0.70:
        return "train"
    elif ratio < 0.85:
        return "val"
    else:
        return "test"


# ==========================================
# CONVERT BOUNDING BOXES
# ==========================================

def convert_annotation(content, width, height):

    labels = []

    for line in content.splitlines():

        parts = line.strip().split()

        if len(parts) != 6:
            continue

        cls = int(parts[0])

        if cls not in VEHICLE_CLASSES:
            continue

        x1, y1, x2, y2 = map(float, parts[1:5])

        # Keep coordinates inside the image
        x1 = max(0, min(x1, width))
        x2 = max(0, min(x2, width))
        y1 = max(0, min(y1, height))
        y2 = max(0, min(y2, height))

        if x2 <= x1 or y2 <= y1:
            continue

        # Convert XYXY to normalized XYWH
        x_center = ((x1 + x2) / 2) / width
        y_center = ((y1 + y2) / 2) / height

        box_width = (x2 - x1) / width
        box_height = (y2 - y1) / height

        labels.append(
            f"{cls} {x_center:.6f} "
            f"{y_center:.6f} "
            f"{box_width:.6f} "
            f"{box_height:.6f}"
        )

    return labels


# ==========================================
# PROCESS ALL FOUR CAMERAS
# ==========================================

for camera in sorted(ROOT.glob("imagesc*")):

    video_path = camera / "video.mp4"

    zip_path = (
        camera / "detection" / "labels_GT.zip"
    )

    print("\n" + "=" * 55)
    print("Processing:", camera.name)
    print("=" * 55, flush=True)

    cap = cv2.VideoCapture(str(video_path))

    if not cap.isOpened():
        raise RuntimeError(
            f"Cannot open {video_path}"
        )

    total_frames = int(
        cap.get(cv2.CAP_PROP_FRAME_COUNT)
    )

    width = int(
        cap.get(cv2.CAP_PROP_FRAME_WIDTH)
    )

    height = int(
        cap.get(cv2.CAP_PROP_FRAME_HEIGHT)
    )

    save_height = round(
        height * SAVE_WIDTH / width
    )

    saved = 0
    missing = 0

    with ZipFile(zip_path) as archive:

        annotation_files = {
            Path(name).stem: name
            for name in archive.namelist()
            if name.endswith(".txt")
        }

        for frame_id in range(total_frames):

            # Advance video without saving every frame
            if not cap.grab():
                print("Video ended at:", frame_id)
                break

            if frame_id % FRAME_STEP != 0:
                continue

            annotation_key = f"img{frame_id:06d}"

            annotation_path = annotation_files.get(
                annotation_key
            )

            if annotation_path is None:
                missing += 1
                continue

            success, frame = cap.retrieve()

            if not success:
                continue

            content = archive.read(
                annotation_path
            ).decode("utf-8")

            labels = convert_annotation(
                content, width, height
            )

            split = get_split(
                frame_id, total_frames
            )

            filename = (
                f"{camera.name}_{frame_id:06d}"
            )

            image_path = (
                OUTPUT / "images" / split
                / f"{filename}.jpg"
            )

            label_path = (
                OUTPUT / "labels" / split
                / f"{filename}.txt"
            )

            resized = cv2.resize(
                frame,
                (SAVE_WIDTH, save_height),
                interpolation=cv2.INTER_AREA
            )

            success = cv2.imwrite(
                str(image_path),
                resized,
                [cv2.IMWRITE_JPEG_QUALITY, 90]
            )

            if not success:
                raise RuntimeError(
                    f"Failed to save {image_path}"
                )

            label_path.write_text(
                "\n".join(labels),
                encoding="utf-8"
            )

            saved += 1
            image_counts[split] += 1

            for label in labels:
                class_counts[int(label.split()[0])] += 1

            if saved % 100 == 0:
                print(
                    f"{camera.name}: "
                    f"{saved} images saved | "
                    f"Frame {frame_id}/{total_frames}",
                    flush=True
                )

    cap.release()

    print("Camera completed:", camera.name)
    print("Images saved:", saved)
    print("Missing annotations:", missing)


# ==========================================
# GENERATE DATA.YAML
# ==========================================

from ultralytics import YOLO

model = YOLO("models/yolo26n.pt")

data_config = {
    "path": OUTPUT.resolve().as_posix(),
    "train": "images/train",
    "val": "images/val",
    "test": "images/test",
    "nc": len(model.names),
    "names": model.names
}

yaml_path = OUTPUT / "data.yaml"

with yaml_path.open("w", encoding="utf-8") as file:
    yaml.safe_dump(
        data_config,
        file,
        sort_keys=False
    )


# ==========================================
# FINAL SUMMARY
# ==========================================

print("\n" + "=" * 55)
print("DATASET PREPARATION COMPLETED")
print("=" * 55)

for split in ["train", "val", "test"]:
    print(f"{split}: {image_counts[split]} images")

print("Total images:", sum(image_counts.values()))

print("\nClass distribution:")

for cls, count in sorted(class_counts.items()):
    print(f"{model.names[cls]}: {count}")

print("\nDataset YAML:", yaml_path.resolve())

print(
    "Time taken:",
    round((time.time() - START_TIME) / 60, 2),
    "minutes"
)
