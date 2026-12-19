import json
import yaml
import cameratransform as ct
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

BASE = Path(
    "data/raw/RoundaboutHD/imagesc002/geo-mapping"
)

JSON_PATH = BASE / "cam02_fitted_cam.json"
YAML_PATH = BASE / "cam02.yaml"

TRACKS_PATH = Path(
    "outputs/calibration/camera02_world_tracks.csv"
)

OUTPUT = Path("outputs/calibration")
OUTPUT.mkdir(parents=True, exist_ok=True)

print("=" * 60)
print("CAMERA CALIBRATION VALIDATION")
print("=" * 60)

# Load calibration
with open(JSON_PATH, "r") as f:
    params = json.load(f)

with open(YAML_PATH, "r") as f:
    config = yaml.safe_load(f)

cam = ct.Camera(
    ct.RectilinearProjection(
        focallength_px=2329.146247858431,
        image=(3840, 2160)
    )
)

cam.load(str(JSON_PATH))

print("Camera calibration loaded")

# Reference GPS origin
lat0 = params["gps_lat"]
lon0 = params["gps_lon"]

EARTH_RADIUS = 6371000.0

def gps_to_local(lat, lon):
    """Approximate local east/north coordinates in metres."""

    x = (
        EARTH_RADIUS
        * np.radians(lon - lon0)
        * np.cos(np.radians(lat0))
    )

    y = (
        EARTH_RADIUS
        * np.radians(lat - lat0)
    )

    return x, y


# Validate reference landmarks
results = []

for i, landmark in enumerate(
    config["landmarks"], start=1
):
    pixel, gps = landmark

    px, py = pixel
    lat, lon, elevation = gps

    reference_x, reference_y = gps_to_local(
        lat, lon
    )

    predicted = np.asarray(
        cam.spaceFromImage(
            np.array([[px, py]], dtype=float),
            Z=elevation
        )
    ).reshape(-1, 3)[0]

    predicted_x = predicted[0]
    predicted_y = predicted[1]

    error = np.hypot(
        predicted_x - reference_x,
        predicted_y - reference_y
    )

    results.append({
        "landmark_id": i,
        "pixel_x": px,
        "pixel_y": py,
        "reference_x_m": reference_x,
        "reference_y_m": reference_y,
        "predicted_x_m": predicted_x,
        "predicted_y_m": predicted_y,
        "elevation_m": elevation,
        "error_m": error
    })

landmarks = pd.DataFrame(results)

landmarks.to_csv(
    OUTPUT / "camera02_landmark_validation.csv",
    index=False
)

errors = landmarks["error_m"].to_numpy()

print("\nLANDMARK VALIDATION RESULTS")
print("-" * 60)

print(landmarks.round(3).to_string(index=False))

print("\nTotal landmarks:", len(landmarks))
print("Finite landmark errors:", np.isfinite(errors).sum())

if np.isfinite(errors).all():
    print("Mean error:", round(np.mean(errors), 3), "m")
    print("Median error:", round(np.median(errors), 3), "m")
    print("RMSE:", round(np.sqrt(np.mean(errors**2)), 3), "m")
    print("Maximum error:", round(np.max(errors), 3), "m")
else:
    print("WARNING: Non-finite landmark projections")

# Plot reference vs projected landmarks
fig, ax = plt.subplots(figsize=(12, 9))

ax.scatter(
    landmarks["reference_x_m"],
    landmarks["reference_y_m"],
    c="green",
    s=80,
    label="GPS reference"
)

ax.scatter(
    landmarks["predicted_x_m"],
    landmarks["predicted_y_m"],
    c="red",
    marker="x",
    s=80,
    label="Camera projection"
)

for _, row in landmarks.iterrows():

    ax.plot(
        [
            row["reference_x_m"],
            row["predicted_x_m"]
        ],
        [
            row["reference_y_m"],
            row["predicted_y_m"]
        ],
        color="gray",
        linestyle="--",
        alpha=0.7
    )

    ax.annotate(
        str(int(row["landmark_id"])),
        (
            row["reference_x_m"],
            row["reference_y_m"]
        )
    )

ax.scatter(
    0, 0,
    marker="^",
    c="black",
    s=150,
    label="Camera origin"
)

ax.set_title("Camera 02 - Landmark Validation")
ax.set_xlabel("Local X (metres)")
ax.set_ylabel("Local Y (metres)")
ax.set_aspect("equal")
ax.grid(alpha=0.3)
ax.legend()

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_landmark_validation.png",
    dpi=180
)

plt.close(fig)

# Load transformed vehicle tracks
tracks = pd.read_csv(TRACKS_PATH)

valid = tracks[
    tracks["projection_valid"] == True
].copy()

invalid = tracks[
    tracks["projection_valid"] == False
].copy()

print("\nVEHICLE PROJECTION ANALYSIS")
print("-" * 60)

print("Total observations:", len(tracks))
print("Valid observations:", len(valid))
print("Invalid observations:", len(invalid))

print(
    "Valid unique track IDs:",
    valid["track_id"].nunique()
)

invalid.to_csv(
    OUTPUT / "camera02_invalid_projections.csv",
    index=False
)

print("\nInvalid projection error statistics:")

print(
    invalid["reprojection_error_px"].describe()
)

print("\nInvalid pixel position statistics:")

print(
    invalid[
        ["ground_x_px", "ground_y_px"]
    ].describe()
)

# Plot valid vehicle trajectories
fig, ax = plt.subplots(figsize=(15, 12))

for track_id, group in valid.groupby("track_id"):

    group = group.sort_values("frame_id")

    if len(group) < 5:
        continue

    # Avoid connecting large temporal gaps
    segments = (
        group["frame_id"].diff().fillna(0) > 3
    ).cumsum()

    for _, segment in group.groupby(segments):

        ax.plot(
            segment["world_x_m"],
            segment["world_y_m"],
            linewidth=1.2,
            alpha=0.7
        )

ax.scatter(
    0, 0,
    c="black",
    marker="^",
    s=200,
    label="Camera 02"
)

ax.set_title(
    "Camera 02 - Bird's-Eye Vehicle Trajectories"
)

ax.set_xlabel("World X (metres)")
ax.set_ylabel("World Y (metres)")
ax.set_aspect("equal")
ax.grid(alpha=0.3)
ax.legend()

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_world_trajectories.png",
    dpi=200
)

plt.close(fig)

# Plot valid and invalid image positions
fig, ax = plt.subplots(figsize=(16, 9))

ax.scatter(
    valid["ground_x_px"],
    valid["ground_y_px"],
    s=3,
    c="green",
    alpha=0.4,
    label="Valid projections"
)

ax.scatter(
    invalid["ground_x_px"],
    invalid["ground_y_px"],
    s=8,
    c="red",
    alpha=0.7,
    label="Invalid projections"
)

ax.set_xlim(0, 3840)
ax.set_ylim(2160, 0)
ax.set_aspect("equal")
ax.set_title("Camera 02 - Projection Validity")
ax.set_xlabel("Image X (pixels)")
ax.set_ylabel("Image Y (pixels)")
ax.legend()

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_projection_validity.png",
    dpi=180
)

plt.close(fig)

print("\nGenerated validation files:")

for name in [
    "camera02_landmark_validation.csv",
    "camera02_landmark_validation.png",
    "camera02_world_trajectories.png",
    "camera02_invalid_projections.csv",
    "camera02_projection_validity.png"
]:
    print(OUTPUT / name)

print("\nCALIBRATION VALIDATION COMPLETED")
