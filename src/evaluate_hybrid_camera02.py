
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

CV_PATH = Path(
    "outputs/prediction_validation/"
    "camera02_cv_evaluated_predictions.csv"
)

HYBRID_PATH = Path(
    "outputs/prediction/camera02_hybrid_predictions.csv"
)

OUTPUT_DIR = Path("outputs/hybrid_evaluation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

KEYS = [
    "camera_id",
    "source_frame",
    "track_id",
    "segment_id",
    "horizon_seconds"
]

print("=" * 65)
print("CV VS CTRV VS HYBRID TRAJECTORY EVALUATION")
print("=" * 65)

# ==========================================================
# LOAD DATA
# ==========================================================

cv = pd.read_csv(CV_PATH)
hybrid = pd.read_csv(HYBRID_PATH)

cv = cv[
    cv["evaluation_valid"]
    .astype(str)
    .str.lower()
    .eq("true")
].copy()

print(f"Valid CV evaluation records: {len(cv)}")
print(f"Hybrid predictions: {len(hybrid)}")

# ==========================================================
# PREPARE REFERENCE COORDINATES
# ==========================================================

reference = cv[
    KEYS + [
        "ref_track_id",
        "reference_future_x_m",
        "reference_future_y_m"
    ]
].copy()

# ==========================================================
# PAIR IDENTICAL PREDICTIONS
# ==========================================================

df = hybrid.merge(
    reference,
    on=KEYS,
    how="inner",
    validate="one_to_one"
)

print(f"Successfully paired records: {len(df)}")
print(f"Unmatched reference records: {len(cv) - len(df)}")

if len(df) != len(cv):
    raise RuntimeError(
        "Not all reference observations were matched."
    )

if df.empty:
    raise RuntimeError("No paired predictions found.")

# ==========================================================
# CALCULATE ERRORS
# ==========================================================

models = {
    "CV": (
        "cv_predicted_x_m",
        "cv_predicted_y_m"
    ),
    "CTRV": (
        "ctrv_predicted_x_m",
        "ctrv_predicted_y_m"
    ),
    "Hybrid": (
        "predicted_x_m",
        "predicted_y_m"
    )
}

for model, (x_col, y_col) in models.items():

    df[f"{model}_error_m"] = np.hypot(
        df[x_col] - df["reference_future_x_m"],
        df[y_col] - df["reference_future_y_m"]
    )

error_columns = [
    "CV_error_m",
    "CTRV_error_m",
    "Hybrid_error_m"
]

if not np.isfinite(
    df[error_columns].to_numpy()
).all():
    raise RuntimeError("Invalid evaluation errors.")

# ==========================================================
# EVALUATION METRICS
# ==========================================================

def calculate_metrics(group, model):

    errors = group[f"{model}_error_m"].to_numpy()

    return {
        "model": model,
        "observations": len(errors),
        "mean_fde_m": np.mean(errors),
        "median_fde_m": np.median(errors),
        "rmse_m": np.sqrt(np.mean(errors ** 2)),
        "p95_error_m": np.percentile(errors, 95),
        "max_error_m": np.max(errors),
        "within_2m_percent": 100 * np.mean(errors <= 2),
        "within_5m_percent": 100 * np.mean(errors <= 5),
        "within_10m_percent": 100 * np.mean(errors <= 10)
    }

records = []

for horizon, group in df.groupby("horizon_seconds"):

    for model in models:

        result = calculate_metrics(group, model)
        result["horizon_seconds"] = horizon
        records.append(result)

metrics = pd.DataFrame(records)

metrics = metrics[
    ["horizon_seconds", "model"] +
    [
        c for c in metrics.columns
        if c not in ["horizon_seconds", "model"]
    ]
]

# ==========================================================
# MODEL COMPARISON
# ==========================================================

comparison = metrics.pivot(
    index="horizon_seconds",
    columns="model",
    values="mean_fde_m"
).reset_index()

comparison["hybrid_vs_cv_percent"] = (
    100 * (comparison["CV"] - comparison["Hybrid"])
    / comparison["CV"]
)

comparison["hybrid_vs_ctrv_percent"] = (
    100 * (comparison["CTRV"] - comparison["Hybrid"])
    / comparison["CTRV"]
)

comparison["best_model"] = comparison[
    ["CV", "CTRV", "Hybrid"]
].apply(
    lambda row: "/".join(
        row.index[np.isclose(row, row.min())]
    ),
    axis=1
)

print("\n" + "=" * 65)
print("OVERALL MODEL COMPARISON")
print("=" * 65)

print(
    comparison.round(4).to_string(index=False)
)

print("\nDetailed evaluation metrics:")

print(
    metrics[[
        "horizon_seconds",
        "model",
        "observations",
        "mean_fde_m",
        "rmse_m",
        "p95_error_m",
        "within_2m_percent",
        "within_5m_percent"
    ]].round(3).to_string(index=False)
)

# ==========================================================
# EVALUATE BY TURNING MOTION
# ==========================================================

turn_rate = df["absolute_turn_rate_deg_s"]

df["motion_group"] = np.select(
    [
        df["turn_status"].eq("straight_motion"),
        ~df["turn_status"].eq("valid_turn"),
        turn_rate < 5,
        turn_rate < 15
    ],
    [
        "straight",
        "unknown_or_fallback",
        "slight_turn",
        "moderate_turn"
    ],
    default="sharp_turn"
)

turning_records = []

for (motion, horizon), group in df.groupby(
    ["motion_group", "horizon_seconds"]
):

    cv_error = group["CV_error_m"].mean()
    ctrv_error = group["CTRV_error_m"].mean()
    hybrid_error = group["Hybrid_error_m"].mean()

    turning_records.append({
        "motion_group": motion,
        "horizon_seconds": horizon,
        "observations": len(group),
        "cv_mean_fde_m": cv_error,
        "ctrv_mean_fde_m": ctrv_error,
        "hybrid_mean_fde_m": hybrid_error,
        "hybrid_vs_cv_percent": (
            100 * (cv_error - hybrid_error) / cv_error
            if cv_error > 0 else 0
        )
    })

turning = pd.DataFrame(turning_records)

print("\n" + "=" * 65)
print("PERFORMANCE BY TURNING MOTION")
print("=" * 65)

print(turning.round(3).to_string(index=False))

# ==========================================================
# COMPLETE TRAJECTORY SAMPLED ADE
# ==========================================================

trajectory_keys = [
    "camera_id",
    "source_frame",
    "track_id",
    "segment_id"
]

complete_records = []

for _, group in df.groupby(trajectory_keys):

    if set(group["horizon_seconds"]) != {1, 2, 3, 5}:
        continue

    if len(group) != 4:
        continue

    record = {}

    for model in models:

        record[f"{model}_sampled_ade_m"] = (
            group[f"{model}_error_m"].mean()
        )

        record[f"{model}_fde_5s_m"] = (
            group.loc[
                group["horizon_seconds"].eq(5),
                f"{model}_error_m"
            ].iloc[0]
        )

    complete_records.append(record)

complete = pd.DataFrame(complete_records)

if complete.empty:
    raise RuntimeError("No complete trajectories.")

ade_records = []

for model in models:

    ade_records.append({
        "model": model,
        "complete_trajectories": len(complete),
        "sampled_ade_m": (
            complete[f"{model}_sampled_ade_m"].mean()
        ),
        "mean_fde_5s_m": (
            complete[f"{model}_fde_5s_m"].mean()
        )
    })

ade = pd.DataFrame(ade_records)

print("\n" + "=" * 65)
print("COMPLETE TRAJECTORY COMPARISON")
print("=" * 65)

print(ade.round(4).to_string(index=False))

# ==========================================================
# SHORT-TERM COMPARISON
# ==========================================================

short_term = df[
    df["horizon_seconds"].isin([1, 2, 3])
]

short_metrics = pd.DataFrame([
    calculate_metrics(short_term, model)
    for model in models
])

print("\n" + "=" * 65)
print("SHORT-TERM PREDICTION: 1 TO 3 SECONDS")
print("=" * 65)

print(short_metrics.round(4).to_string(index=False))

# ==========================================================
# SAVE CSV FILES
# ==========================================================

outputs = {
    "camera02_three_model_metrics.csv": metrics,
    "camera02_hybrid_comparison.csv": comparison,
    "camera02_hybrid_turning_metrics.csv": turning,
    "camera02_hybrid_ade_comparison.csv": ade,
    "camera02_hybrid_evaluated_predictions.csv": df,
    "camera02_short_term_metrics.csv": short_metrics
}

for filename, data in outputs.items():

    data.to_csv(
        OUTPUT_DIR / filename,
        index=False
    )

# ==========================================================
# GRAPH 1: THREE MODEL COMPARISON
# ==========================================================

horizons = comparison["horizon_seconds"].to_numpy()

x = np.arange(len(horizons))
width = 0.25

colors = {
    "CV": "#2563eb",
    "CTRV": "#f59e0b",
    "Hybrid": "#16a34a"
}

fig, ax = plt.subplots(figsize=(11, 6))

for index, model in enumerate(models):

    ax.bar(
        x + (index - 1) * width,
        comparison[model],
        width,
        label=model,
        color=colors[model]
    )

ax.set_xticks(x)
ax.set_xticklabels([f"{h:g}s" for h in horizons])
ax.set_xlabel("Prediction horizon")
ax.set_ylabel("Mean displacement error (m)")
ax.set_title("CV vs CTRV vs Adaptive Hybrid")
ax.legend()
ax.grid(axis="y", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_three_model_comparison.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 2: HYBRID IMPROVEMENT
# ==========================================================

fig, ax = plt.subplots(figsize=(10, 6))

values = comparison["hybrid_vs_cv_percent"]

bars = ax.bar(
    x,
    values,
    color=[
        "#16a34a" if value >= 0 else "#dc2626"
        for value in values
    ]
)

ax.bar_label(
    bars,
    labels=[f"{v:.2f}%" for v in values],
    padding=4
)

ax.axhline(0, color="black", linewidth=1)
ax.set_xticks(x)
ax.set_xticklabels([f"{h:g}s" for h in horizons])
ax.set_ylabel("Improvement over CV (%)")
ax.set_title("Adaptive Hybrid Prediction Improvement")
ax.margins(y=0.2)
ax.grid(axis="y", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_hybrid_improvement.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 3: TAIL RISK
# ==========================================================

fig, ax = plt.subplots(figsize=(11, 6))

for model in models:

    subset = metrics[
        metrics["model"].eq(model)
    ].sort_values("horizon_seconds")

    ax.plot(
        subset["horizon_seconds"],
        subset["p95_error_m"],
        marker="o",
        linewidth=2,
        color=colors[model],
        label=model
    )

ax.set_xlabel("Prediction horizon (seconds)")
ax.set_ylabel("95th percentile error (m)")
ax.set_title("Trajectory Prediction Tail Risk")
ax.set_xticks(horizons)
ax.legend()
ax.grid(alpha=0.25)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_hybrid_tail_risk.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# GRAPH 4: SHORT-TERM ERROR
# ==========================================================

fig, ax = plt.subplots(figsize=(9, 6))

x_short = np.arange(len(short_metrics))

ax.bar(
    x_short - 0.18,
    short_metrics["mean_fde_m"],
    0.36,
    label="Mean FDE"
)

ax.bar(
    x_short + 0.18,
    short_metrics["rmse_m"],
    0.36,
    label="RMSE"
)

ax.set_xticks(x_short)
ax.set_xticklabels(short_metrics["model"])
ax.set_ylabel("Error (metres)")
ax.set_title("Short-Term Prediction Accuracy: 1-3 Seconds")
ax.legend()
ax.grid(axis="y", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_short_term_comparison.png",
    dpi=180
)

plt.close(fig)

print("\n" + "=" * 65)
print(f"Output directory: {OUTPUT_DIR.resolve()}")
print("HYBRID MODEL EVALUATION COMPLETED")
print("=" * 65)

