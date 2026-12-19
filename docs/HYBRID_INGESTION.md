# CurveGuard hybrid ingestion · Batch 1

This local prototype uses simulated devices. It has no physical sensor connection, automated dispatch or accident confirmation. It has not been validated for safety-critical deployment.

## Run

Use PowerShell in C:\blind-corner-ai with the environment described in the root README.

```powershell
.\start_curveguard.ps1
# Open http://127.0.0.1:5173 and choose Infrastructure Monitoring for failover exercises
.\.venv\Scripts\python -m unittest tests.test_hybrid -v
.\.venv\Scripts\python -m backend.hybrid_report
node frontend/check.mjs
npm run build --prefix frontend
```

The report runs the whole Python suite, including the local RoundaboutHD clip test, and regenerates only Batch 1 outputs. The browser test requires the running app and Edge. No new dependencies are required. Hybrid-only tests use synthetic data.

## Data flow

Camera.read, BeamPair.read and Radar.read in backend/sensors.py produce validated observations. The event scheduler in backend/hybrid_demo.py advances a synthetic clock in 100 ms steps. Controller.step in backend/hybrid.py groups redundant measurements by approach and vehicle, evaluates all opposing pairs with src/collision_risk_engine.py, evaluates hazards separately with src/road_hazard_engine.py and prioritizes the strongest warning on each side. Hybrid simulations remain available via the backend API. The existing road animation and recorded video processing stay separate.

Only simulated observations at location_id demo-bend are eligible for assessment. Both approaches refer to the same synthetic 8 m zone. Camera01 and Camera02 from RoundaboutHD belong to different roundabouts. Their recordings and coordinates are never paired here. The hybrid controls model a short instrumented segment independently of Live Demo.

## Observation contract

See /docs on the API for all fields. observation_id identifies evidence, vehicle_id identifies a local track and device_id identifies the device. source is camera, ir or radar. simulated records provenance. location_id and approach (A or B) scope the track. timestamp uses seconds on one shared clock. speed_kmh is a nonnegative magnitude. distance_m is signed front-bumper distance to entry. direction is toward, away, stationary or unknown. approaching follows direction. length_m and length_estimated distinguish supplied lengths from the 4.5 m demonstration assumption. confidence is nullable and never synthesized. reliable is a quality flag. freshness is recomputed at each snapshot, with 1 s camera/radar and 10 s IR limits. occupancy is outside, inside, cleared or unknown. basis distinguishes samples, extrapolations, exit edges and unavailable data. An exit event is retained as historical clearance evidence. Null measurements are unavailable. Repeated IR rows refer to the original beam evidence at successive as_of times.

## Sensing assumptions

- Two anonymous IR beams stand 45 and 40 m from entry by default. Outer then inner implies approach. Reverse order implies departure. Speed in km/h equals spacing in metres divided by elapsed seconds times 3.6. A 5 m gap crossed in 0.5 s gives 36 km/h. After the second edge the position estimate advances using constant speed. A beam cannot continuously measure speed changes or stops.
- Unmatched edges become faults after 5 s. Invalid timestamps, duplicate triggers, ambiguous candidates and disconnects latch caution for that run. This simple matcher cannot resolve all interleaved traffic. A downstream rear-clearance event is accepted only for one eligible track. Without an exit sensor, an extrapolation cannot prove clearance. Late exits can resolve an open report.
- Radar generates multiple timestamped tracks with deterministic uniform noise bounded by the noise setting in metres and km/h respectively. Zero noise is the default. The signal-loss example drops A for two seconds. Backup assumes a shared vehicle ID from registration. A valid camera wins ties, otherwise a reliable radar track is selected. There is no learned cross-device association.
- A missing approach produces UNKNOWN. Positive conflicts take precedence. A half-second hold and unresolved high-risk tracks retain caution after the conflict prediction ends. Stationary vehicles, overdue occupancy, signal loss, unverified exits and sensor faults produce unverified incident records. A fresh clearance or confirmed departure can close a record. Caution is a verification request, never a crash diagnosis. Traffic congestion and equipment faults can produce the same symptoms.

## API

The existing FastAPI service exposes the following routes under /api.

| Method and path | Purpose |
|---|---|
| GET ingestion/sources | Source types, age limits and registered demo zone |
| POST ingestion/observation | Validate and remember one device sample, reject out-of-order updates |
| GET sensors/status | Last submitted samples and final selected demo tracks |
| GET simulation/scenarios | Supported modes and scenario names |
| POST simulation/run | Independent synthetic replay with frames, beam events and incident history |
| POST risk/assess?session=trial1 | Submit a complete timestamped snapshot with observations, optional road and night. Advance time strictly within each session |
| GET incidents/suspected | Latest demo and assessment session incident histories |
| GET hybrid/test-results | Generated test summary |

Use a new session name for a new assessment clock. Telemetry ingestion is separate from submitting a synchronized risk snapshot. Supply every current track in each snapshot. State is in memory and resets on restart. Use a single worker and loopback access.

```powershell
$body = @{mode='camera+ir'; scenario='simultaneous'; spacing_m=5; inner_m=40; exit_sensor=$true} | ConvertTo-Json
$r = Invoke-RestMethod http://127.0.0.1:8000/api/simulation/run -Method Post -ContentType application/json -Body $body
$r.frames[5] | ConvertTo-Json -Depth 6
```

The report covers six sensor configurations plus IR edge failures, several vehicles, changed speed, delayed or missing exits, radar separation, near conflict, stopping, signal loss, overspeed, departure, radar fallback and complete failure. Use scenarios.csv for frame counts, observations.csv for inputs, sensors/ir_events.csv and sensors/radar_observations.csv for source traces, incidents/suspected.csv for reports and hybrid/timeline.png for warning timing. Counts are deterministic functional examples, not field performance metrics.

## Future hardware

An ESP32 gateway would timestamp debounced beam edges, send device and sequence IDs with heartbeat status, and synchronize its clock to the site controller. A radar gateway would convert manufacturer range and velocity units, register track IDs, transform line-of-sight range into signed road distance and expose quality flags. Both require surveyed geometry, clock-drift tests, device authentication, field validation and a reviewed failure policy before enabling any physical signal.
