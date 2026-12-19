import pandas as pd
import numpy as np
from pathlib import Path

PATH = Path(
    "data/raw/RoundaboutHD/"
    "Multi_CAM_Ground_Turth.txt"
)

COLUMNS = [
    "camera_id",
    "track_id",
    "frame_id",
    "x1",
    "y1",
    "width",
    "height",
    "world_x",
    "world_y"
]

print("=" * 60)
print("MULTI-CAMERA GROUND TRUTH INSPECTION")
print("=" * 60)

df = pd.read_csv(
    PATH,
    sep=r"\s+",
    header=None,
    names=COLUMNS
)

print("\nTotal observations:", len(df))
print("Unique global vehicle IDs:", df["track_id"].nunique())

print("\nAvailable cameras:")
print(df["camera_id"].value_counts().sort_index())

print("\nFrame range by camera:")
print(
    df.groupby("camera_id")["frame_id"]
    .agg(["min", "max"])
)

# Identify potentially missing world coordinates

finite = np.isfinite(
    df[["world_x", "world_y"]]
    .to_numpy(dtype=float)
).all(axis=1)

sentinel = (
    (df["world_x"] == -1)
    & (df["world_y"] == -1)
)

df["world_available"] = finite & ~sentinel

print("\n" + "=" * 60)
print("WORLD COORDINATE AVAILABILITY")
print("=" * 60)

print("Total observations:", len(df))
print("Missing (-1, -1):", sentinel.sum())
print("Non-finite coordinates:", (~finite).sum())

print(
    "Potentially available coordinates:",
    df["world_available"].sum()
)

summary = df.groupby("camera_id").agg(
    total_observations=("frame_id", "count"),
    available_world=("world_available", "sum"),
    unique_tracks=("track_id", "nunique")
)

summary["availability_percent"] = (
    summary["available_world"]
    / summary["total_observations"]
    * 100
)

print("\nAvailability by camera:")
print(summary.round(3))

# Inspect Camera 01

camera01 = df[df["camera_id"] == 1].copy()

print("\n" + "=" * 60)
print("CAMERA 01 ANALYSIS")
print("=" * 60)

print("Total observations:", len(camera01))

available = camera01[
    camera01["world_available"]
].copy()

print("Available world observations:", len(available))

if not available.empty:

    print("\nWorld coordinate statistics:")

    print(
        available[["world_x", "world_y"]]
        .describe()
    )

    print("\nFirst 15 available world observations:")

    print(
        available.head(15).to_string(index=False)
    )

else:

    print("No available world coordinates found.")

# Inspect both possible frame indexing conventions

print("\n" + "=" * 60)
print("FIRST 900 FRAMES")
print("=" * 60)

for start in [0, 1]:

    subset = camera01[
        (camera01["frame_id"] >= start)
        & (camera01["frame_id"] < start + 900)
    ].copy()

    subset_available = subset[
        subset["world_available"]
    ]

    print("\nAssumed starting frame:", start)
    print("Observations:", len(subset))

    print(
        "Unique vehicle IDs:",
        subset["track_id"].nunique()
    )

    print(
        "Available world observations:",
        len(subset_available)
    )

    print(
        "Tracks with world coordinates:",
        subset_available["track_id"].nunique()
    )

# Save inspection results

output = Path("outputs/speed")
output.mkdir(parents=True, exist_ok=True)

summary.to_csv(
    output / "ground_truth_availability.csv"
)

print("\nOutput:")
print(output / "ground_truth_availability.csv")

print("\nGROUND TRUTH INSPECTION COMPLETED")