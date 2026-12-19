import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from scipy.optimize import linear_sum_assignment
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

PRED_BOX_PATH = Path(
    "outputs/tracking/camera02_optimized_road_tracks.csv"
)

REF_BOX_PATH = Path(
    "outputs/speed_validation/"
    "camera02_reference_world_tracks.csv"
)

PRED_SPEED_PATH = Path(
    "outputs/speed/camera02_speed_tracks.csv"
)

REF_SPEED_PATH = Path(
    "outputs/speed_validation/"
    "camera02_reference_speed_tracks.csv"
)

OUTPUT = Path("outputs/speed_validation")
OUTPUT.mkdir(parents=True, exist_ok=True)

MIN_IOU = 0.50
MAX_FRAMES = 900

print("=" * 60)
print("VEHICLE SPEED AND DIRECTION ACCURACY EVALUATION")
print("=" * 60)

# ==========================================================
# LOAD DATA
# ==========================================================

pred_boxes = pd.read_csv(PRED_BOX_PATH)
ref_boxes = pd.read_csv(REF_BOX_PATH)

pred_speed = pd.read_csv(PRED_SPEED_PATH)
ref_speed = pd.read_csv(REF_SPEED_PATH)

print("Predicted road observations:", len(pred_boxes))
print("Reference road observations:", len(ref_boxes))

print(
    "Valid predicted speeds:",
    pred_speed["speed_valid"].sum()
)

print(
    "Valid reference speeds:",
    ref_speed["speed_valid"].sum()
)

KEYS = ["camera_id", "frame_id", "track_id"]

for name, data in [
    ("predicted boxes", pred_boxes),
    ("reference boxes", ref_boxes),
    ("predicted speeds", pred_speed),
    ("reference speeds", ref_speed)
]:

    if data.duplicated(KEYS).any():

        raise ValueError(
            f"Duplicate observation keys in {name}"
        )

# ==========================================================
# BOUNDING BOX IOU
# ==========================================================

def calculate_iou(a, b):

    left = np.maximum(
        a[:, None, :2],
        b[None, :, :2]
    )

    right = np.minimum(
        a[:, None, 2:],
        b[None, :, 2:]
    )

    intersection_wh = np.maximum(
        right - left, 0
    )

    intersection = (
        intersection_wh[:, :, 0]
        * intersection_wh[:, :, 1]
    )

    area_a = np.prod(
        np.maximum(a[:, 2:] - a[:, :2], 0),
        axis=1
    )

    area_b = np.prod(
        np.maximum(b[:, 2:] - b[:, :2], 0),
        axis=1
    )

    union = (
        area_a[:, None]
        + area_b[None, :]
        - intersection
    )

    return np.divide(
        intersection,
        union,
        out=np.zeros_like(intersection),
        where=union > 0
    )

# ==========================================================
# MATCH VEHICLES FRAME BY FRAME
# ==========================================================

matches = []

box_columns = ["x1", "y1", "x2", "y2"]

for frame_id in range(MAX_FRAMES):

    pred = pred_boxes[
        pred_boxes["frame_id"] == frame_id
    ].reset_index(drop=True)

    ref = ref_boxes[
        ref_boxes["frame_id"] == frame_id
    ].reset_index(drop=True)

    if pred.empty or ref.empty:
        continue

    a = pred[box_columns].to_numpy(dtype=float)
    b = ref[box_columns].to_numpy(dtype=float)

    iou = calculate_iou(a, b)

    # Prioritize valid match count, then IoU quality.
    # Invalid pairs receive zero reward.

    reward = np.where(
        iou >= MIN_IOU,
        1.0 + iou / (min(len(pred), len(ref)) + 1),
        0.0
    )

    rows, cols = linear_sum_assignment(-reward)

    for r, c in zip(rows, cols):

        if iou[r, c] < MIN_IOU:
            continue

        matches.append({
            "camera_id": "camera02",
            "frame_id": frame_id,
            "pred_track_id": int(
                pred.loc[r, "track_id"]
            ),
            "ref_track_id": int(
                ref.loc[c, "track_id"]
            ),
            "iou": float(iou[r, c]),
            "pred_class_id": pred.loc[r, "class_id"],
            "ref_class_id": ref.loc[c, "class_id"]
        })

    if (frame_id + 1) % 300 == 0:

        print(
            f"Matched frames: {frame_id + 1}"
            f"/{MAX_FRAMES}"
        )

matched = pd.DataFrame(matches)

if matched.empty:
    raise RuntimeError("No bounding-box matches found")

matched.to_csv(
    OUTPUT / "camera02_bbox_matches.csv",
    index=False
)

print("\nTotal bounding-box matches:", len(matched))

print(
    "Mean matching IoU:",
    round(matched["iou"].mean(), 4)
)

print(
    "Reference box matching coverage:",
    round(len(matched) / len(ref_boxes) * 100, 2),
    "%"
)

print(
    "Prediction box matching coverage:",
    round(len(matched) / len(pred_boxes) * 100, 2),
    "%"
)

# ==========================================================
# ATTACH SPEED AND POSITION ESTIMATES
# ==========================================================

fields = [
    "camera_id",
    "frame_id",
    "track_id",
    "speed_valid",
    "speed_kmh",
    "heading_deg",
    "world_x_m",
    "world_y_m",
    "distance_from_camera_m",
    "fit_residual_m"
]

def prepare_speed(data, prefix):

    result = data[fields].copy()

    result = result.rename(columns={
        column: f"{prefix}_{column}"
        for column in fields
        if column not in ["camera_id", "frame_id"]
    })

    return result

matched = matched.merge(
    prepare_speed(pred_speed, "pred"),
    on=["camera_id", "frame_id", "pred_track_id"],
    how="left",
    validate="one_to_one"
)

matched = matched.merge(
    prepare_speed(ref_speed, "ref"),
    on=["camera_id", "frame_id", "ref_track_id"],
    how="left",
    validate="one_to_one"
)

valid = matched[
    matched["pred_speed_valid"].eq(True)
    & matched["ref_speed_valid"].eq(True)
].copy()

finite = np.isfinite(
    valid[
        ["pred_speed_kmh", "ref_speed_kmh"]
    ].to_numpy(dtype=float)
).all(axis=1)

valid = valid[finite].copy()

if valid.empty:

    raise RuntimeError(
        "No matched pairs with valid speeds"
    )

# ==========================================================
# SPEED ERROR CALCULATION
# ==========================================================

valid["speed_error_kmh"] = (
    valid["pred_speed_kmh"]
    - valid["ref_speed_kmh"]
)

valid["absolute_speed_error_kmh"] = (
    valid["speed_error_kmh"].abs()
)

valid["position_error_m"] = np.hypot(
    valid["pred_world_x_m"]
    - valid["ref_world_x_m"],
    valid["pred_world_y_m"]
    - valid["ref_world_y_m"]
)

# Circular heading difference.
# 359 degrees vs 1 degree = 2 degrees.

valid["heading_error_deg"] = np.abs(
    (
        valid["pred_heading_deg"]
        - valid["ref_heading_deg"]
        + 180
    ) % 360 - 180
)

# Heading is unreliable for near-stationary vehicles.

slow = (
    (valid["pred_speed_kmh"] < 5)
    | (valid["ref_speed_kmh"] < 5)
)

valid.loc[slow, "heading_error_deg"] = np.nan

errors = valid["speed_error_kmh"].to_numpy()

absolute_errors = np.abs(errors)

mae = absolute_errors.mean()
rmse = np.sqrt(np.mean(errors ** 2))
bias = errors.mean()

reference_count = int(
    ref_speed["speed_valid"].sum()
)

prediction_count = int(
    pred_speed["speed_valid"].sum()
)

metrics = {
    "bbox_matches": len(matched),
    "valid_speed_pairs": len(valid),

    "reference_speed_coverage_percent":
        len(valid) / reference_count * 100,

    "prediction_speed_coverage_percent":
        len(valid) / prediction_count * 100,

    "mae_kmh": mae,
    "rmse_kmh": rmse,
    "bias_kmh": bias,

    "median_absolute_error_kmh":
        np.median(absolute_errors),

    "p95_absolute_error_kmh":
        np.percentile(absolute_errors, 95),

    "maximum_absolute_error_kmh":
        absolute_errors.max(),

    "within_5_kmh_percent":
        np.mean(absolute_errors <= 5) * 100,

    "within_10_kmh_percent":
        np.mean(absolute_errors <= 10) * 100,

    "mean_position_error_m":
        valid["position_error_m"].mean(),

    "median_position_error_m":
        valid["position_error_m"].median(),

    "mean_heading_error_deg":
        valid["heading_error_deg"].mean(),

    "median_heading_error_deg":
        valid["heading_error_deg"].median(),

    "heading_evaluation_pairs":
        valid["heading_error_deg"].count(),

    "matched_reference_vehicles":
        valid["ref_track_id"].nunique(),

    "matched_prediction_track_ids":
        valid["pred_track_id"].nunique()
}

print("\n" + "=" * 60)
print("SPEED ACCURACY RESULTS")
print("=" * 60)

for name, value in metrics.items():

    print(f"{name}: {value:.4f}")

pd.DataFrame([metrics]).to_csv(
    OUTPUT / "camera02_speed_accuracy_metrics.csv",
    index=False
)

valid.to_csv(
    OUTPUT / "camera02_matched_speed_observations.csv",
    index=False
)

# ==========================================================
# DISTANCE-BASED ERROR ANALYSIS
# ==========================================================

valid["distance_group"] = pd.cut(
    valid["ref_distance_from_camera_m"],
    bins=[0, 25, 50, 75, 100, np.inf],
    labels=[
        "0-25 m",
        "25-50 m",
        "50-75 m",
        "75-100 m",
        "100+ m"
    ],
    include_lowest=True
)

distance_summary = valid.groupby(
    "distance_group",
    observed=True
).agg(
    observations=("speed_error_kmh", "count"),

    mae_kmh=(
        "absolute_speed_error_kmh",
        "mean"
    ),

    rmse_kmh=(
        "speed_error_kmh",
        lambda x: np.sqrt(np.mean(x ** 2))
    ),

    mean_position_error_m=(
        "position_error_m",
        "mean"
    ),

    mean_heading_error_deg=(
        "heading_error_deg",
        "mean"
    )
).reset_index()

print("\nDISTANCE-BASED ACCURACY")
print(distance_summary.round(3).to_string(index=False))

distance_summary.to_csv(
    OUTPUT / "camera02_distance_accuracy.csv",
    index=False
)

# ==========================================================
# TRACK ID CONSISTENCY
# ==========================================================

identity_summary = matched.groupby(
    "pred_track_id"
).agg(
    matched_observations=("ref_track_id", "size"),
    unique_reference_ids=("ref_track_id", "nunique")
).reset_index()

ambiguous = identity_summary[
    identity_summary["unique_reference_ids"] > 1
]

print("\nTRACK ID CONSISTENCY")

print(
    "Predicted IDs matched to multiple reference IDs:",
    len(ambiguous)
)

identity_summary.to_csv(
    OUTPUT / "camera02_identity_consistency.csv",
    index=False
)

# ==========================================================
# PER-VEHICLE ERROR
# ==========================================================

vehicle_summary = valid.groupby(
    "ref_track_id"
).agg(
    observations=("speed_error_kmh", "count"),

    predicted_mean_speed_kmh=(
        "pred_speed_kmh",
        "mean"
    ),

    reference_mean_speed_kmh=(
        "ref_speed_kmh",
        "mean"
    ),

    mae_kmh=(
        "absolute_speed_error_kmh",
        "mean"
    ),

    prediction_track_ids=(
        "pred_track_id",
        "nunique"
    )
).reset_index()

vehicle_summary.to_csv(
    OUTPUT / "camera02_per_vehicle_accuracy.csv",
    index=False
)

print("\nPER-VEHICLE ACCURACY")
print(vehicle_summary.round(3).to_string(index=False))

# ==========================================================
# VISUALIZATION 1: PREDICTED VS REFERENCE SPEED
# ==========================================================

fig, ax = plt.subplots(figsize=(9, 9))

ax.scatter(
    valid["ref_speed_kmh"],
    valid["pred_speed_kmh"],
    s=9,
    alpha=0.3,
    color="steelblue"
)

maximum = max(
    valid["ref_speed_kmh"].max(),
    valid["pred_speed_kmh"].max()
) + 5

ax.plot(
    [0, maximum],
    [0, maximum],
    "r--",
    label="Perfect agreement"
)

ax.set_xlim(0, maximum)
ax.set_ylim(0, maximum)
ax.set_aspect("equal")

ax.set_xlabel("Reference speed (km/h)")
ax.set_ylabel("Predicted speed (km/h)")

ax.set_title(
    f"Speed Agreement | MAE={mae:.2f} km/h"
    f" | RMSE={rmse:.2f} km/h"
)

ax.grid(alpha=0.3)
ax.legend()

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_speed_accuracy_scatter.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 2: SPEED ERROR DISTRIBUTION
# ==========================================================

fig, ax = plt.subplots(figsize=(12, 7))

ax.hist(
    errors,
    bins=50,
    color="steelblue",
    edgecolor="black",
    alpha=0.8
)

ax.axvline(
    0,
    color="black",
    linestyle="--",
    label="Zero error"
)

ax.axvline(
    bias,
    color="red",
    linestyle="--",
    label=f"Bias: {bias:.2f} km/h"
)

ax.set_title("Vehicle Speed Error Distribution")
ax.set_xlabel("Predicted minus reference speed (km/h)")
ax.set_ylabel("Matched observations")
ax.legend()
ax.grid(alpha=0.3)

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_speed_error_distribution.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 3: DISTANCE-BASED SPEED ERROR
# ==========================================================

fig, ax = plt.subplots(figsize=(11, 7))

bars = ax.bar(
    distance_summary["distance_group"].astype(str),
    distance_summary["mae_kmh"],
    color="steelblue"
)

for bar, count in zip(
    bars,
    distance_summary["observations"]
):

    ax.annotate(
        f"{bar.get_height():.2f}\nn={count}",
        (
            bar.get_x() + bar.get_width() / 2,
            bar.get_height()
        ),
        xytext=(0, 5),
        textcoords="offset points",
        ha="center"
    )

ax.set_title("Speed Accuracy vs Camera Distance")
ax.set_xlabel("Distance from camera")
ax.set_ylabel("Mean absolute speed error (km/h)")
ax.grid(axis="y", alpha=0.3)
ax.margins(y=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_distance_speed_error.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 4: HEADING ERROR
# ==========================================================

fig, ax = plt.subplots(figsize=(11, 7))

ax.hist(
    valid["heading_error_deg"].dropna(),
    bins=np.linspace(0, 180, 37),
    color="seagreen",
    edgecolor="black",
    alpha=0.8
)

ax.set_title("Vehicle Movement Heading Error")
ax.set_xlabel("Absolute heading error (degrees)")
ax.set_ylabel("Matched observations")
ax.grid(alpha=0.3)

fig.tight_layout()

fig.savefig(
    OUTPUT / "camera02_heading_error.png",
    dpi=180
)

plt.close(fig)

print("\nOutput directory:", OUTPUT.resolve())

print("\nSPEED ACCURACY EVALUATION COMPLETED")
