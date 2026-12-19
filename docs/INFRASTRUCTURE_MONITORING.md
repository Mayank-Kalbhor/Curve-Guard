# Sentinel

Start .\start_curveguard.ps1 and open Infrastructure. Run .\.venv\Scripts\python.exe -m backend.atlas_report for outputs/release/infrastructure. The exercises use simulated camera, radar, IR, controller and edge devices. The timeline records state transitions in SQLite. The app uses the existing incident database and the report uses an isolated database.

Register IDs and locations at /api/infrastructure/register and send full telemetry snapshots to /api/infrastructure/heartbeat. Missing data may become unknown. Health is reevaluated on access. Defaults are 60 seconds for heartbeat loss and 3 seconds for measurement freshness. The demo allows 300 seconds. Check device timeouts and configure them for the site. Disconnection or power loss means offline. Stale or unreliable measurements degrade service. Recovery timestamps and open maintenance state accompany event history.

OpenCV checks up to five frames, requiring at least three. It tests brightness with a lower night threshold, variance, Laplacian sharpness, identical frames and correlation against an optional reference. The recorded sample uses the first five frames without a trusted displacement reference. Weather, static scenes, lighting and exposure can confound these indicators. Inspect footage and equipment before acting. A switch indicates suspected tampering. Theft requires independent verification supplied externally. A missing stream alone cannot establish theft.

Registered observations in /api/risk/assess must match device type, location and simulation mode and pass health checks before hybrid selection. Unregistered inputs retain legacy behavior. Use compatible fresh tracks for the same vehicle and approach. Radar can replace a failed camera and camera can cover radar failure. No usable observations means unknown with caution. Missing controller acknowledgment leaves delivery unverified. No physical lamp or emergency response is actuated.

Before physical use add authenticated telemetry and verification roles, continuous watchdogs, redundant power, validated acknowledgment paths, site calibration and a tested independent failure procedure.
