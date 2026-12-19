import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

PREDICTION_PATH = Path(
    "outputs/prediction/camera02_cv_predictions.csv"
)

MATCH_PATH = Path(
    "outputs/speed_validation/camera02_bbox_matches.csv"
)

REFERENCE_PATH = Path(
    "outputs/speed_validation/camera02_reference_world_tracks.csv"
)

OUTPUT_DIR = Path("outputs/prediction_validation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

HORIZONS = [1.0, 2.0, 3.0, 5.0]
FPS = 15

print("=" * 60)
print("TRAJECTORY PREDICTION ACCURACY EVALUATION")
print("=" * 60)

# ==========================================================
# LOAD DATA
# ==========================================================

pred = pd.read_csv(PREDICTION_PATH)
matches = pd.read_csv(MATCH_PATH)
ref = pd.read_csv(REFERENCE_PATH)

print("Total predictions:", len(pred))
print("Bounding-box matches:", len(matches))
print("Reference observations:", len(ref))

# ==========================================================
# MATCH PREDICTED AND REFERENCE IDENTITIES
# ==========================================================

match_columns = [
    "camera_id",
    "frame_id",
    "pred_track_id",
    "ref_track_id",
    "iou"
]

match_data = matches[match_columns].rename(
    columns={
        "frame_id": "source_frame",
        "pred_track_id": "track_id"
    }
)

merged = pred.merge(
    match_data,
    on=[
        "camera_id",
        "source_frame",
        "track_id"
    ],
    how="left",
    validate="many_to_one"
)

merged["source_matched"] = (
    merged["ref_track_id"].notna()
)

print("\nSource matched predictions:",
      merged["source_matched"].sum())

# ==========================================================
# PREPARE VALID REFERENCE POSITIONS
# ==========================================================

ref = ref[
    ref["projection_valid"].eq(True)
].copy()

ref = ref[
    np.isfinite(
        ref[["world_x_m", "world_y_m"]]
        .to_numpy(dtype=float)
    ).all(axis=1)
].copy()

reference_columns = [
    "camera_id",
    "frame_id",
    "track_id",
    "world_x_m",
    "world_y_m"
]

source_ref = ref[reference_columns].rename(
    columns={
        "frame_id": "source_frame",
        "track_id": "ref_track_id",
        "world_x_m": "reference_source_x_m",
        "world_y_m": "reference_source_y_m"
    }
)

future_ref = ref[reference_columns].rename(
    columns={
        "frame_id": "target_frame",
        "track_id": "ref_track_id",
        "world_x_m": "reference_future_x_m",
        "world_y_m": "reference_future_y_m"
    }
)

# ==========================================================
# JOIN SOURCE AND FUTURE REFERENCE POSITIONS
# ==========================================================

merged = merged.merge(
    source_ref,
    on=[
        "camera_id",
        "source_frame",
        "ref_track_id"
    ],
    how="left",
    validate="many_to_one"
)

merged = merged.merge(
    future_ref,
    on=[
        "camera_id",
        "target_frame",
        "ref_track_id"
    ],
    how="left",
    validate="many_to_one"
)

required = [
    "reference_source_x_m",
    "reference_source_y_m",
    "reference_future_x_m",
    "reference_future_y_m",
    "predicted_x_m",
    "predicted_y_m"
]

merged["evaluation_valid"] = (
    np.isfinite(
        merged[required].to_numpy(dtype=float)
    ).all(axis=1)
)

merged["evaluation_status"] = np.select(
    [
        ~merged["source_matched"],
        merged["reference_source_x_m"].isna(),
        merged["reference_future_x_m"].isna(),
        merged["evaluation_valid"]
    ],
    [
        "no_source_match",
        "invalid_source_reference",
        "future_reference_unavailable",
        "evaluated"
    ],
    default="invalid_coordinates"
)

valid = merged[
    merged["evaluation_valid"]
].copy()

if valid.empty:
    raise RuntimeError(
        "No evaluable trajectory predictions."
    )

print("\nEvaluation status:")
print(merged["evaluation_status"].value_counts())

# ==========================================================
# CALCULATE DISPLACEMENT ERRORS
# ==========================================================

valid["error_x_m"] = (
    valid["predicted_x_m"]
    - valid["reference_future_x_m"]
)

valid["error_y_m"] = (
    valid["predicted_y_m"]
    - valid["reference_future_y_m"]
)

valid["displacement_error_m"] = np.hypot(
    valid["error_x_m"],
    valid["error_y_m"]
)

valid["source_position_error_m"] = np.hypot(
    valid["current_x_m"]
    - valid["reference_source_x_m"],

    valid["current_y_m"]
    - valid["reference_source_y_m"]
)

# Compare with a stationary-position baseline.

valid["stationary_error_m"] = np.hypot(
    valid["current_x_m"]
    - valid["reference_future_x_m"],

    valid["current_y_m"]
    - valid["reference_future_y_m"]
)

# ==========================================================
# HORIZON METRICS
# ==========================================================

def calculate_metrics(group, horizon, data, total):

    error = data["displacement_error_m"]

    return {
        "evaluation_group": group,
        "horizon_seconds": horizon,
        "total_predictions": total,
        "evaluated_predictions": len(data),
        "coverage_percent":
            len(data) / total * 100
            if total else np.nan,

        "reference_vehicles":
            data["ref_track_id"].nunique(),

        "mean_fde_m": error.mean(),
        "median_fde_m": error.median(),

        "rmse_m":
            np.sqrt((error ** 2).mean()),

        "p95_error_m": error.quantile(0.95),
        "maximum_error_m": error.max(),

        "within_1m_percent":
            (error <= 1).mean() * 100,

        "within_2m_percent":
            (error <= 2).mean() * 100,

        "within_5m_percent":
            (error <= 5).mean() * 100,

        "mean_source_error_m":
            data["source_position_error_m"].mean(),

        "stationary_baseline_error_m":
            data["stationary_error_m"].mean()
    }


results = []

for horizon in HORIZONS:

    all_horizon = merged[
        merged["horizon_seconds"].eq(horizon)
    ]

    valid_horizon = valid[
        valid["horizon_seconds"].eq(horizon)
    ]

    results.append(
        calculate_metrics(
            "all",
            horizon,
            valid_horizon,
            len(all_horizon)
        )
    )

    for reliability in ["high", "medium"]:

        subset = valid_horizon[
            valid_horizon["motion_reliability"]
            .eq(reliability)
        ]

        total = len(
            all_horizon[
                all_horizon["motion_reliability"]
                .eq(reliability)
            ]
        )

        results.append(
            calculate_metrics(
                reliability,
                horizon,
                subset,
                total
            )
        )

metrics = pd.DataFrame(results)

overall = metrics[
    metrics["evaluation_group"].eq("all")
].copy()

print("\n" + "=" * 60)
print("TRAJECTORY ACCURACY BY HORIZON")
print("=" * 60)

display_columns = [
    "horizon_seconds",
    "evaluated_predictions",
    "coverage_percent",
    "mean_fde_m",
    "median_fde_m",
    "rmse_m",
    "p95_error_m",
    "within_2m_percent",
    "within_5m_percent"
]

print(
    overall[display_columns]
    .round(3)
    .to_string(index=False)
)

print("\nAccuracy by reliability:")

print(
    metrics[[
        "evaluation_group",
        "horizon_seconds",
        "evaluated_predictions",
        "mean_fde_m",
        "rmse_m"
    ]].round(3).to_string(index=False)
)

# ==========================================================
# SAMPLED ADE ON COMPLETE FOUR-HORIZON TRAJECTORIES
# ==========================================================

trajectory_keys = [
    "camera_id",
    "source_frame",
    "track_id",
    "ref_track_id"
]

error_matrix = valid.pivot(
    index=trajectory_keys,
    columns="horizon_seconds",
    values="displacement_error_m"
)

complete = error_matrix.reindex(
    columns=HORIZONS
).dropna()

ade = complete.mean(axis=1)

print("\n" + "=" * 60)
print("COMPLETE TRAJECTORY EVALUATION")
print("=" * 60)

print("Complete four-horizon trajectories:",
      len(complete))

print("Sampled ADE (metres):",
      round(ade.mean(), 4))

print("Mean 5-second FDE on complete trajectories:",
      round(complete[5.0].mean(), 4))

print("Overall evaluated predictions:",
      len(valid), "/", len(pred))

print("Overall evaluation coverage:",
      round(len(valid) / len(pred) * 100, 2),
      "%")

ade_summary = pd.DataFrame([{
    "complete_trajectories": len(complete),
    "sampled_ade_m": ade.mean(),
    "median_sampled_ade_m": ade.median(),
    "p95_sampled_ade_m": ade.quantile(0.95),
    "complete_trajectory_fde_5s_m":
        complete[5.0].mean()
}])

# ==========================================================
# SAVE RESULTS
# ==========================================================

merged.to_csv(
    OUTPUT_DIR / "camera02_prediction_evaluation_status.csv",
    index=False
)

valid.to_csv(
    OUTPUT_DIR / "camera02_cv_evaluated_predictions.csv",
    index=False
)

metrics.to_csv(
    OUTPUT_DIR / "camera02_cv_accuracy_metrics.csv",
    index=False
)

ade_summary.to_csv(
    OUTPUT_DIR / "camera02_cv_ade_summary.csv",
    index=False
)

# ==========================================================
# GRAPH 1: ERROR VS PREDICTION HORIZON
# ==========================================================

fig, ax = plt.subplots(figsize=(10, 6))

ax.plot(
    overall["horizon_seconds"],
    overall["mean_fde_m"],
    "o-",
    linewidth=2,
    label="Mean FDE"
)

ax.plot(
    overall["horizon_seconds"],
    overall["rmse_m"],
    "s-",
    linewidth=2,
    label="RMSE"
)

ax.plot(
    overall["horizon_seconds"],
    overall["p95_error_m"],
    "^-",
    linewidth=2,
    label="95th percentile error"
)

ax.set_xticks(HORIZONS)
ax.set_xlabel("Prediction horizon (seconds)")
ax.set_ylabel("Displacement error (metres)")
ax.set_title("Trajectory Prediction Error vs Horizon")
ax.legend()
ax.grid(alpha=0.25)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_cv_horizon_error.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 2: ERROR DISTRIBUTION
# ==========================================================

fig, ax = plt.subplots(figsize=(10, 6))

groups = [
    valid.loc[
        valid["horizon_seconds"].eq(h),
        "displacement_error_m"
    ].to_numpy()
    for h in HORIZONS
]

ax.boxplot(
    groups,
    tick_labels=["1s", "2s", "3s", "5s"],
    showfliers=True
)

ax.set_xlabel("Prediction horizon")
ax.set_ylabel("Displacement error (metres)")
ax.set_title("Trajectory Prediction Error Distribution")
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_cv_error_distribution.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 3: RELIABILITY COMPARISON
# ==========================================================

fig, ax = plt.subplots(figsize=(10, 6))

x = np.arange(len(HORIZONS))
width = 0.35

high = metrics[
    metrics["evaluation_group"].eq("high")
]

medium = metrics[
    metrics["evaluation_group"].eq("medium")
]

ax.bar(
    x - width / 2,
    high["mean_fde_m"],
    width,
    label="High reliability"
)

ax.bar(
    x + width / 2,
    medium["mean_fde_m"],
    width,
    label="Medium reliability"
)

ax.set_xticks(x)
ax.set_xticklabels(["1s", "2s", "3s", "5s"])
ax.set_ylabel("Mean displacement error (metres)")
ax.set_title("Trajectory Accuracy by Motion Reliability")
ax.legend()
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_cv_reliability_comparison.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 4: EVALUATION COVERAGE
# ==========================================================

fig, ax = plt.subplots(figsize=(9, 5))

bars = ax.bar(
    ["1s", "2s", "3s", "5s"],
    overall["coverage_percent"]
)

ax.bar_label(
    bars,
    fmt="%.2f%%",
    padding=4
)

ax.set_ylim(0, 110)
ax.set_ylabel("Evaluation coverage (%)")
ax.set_title("Available Reference Coverage by Horizon")
ax.grid(axis="y", alpha=0.25)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_cv_evaluation_coverage.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 5: EXAMPLE PREDICTED VS REFERENCE PATHS
# ==========================================================

fig, ax = plt.subplots(figsize=(13, 9))

for _, track in ref.groupby("track_id"):

    track = track.sort_values("frame_id")

    ax.scatter(
        track["world_x_m"],
        track["world_y_m"],
        s=2,
        color="gray",
        alpha=0.12
    )

# Select representative complete trajectories.

examples = (
    complete.reset_index()
    .drop_duplicates("ref_track_id")
    .head(8)
)

for i, (_, example) in enumerate(examples.iterrows()):

    mask = np.ones(len(valid), dtype=bool)

    for key in trajectory_keys:
        mask &= valid[key].eq(example[key]).to_numpy()

    path = valid.loc[mask].sort_values(
        "horizon_seconds"
    )

    if path.empty:
        continue

    first = path.iloc[0]

    px = [
        first["current_x_m"],
        *path["predicted_x_m"]
    ]

    py = [
        first["current_y_m"],
        *path["predicted_y_m"]
    ]

    rx = [
        first["reference_source_x_m"],
        *path["reference_future_x_m"]
    ]

    ry = [
        first["reference_source_y_m"],
        *path["reference_future_y_m"]
    ]

    ax.plot(
        px, py,
        "o--",
        color="royalblue",
        markersize=3,
        label="CV prediction" if i == 0 else None
    )

    ax.plot(
        rx, ry,
        "o-",
        color="seagreen",
        markersize=3,
        label="Reference path" if i == 0 else None
    )

    for _, point in path.iterrows():

        ax.plot(
            [
                point["predicted_x_m"],
                point["reference_future_x_m"]
            ],
            [
                point["predicted_y_m"],
                point["reference_future_y_m"]
            ],
            ":",
            color="red",
            alpha=0.5
        )

ax.scatter(
    0, 0,
    marker="^",
    color="black",
    s=100,
    label="Camera 02"
)

ax.set_xlabel("World X (metres)")
ax.set_ylabel("World Y (metres)")
ax.set_title("Constant Velocity Predictions vs Reference Trajectories")
ax.set_aspect("equal")
ax.legend()
ax.grid(alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_cv_trajectory_examples.png",
    dpi=180
)

plt.close(fig)

print("\nOutput directory:", OUTPUT_DIR.resolve())

print("\nTRAJECTORY EVALUATION COMPLETED")
