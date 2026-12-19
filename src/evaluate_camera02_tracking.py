import cv2
import json
import numpy as np

if not hasattr(np, "asfarray"):
    np.asfarray = lambda a, dtype=np.float64: np.asarray(a, dtype=dtype)

import pandas as pd
import motmetrics as mm
from pathlib import Path

ROOT = Path("data/raw/RoundaboutHD")

GT_PATH = (
    ROOT / "imagesc002/SCT/SCT_GT.txt"
)

ROI_PATH = Path("configs/roi/camera02.json")

BASELINE_PATH = Path(
    "outputs/tracking/camera02_optimized_tracks.csv"
)

FILTERED_PATH = Path(
    "outputs/tracking/camera02_optimized_road_tracks.csv"
)

OUTPUT_DIR = Path("outputs/tracking_evaluation")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TOTAL_FRAMES = 900

with open(ROI_PATH, "r") as f:
    config = json.load(f)

polygon = np.array(
    config["polygon"],
    dtype=np.int32
)

# Load ground truth
gt = pd.read_csv(
    GT_PATH,
    sep=r"\s+",
    header=None,
    names=[
        "frame_id", "track_id",
        "x1", "y1", "x2", "y2",
        "class_id"
    ]
)

# Ground truth uses one-based frame numbering
gt["frame_id"] -= 1

gt = gt[
    (gt["frame_id"] >= 0) &
    (gt["frame_id"] < TOTAL_FRAMES)
].copy()

baseline = pd.read_csv(BASELINE_PATH)
filtered = pd.read_csv(FILTERED_PATH)


def filter_roi(df):

    mask = [
        cv2.pointPolygonTest(
            polygon,
            (
                float((row.x1 + row.x2) / 2),
                float(row.y2)
            ),
            False
        ) >= 0

        for row in df.itertuples(index=False)
    ]

    return df.loc[mask].copy()


gt_roi = filter_roi(gt)


def get_boxes(df):

    boxes = df[
        ["x1", "y1", "x2", "y2"]
    ].to_numpy(dtype=float, copy=True)

    boxes[:, 2] -= boxes[:, 0]
    boxes[:, 3] -= boxes[:, 1]

    return boxes


def evaluate(gt_df, pred_df, name):

    accumulator = mm.MOTAccumulator(
        auto_id=True
    )

    gt_groups = dict(
        tuple(gt_df.groupby("frame_id"))
    )

    pred_groups = dict(
        tuple(pred_df.groupby("frame_id"))
    )

    empty_gt = gt_df.iloc[:0]
    empty_pred = pred_df.iloc[:0]

    print("\nEvaluating:", name)
    print("GT observations:", len(gt_df))
    print("Predicted observations:", len(pred_df))
    print("GT IDs:", gt_df["track_id"].nunique())
    print("Predicted IDs:", pred_df["track_id"].nunique())

    for frame in range(TOTAL_FRAMES):

        g = gt_groups.get(frame, empty_gt)
        p = pred_groups.get(frame, empty_pred)

        distances = mm.distances.iou_matrix(
            get_boxes(g),
            get_boxes(p),
            max_iou=0.5
        )

        accumulator.update(
            g["track_id"].tolist(),
            p["track_id"].tolist(),
            distances
        )

        if (frame + 1) % 300 == 0:
            print(
                f"Evaluated {frame + 1}/{TOTAL_FRAMES}",
                flush=True
            )

    return accumulator


print("=" * 60)
print("ROI TRACKING ACCURACY EVALUATION")
print("=" * 60)

print("Original GT observations:", len(gt))
print("Road GT observations:", len(gt_roi))

acc1 = evaluate(
    gt,
    baseline,
    "Original baseline"
)

acc2 = evaluate(
    gt_roi,
    baseline,
    "Unfiltered predictions against road GT"
)

acc3 = evaluate(
    gt_roi,
    filtered,
    "ROI filtered predictions against road GT"
)

mh = mm.metrics.create()

summary = mh.compute_many(
    [acc1, acc2, acc3],
    names=[
        "Original_Baseline",
        "Road_GT_Unfiltered",
        "Road_GT_Filtered"
    ],
    metrics=mm.metrics.motchallenge_metrics,
    generate_overall=False
)

print("\n" + "=" * 60)
print("TRACKING COMPARISON RESULTS")
print("=" * 60)

print(
    mm.io.render_summary(
        summary,
        formatters=mh.formatters,
        namemap=mm.io.motchallenge_metric_names
    )
)

output = OUTPUT_DIR / "camera02_optimized_tracking_comparison.csv"

summary.to_csv(output)

print("\nResults saved:", output.resolve())
print("\nROI EVALUATION COMPLETED")



