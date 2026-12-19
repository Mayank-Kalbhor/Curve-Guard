# CurveGuard AI

**Predict. Warn. Protect.**

CurveGuard demonstrates a roadside warning concept for obstructed curves, turns and dead ends. Drivers would see amber signals on the approaches without installing an app. This is a local research and presentation prototype.

## Hackathon release

Open **Collision Prevention** and play **Collision despite warning**. Both vehicles enter the same narrow bend. Impact generates a local mock SOS. Open the linked incident to acknowledge, respond and resolve. Compare **Collision prevented** and **Sensor-only collision**. The latter requires operator review. No calls leave this simulation.

To see real model inference, open **AI Video Analysis → Accident Detection → Analyse CCTV**. After processing, choose **Show trigger frame** and **Open Emergency SOS**. The automatic notification is local only. See [CCTV setup and limitations](docs/ACCIDENT_DETECTION.md).

Explore **Emergency SOS** for separate recorded-video review. In **GeoRisk and Planner**, choose the offline Jabalpur snapshot and compare illustrative costs. Try **Infrastructure Monitoring** for simulated faults.

[Release audit and reproduction](docs/RELEASE.md) · [Screening](docs/GEORISK.md) · [Planning](docs/DEPLOYMENT_PLANNER.md) · [Sentinel](docs/INFRASTRUCTURE_MONITORING.md) · [Accident model limitations](outputs/accidents/evaluation.md)

## Optional test phone calls

[Configure consenting test phones and voice messages](docs/VOICE_TESTS.md). Calls are off by default. With Twilio configured, explicit opt-in for one recorded CCTV analysis can place two real test calls. Public emergency services are never intended recipients.

## Start on Windows

In PowerShell, from C:\blind-corner-ai on the configured machine, run

```powershell
.\start_curveguard.ps1
```

Open http://127.0.0.1:5173 or the URL printed by the script. The launcher checks the existing virtual environment, starts FastAPI on loopback port 8000 and Vite on 5173, selects free alternatives if needed, checks the API through Vite and prints stop commands. API schemas are available at http://127.0.0.1:8000/docs. Run one backend worker per instance.

### First installation

Use Python 3.11 and Node 24 with npm. Reuse the project's CUDA-enabled PyTorch environment. On a fresh machine create .venv with Python 3.11, install PyTorch and torchvision appropriate to the machine, then install the original scientific stack before the new dependencies.

```powershell
# Only on a new environment with PyTorch already installed
.\.venv\Scripts\python -m pip install ultralytics==8.4.246 lap opencv-python pandas numpy matplotlib cameratransform
# Application dependencies
.\.venv\Scripts\python -m pip install -r requirements-curveguard.txt
npm ci --prefix frontend
.\start_curveguard.ps1
```

The repository includes saved outputs and YOLO weights. Accident checkpoints and source recordings are separate. See [accident setup](docs/ACCIDENT_DETECTION.md). Real calibrated sample inference and the integration test require the existing authorized RoundaboutHD files in data/raw/RoundaboutHD/imagesc001 and imagesc002, each with video.mp4 and geo-mapping/cam01_fitted_cam.json or cam02_fitted_cam.json respectively. Raw data is excluded. Keep camera files paired with their original calibration. The app never downloads training data or retrains models.

## Presentation guide

1. **Collision Prevention** starts paused. Choose Camera or Sensors, then select a scenario and play or scrub the timeline. Switching detection sources keeps the scenario and resets playback. Sensors use paired IR crossings at 100 m and 90 m to measure entry speed and check direction, with simulated speed radar tracking subsequent braking. Night visibility remains part of applicable scenarios. Sensor impacts require operator review and cannot call test phones. Try reduced flashing, playback speed and custom parameters. Positions use signed front-bumper distances. The 8 m zone stays occupied until the 4.5 m vehicle clears it. The schematic compresses long straights. Cameras start tracking 100 m before the entrance. Signals stand 12 m before it and are assumed visible upstream. These are demonstration settings, not surveyed sight distances. The display uses simulated ground truth even during camera failure, with measurements marked unavailable.
2. **AI Video Analysis** shows recorded tracks and CSV samples from separate roundabouts. First playback transcodes to H.264. New inference accepts calibrated samples or a local MP4, MOV, WebM or AVI up to 250 MiB. Select the first 1–300 seconds. Uploads provide detection, track IDs, class confidence and trails only. Use a six-second or longer calibrated sample for motion history.
3. **Evaluation and Reports** reads existing evaluation tables and the original six simulation runs from outputs. These runs predate the combined controller.
4. The **About CurveGuard AI** section in reports outlines the architecture and deployment limits.

| Scenario | A (m, km/h) | B (m, km/h) | Expected behavior during playback |
|---|---|---|---|
| Simultaneous | 150, 36 | 187.5, 45 | Flashing on both sides |
| Separated | 150, 24 | 192, 24 | Monitor |
| Near collision | 150, 36 | 168, 36 | Buffered conflict |
| Sharp turn at night | 150, 18 | — | Steady turn warning |
| Dead end at night | 150, 12 | — | Steady dead-end warning |
| Daytime sharp turn | 150, 54 | — | Steady overspeed warning |
| Night conflict | 150, 36 | 187.5, 45 | Collision takes priority |
| Normal | 150, 24 | — | Monitor |
| Camera failure | 150, 36 | 187.5, 45 | Caution |
| Distant vehicles | 240, 36 | 240, 36 | Monitor until 8 seconds remain |

Other than marked exceptions the scenarios use daytime blind corners. Simulation uses constant speed at 0.1 s intervals, caps custom playback at 90 s and stops a dead-end vehicle at the boundary without modeling deceleration. The assessment API accepts multiple tracks per approach. Explicit single mode distinguishes a one-vehicle demonstration from missing data. Measurements older than one second trigger caution. An unlit signal is no guarantee of safety.

## Processing

React, Tailwind, Lucide and SVG → Vite proxy → FastAPI and Pydantic → one background video worker.

- The worker caches models/roundabout_yolo26n_v1.pt, selects CUDA with FP16 when available and CPU otherwise, uses 960 px inference, confidence 0.10, classes 2/3/5/7 and configs/bytetrack_custom.yaml. Tracking persists within a clip and resets between clips.
- Local samples → original road polygon filter → CameraTransform projection → speed fitting → motion reliability → CV, CTRV and hybrid predictions. Each job runs the original scripts in its own folder. Tables are clip summaries and example observations, independent of the playback cursor.
- Synthetic geometry → per-approach hazard and pairwise collision engines → priority controller → two roadside lights. Real recordings lack mapped hazard distances and a shared conflict zone. Video jobs therefore report warnings unavailable. Never combine the two roundabout coordinate systems.
- Jobs cancel between frames or processing stages. Job IDs are in memory. Uploads and derivatives remain under .runtime until manually removed after shutdown. Use only trusted recordings on this local development server.

## Evidence and limits

| Detector | Precision % | Recall % | mAP50 % | mAP50–95 % |
|---|---:|---:|---:|---:|
| Pretrained YOLO26n | 42.84 | 32.70 | 36.14 | 22.50 |
| Fine-tuned YOLO26n | 76.31 | 68.85 | 77.14 | 50.52 |

From outputs/evaluation/model_comparison.csv. Road-filtered tracking IDF1 was 0.593 and 0.711. Speed MAE was 2.37 and 2.67 km/h for cameras 01 and 02 against annotation-based references sharing calibration. This measures agreement, without independent physical ground truth. See outputs/tracking_evaluation, speed_validation and hybrid_evaluation for detail.

Configure prototype thresholds and braking in src/road_hazard_engine.py, conflict timing in src/collision_risk_engine.py, freshness in backend/simulation.py and flashing in frontend/style.css. Exposure affects brightness estimates. These assumptions lack traffic engineering certification. Synthetic conflicts and model validation cannot establish crash prevention. No live camera or physical light integration is connected.

## Verification

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
npm run build --prefix frontend
# With the app running and Microsoft Edge installed
node frontend/check.mjs
# Optional end-to-end calibrated inference
$env:CURVE_INFERENCE='1'
node frontend/check.mjs
```

Original functional checks passed for collision (6/6), hazards (10/10), brightness (2/2) and six dynamic scenarios (1,506 records). Run the original collision_risk_engine.py, road_hazard_engine.py and simulate_blind_corner.py scripts from a separate working directory to avoid overwriting archived output. Browser screenshots go to .runtime.
