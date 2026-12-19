# CurveGuard model review · Batch 2.1

Model-card licensing refers to the published model artifacts. It does not establish dataset rights, data quality, authorship or field performance. No third-party training data was downloaded. Model files are excluded from Git. Checksums below refer to the published LFS objects.

| Publisher and architecture | Training lineage and classes | Stated model license | Weights and runtime | Limits and decision |
|---|---|---|---|---|
| [dri11heaD RT-DETR R18 CCTV](https://huggingface.co/dri11heaD/rtdetr-accident-cctv/tree/aa82af22b2fec26c6c972c7bfc7a643f70ec809f) | PekingU/rtdetr_r18vd, custom set unnamed, accident / non-accident | Apache-2.0 | 80.5 MB SafeTensors, Transformers, PyTorch CPU/CUDA, 640 RGB | Tested locally. CCTV focus and small footprint. Missed both positive clips. |
| [dri11heaD RT-DETRv2 R50](https://huggingface.co/dri11heaD/accident-detection-model/tree/66b47b14ff8914d72b92ce8e93ddadfe8713bea2) | PekingU/rtdetr_v2_r50vd, custom set unnamed, accident / vehicle | Apache-2.0 | 171.5 MB SafeTensors, Transformers, CPU/CUDA | Larger alternative. Fine-tune has no processor JSON. Used the [base processor](https://huggingface.co/PekingU/rtdetr_v2_r50vd/blob/main/preprocessor_config.json). |
| [dri11heaD RT-DETR R50](https://huggingface.co/dri11heaD/rtdetr-vehicle-accident-detection/tree/c93ff7b3630288278828fd074387fc75416390eb) | PekingU/rtdetr_r50vd_coco_o365, fine-tuning set unnamed, accident / non-accident | Apache-2.0 | 171.5 MB SafeTensors, Transformers/PyTorch | Metadata review only. Similar lineage and larger than R18. No independent benchmark. |
| [hilmantm DETR ResNet-50](https://huggingface.co/hilmantm/detr-traffic-accident-detection/tree/38c6660dd2563da5eaf8ba62481b78ebec2fd5d6) | facebook/detr-resnet-50, unspecified traffic scenes | Apache-2.0 | 166.5 MB SafeTensors, Transformers/PyTorch | Config maps both 0 and 1 to accident and 2 to vehicle. Ambiguous class interpretation. |
| [Shreyas183 YOLOv8s](https://github.com/Shreyas183/Accident-Detector-Python/tree/ce59c4e25242366b4c80cb44ada854aca2096875) | Custom data with example labels, car / accident / truck | No explicit weight grant found | best.pt, Ultralytics | Unverified pickle artifact. Excluded. [VISIONNEX](https://github.com/himani046/VISIONNEX/tree/d8084e13ccc5267b490b72e373885e44afdfa6ff) points to separately obtained weights. Its third-party DAMO license does not cover these weights. Both Git trees were rechecked at the same revisions. |

[Roboflow accident_v2](https://universe.roboflow.com/proyectfin/accident_v2) lists 9,071 images, three classes and CC BY 4.0 but no hosted model in the reviewed listing. Source grouping, class counts and annotation quality need verification before training. [CADP](https://ankitshah009.github.io/accident_forecasting_traffic_camera.html) is a research resource for traffic camera accident analysis. No compatible licensed non-pickle checkpoint was established there. No training was initiated.

## Integrity and compatibility

The pinned publisher cards specify [Apache License 2.0](https://www.apache.org/licenses/LICENSE-2.0). Training-image rights and exact split membership are unknown. This is a local experiment. No assertion is made that redistribution or operational safety has been independently cleared.

- [R18 weight file](https://huggingface.co/dri11heaD/rtdetr-accident-cctv/resolve/aa82af22b2fec26c6c972c7bfc7a643f70ec809f/model.safetensors) SHA-256 `7425919c63c87dba6287c55597ebd0d019b2e3ef3038f37e810b5bb63576643d`
- [R50v2 weight file](https://huggingface.co/dri11heaD/accident-detection-model/resolve/66b47b14ff8914d72b92ce8e93ddadfe8713bea2/model.safetensors) SHA-256 `5289e1b5970c1f33f58655e3bc5f7ed93437de20ca7eb5712d86051d4ee1c5e9`

Both model paths verify the weight and config digests and class mapping. Code uses local Transformers classes, strict tensor loading and only restores tied decoder parameter aliases verified by object identity. No downloaded Python is run. Stored outputs are independent of the original CurveGuard vehicle detector.
