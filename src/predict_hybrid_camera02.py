
import numpy as np
import pandas as pd
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

INPUT_PATH = Path(
    "outputs/prediction/camera02_ctrv_predictions.csv"
)

OUTPUT_DIR = Path("outputs/prediction")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "camera02_hybrid_predictions.csv"

MIN_TURN_RATE_DEG = 5.0
MAX_CTRV_HORIZON = 3.0

print("=" * 60)
print("ADAPTIVE HYBRID TRAJECTORY PREDICTION")
print("=" * 60)

# ==========================================================
# LOAD EXISTING PREDICTIONS
# ==========================================================

df = pd.read_csv(INPUT_PATH)

print(f"Input predictions: {len(df)}")
print(f"Unique track IDs: {df['track_id'].nunique()}")

required = [
    "camera_id",
    "source_frame",
    "track_id",
    "segment_id",
    "horizon_seconds",
    "turn_status",
    "turn_rate_deg_s",
    "motion_reliability",
    "predicted_x_m",
    "predicted_y_m",
    "cv_predicted_x_m",
    "cv_predicted_y_m",
    "current_x_m",
    "current_y_m"
]

missing = [
    column for column in required
    if column not in df.columns
]

if missing:
    raise RuntimeError(f"Missing columns: {missing}")

# ==========================================================
# PRESERVE ORIGINAL PREDICTIONS
# ==========================================================

df["ctrv_predicted_x_m"] = df["predicted_x_m"]
df["ctrv_predicted_y_m"] = df["predicted_y_m"]

df["original_prediction_model"] = df["prediction_model"]

df["absolute_turn_rate_deg_s"] = (
    df["turn_rate_deg_s"].abs()
)

# ==========================================================
# MODEL SELECTION
# ==========================================================

valid_turn = df["turn_status"].eq("valid_turn")

reliable_motion = df["motion_reliability"].isin(
    ["high", "medium"]
)

significant_turn = (
    df["absolute_turn_rate_deg_s"] >= MIN_TURN_RATE_DEG
)

short_horizon = (
    df["horizon_seconds"] <= MAX_CTRV_HORIZON
)

use_ctrv = (
    valid_turn
    & reliable_motion
    & significant_turn
    & short_horizon
)

df["selected_model"] = np.where(
    use_ctrv,
    "CTRV",
    "CV"
)

df["selection_reason"] = np.select(
    [
        ~reliable_motion,
        ~valid_turn,
        ~short_horizon,
        ~significant_turn
    ],
    [
        "unreliable_motion",
        "turn_estimation_unavailable",
        "long_prediction_horizon",
        "small_turn_rate"
    ],
    default="significant_short_term_turn"
)

# ==========================================================
# SELECT FUTURE COORDINATES
# ==========================================================

df["predicted_x_m"] = np.where(
    use_ctrv,
    df["ctrv_predicted_x_m"],
    df["cv_predicted_x_m"]
)

df["predicted_y_m"] = np.where(
    use_ctrv,
    df["ctrv_predicted_y_m"],
    df["cv_predicted_y_m"]
)

df["prediction_model"] = "adaptive_hybrid"

df["predicted_displacement_m"] = np.hypot(
    df["predicted_x_m"] - df["current_x_m"],
    df["predicted_y_m"] - df["current_y_m"]
)

# ==========================================================
# VALIDATION
# ==========================================================

if not np.isfinite(
    df[["predicted_x_m", "predicted_y_m"]].to_numpy()
).all():
    raise RuntimeError("Invalid prediction coordinates.")

keys = [
    "camera_id",
    "source_frame",
    "track_id",
    "segment_id",
    "horizon_seconds"
]

if df.duplicated(keys).any():
    raise RuntimeError("Duplicate prediction records.")

# Long-term predictions are diagnostic only.
# They are not validated collision warning decisions.

df["prediction_usage"] = np.where(
    df["horizon_seconds"] <= 2.0,
    "short_term_candidate",
    np.where(
        df["horizon_seconds"] <= 3.0,
        "extended_candidate",
        "diagnostic_only"
    )
)

# ==========================================================
# GENERATE SUMMARY
# ==========================================================

summary = (
    df.groupby("horizon_seconds")
    .agg(
        predictions=("track_id", "size"),
        unique_track_ids=("track_id", "nunique"),
        cv_selected=(
            "selected_model",
            lambda s: s.eq("CV").sum()
        ),
        ctrv_selected=(
            "selected_model",
            lambda s: s.eq("CTRV").sum()
        ),
        mean_displacement_m=(
            "predicted_displacement_m", "mean"
        )
    )
    .reset_index()
)

summary["ctrv_selection_percent"] = (
    100 * summary["ctrv_selected"]
    / summary["predictions"]
)

print("\n" + "=" * 60)
print("HYBRID MODEL RESULTS")
print("=" * 60)

print(f"Total predictions: {len(df)}")

print("\nSelected model distribution:")
print(df["selected_model"].value_counts())

print("\nSelection reasons:")
print(df["selection_reason"].value_counts())

print("\nPrediction summary:")
print(summary.round(3).to_string(index=False))

# ==========================================================
# SAVE OUTPUTS
# ==========================================================

df.to_csv(OUTPUT_PATH, index=False)

summary.to_csv(
    OUTPUT_DIR / "camera02_hybrid_prediction_summary.csv",
    index=False
)

print("\nFirst 12 predictions:")

print(
    df[[
        "source_frame",
        "track_id",
        "horizon_seconds",
        "absolute_turn_rate_deg_s",
        "selected_model",
        "predicted_x_m",
        "predicted_y_m"
    ]].head(12).round(3).to_string(index=False)
)

print(f"\nOutput: {OUTPUT_PATH.resolve()}")
print("\nHYBRID PREDICTION COMPLETED")

