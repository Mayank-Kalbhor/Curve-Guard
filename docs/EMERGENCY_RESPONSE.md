# Emergency response · local demonstration

All actions are local. The mock adapter returns structured data and writes a SQLite record. It sends no requests, texts, calls, emails or webhooks. There is no official emergency integration. Any future interface to India's 112 system would require formal authorization, authenticated operators, approved schemas, security review and independently tested delivery semantics.

## Walkthrough

Start the app and select Emergency SOS. Run the synthetic blind corner. A backend hybrid simulation supplies HIGH risk, flashing warnings and vehicle observations. A scripted impact at 4.5 seconds is followed by temporal verification. Inspect the synthetic snapshot, clip and event timeline. Choose Verify incident, select services, then Simulate SOS, Acknowledge, Mark responding and Resolve. Run Sensor only for a missing exit. Missing exits and stopped tracks may reflect congestion or equipment failure. No sensor-only event supplies visual proof. Manual verification is a local operator decision.

The app polls the local queue every four seconds. Active reports retain SYSTEM_CAUTION until rejection or resolution. This warning applies to the incident record and does not control physical hardware or override unrelated historical replays. Device recovery does not automatically close an operator case. Batch 1 simulation runs and stateful risk snapshots feed suspected incidents into the ledger. Each open episode has one fingerprint. Synthetic replays after closure can create a new exercise.

## Storage and operation

The ledger at .runtime/incidents.sqlite3 initializes ledger and sites tables on first access. Each record contains the latest state and chronological audit events. Transactions serialize writes. Each dispatch is keyed by incident ID and subsequent SOS requests return the stored payload. In-memory job status and video uploads do not survive process restart as registered jobs. The SQLite records persist. Files are not encrypted. The control surface is for a trusted single-user loopback demo only. A local-only client check and X-Curve-Demo header prevent accidental actions. They are not authentication. Never expose this service on a network.

New reports progress through DETECTED, PENDING_VERIFICATION, VERIFIED and SOS_READY. A pending report may instead become UNRESOLVED or REJECTED. Verified reports can progress through SIMULATED_DISPATCH, ACKNOWLEDGED, RESPONDING and RESOLVED. Local resolution is also permitted before dispatch or directly after acknowledgment. Suggestions are service categories only and never statements about injuries.

## API

All paths start with /api. For writes to emergency, accidents and incident controls include the header X-Curve-Demo with value local-operator. Invalid transitions return 409. Invalid bodies return 422. Audit times are UTC. Source seconds are relative to a recording or simulation. Absolute incident times are null when unknown.

- GET /incidents, /incidents/{id}, /incidents/suspected, /emergency/statistics and /emergency/test-results
- POST /incidents/{id}/{action} for verify, defer, reject, sos, acknowledge, respond or resolve. Body example `{"operator":"local-demo","categories":["medical","police","fire-rescue","maintenance"]}`. Optional note records context.
- GET /incidents/{id}/report for JSON. Append ?download=true for a human-readable file.
- GET /incidents/{id}/evidence for available filenames, GET /incidents/{id}/evidence/{name} for media, DELETE /incidents/{id}/evidence for removal.
- POST /emergency/locations accepts location_id, road_name, optional paired latitude and longitude, approaches as a mapping, devices as an array, conflict_zone and demonstration. Configure demo-bend for an explicitly synthetic site. For a verified original recording use its camera ID as both site ID and a devices entry, with demonstration false. Location is copied at incident creation. Only valid coordinates produce a user-opened map link.
- See ACCIDENT_DETECTION.md for model status, uploads and evidence constraints.

## Tests

Run from C:\blind-corner-ai using the existing environment. The full suite needs the previously installed RoundaboutHD sample for the vehicle-model regression. Browser checks need Edge and the local application running. They create labeled demo records.

```powershell
.\.venv\Scripts\python -m unittest tests.test_emergency -v
.\.venv\Scripts\python -m backend.emergency_report
npm run build --prefix frontend
.\start_curveguard.ps1
node frontend/check-emergency.mjs
node frontend/check.mjs
```

The report runner isolates tests from the operational ledger, checks persistence in a new Python process and generates a separate synthetic example. Review outputs/emergency/test_summary.json, example_report.txt, mock_notification.json, outputs/incidents/response_timeline.csv and outputs/accidents. The generated synthetic clip and JPEG live in the evidence directory named by the evaluation report. Batch 1 outputs are not regenerated.
