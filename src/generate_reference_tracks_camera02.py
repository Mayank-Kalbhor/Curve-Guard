import json
import cv2
import numpy as np
import pandas as pd
import cameratransform as ct
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

GT_PATH = Path(
    "data/raw/RoundaboutHD/imagesc002/SCT/SCT_GT.txt"
)

CALIBRATION_PATH = Path(
    "data/raw/RoundaboutHD/imagesc002/"
    "geo-mapping/cam02_fitted_cam.json"
)

ROI_PATH = Path("configs/roi/camera02.json")

OUTPUT_DIR = Path("outputs/speed_validation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "camera02_reference_world_tracks.csv"

FPS = 15
MAX_FRAMES = 900
MAX_REPROJECTION_ERROR = 2.0

CLASS_NAMES = {
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck"
}

print("=" * 60)
print("REFERENCE WORLD TRAJECTORY GENERATION")
print("=" * 60)

# ==========================================================
# LOAD GROUND TRUTH
# ==========================================================

df = pd.read_csv(
    GT_PATH,
    sep=r"\s+",
    header=None,
    names=[
        "frame_id",
        "track_id",
        "x1",
        "y1",
        "x2",
        "y2",
        "class_id"
    ]
)

# Dataset frames are 1-based.
# Our prediction frames are 0-based.

df["frame_id"] = df["frame_id"] - 1

df = df[
    (df["frame_id"] >= 0)
    & (df["frame_id"] < MAX_FRAMES)
].copy()

print("Ground truth observations:", len(df))
print("Ground truth track IDs:", df["track_id"].nunique())

df["camera_id"] = "camera02"

df["timestamp_seconds"] = (
    df["frame_id"] / FPS
).round(4)

df["class_name"] = (
    df["class_id"]
    .map(CLASS_NAMES)
    .fillna("unknown")
)

# ==========================================================
# COMPUTE GROUND CONTACT POINTS
# ==========================================================

df["ground_x_px"] = (
    df["x1"] + df["x2"]
) / 2

df["ground_y_px"] = df["y2"]

# ==========================================================
# APPLY SAME ROAD ROI
# ==========================================================

with open(ROI_PATH, "r") as f:
    roi_config = json.load(f)

polygon = np.asarray(
    roi_config["polygon"],
    dtype=np.float32
).reshape(-1, 1, 2)

inside_roi = []

for x, y in df[
    ["ground_x_px", "ground_y_px"]
].to_numpy():

    result = cv2.pointPolygonTest(
        polygon,
        (float(x), float(y)),
        False
    )

    inside_roi.append(result >= 0)

df = df[np.asarray(inside_roi)].copy()

df = df.reset_index(drop=True)

print("\nRoad ROI observations:", len(df))
print("Road ROI track IDs:", df["track_id"].nunique())

# ==========================================================
# LOAD CAMERA CALIBRATION
# ==========================================================

cam = ct.Camera(
    ct.RectilinearProjection(
        focallength_px=2329.146247858431,
        image=(3840, 2160)
    )
)

cam.load(str(CALIBRATION_PATH))

print("\nCamera calibration loaded")

# ==========================================================
# PIXEL TO WORLD TRANSFORMATION
# ==========================================================

pixels = df[
    ["ground_x_px", "ground_y_px"]
].to_numpy(dtype=float, copy=True)

world = np.asarray(
    cam.spaceFromImage(pixels, Z=0),
    dtype=float
)

if world.shape != (len(df), 3):

    raise ValueError(
        f"Unexpected world coordinate shape: {world.shape}"
    )

df["world_x_m"] = world[:, 0]
df["world_y_m"] = world[:, 1]
df["world_z_m"] = world[:, 2]

df["distance_from_camera_m"] = np.hypot(
    df["world_x_m"] - cam.pos_x_m,
    df["world_y_m"] - cam.pos_y_m
)

# ==========================================================
# VALIDATE PROJECTIONS
# ==========================================================

reprojected = np.asarray(
    cam.imageFromSpace(world),
    dtype=float
)

error = np.linalg.norm(
    reprojected - pixels,
    axis=1
)

df["reprojection_error_px"] = error

df["projection_valid"] = (
    np.isfinite(world).all(axis=1)
    & np.isfinite(reprojected).all(axis=1)
    & (error < MAX_REPROJECTION_ERROR)
)

valid = df[df["projection_valid"]].copy()

# Preserve all observations for coverage evaluation.

df = df.sort_values(
    ["track_id", "frame_id"]
)

df.to_csv(OUTPUT_PATH, index=False)

# ==========================================================
# RESULTS
# ==========================================================

print("\n" + "=" * 60)
print("REFERENCE TRANSFORMATION RESULTS")
print("=" * 60)

print("Total road observations:", len(df))
print("Valid projections:", len(valid))
print("Invalid projections:", len(df) - len(valid))

if len(df) > 0:

    print(
        "Valid projection percentage:",
        round(len(valid) / len(df) * 100, 2)
    )

print("Valid reference track IDs:", valid["track_id"].nunique())

print("\nReference distance statistics:")

print(
    valid["distance_from_camera_m"].describe()
)

print("\nReference reprojection error statistics:")

print(
    valid["reprojection_error_px"].describe()
)

print("\nFirst 10 valid reference observations:")

print(
    valid[
        [
            "frame_id",
            "track_id",
            "ground_x_px",
            "ground_y_px",
            "world_x_m",
            "world_y_m",
            "distance_from_camera_m"
        ]
    ].head(10).round(4).to_string(index=False)
)

print("\nOutput:", OUTPUT_PATH.resolve())

print("\nREFERENCE TRAJECTORY GENERATION COMPLETED")
