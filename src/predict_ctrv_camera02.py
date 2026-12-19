import numpy as np
import pandas as pd
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

MOTION_PATH = Path(
    "outputs/motion/camera02_motion_tracks.csv"
)

CV_PATH = Path(
    "outputs/prediction/camera02_cv_predictions.csv"
)

OUTPUT_DIR = Path("outputs/prediction")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

FPS = 15

TURN_WINDOW_SECONDS = 1.0
MIN_TURN_OBSERVATIONS = 5
MIN_TURN_DURATION = 0.4

MIN_SPEED_MPS = 2.0
MAX_TURN_RATE_DEG = 45.0
TURN_DEADBAND_DEG = 2.0
MAX_FRAME_GAP = 3

print("=" * 60)
print("CONSTANT TURN RATE AND VELOCITY PREDICTION")
print("=" * 60)

# ==========================================================
# LOAD MOTION AND BASELINE PREDICTIONS
# ==========================================================

motion = pd.read_csv(MOTION_PATH)
cv = pd.read_csv(CV_PATH)

print("Motion observations:", len(motion))
print("Baseline predictions:", len(cv))

motion = motion.sort_values([
    "camera_id",
    "track_id",
    "segment_id",
    "frame_id"
]).copy()

# Use Cartesian velocity direction to avoid ambiguity
# in compass heading conventions.

motion["theta_rad"] = np.arctan2(
    motion["velocity_y_mps"],
    motion["velocity_x_mps"]
)

motion["turn_rate_rad_s"] = 0.0
motion["turn_status"] = "insufficient_history"

# ==========================================================
# ESTIMATE TURN RATE FROM PAST OBSERVATIONS
# ==========================================================

for _, track in motion.groupby([
    "camera_id",
    "track_id",
    "segment_id"
]):

    track = track.sort_values("frame_id")

    frames = track["frame_id"].to_numpy(dtype=int)
    angles = track["theta_rad"].to_numpy(dtype=float)
    speeds = track["speed_mps"].to_numpy(dtype=float)

    valid = (
        track["speed_valid"].eq(True).to_numpy()
        & np.isfinite(angles)
        & np.isfinite(speeds)
        & (speeds >= MIN_SPEED_MPS)
    )

    indices = track.index.to_numpy()

    for i in range(len(track)):

        idx = indices[i]

        if not valid[i]:

            motion.loc[idx, "turn_status"] = (
                "invalid_motion"
            )

            continue

        # Only use current and historical observations.

        start = np.searchsorted(
            frames,
            frames[i] - TURN_WINDOW_SECONDS * FPS
        )

        selected = np.arange(start, i + 1)

        # Do not estimate turn rate across invalid motion
        # or substantial tracking gaps.

        while len(selected) > 1:

            gaps = np.diff(frames[selected])

            invalid_edges = (
                (gaps > MAX_FRAME_GAP)
                | (~valid[selected[:-1]])
                | (~valid[selected[1:]])
            )

            if not invalid_edges.any():
                break

            last_break = np.where(invalid_edges)[0][-1]

            selected = selected[last_break + 1:]

        if len(selected) < MIN_TURN_OBSERVATIONS:
            continue

        times = (
            frames[selected] - frames[i]
        ) / FPS

        duration = times[-1] - times[0]

        if duration < MIN_TURN_DURATION:
            continue

        headings = np.unwrap(angles[selected])

        # Linear regression of heading against time.

        slope, intercept = np.polyfit(
            times,
            headings,
            1
        )

        if not np.isfinite(slope):
            continue

        turn_deg = np.degrees(slope)

        if abs(turn_deg) > MAX_TURN_RATE_DEG:

            motion.loc[idx, "turn_status"] = (
                "turn_rate_outlier"
            )

            continue

        if abs(turn_deg) < TURN_DEADBAND_DEG:

            motion.loc[idx, "turn_status"] = (
                "straight_motion"
            )

            continue

        motion.loc[idx, "turn_rate_rad_s"] = slope

        motion.loc[idx, "turn_status"] = (
            "valid_turn"
        )

# ==========================================================
# MATCH EXACT BASELINE SOURCE OBSERVATIONS
# ==========================================================

turn_data = motion[[
    "camera_id",
    "frame_id",
    "track_id",
    "segment_id",
    "turn_rate_rad_s",
    "turn_status"
]].rename(columns={
    "frame_id": "source_frame"
})

pred = cv.merge(
    turn_data,
    on=[
        "camera_id",
        "source_frame",
        "track_id",
        "segment_id"
    ],
    how="left",
    validate="many_to_one"
)

assert len(pred) == len(cv)

pred["turn_rate_rad_s"] = (
    pred["turn_rate_rad_s"].fillna(0.0)
)

pred["turn_status"] = (
    pred["turn_status"].fillna("missing_turn_data")
)

pred["turn_rate_deg_s"] = np.degrees(
    pred["turn_rate_rad_s"]
)

# Preserve the original CV predictions.

pred["cv_predicted_x_m"] = pred["predicted_x_m"]
pred["cv_predicted_y_m"] = pred["predicted_y_m"]

# ==========================================================
# CTRV POSITION PREDICTION
# ==========================================================

x = pred["current_x_m"].to_numpy(dtype=float)
y = pred["current_y_m"].to_numpy(dtype=float)

vx = pred["velocity_x_mps"].to_numpy(dtype=float)
vy = pred["velocity_y_mps"].to_numpy(dtype=float)

speed = np.hypot(vx, vy)
theta = np.arctan2(vy, vx)

omega = pred["turn_rate_rad_s"].to_numpy(dtype=float)

t = pred["horizon_seconds"].to_numpy(dtype=float)

# Default to constant velocity.

px = x + vx * t
py = y + vy * t

turning = np.abs(omega) > 1e-6

# Apply curved trajectory equations.

px[turning] = (
    x[turning]
    + speed[turning] / omega[turning]
    * (
        np.sin(
            theta[turning]
            + omega[turning] * t[turning]
        )
        - np.sin(theta[turning])
    )
)

py[turning] = (
    y[turning]
    + speed[turning] / omega[turning]
    * (
        np.cos(theta[turning])
        - np.cos(
            theta[turning]
            + omega[turning] * t[turning]
        )
    )
)

pred["predicted_x_m"] = px
pred["predicted_y_m"] = py

pred["predicted_displacement_m"] = np.hypot(
    px - x,
    py - y
)

pred["prediction_model"] = np.where(
    turning,
    "ctrv",
    "cv_fallback"
)

pred["difference_from_cv_m"] = np.hypot(
    px - pred["cv_predicted_x_m"],
    py - pred["cv_predicted_y_m"]
)

assert np.isfinite(px).all()
assert np.isfinite(py).all()

# ==========================================================
# RESULTS
# ==========================================================

print("\n" + "=" * 60)
print("CTRV PREDICTION RESULTS")
print("=" * 60)

print("Total predictions:", len(pred))

print("\nPrediction model distribution:")
print(pred["prediction_model"].value_counts())

print("\nTurn estimation status:")
print(pred["turn_status"].value_counts())

print("\nTurn rate statistics (degrees/second):")

print(
    pred.loc[
        turning,
        "turn_rate_deg_s"
    ].describe()
)

summary = pred.groupby(
    "horizon_seconds"
).agg(
    predictions=("track_id", "size"),
    unique_track_ids=("track_id", "nunique"),
    mean_displacement_m=(
        "predicted_displacement_m", "mean"
    ),
    mean_difference_from_cv_m=(
        "difference_from_cv_m", "mean"
    ),
    max_difference_from_cv_m=(
        "difference_from_cv_m", "max"
    )
).reset_index()

print("\nPrediction summary:")
print(summary.round(3).to_string(index=False))

print("\nExample curved predictions:")

print(
    pred.loc[turning, [
        "source_frame",
        "track_id",
        "horizon_seconds",
        "turn_rate_deg_s",
        "predicted_x_m",
        "predicted_y_m",
        "difference_from_cv_m"
    ]].head(12).round(3).to_string(index=False)
)

output = OUTPUT_DIR / "camera02_ctrv_predictions.csv"

pred.to_csv(output, index=False)

summary.to_csv(
    OUTPUT_DIR / "camera02_ctrv_prediction_summary.csv",
    index=False
)

print("\nOutput:", output.resolve())

print("\nCTRV PREDICTION COMPLETED")
