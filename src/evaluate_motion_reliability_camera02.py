import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

MOTION_PATH = Path(
    "outputs/motion/camera02_motion_tracks.csv"
)

MATCHED_PATH = Path(
    "outputs/speed_validation/camera02_matched_speed_observations.csv"
)

REFERENCE_PATH = Path(
    "outputs/speed_validation/camera02_reference_speed_tracks.csv"
)

OUTPUT_DIR = Path("outputs/motion_validation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

print("=" * 60)
print("MOTION RELIABILITY EVALUATION")
print("=" * 60)

# ==========================================================
# LOAD DATA
# ==========================================================

motion = pd.read_csv(MOTION_PATH)
matched = pd.read_csv(MATCHED_PATH)
reference = pd.read_csv(REFERENCE_PATH)

reference_valid = reference[
    reference["speed_valid"].eq(True)
]

total_reference = len(reference_valid)

print("Motion observations:", len(motion))
print("Matched speed observations:", len(matched))
print("Valid reference speeds:", total_reference)

# ==========================================================
# JOIN RELIABILITY WITH EXISTING MATCHES
# ==========================================================

motion_columns = [
    "camera_id",
    "frame_id",
    "track_id",
    "motion_reliability",
    "prediction_ready",
    "distance_zone",
    "track_history_seconds",
    "heading_reliable"
]

motion_subset = motion[motion_columns].rename(
    columns={"track_id": "pred_track_id"}
)

keys = [
    "camera_id",
    "frame_id",
    "pred_track_id"
]

merged = matched.merge(
    motion_subset,
    on=keys,
    how="left",
    validate="one_to_one",
    indicator=True
)

missing = merged["_merge"].ne("both").sum()

print("\nSuccessfully joined:", len(merged) - missing)
print("Unmatched reliability records:", missing)

if missing > 0:
    raise RuntimeError(
        "Some matched observations have no reliability record."
    )

merged = merged.drop(columns="_merge")

ready = merged[
    merged["prediction_ready"].eq(True)
].copy()

not_ready = merged[
    ~merged["prediction_ready"].eq(True)
].copy()

high = ready[
    ready["motion_reliability"].eq("high")
].copy()

medium = ready[
    ready["motion_reliability"].eq("medium")
].copy()

# ==========================================================
# METRIC CALCULATION
# ==========================================================

def calculate_metrics(name, data):

    error = data["speed_error_kmh"].dropna()
    absolute_error = error.abs()

    heading = data["heading_error_deg"].dropna()
    position = data["position_error_m"].dropna()

    return {
        "evaluation_group": name,

        "observations": len(data),

        "matched_retention_percent":
            len(data) / len(merged) * 100,

        "reference_coverage_percent":
            len(data) / total_reference * 100,

        "reference_vehicles":
            data["ref_track_id"].nunique(),

        "prediction_track_ids":
            data["pred_track_id"].nunique(),

        "mae_kmh":
            absolute_error.mean(),

        "rmse_kmh":
            np.sqrt((error ** 2).mean()),

        "bias_kmh":
            error.mean(),

        "median_absolute_error_kmh":
            absolute_error.median(),

        "p95_absolute_error_kmh":
            absolute_error.quantile(0.95),

        "maximum_absolute_error_kmh":
            absolute_error.max(),

        "within_5_kmh_percent":
            (absolute_error <= 5).mean() * 100,

        "within_10_kmh_percent":
            (absolute_error <= 10).mean() * 100,

        "mean_position_error_m":
            position.mean(),

        "mean_heading_error_deg":
            heading.mean(),

        "heading_evaluation_pairs":
            len(heading)
    }

# ==========================================================
# COMPARE RELIABILITY GROUPS
# ==========================================================

results = pd.DataFrame([
    calculate_metrics("Before_Filtering", merged),
    calculate_metrics("Prediction_Ready", ready),
    calculate_metrics("Not_Ready", not_ready),
    calculate_metrics("High_Reliability", high),
    calculate_metrics("Medium_Reliability", medium)
])

print("\n" + "=" * 60)
print("RELIABILITY COMPARISON RESULTS")
print("=" * 60)

display_columns = [
    "evaluation_group",
    "observations",
    "mae_kmh",
    "rmse_kmh",
    "bias_kmh",
    "p95_absolute_error_kmh",
    "mean_position_error_m",
    "mean_heading_error_deg",
    "reference_coverage_percent"
]

print(
    results[display_columns]
    .round(3)
    .to_string(index=False)
)

# ==========================================================
# IMPROVEMENT CALCULATION
# ==========================================================

before = results.iloc[0]
after = results.iloc[1]

print("\n" + "=" * 60)
print("FILTERING IMPROVEMENTS")
print("=" * 60)

metrics = [
    "mae_kmh",
    "rmse_kmh",
    "p95_absolute_error_kmh",
    "mean_position_error_m",
    "mean_heading_error_deg"
]

improvements = []

for metric in metrics:

    old = before[metric]
    new = after[metric]

    improvement = (
        (old - new) / old * 100
        if old > 0 else np.nan
    )

    improvements.append({
        "metric": metric,
        "before": old,
        "after": new,
        "improvement_percent": improvement
    })

    print(
        f"{metric}: "
        f"{old:.4f} -> {new:.4f} "
        f"({improvement:.2f}% improvement)"
    )

print("\nMatched observations retained:",
      len(ready), "/", len(merged))

print(
    "Matched observation retention:",
    round(len(ready) / len(merged) * 100, 2),
    "%"
)

print(
    "Reference speed coverage:",
    round(before["reference_coverage_percent"], 2),
    "% ->",
    round(after["reference_coverage_percent"], 2),
    "%"
)

print(
    "Reference vehicles retained:",
    ready["ref_track_id"].nunique(),
    "/",
    merged["ref_track_id"].nunique()
)

# ==========================================================
# SAVE RESULTS
# ==========================================================

results.to_csv(
    OUTPUT_DIR / "camera02_reliability_metrics.csv",
    index=False
)

pd.DataFrame(improvements).to_csv(
    OUTPUT_DIR / "camera02_reliability_improvements.csv",
    index=False
)

merged.to_csv(
    OUTPUT_DIR / "camera02_evaluated_motion.csv",
    index=False
)

ready.to_csv(
    OUTPUT_DIR / "camera02_prediction_ready_matches.csv",
    index=False
)

# ==========================================================
# VISUALIZATION 1: ERROR COMPARISON
# ==========================================================

plot_groups = results.iloc[[0, 1, 3, 4]]

fig, ax = plt.subplots(figsize=(11, 6))

x = np.arange(len(plot_groups))
width = 0.35

ax.bar(
    x - width / 2,
    plot_groups["mae_kmh"],
    width,
    label="MAE",
    color="steelblue"
)

ax.bar(
    x + width / 2,
    plot_groups["rmse_kmh"],
    width,
    label="RMSE",
    color="darkorange"
)

ax.set_xticks(x)

ax.set_xticklabels([
    "Before filtering",
    "Prediction ready",
    "High reliability",
    "Medium reliability"
])

ax.set_ylabel("Speed error (km/h)")
ax.set_title("Speed Accuracy Before and After Reliability Filtering")
ax.legend()
ax.grid(axis="y", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_reliability_comparison.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 2: SPEED AGREEMENT
# ==========================================================

fig, ax = plt.subplots(figsize=(8, 8))

ax.scatter(
    not_ready["ref_speed_kmh"],
    not_ready["pred_speed_kmh"],
    s=8,
    alpha=0.25,
    color="tomato",
    label="Not prediction ready"
)

ax.scatter(
    ready["ref_speed_kmh"],
    ready["pred_speed_kmh"],
    s=8,
    alpha=0.4,
    color="seagreen",
    label="Prediction ready"
)

limit = max(
    merged["ref_speed_kmh"].max(),
    merged["pred_speed_kmh"].max()
)

ax.plot(
    [0, limit],
    [0, limit],
    "k--",
    label="Perfect agreement"
)

ax.set_xlabel("Reference speed (km/h)")
ax.set_ylabel("Estimated speed (km/h)")
ax.set_title("Speed Agreement by Motion Reliability")
ax.legend()
ax.grid(alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_filtered_speed_agreement.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 3: COVERAGE
# ==========================================================

fig, ax = plt.subplots(figsize=(9, 5))

coverage = [
    before["reference_coverage_percent"],
    after["reference_coverage_percent"]
]

bars = ax.bar(
    ["Before filtering", "Prediction ready"],
    coverage,
    color=["steelblue", "seagreen"],
    width=0.5
)

ax.bar_label(
    bars,
    labels=[f"{v:.2f}%" for v in coverage],
    padding=5
)

ax.set_ylim(0, 100)
ax.set_ylabel("Reference speed coverage (%)")
ax.set_title("Accuracy-Coverage Trade-off")
ax.grid(axis="y", alpha=0.2)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_reliability_coverage.png",
    dpi=180
)

plt.close(fig)

print("\nOutput directory:", OUTPUT_DIR.resolve())

print("\nMOTION RELIABILITY EVALUATION COMPLETED")
