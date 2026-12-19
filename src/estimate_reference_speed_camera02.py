import numpy as np
import pandas as pd
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from pathlib import Path

# ==========================================================
# CONFIGURATION
# ==========================================================

INPUT_PATH = Path(
    "outputs/speed_validation/camera02_reference_world_tracks.csv"
)

OUTPUT_DIR = Path("outputs/speed_validation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

OUTPUT_PATH = OUTPUT_DIR / "camera02_reference_speed_tracks.csv"

FPS = 15
WINDOW_SECONDS = 1.0
MIN_OBSERVATIONS = 5
MIN_DURATION = 0.4

MAX_SPEED_KMH = 120.0
MAX_ACCELERATION = 12.0

print("=" * 60)
print("REFERENCE VEHICLE SPEED ESTIMATION")
print("=" * 60)

# ==========================================================
# LOAD VALID WORLD COORDINATES
# ==========================================================

df = pd.read_csv(INPUT_PATH)

print("Original observations:", len(df))

df = df[df["projection_valid"] == True].copy()

finite = np.isfinite(
    df[
        [
            "world_x_m",
            "world_y_m",
            "timestamp_seconds"
        ]
    ].to_numpy()
).all(axis=1)

df = df[finite].copy()

df = df.sort_values(
    ["camera_id", "track_id", "frame_id"]
).reset_index(drop=True)

print("Valid observations:", len(df))
print("Unique track IDs:", df["track_id"].nunique())

# ==========================================================
# INITIALIZE OUTPUT COLUMNS
# ==========================================================

columns = [
    "raw_speed_kmh",
    "velocity_x_mps",
    "velocity_y_mps",
    "speed_mps",
    "speed_kmh",
    "acceleration_mps2",
    "heading_deg",
    "fit_residual_m",
    "window_duration_s"
]

for column in columns:
    df[column] = np.nan

df["segment_id"] = -1
df["window_observations"] = 0
df["speed_valid"] = False
df["speed_status"] = "insufficient_history"

# ==========================================================
# PROCESS EACH VEHICLE TRACK
# ==========================================================

for (camera_id, track_id), group in df.groupby(
    ["camera_id", "track_id"]
):

    group = group.copy()

    # Start a new segment after missing frames.
    # Never calculate speed across invalid observations.

    frame_gap = group["frame_id"].diff()
    time_gap = group["timestamp_seconds"].diff()

    breaks = (
        (frame_gap != 1)
        | (time_gap <= 0)
        | (time_gap > 1.5 / FPS)
    )

    group["segment_id"] = breaks.cumsum()

    for segment_id, segment in group.groupby(
        "segment_id"
    ):

        indices = segment.index.to_numpy()

        t = segment[
            "timestamp_seconds"
        ].to_numpy(dtype=float)

        x = segment[
            "world_x_m"
        ].to_numpy(dtype=float)

        y = segment[
            "world_y_m"
        ].to_numpy(dtype=float)

        df.loc[indices, "segment_id"] = segment_id

        previous_velocity = None
        previous_time = None

        for i in range(len(segment)):

            idx = indices[i]

            # Raw frame-to-frame speed for comparison

            if i > 0:

                dt = t[i] - t[i - 1]

                if dt > 0:

                    displacement = np.hypot(
                        x[i] - x[i - 1],
                        y[i] - y[i - 1]
                    )

                    df.at[idx, "raw_speed_kmh"] = (
                        displacement / dt * 3.6
                    )

            # Use current and past observations only

            start = np.searchsorted(
                t,
                t[i] - WINDOW_SECONDS
            )

            tw = t[start:i + 1]
            xw = x[start:i + 1]
            yw = y[start:i + 1]

            duration = tw[-1] - tw[0]

            df.at[idx, "window_observations"] = len(tw)
            df.at[idx, "window_duration_s"] = duration

            if len(tw) < MIN_OBSERVATIONS:
                continue

            if duration < MIN_DURATION:
                continue

            # Center timestamps for numerical stability

            tc = tw - tw.mean()

            # Fit position against time

            vx, intercept_x = np.polyfit(
                tc, xw, 1
            )

            vy, intercept_y = np.polyfit(
                tc, yw, 1
            )

            speed_mps = np.hypot(vx, vy)
            speed_kmh = speed_mps * 3.6

            predicted_x = vx * tc + intercept_x
            predicted_y = vy * tc + intercept_y

            residual = np.sqrt(
                np.mean(
                    (xw - predicted_x) ** 2
                    + (yw - predicted_y) ** 2
                )
            )

            df.at[idx, "velocity_x_mps"] = vx
            df.at[idx, "velocity_y_mps"] = vy
            df.at[idx, "speed_mps"] = speed_mps
            df.at[idx, "speed_kmh"] = speed_kmh
            df.at[idx, "fit_residual_m"] = residual

            # Compass heading:
            # North = 0, East = 90 degrees

            if speed_mps >= 0.5:

                heading = (
                    np.degrees(np.arctan2(vx, vy))
                    + 360
                ) % 360

                df.at[idx, "heading_deg"] = heading

            # Estimate acceleration from velocity change

            acceleration = np.nan

            if previous_velocity is not None:

                dt = t[i] - previous_time

                if dt > 0:

                    acceleration = np.hypot(
                        vx - previous_velocity[0],
                        vy - previous_velocity[1]
                    ) / dt

                    df.at[
                        idx, "acceleration_mps2"
                    ] = acceleration

            previous_velocity = (vx, vy)
            previous_time = t[i]

            # Flag physically implausible estimates

            if speed_kmh > MAX_SPEED_KMH:

                df.at[idx, "speed_status"] = (
                    "speed_outlier"
                )

                continue

            if (
                np.isfinite(acceleration)
                and acceleration > MAX_ACCELERATION
            ):

                df.at[idx, "speed_status"] = (
                    "acceleration_outlier"
                )

                continue

            df.at[idx, "speed_valid"] = True
            df.at[idx, "speed_status"] = "valid"

# ==========================================================
# SAVE RESULTS
# ==========================================================

df.to_csv(OUTPUT_PATH, index=False)

valid = df[df["speed_valid"] == True].copy()

print("\n" + "=" * 60)
print("SPEED ESTIMATION RESULTS")
print("=" * 60)

print("Input valid projections:", len(df))
print("Valid speed estimates:", len(valid))
print("Other observations:", len(df) - len(valid))

print("\nSpeed status distribution:")
print(df["speed_status"].value_counts())

print("\nVehicles with valid speed estimates:")
print(valid["track_id"].nunique())

print("\nRaw speed statistics (km/h):")
print(df["raw_speed_kmh"].describe())

print("\nValid smoothed speed statistics (km/h):")
print(valid["speed_kmh"].describe())

print("\nTrajectory fit residuals (metres):")
print(valid["fit_residual_m"].describe())

# ==========================================================
# PER-VEHICLE SUMMARY
# ==========================================================

summary = valid.groupby(
    ["camera_id", "track_id"]
).agg(
    class_name=("class_name", "first"),
    observations=("speed_kmh", "count"),
    mean_speed_kmh=("speed_kmh", "mean"),
    median_speed_kmh=("speed_kmh", "median"),
    max_speed_kmh=("speed_kmh", "max"),
    mean_fit_residual_m=("fit_residual_m", "mean")
).reset_index()

summary.to_csv(
    OUTPUT_DIR / "camera02_reference_speed_summary.csv",
    index=False
)

print("\nFirst 15 vehicle summaries:")
print(
    summary.head(15).round(3).to_string(index=False)
)

# ==========================================================
# VISUALIZATION 1: SPEED DISTRIBUTION
# ==========================================================

fig, ax = plt.subplots(figsize=(12, 7))

ax.hist(
    valid["speed_kmh"],
    bins=30,
    color="steelblue",
    edgecolor="black",
    alpha=0.8
)

ax.set_title("Camera 02 - Vehicle Speed Distribution")
ax.set_xlabel("Estimated speed (km/h)")
ax.set_ylabel("Number of observations")
ax.grid(alpha=0.3)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_reference_speed_distribution.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 2: RAW VS SMOOTHED SPEED
# ==========================================================

top_tracks = (
    valid.groupby("track_id")
    .size()
    .nlargest(6)
    .index
)

fig, axes = plt.subplots(
    3, 2,
    figsize=(16, 12)
)

axes = axes.flatten()

for ax, track_id in zip(axes, top_tracks):

    track = df[df["track_id"] == track_id]

    for _, segment in track.groupby("segment_id"):

        ax.plot(
            segment["timestamp_seconds"],
            segment["raw_speed_kmh"],
            color="orange",
            alpha=0.5
        )

        accepted_speed = segment[
            "speed_kmh"
        ].where(segment["speed_valid"])

        ax.plot(
            segment["timestamp_seconds"],
            accepted_speed,
            color="green",
            linewidth=2
        )

    ax.set_title(f"Track ID {track_id}")
    ax.set_xlabel("Time (seconds)")
    ax.set_ylabel("Speed (km/h)")
    ax.grid(alpha=0.3)

for ax in axes[len(top_tracks):]:
    ax.set_visible(False)

fig.suptitle(
    "Raw Speed (Orange) vs Smoothed Speed (Green)"
)

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_reference_speed_comparison.png",
    dpi=180
)

plt.close(fig)

# ==========================================================
# VISUALIZATION 3: SPEED-COLORED WORLD TRAJECTORIES
# ==========================================================

fig, ax = plt.subplots(figsize=(15, 11))

scatter = ax.scatter(
    valid["world_x_m"],
    valid["world_y_m"],
    c=valid["speed_kmh"],
    cmap="turbo",
    s=10,
    alpha=0.8
)

ax.scatter(
    0, 0,
    marker="^",
    color="black",
    s=150,
    label="Camera 02"
)

fig.colorbar(
    scatter,
    ax=ax,
    label="Estimated speed (km/h)"
)

ax.set_title("Camera 02 - Speed-Colored Trajectories")
ax.set_xlabel("World X (metres)")
ax.set_ylabel("World Y (metres)")
ax.set_aspect("equal")
ax.grid(alpha=0.3)
ax.legend()

fig.tight_layout()

fig.savefig(
    OUTPUT_DIR / "camera02_reference_speed_map.png",
    dpi=200
)

plt.close(fig)

print("\nOutput:", OUTPUT_PATH.resolve())
print("\nSPEED ESTIMATION COMPLETED")

