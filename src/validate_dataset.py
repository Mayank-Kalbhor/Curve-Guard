
from pathlib import Path
import cv2
import random
from collections import Counter

ROOT = Path("data/processed/roundabout_yolo")
OUTPUT = Path("outputs/dataset_validation")

OUTPUT.mkdir(parents=True, exist_ok=True)

NAMES = {
    2: "Car",
    3: "Motorcycle",
    5: "Bus",
    7: "Truck"
}

COLORS = {
    2: (0, 255, 0),
    3: (0, 255, 255),
    5: (255, 0, 0),
    7: (0, 165, 255)
}

random.seed(42)

errors = 0
counts = Counter()

for split in ["train", "val", "test"]:

    images = sorted(
        (ROOT / "images" / split).glob("*.jpg")
    )

    print(f"\nChecking {split}: {len(images)} images")

    for image_path in images:

        label_path = (
            ROOT / "labels" / split
            / f"{image_path.stem}.txt"
        )

        if not label_path.exists():
            errors += 1
            print("Missing label:", image_path.name)
            continue

        for line in label_path.read_text().splitlines():

            try:
                cls, xc, yc, bw, bh = map(
                    float, line.split()
                )

                if (
                    cls not in NAMES
                    or not (0 <= xc <= 1)
                    or not (0 <= yc <= 1)
                    or not (0 < bw <= 1)
                    or not (0 < bh <= 1)
                    or xc - bw / 2 < -0.000002
                    or yc - bh / 2 < -0.000002
                    or xc + bw / 2 > 1.000002
                    or yc + bh / 2 > 1.000002
                ):
                    errors += 1
                else:
                    counts[int(cls)] += 1

            except ValueError:
                errors += 1

    # Select one image from each camera
    for camera in range(1, 5):

        prefix = f"imagesc{camera:03d}_"

        candidates = [
            p for p in images
            if p.name.startswith(prefix)
        ]

        if not candidates:
            continue

        image_path = random.choice(candidates)

        image = cv2.imread(str(image_path))

        if image is None:
            errors += 1
            continue

        h, w = image.shape[:2]

        label_path = (
            ROOT / "labels" / split
            / f"{image_path.stem}.txt"
        )

        if not label_path.exists():
            continue

        for line in label_path.read_text().splitlines():

            cls, xc, yc, bw, bh = map(
                float, line.split()
            )

            cls = int(cls)

            x1 = int((xc - bw / 2) * w)
            y1 = int((yc - bh / 2) * h)
            x2 = int((xc + bw / 2) * w)
            y2 = int((yc + bh / 2) * h)

            color = COLORS.get(cls, (255, 255, 255))

            cv2.rectangle(
                image, (x1, y1), (x2, y2),
                color, 2
            )

            cv2.putText(
                image,
                NAMES.get(cls, str(cls)),
                (x1, max(15, y1 - 5)),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.45, color, 1
            )

        output_path = (
            OUTPUT / f"{split}_{image_path.name}"
        )

        cv2.imwrite(str(output_path), image)

        print("Saved preview:", output_path.name)

print("\n" + "=" * 50)
print("DATASET VALIDATION COMPLETED")
print("=" * 50)

print("Annotation errors:", errors)

for cls, count in sorted(counts.items()):
    print(f"{NAMES[cls]}: {count}")

print("Total valid annotations:", sum(counts.values()))
print("Preview folder:", OUTPUT.resolve())
