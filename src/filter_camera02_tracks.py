import cv2
import json
import numpy as np
import pandas as pd
from pathlib import Path

ROI_PATH = Path("configs/roi/camera02.json")

INPUT_CSV = Path(
    "outputs/tracking/camera02_optimized_tracks.csv"
)

OUTPUT_CSV = Path(
    "outputs/tracking/camera02_optimized_road_tracks.csv"
)

with open(ROI_PATH, "r") as f:
    config = json.load(f)

polygon = np.array(
    config["polygon"],
    dtype=np.int32
)

df = pd.read_csv(INPUT_CSV)

print("=" * 60)
print("ROAD ROI TRACK FILTERING")
print("=" * 60)

print("Camera:", config["camera_id"])
print("Polygon points:", len(polygon))
print("Original observations:", len(df))
print("Original track IDs:", df["track_id"].nunique())

inside_roi = []

for row in df.itertuples(index=False):

    point = (
        float(row.ground_x_px),
        float(row.ground_y_px)
    )

    result = cv2.pointPolygonTest(
        polygon,
        point,
        False
    )

    inside_roi.append(result >= 0)

filtered = df.loc[inside_roi].copy()

filtered.to_csv(OUTPUT_CSV, index=False)

removed = len(df) - len(filtered)

reduction = (
    removed / len(df) * 100
    if len(df) else 0
)

print("\n" + "=" * 60)
print("ROI FILTERING RESULTS")
print("=" * 60)

print("Original observations:", len(df))
print("Road observations:", len(filtered))
print("Excluded observations:", removed)
print(f"Observation reduction: {reduction:.2f}%")

print("\nOriginal track IDs:", df["track_id"].nunique())
print("Remaining track IDs:", filtered["track_id"].nunique())

print("\nRemaining class distribution:")

print(
    filtered["class_name"].value_counts()
)

print("\nOutput:", OUTPUT_CSV.resolve())
print("\nROI FILTERING COMPLETED")

