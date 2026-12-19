# Accident analysis

## Automated local demonstration

In AI Video Analysis choose Accident Detection, select the recorded EGM intersection sample or a trusted upload and press Analyse CCTV. The default window is the first nine seconds. Select up to 30 seconds. The detector evaluates every frame. An accident-class box must beat the competing class and score at least 0.50. Three qualifying frames spanning at least 0.5 seconds with gaps of at most 1 second create a local simulated notification during analysis. Motion cues do not lower this threshold. No person needs to review the clip first. The model can miss collisions and produce false alarms.

The player shows a silent H.264 rendering with source timestamps, model boxes and a mock dispatch marker. Amber ticks indicate positive frames. The raw score is the maximum accident query score before comparing with the other class. Use Show trigger frame, then Open Emergency SOS. The SQLite entry retains recorded provenance and MODEL_TRIGGERED_UNVERIFIED status. The local mock notification contains medical and police categories. By default no external service is contacted. Separately enabling [test phone calls](VOICE_TESTS.md) for a run authorizes Twilio calls to verified consenting test phones. Seeking or replaying never sends a notification. An identical sample, method and frame reuse the existing automatic record, including after resolution. Uploads have distinct source IDs.

POST /api/accidents/analyze accepts auto_demo=true with detector settings and limit_seconds. GET /api/accidents/jobs/{job_id}/playback serves the completed recording. Jobs are in memory. Annotated previews remain in .runtime alongside local uploads and are separate from retained incident evidence. Run node frontend/check-cctv.mjs with the configured app, Edge, V2 and EGM installed.

## Manual review and model provenance

## Model review

The [VISIONNEX review app](https://github.com/himani046/VISIONNEX/blob/d8084e13ccc5267b490b72e373885e44afdfa6ff/modules/accident_detection/app.py) expects separately supplied local weights. No accident checkpoint was listed in that revision. The expected Downloads/Accident-Detector-Python/best.pt was absent here. The local outputs/training/roundabout_yolo26n_v1/weights/best.pt belongs to vehicle detection.

[Accident-Detector-Python](https://github.com/Shreyas183/Accident-Detector-Python/tree/ce59c4e25242366b4c80cb44ada854aca2096875) lists best.pt and cr.mp4. Its [class file](https://github.com/Shreyas183/Accident-Detector-Python/blob/ce59c4e25242366b4c80cb44ada854aca2096875/coco1.txt) orders car, accident and truck. Static ZIP and pickle opcode inspection in memory found the same names, detect task, yolov8s.yaml and version 8.0.20. Git blob d8e28a27213cf4e882e04d8b4952c3753aee9c5d, SHA-256 92eaf64bc2d00cbadeb172c3a30b9c7acd5234713e6e16daefab123144775a35. A hash identifies bytes but cannot establish trust. No clear checkpoint redistribution permission or independently authenticated provenance was established. No third-party code was executed, weights deserialized, or checkpoint or test video installed.

## Batch 2.1 · recorded inference

The current local installation uses the pinned [RT-DETRv2 R50](https://huggingface.co/dri11heaD/accident-detection-model/tree/66b47b14ff8914d72b92ce8e93ddadfe8713bea2) SafeTensors checkpoint, labeled Apache-2.0 by its publisher. The smaller RT-DETR R18 checkpoint is an optional comparison. See [model comparison and checksums](../outputs/accidents/model_comparison.md) and [recorded evaluation](../outputs/accidents/evaluation.md). The training dataset, annotation procedures and independent performance remain unverified. False alerts and missed events were observed. Never rely on this prototype for safety decisions.

Installation on a fresh copy requires the existing project setup, the listed dependencies, and explicit model installation. No model is downloaded during server startup. In PowerShell from the project root run

```powershell
.\.venv\Scripts\python -m pip install -r requirements-curveguard.txt
.\.venv\Scripts\python -m backend.fetch_accident --v2
.\.venv\Scripts\python -m backend.fetch_clips
.\.venv\Scripts\python -m backend.real_evaluation
.\.venv\Scripts\python -m unittest discover -s tests -v
npm run build --prefix frontend
.\start_curveguard.ps1
node frontend/check-recorded.mjs
```

To install the optional R18 comparison use `python -m backend.fetch_accident` with the virtual environment active. Set `$env:CURVE_DETECTOR='r18'` before starting a new process to override the V2 preference. Remove that environment setting to restore V2. Evaluation rewrites the real-run summary, samples and preview images and persists local pending incidents. The original synthetic CSV is untouched.

Use Emergency SOS → Recorded crash | EGM CCTV → Accident detector → Analyze video. The API accepts source egm, camera01, camera02 or an opaque uploaded video key and method detector, motion or auto. An optional limit_seconds controls how much footage to process. Method auto uses motion if no detector is operational. The explicit motion option works independently. Recorded footage is not a live feed. Status performs a strict load and a finite-output warm-up on CUDA or CPU before advertising availability.

The processor converts BGR to RGB, bilinear resizes to 640 × 640, scales by 1/255, and uses NCHW float32. The native focal-loss decoder applies sigmoid, retains accident-class queries above threshold and stronger than the other class, and maps normalized center boxes to clipped original coordinates. The raw maximum score recorded per frame is distinct from a thresholded detection and from the score on a candidate's trigger frame. Real candidate snapshots, surrounding clips, SQLite state and operator actions use the existing Batch 2 services.

The alternative motion pass uses existing per-frame calibrated track estimates for matching RoundaboutHD recordings. The other clips use YOLO26n and reset ByteTrack state per source. No metre or speed conversion is applied to unrelated videos. Tracks with missing IDs or weak observations are excluded. Image-space displacement drops, direction changes, bounding-box proximity and short projected crossings are heuristics. Stationary evidence and overdue occupancy may contribute when available. Proximity, projected conflict or simple stillness alone cannot confirm a crash. A persistent combination can create SUSPECTED_MOTION for review. No shared physical conflict zone is assumed. Camera movement and ID changes can cause false alarms. Motion runs are separate from accident-score runs.

## Legacy optional ONNX interface

Only after an administrator verifies rights, provenance, model safety, class order and compatibility, they may install a trusted standalone ONNX export at models/accident/approved.onnx and provide its separately approved SHA-256 via CURVE_APPROVED_ONNX_SHA256 before starting the app. Keep this file out of Git. Never rename a .pt to .onnx or load an untrusted checkpoint for conversion. Status checks the approved digest. It cannot certify the underlying model. Additional inference validation is required.

The adapter expects static RGB 640×640 direct resize, 1/255 scaling and raw [1,7,N] output with center x/y, width, height and three class scores in the order above. It uses the highest-class accident candidates and NMS. OpenCV DNN attempts CUDA only for compatible OpenCV builds and otherwise uses CPU. PyTorch CUDA availability does not imply OpenCV CUDA support. The service caches one model and shares the existing single video worker. This model path, speed and detection quality remain untested.

POST /api/videos/upload returns an opaque source key. POST /api/accidents/analyze accepts that key, camera01, camera02, synthetic or sensor as source. Optional threshold, hits, duration, stride, pre and post configure score, temporal evidence, sampling and evidence seconds. GET /api/accidents/model-status, GET /api/accidents/jobs/{id} and POST /api/accidents/jobs/{id}/cancel expose availability and job progress. See EMERGENCY_RESPONSE.md for the local request header. Cancellation is cooperative between frames. Jobs are in memory.

## Verification and evidence

Default settings require a score of at least 0.5, three distinct sampled frames and a span of 0.5 s. Supporting evidence can reduce the count by one, never below two. A gap longer than the larger of one second or two sample intervals opens a new window. Continuous positive samples generate one candidate. A score is not a calibrated probability. No prediction confirms a crash or initiates a dispatch.

For original recordings only, calibrated medium/high reliability vehicle centers inside a candidate box can contribute deceleration below −5 m/s², speed below 1 km/h for three seconds or a heading jump exceeding 45 degrees. These heuristics can be noisy. Synthetic scenarios also supply risk and occupancy. The two real roundabouts remain independent. Unmapped uploads have no physical calibration or location. Multiple simultaneous events in one frame can be merged by this temporal verifier.

The synthetic replay uses a bounded history and generates a labeled illustration. For a configured model the service extracts available surrounding video from the original, stores a separate annotated JPEG and records detection times and scores in SQLite. Missing clips remain unavailable. No face or plate identification is performed. Evidence resides in outputs/incidents/evidence/{id} and is served only through whitelisted routes. CURVE_EVIDENCE_MB (250 by default) limits retained evidence and CURVE_RETAIN_DAYS (7) is checked on new capture. DELETE /api/incidents/{id}/evidence removes attached evidence. Limits exclude original uploads and test exports. Review local storage after testing. There is no live feed.

## Reproduce

From the project root with the existing virtual environment use the commands in EMERGENCY_RESPONSE.md. outputs/accidents/evaluation.md records the evaluation boundary. inference.csv labels every simulated score. No precision, recall or crash-prevention conclusions follow from these examples.
