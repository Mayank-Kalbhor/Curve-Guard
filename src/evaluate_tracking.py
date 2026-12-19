
from pathlib import Path
import pandas as pd
import numpy as np
import motmetrics as mm

# Compatibility with NumPy 2.x
if not hasattr(np, "asfarray"):
    np.asfarray = lambda a: np.asarray(
        a, dtype=np.float64
    )

# ==========================================
# CONFIGURATION
# ==========================================

GT_PATH = Path(
    "data/raw/RoundaboutHD/"
    "imagesc001/SCT/SCT_GT.txt"
)

PRED_PATH = Path(
    "outputs/tracking/camera01_tracks.csv"
)

OUTPUT = Path("outputs/tracking_evaluation")
OUTPUT.mkdir(parents=True, exist_ok=True)

MAX_FRAMES = 900
IOU_THRESHOLD = 0.5

# ==========================================
# LOAD GROUND TRUTH
# ==========================================

gt = pd.read_csv(
    GT_PATH,
    sep=r"\s+",
    header=None,
    names=[
        "frame_id",
        "track_id",
        "x1",
        "y1",
        "x2",
        "y2",
        "class_id"
    ]
)

# Ground truth uses 1-based frame numbering.
# Our tracking CSV uses 0-based numbering.

gt["frame_id"] = gt["frame_id"] - 1

gt = gt[
    (gt["frame_id"] >= 0)
    & (gt["frame_id"] < MAX_FRAMES)
].copy()

# ==========================================
# LOAD PREDICTED TRACKS
# ==========================================

pred = pd.read_csv(PRED_PATH)

pred = pred[
    (pred["frame_id"] >= 0)
    & (pred["frame_id"] < MAX_FRAMES)
].copy()

# Convert XYXY bounding boxes to XYWH

for df in [gt, pred]:
    df["width"] = df["x2"] - df["x1"]
    df["height"] = df["y2"] - df["y1"]

    df.drop(
        df[
            (df["width"] <= 0)
            | (df["height"] <= 0)
        ].index,
        inplace=True
    )

print("=" * 60)
print("TRACKING ACCURACY EVALUATION")
print("=" * 60)

print("Frames:", MAX_FRAMES)
print("Ground truth observations:", len(gt))
print("Predicted observations:", len(pred))

print(
    "Ground truth vehicle IDs:",
    gt["track_id"].nunique()
)

print(
    "Predicted track IDs:",
    pred["track_id"].nunique()
)

# ==========================================
# FRAME-BY-FRAME EVALUATION
# ==========================================

acc = mm.MOTAccumulator(auto_id=True)

for frame in range(MAX_FRAMES):

    gt_frame = gt[gt["frame_id"] == frame]
    pred_frame = pred[pred["frame_id"] == frame]

    gt_ids = gt_frame["track_id"].tolist()
    pred_ids = pred_frame["track_id"].tolist()

    gt_boxes = gt_frame[
        ["x1", "y1", "width", "height"]
    ].to_numpy(dtype=float)

    pred_boxes = pred_frame[
        ["x1", "y1", "width", "height"]
    ].to_numpy(dtype=float)

    distances = mm.distances.iou_matrix(
        gt_boxes,
        pred_boxes,
        max_iou=1 - IOU_THRESHOLD
    )

    acc.update(
        gt_ids,
        pred_ids,
        distances
    )

    if (frame + 1) % 100 == 0:
        print(
            f"Evaluated {frame + 1}/{MAX_FRAMES}",
            flush=True
        )

# ==========================================
# CALCULATE TRACKING METRICS
# ==========================================

mh = mm.metrics.create()

metrics = [
    "num_frames",
    "num_unique_objects",
    "mota",
    "motp",
    "idf1",
    "idp",
    "idr",
    "precision",
    "recall",
    "num_switches",
    "num_false_positives",
    "num_misses",
    "mostly_tracked",
    "mostly_lost",
    "num_fragmentations"
]

summary = mh.compute(
    acc,
    metrics=metrics,
    name="ByteTrack_Camera01"
)

print("\n" + "=" * 60)
print("TRACKING EVALUATION RESULTS")
print("=" * 60)

print(
    mm.io.render_summary(
        summary,
        formatters=mh.formatters,
        namemap=mm.io.motchallenge_metric_names
    )
)

summary.to_csv(
    OUTPUT / "tracking_metrics.csv"
)

acc.events.to_csv(
    OUTPUT / "tracking_events.csv"
)

print("\nResults saved:", OUTPUT.resolve())

print("\nTRACKING EVALUATION COMPLETED")
