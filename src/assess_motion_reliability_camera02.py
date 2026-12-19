import json
import numpy as np
import pandas as pd
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

CONFIG_PATH = Path(
    "configs/motion_reliability.json"
)

INPUT_PATH = Path(
    "outputs/speed/camera02_speed_tracks.csv"
)

OUTPUT_DIR = Path("outputs/motion")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = (
    OUTPUT_DIR / "camera02_motion_tracks.csv"
)

with open(CONFIG_PATH, "r") as f:
    config = json.load(f)

FPS = config["fps"]

print("=" * 60)
print("VEHICLE MOTION RELIABILITY ASSESSMENT")
print("=" * 60)

# ==========================================================
# LOAD SPEED ESTIMATES
# ==========================================================

df = pd.read_csv(INPUT_PATH)

df = df.sort_values(
    ["camera_id", "track_id", "frame_id"]
).reset_index(drop=True)

print("Input observations:", len(df))
print("Unique track IDs:", df["track_id"].nunique())

# ==========================================================
# TRACK CONTINUITY
# ==========================================================

keys = ["camera_id", "track_id"]

df["frame_gap"] = (
    df.groupby(keys)["frame_id"].diff()
)

df["new_segment"] = (
    df["frame_gap"].isna()
    | (
        df["frame_gap"]
        > config["maximum_frame_gap"]
    )
    | (df["frame_gap"] <= 0)
)

df["segment_id"] = (
    df.groupby(keys)["new_segment"].cumsum()
)

segment_keys = keys + ["segment_id"]

df["segment_start_frame"] = (
    df.groupby(segment_keys)["frame_id"]
    .transform("min")
)

df["track_history_seconds"] = (
    df["frame_id"] - df["segment_start_frame"]
) / FPS

# ==========================================================
# DISTANCE CLASSIFICATION
# ==========================================================

distance = df["distance_from_camera_m"]

df["distance_zone"] = np.select(
    [
        distance.between(
            0, config["preferred_distance_m"]
        ),
        distance.between(
            config["preferred_distance_m"],
            config["maximum_reliable_distance_m"],
            inclusive="right"
        ),
        distance.between(
            config["maximum_reliable_distance_m"],
            config["maximum_caution_distance_m"],
            inclusive="right"
        ),
        distance > config["maximum_caution_distance_m"]
    ],
    [
        "preferred",
        "reliable_range",
        "caution",
        "out_of_range"
    ],
    default="unknown"
)

# ==========================================================
# VALIDITY CHECKS
# ==========================================================

df["valid_speed_measurement"] = (
    df["speed_valid"].eq(True)
    & np.isfinite(df["speed_kmh"])
    & (df["speed_kmh"] >= 0)
)

df["valid_position_measurement"] = (
    np.isfinite(df["world_x_m"])
    & np.isfinite(df["world_y_m"])
    & np.isfinite(distance)
    & (distance >= 0)
)

df["valid_trajectory_fit"] = (
    np.isfinite(df["fit_residual_m"])
    & (
        df["fit_residual_m"]
        <= config["maximum_fit_residual_m"]
    )
)

df["sufficient_history"] = (
    df["track_history_seconds"]
    >= config["minimum_track_history_seconds"]
)

df["heading_reliable"] = (
    df["valid_speed_measurement"]
    & np.isfinite(df["heading_deg"])
    & (
        df["speed_kmh"]
        >= config["minimum_heading_speed_kmh"]
    )
)

# ==========================================================
# MOTION RELIABILITY CLASSIFICATION
# ==========================================================

df["motion_reliability"] = np.select(
    [
        ~df["valid_position_measurement"],

        ~df["valid_speed_measurement"],

        distance > config[
            "maximum_caution_distance_m"
        ],

        ~df["valid_trajectory_fit"],

        ~df["sufficient_history"],

        distance > config[
            "maximum_reliable_distance_m"
        ],

        (
            distance <= config[
                "preferred_distance_m"
            ]
        )
        & (
            df["fit_residual_m"]
            <= config[
                "preferred_fit_residual_m"
            ]
        )
    ],
    [
        "invalid_position",
        "invalid_speed",
        "out_of_range",
        "unstable_trajectory",
        "insufficient_history",
        "low",
        "high"
    ],
    default="medium"
)

# Candidate motion estimates for prediction.
# This is not a road-safety certification.

df["prediction_ready"] = (
    df["motion_reliability"].isin(
        ["high", "medium"]
    )
    & df["heading_reliable"]
)

# ==========================================================
# SAVE ALL OBSERVATIONS
# ==========================================================

df.to_csv(OUTPUT_PATH, index=False)

# ==========================================================
# SUMMARY
# ==========================================================

print("\n" + "=" * 60)
print("MOTION RELIABILITY RESULTS")
print("=" * 60)

print("\nDistance zone distribution:")

print(
    df["distance_zone"]
    .value_counts()
    .to_string()
)

print("\nMotion reliability distribution:")

print(
    df["motion_reliability"]
    .value_counts()
    .to_string()
)

ready = df[df["prediction_ready"]]

print("\nPrediction-ready observations:", len(ready))

print(
    "Prediction-ready percentage:",
    round(len(ready) / len(df) * 100, 2)
)

print(
    "Prediction-ready track IDs:",
    ready["track_id"].nunique()
)

if not ready.empty:

    print("\nPrediction-ready speed statistics:")

    print(ready["speed_kmh"].describe())

    print("\nPrediction-ready distance statistics:")

    print(
        ready["distance_from_camera_m"].describe()
    )

    print("\nPrediction-ready fit residual statistics:")

    print(
        ready["fit_residual_m"].describe()
    )

summary = (
    df.groupby("motion_reliability")
    .agg(
        observations=("track_id", "size"),
        unique_track_ids=("track_id", "nunique"),
        mean_speed_kmh=("speed_kmh", "mean"),
        mean_distance_m=(
            "distance_from_camera_m", "mean"
        )
    )
    .reset_index()
)

summary.to_csv(
    OUTPUT_DIR / "camera02_reliability_summary.csv",
    index=False
)

print("\nReliability summary:")

print(summary.round(3).to_string(index=False))

print("\nOutput:", OUTPUT_PATH.resolve())

print("\nMOTION RELIABILITY ASSESSMENT COMPLETED")
