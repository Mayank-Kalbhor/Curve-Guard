import cameratransform as ct
import numpy as np
import pandas as pd
from pathlib import Path

CALIBRATION_PATH = Path(
    "data/raw/RoundaboutHD/imagesc002/"
    "geo-mapping/cam02_fitted_cam.json"
)

INPUT_PATH = Path(
    "outputs/tracking/"
    "camera02_optimized_road_tracks.csv"
)

OUTPUT_DIR = Path("outputs/calibration")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = (
    OUTPUT_DIR / "camera02_world_tracks.csv"
)

print("=" * 60)
print("PIXEL TO WORLD COORDINATE TRANSFORMATION")
print("=" * 60)

# Initialize and load fitted camera
cam = ct.Camera(
    ct.RectilinearProjection(
        focallength_px=2329.146247858431,
        image=(3840, 2160)
    )
)

cam.load(str(CALIBRATION_PATH))

print("Camera calibration loaded")

# Load optimized road tracking observations
df = pd.read_csv(INPUT_PATH)

print("Input observations:", len(df))
print("Unique track IDs:", df["track_id"].nunique())

# Extract vehicle ground contact points
pixels = df[
    ["ground_x_px", "ground_y_px"]
].to_numpy(dtype=float, copy=True)

# Project image coordinates onto ground plane Z=0
world = np.asarray(
    cam.spaceFromImage(pixels, Z=0),
    dtype=float
)

if world.shape != (len(df), 3):
    raise ValueError(
        f"Unexpected coordinate shape: {world.shape}"
    )

df["world_x_m"] = world[:, 0]
df["world_y_m"] = world[:, 1]
df["world_z_m"] = world[:, 2]

# Check numerical validity
finite = np.isfinite(world).all(axis=1)

# Distance from camera's ground position
df["distance_from_camera_m"] = np.hypot(
    df["world_x_m"] - cam.pos_x_m,
    df["world_y_m"] - cam.pos_y_m
)

# Confirm projected points are in front of camera
reprojected = np.asarray(
    cam.imageFromSpace(world),
    dtype=float
)

reprojection_error = np.linalg.norm(
    reprojected - pixels,
    axis=1
)

df["reprojection_error_px"] = reprojection_error

df["projection_valid"] = (
    finite
    & np.isfinite(reprojected).all(axis=1)
    & (reprojection_error < 2.0)
)

valid = df[df["projection_valid"]].copy()

invalid_count = len(df) - len(valid)

df.to_csv(OUTPUT_PATH, index=False)

print("\n" + "=" * 60)
print("TRANSFORMATION RESULTS")
print("=" * 60)

print("Total observations:", len(df))
print("Numerically valid:", len(valid))
print("Invalid projections:", invalid_count)

if not valid.empty:

    print("\nWorld X range (metres):")
    print(valid["world_x_m"].describe())

    print("\nWorld Y range (metres):")
    print(valid["world_y_m"].describe())

    print("\nDistance from camera (metres):")
    print(
        valid["distance_from_camera_m"].describe()
    )

    print("\nReprojection error (pixels):")
    print(
        valid["reprojection_error_px"].describe()
    )

    print("\nFirst 10 transformed observations:")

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
        ].head(10).to_string(index=False)
    )

print("\nOutput:", OUTPUT_PATH.resolve())
print("\nCOORDINATE TRANSFORMATION COMPLETED")
