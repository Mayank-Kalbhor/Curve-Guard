
from ultralytics import YOLO
from pathlib import Path
import torch
import time


def main():

    start_time = time.time()

    print("=" * 60)
    print("BLIND CORNER AI - VEHICLE DETECTION TRAINING")
    print("=" * 60)

    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU is not available")

    print("GPU:", torch.cuda.get_device_name(0))

    print(
        "GPU Memory:",
        round(
            torch.cuda.get_device_properties(0).total_memory
            / 1024**3, 2
        ),
        "GB"
    )

    model_path = Path("models/yolo26n.pt")

    dataset_path = Path(
        "data/processed/roundabout_yolo/data.yaml"
    )

    if not model_path.exists():
        raise FileNotFoundError(model_path)

    if not dataset_path.exists():
        raise FileNotFoundError(dataset_path)

    model = YOLO(str(model_path))

    print("\nStarting GPU training...\n")

    model.train(
        data=str(dataset_path.resolve()),
        epochs=5,
        imgsz=640,
        batch=4,
        device=0,
        workers=2,
        optimizer="auto",
        pretrained=True,
        amp=True,
        cache=False,
        patience=5,
        project=str(Path("outputs/training").resolve()),
        name="roundabout_yolo26n_v1",
        exist_ok=False,
        plots=True,
        save=True,
        val=True,
        seed=42
    )

    save_dir = Path(model.trainer.save_dir)

    print("\n" + "=" * 60)
    print("TRAINING COMPLETED")
    print("=" * 60)

    print(
        "Training time:",
        round((time.time() - start_time) / 60, 2),
        "minutes"
    )

    print("Results:", save_dir)
    print("Best weights:", save_dir / "weights/best.pt")
    print("Last weights:", save_dir / "weights/last.pt")


if __name__ == "__main__":
    main()
