import numpy as np
import pandas as pd
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

INPUT_PATH = Path(
    "outputs/motion/camera02_motion_tracks.csv"
)

OUTPUT_DIR = Path("outputs/prediction")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "camera02_cv_predictions.csv"

HORIZONS = [1.0, 2.0, 3.0, 5.0]
FPS = 15

print("=" * 60)
print("CONSTANT VELOCITY TRAJECTORY PREDICTION")
print("=" * 60)

# ==========================================================
# LOAD MOTION OBSERVATIONS
# ==========================================================

df = pd.read_csv(INPUT_PATH)

print("Total motion observations:", len(df))
print("Total track IDs:", df["track_id"].nunique())

required_columns = [
    "world_x_m",
    "world_y_m",
    "velocity_x_mps",
    "velocity_y_mps"
]

ready = df[
    df["prediction_ready"].eq(True)
].copy()

ready = ready[
    np.isfinite(
        ready[required_columns].to_numpy(dtype=float)
    ).all(axis=1)
].copy()

ready = ready.sort_values(
    ["frame_id", "track_id"]
)

if ready.empty:
    raise RuntimeError("No prediction-ready observations.")

print("Prediction-ready observations:", len(ready))
print("Prediction-ready track IDs:",
      ready["track_id"].nunique())

print("\nReliability distribution:")
print(ready["motion_reliability"].value_counts())

# ==========================================================
# GENERATE FUTURE POSITIONS
# ==========================================================

predictions = []

for horizon in HORIZONS:

    result = ready[[
        "camera_id",
        "frame_id",
        "timestamp_seconds",
        "track_id",
        "segment_id",
        "class_name",
        "world_x_m",
        "world_y_m",
        "velocity_x_mps",
        "velocity_y_mps",
        "speed_kmh",
        "heading_deg",
        "motion_reliability",
        "fit_residual_m",
        "distance_from_camera_m"
    ]].copy()

    result = result.rename(columns={
        "frame_id": "source_frame",
        "timestamp_seconds": "source_timestamp",
        "world_x_m": "current_x_m",
        "world_y_m": "current_y_m"
    })

    result["prediction_model"] = "constant_velocity"

    result["horizon_seconds"] = horizon

    result["target_frame"] = (
        result["source_frame"]
        + round(horizon * FPS)
    )

    result["target_timestamp"] = (
        result["target_frame"] / FPS
    )

    result["predicted_x_m"] = (
        result["current_x_m"]
        + result["velocity_x_mps"] * horizon
    )

    result["predicted_y_m"] = (
        result["current_y_m"]
        + result["velocity_y_mps"] * horizon
    )

    result["predicted_displacement_m"] = np.hypot(
        result["predicted_x_m"]
        - result["current_x_m"],

        result["predicted_y_m"]
        - result["current_y_m"]
    )

    predictions.append(result)

    print(
        f"Horizon {horizon:.1f}s: "
        f"{len(result)} predictions"
    )

# ==========================================================
# COMBINE AND VALIDATE
# ==========================================================

output = pd.concat(
    predictions,
    ignore_index=True
)

output = output.sort_values([
    "source_frame",
    "track_id",
    "horizon_seconds"
])

assert len(output) == len(ready) * len(HORIZONS)

assert np.isfinite(
    output[[
        "predicted_x_m",
        "predicted_y_m"
    ]].to_numpy()
).all()

assert (
    output["target_frame"] > output["source_frame"]
).all()

# ==========================================================
# SUMMARY
# ==========================================================

summary = output.groupby(
    "horizon_seconds"
).agg(
    predictions=("track_id", "size"),
    unique_track_ids=("track_id", "nunique"),
    mean_displacement_m=(
        "predicted_displacement_m", "mean"
    ),
    median_displacement_m=(
        "predicted_displacement_m", "median"
    ),
    max_displacement_m=(
        "predicted_displacement_m", "max"
    )
).reset_index()

print("\n" + "=" * 60)
print("TRAJECTORY PREDICTION RESULTS")
print("=" * 60)

print("Total predictions:", len(output))

print("\nPrediction summary:")
print(summary.round(3).to_string(index=False))

print("\nFirst 12 predictions:")

print(output[[
    "source_frame",
    "track_id",
    "horizon_seconds",
    "current_x_m",
    "current_y_m",
    "predicted_x_m",
    "predicted_y_m",
    "predicted_displacement_m"
]].head(12).round(3).to_string(index=False))

# ==========================================================
# SAVE RESULTS
# ==========================================================

output.to_csv(
    OUTPUT_PATH,
    index=False
)

summary.to_csv(
    OUTPUT_DIR / "camera02_cv_prediction_summary.csv",
    index=False
)

print("\nOutput:", OUTPUT_PATH.resolve())

print("\nTRAJECTORY PREDICTION COMPLETED")
