
from ultralytics import YOLO
from pathlib import Path
import pandas as pd
import torch


def main():

    DATA = Path(
        "data/processed/roundabout_yolo/data.yaml"
    ).resolve()

    OUTPUT = Path("outputs/evaluation").resolve()
    OUTPUT.mkdir(parents=True, exist_ok=True)

    MODELS = {
        "Pretrained YOLO26n":
            "models/yolo26n.pt",

        "Fine-tuned YOLO26n":
            "outputs/training/roundabout_yolo26n_v1/weights/best.pt"
    }

    results = []

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA is unavailable")

    for name, weights in MODELS.items():

        print("\n" + "=" * 60)
        print("Evaluating:", name)
        print("=" * 60, flush=True)

        model = YOLO(weights)

        metrics = model.val(
            data=str(DATA),
            split="val",
            imgsz=640,
            batch=4,
            device=0,
            workers=2,
            classes=[2, 7],
            conf=0.001,
            plots=True,
            project=str(OUTPUT),
            name=name.replace(" ", "_"),
            exist_ok=True
        )

        results.append({
            "Model": name,
            "Precision": round(metrics.box.mp * 100, 2),
            "Recall": round(metrics.box.mr * 100, 2),
            "mAP50": round(metrics.box.map50 * 100, 2),
            "mAP50-95": round(metrics.box.map * 100, 2),
            "Inference_ms": round(
                metrics.speed["inference"], 3
            )
        })

    df = pd.DataFrame(results)

    print("\n" + "=" * 70)
    print("MODEL COMPARISON RESULTS")
    print("=" * 70)

    print(df.to_string(index=False))

    csv_path = OUTPUT / "model_comparison.csv"

    df.to_csv(csv_path, index=False)

    print("\nResults saved:", csv_path)

    print("\nMODEL EVALUATION COMPLETED")


if __name__ == "__main__":
    main()
