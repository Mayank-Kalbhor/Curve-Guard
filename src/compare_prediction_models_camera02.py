
import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

CV_PATH = Path(
    "outputs/prediction_validation/"
    "camera02_cv_evaluated_predictions.csv"
)

CTRV_PATH = Path(
    "outputs/prediction/camera02_ctrv_predictions.csv"
)

OUTPUT_DIR = Path("outputs/model_comparison")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

HORIZONS = [1.0, 2.0, 3.0, 5.0]

KEYS = [
    "camera_id",
    "source_frame",
    "track_id",
    "segment_id",
    "horizon_seconds",
    "target_frame"
]

print("=" * 60)
print("CV VS CTRV TRAJECTORY MODEL COMPARISON")
print("=" * 60)

# ==========================================================
# LOAD DATA
# ==========================================================

cv = pd.read_csv(CV_PATH)
ctrv = pd.read_csv(CTRV_PATH)

print(f"CV evaluation records: {len(cv)}")
print(f"CTRV predictions: {len(ctrv)}")

cv = cv[
    cv["evaluation_valid"].astype(str).str.lower() == "true"
].copy()

print(f"Valid CV evaluation records: {len(cv)}")

# ==========================================================
# PREPARE PAIRED EVALUATION
# ==========================================================

cv = cv.rename(columns={
    "predicted_x_m": "cv_x_m",
    "predicted_y_m": "cv_y_m",
    "displacement_error_m": "original_cv_error_m"
})

ctrv_columns = KEYS + [
    "predicted_x_m",
    "predicted_y_m",
    "prediction_model",
    "turn_rate_deg_s",
    "turn_status",
    "cv_predicted_x_m",
    "cv_predicted_y_m"
]

ctrv = ctrv[ctrv_columns].rename(columns={
    "predicted_x_m": "ctrv_x_m",
    "predicted_y_m": "ctrv_y_m",
    "prediction_model": "ctrv_model"
})

paired = cv.merge(
    ctrv,
    on=KEYS,
    how="inner",
    validate="one_to_one"
)

print(f"Successfully paired: {len(paired)}")
print(f"Unmatched CV records: {len(cv) - len(paired)}")

if len(paired) != len(cv):
    raise RuntimeError(
        "Incomplete pairing. Check prediction identifiers."
    )

if not np.allclose(
    paired[["cv_x_m", "cv_y_m"]].to_numpy(),
    paired[
        ["cv_predicted_x_m", "cv_predicted_y_m"]
    ].to_numpy(),
    atol=1e-6,
    rtol=0
):
    raise RuntimeError("CV baseline coordinates do not match.")

# ==========================================================
# CALCULATE ERRORS
# ==========================================================

paired["cv_error_m"] = np.hypot(
    paired["cv_x_m"] - paired["reference_future_x_m"],
    paired["cv_y_m"] - paired["reference_future_y_m"]
)

paired["ctrv_error_m"] = np.hypot(
    paired["ctrv_x_m"] - paired["reference_future_x_m"],
    paired["ctrv_y_m"] - paired["reference_future_y_m"]
)

if not np.isfinite(
    paired[["cv_error_m", "ctrv_error_m"]].to_numpy()
).all():
    raise RuntimeError("Non-finite displacement errors.")

if not np.allclose(
    paired["cv_error_m"],
    paired["original_cv_error_m"],
    atol=1e-6,
    rtol=0
):
    raise RuntimeError("CV error consistency check failed.")

paired["improvement_m"] = (
    paired["cv_error_m"] - paired["ctrv_error_m"]
)

paired["winner"] = np.select(
    [
        paired["improvement_m"] > 1e-6,
        paired["improvement_m"] < -1e-6
    ],
    ["CTRV", "CV"],
    default="Tie"
)

paired["absolute_turn_rate"] = (
    paired["turn_rate_deg_s"].abs()
)

paired["motion_group"] = np.select(
    [
        paired["turn_status"].eq("straight_motion"),
        paired["turn_status"].eq("valid_turn")
        & (paired["absolute_turn_rate"] < 5),
        paired["turn_status"].eq("valid_turn")
        & (paired["absolute_turn_rate"] < 15),
        paired["turn_status"].eq("valid_turn")
        & (paired["absolute_turn_rate"] >= 15)
    ],
    [
        "straight",
        "slight_turn",
        "moderate_turn",
        "sharp_turn"
    ],
    default="unknown_or_fallback"
)

# ==========================================================
# METRIC FUNCTION
# ==========================================================

def calculate_metrics(group, name, horizon):

    cv_error = group["cv_error_m"].to_numpy()
    ctrv_error = group["ctrv_error_m"].to_numpy()

    cv_mean = np.mean(cv_error)
    ctrv_mean = np.mean(ctrv_error)

    return {
        "evaluation_group": name,
        "horizon_seconds": horizon,
        "observations": len(group),
        "cv_mean_fde_m": cv_mean,
        "ctrv_mean_fde_m": ctrv_mean,
        "cv_median_fde_m": np.median(cv_error),
        "ctrv_median_fde_m": np.median(ctrv_error),
        "cv_rmse_m": np.sqrt(np.mean(cv_error ** 2)),
        "ctrv_rmse_m": np.sqrt(np.mean(ctrv_error ** 2)),
        "cv_p95_m": np.percentile(cv_error, 95),
        "ctrv_p95_m": np.percentile(ctrv_error, 95),
        "improvement_percent": (
            100 * (cv_mean - ctrv_mean) / cv_mean
            if cv_mean > 0 else np.nan
        ),
        "cv_within_2m_percent": (
            100 * np.mean(cv_error <= 2)
        ),
        "ctrv_within_2m_percent": (
            100 * np.mean(ctrv_error <= 2)
        ),
        "cv_within_5m_percent": (
            100 * np.mean(cv_error <= 5)
        ),
        "ctrv_within_5m_percent": (
            100 * np.mean(ctrv_error <= 5)
        ),
        "ctrv_win_percent": (
            100 * group["winner"].eq("CTRV").mean()
        ),
        "cv_win_percent": (
            100 * group["winner"].eq("CV").mean()
        ),
        "tie_percent": (
            100 * group["winner"].eq("Tie").mean()
        )
    }

# ==========================================================
# EVALUATE BY HORIZON
# ==========================================================

results = []

for horizon in HORIZONS:

    group = paired[
        paired["horizon_seconds"] == horizon
    ]

    if group.empty:
        continue

    results.append(
        calculate_metrics(group, "all", horizon)
    )

    for reliability, subset in group.groupby(
        "motion_reliability"
    ):
        results.append(
            calculate_metrics(
                subset,
                str(reliability),
                horizon
            )
        )

    for motion, subset in group.groupby("motion_group"):
        results.append(
            calculate_metrics(
                subset,
                str(motion),
                horizon
            )
        )

    for model, subset in group.groupby("ctrv_model"):
        results.append(
            calculate_metrics(
                subset,
                str(model),
                horizon
            )
        )

metrics = pd.DataFrame(results)

overall = metrics[
    metrics["evaluation_group"] == "all"
].sort_values("horizon_seconds")

print("\n" + "=" * 60)
print("OVERALL MODEL COMPARISON")
print("=" * 60)

display_columns = [
    "horizon_seconds",
    "observations",
    "cv_mean_fde_m",
    "ctrv_mean_fde_m",
    "cv_rmse_m",
    "ctrv_rmse_m",
    "improvement_percent",
    "ctrv_win_percent"
]

print(
    overall[display_columns]
    .round(3)
    .to_string(index=False)
)

# ==========================================================
# TURNING PERFORMANCE
# ==========================================================

turn_groups = [
    "straight",
    "slight_turn",
    "moderate_turn",
    "sharp_turn",
    "unknown_or_fallback"
]

turn_metrics = metrics[
    metrics["evaluation_group"].isin(turn_groups)
].copy()

print("\n" + "=" * 60)
print("PERFORMANCE BY MOTION TYPE")
print("=" * 60)

print(
    turn_metrics[[
        "evaluation_group",
        "horizon_seconds",
        "observations",
        "cv_mean_fde_m",
        "ctrv_mean_fde_m",
        "improvement_percent"
    ]].round(3).to_string(index=False)
)

# ==========================================================
# COMPLETE TRAJECTORY ADE
# ==========================================================

trajectory_keys = [
    "camera_id",
    "source_frame",
    "track_id",
    "segment_id"
]

complete_rows = []

for key, group in paired.groupby(trajectory_keys):

    if (
        len(group) != len(HORIZONS)
        or set(group["horizon_seconds"]) != set(HORIZONS)
    ):
        continue

    last = group[
        group["horizon_seconds"] == 5.0
    ].iloc[0]

    complete_rows.append({
        **dict(zip(trajectory_keys, key)),
        "cv_sampled_ade_m": group["cv_error_m"].mean(),
        "ctrv_sampled_ade_m": group["ctrv_error_m"].mean(),
        "cv_fde_5s_m": last["cv_error_m"],
        "ctrv_fde_5s_m": last["ctrv_error_m"]
    })

complete = pd.DataFrame(complete_rows)

if complete.empty:
    raise RuntimeError("No complete trajectories available.")

cv_ade = complete["cv_sampled_ade_m"].mean()
ctrv_ade = complete["ctrv_sampled_ade_m"].mean()

ade_summary = pd.DataFrame([{
    "complete_trajectories": len(complete),
    "cv_sampled_ade_m": cv_ade,
    "ctrv_sampled_ade_m": ctrv_ade,
    "ade_improvement_percent": (
        100 * (cv_ade - ctrv_ade) / cv_ade
        if cv_ade > 0 else np.nan
    ),
    "cv_mean_fde_5s_m": complete["cv_fde_5s_m"].mean(),
    "ctrv_mean_fde_5s_m": complete["ctrv_fde_5s_m"].mean()
}])

print("\n" + "=" * 60)
print("COMPLETE TRAJECTORY COMPARISON")
print("=" * 60)

print(ade_summary.round(4).to_string(index=False))

# ==========================================================
# SAVE RESULTS
# ==========================================================

paired.to_csv(
    OUTPUT_DIR / "camera02_paired_predictions.csv",
    index=False
)

metrics.to_csv(
    OUTPUT_DIR / "camera02_model_comparison_metrics.csv",
    index=False
)

turn_metrics.to_csv(
    OUTPUT_DIR / "camera02_turning_comparison.csv",
    index=False
)

complete.to_csv(
    OUTPUT_DIR / "camera02_complete_trajectories.csv",
    index=False
)

ade_summary.to_csv(
    OUTPUT_DIR / "camera02_ade_comparison.csv",
    index=False
)

# ==========================================================
# PLOT 1: FDE COMPARISON
# ==========================================================

x = np.arange(len(overall))
width = 0.36

plt.figure(figsize=(10, 6))

plt.bar(
    x - width / 2,
    overall["cv_mean_fde_m"],
    width,
    label="Constant Velocity"
)

plt.bar(
    x + width / 2,
    overall["ctrv_mean_fde_m"],
    width,
    label="CTRV"
)

plt.xticks(
    x,
    [f"{h:g}s" for h in overall["horizon_seconds"]]
)

plt.xlabel("Prediction horizon")
plt.ylabel("Mean displacement error (m)")
plt.title("CV vs CTRV Prediction Accuracy")
plt.legend()
plt.grid(axis="y", alpha=0.25)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "camera02_fde_comparison.png",
    dpi=180
)

plt.close()

# ==========================================================
# PLOT 2: RMSE AND P95
# ==========================================================

plt.figure(figsize=(10, 6))

plt.plot(
    overall["horizon_seconds"],
    overall["cv_rmse_m"],
    "o-",
    label="CV RMSE"
)

plt.plot(
    overall["horizon_seconds"],
    overall["ctrv_rmse_m"],
    "o-",
    label="CTRV RMSE"
)

plt.plot(
    overall["horizon_seconds"],
    overall["cv_p95_m"],
    "s--",
    label="CV P95"
)

plt.plot(
    overall["horizon_seconds"],
    overall["ctrv_p95_m"],
    "s--",
    label="CTRV P95"
)

plt.xlabel("Prediction horizon (seconds)")
plt.ylabel("Error (metres)")
plt.title("Trajectory Error and Tail Risk")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "camera02_rmse_p95_comparison.png",
    dpi=180
)

plt.close()

# ==========================================================
# PLOT 3: PERCENTAGE IMPROVEMENT
# ==========================================================

improvement = overall["improvement_percent"]

colors = [
    "seagreen" if value >= 0 else "indianred"
    for value in improvement
]

plt.figure(figsize=(10, 6))

bars = plt.bar(
    x,
    improvement,
    color=colors
)

plt.axhline(0, color="black", linewidth=1)

plt.bar_label(
    bars,
    fmt="%.1f%%",
    padding=3
)

plt.xticks(
    x,
    [f"{h:g}s" for h in overall["horizon_seconds"]]
)

plt.ylabel("CTRV improvement over CV (%)")
plt.title("Relative Trajectory Prediction Improvement")
plt.grid(axis="y", alpha=0.25)
plt.margins(y=0.15)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "camera02_prediction_improvement.png",
    dpi=180
)

plt.close()

# ==========================================================
# PLOT 4: PAIRED MODEL WIN RATES
# ==========================================================

plt.figure(figsize=(10, 6))

cv_wins = overall["cv_win_percent"].to_numpy()
ctrv_wins = overall["ctrv_win_percent"].to_numpy()
ties = overall["tie_percent"].to_numpy()

plt.bar(x, cv_wins, label="CV better")

plt.bar(
    x,
    ctrv_wins,
    bottom=cv_wins,
    label="CTRV better"
)

plt.bar(
    x,
    ties,
    bottom=cv_wins + ctrv_wins,
    label="Tie"
)

plt.xticks(
    x,
    [f"{h:g}s" for h in overall["horizon_seconds"]]
)

plt.ylim(0, 100)
plt.ylabel("Paired predictions (%)")
plt.title("Prediction Model Win Rates")
plt.legend()
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "camera02_model_win_rates.png",
    dpi=180
)

plt.close()

# ==========================================================
# PLOT 5: TURNING PERFORMANCE
# ==========================================================

plt.figure(figsize=(11, 6))

for motion in turn_groups:

    group = turn_metrics[
        turn_metrics["evaluation_group"] == motion
    ].sort_values("horizon_seconds")

    if group.empty:
        continue

    plt.plot(
        group["horizon_seconds"],
        group["improvement_percent"],
        marker="o",
        label=motion
    )

plt.axhline(0, color="black", linestyle="--")
plt.xlabel("Prediction horizon (seconds)")
plt.ylabel("CTRV improvement over CV (%)")
plt.title("Prediction Improvement by Estimated Turning Motion")
plt.legend()
plt.grid(alpha=0.3)
plt.tight_layout()

plt.savefig(
    OUTPUT_DIR / "camera02_turning_performance.png",
    dpi=180
)

plt.close()

print("\n" + "=" * 60)
print(f"Output directory: {OUTPUT_DIR.resolve()}")
print("MODEL COMPARISON COMPLETED")
print("=" * 60)

