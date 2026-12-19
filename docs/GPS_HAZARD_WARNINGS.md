# Drive

Run .\start_curveguard.ps1, register a site in GeoRisk, then open Drive. Set the warning range and optional voice while stationary. Choose simulated playback to exercise the Jabalpur route without GPS. Run .\.venv\Scripts\python.exe -m backend.atlas_report to regenerate outputs/release/drive/route.csv.

Browser GPS starts only on request. Denial leaves live position unavailable. Drive processes positions locally and caches the site list and demonstration route in browser storage. Cached data can be stale or cleared. Loading the application still requires access to the local frontend. The separate /api/drive/nearby-hazards endpoint accepts supplied fixes for programmatic clients.

Direction needs two fixes within 15 seconds, each with accuracy within 30 m, movement exceeding both 3 m and summed uncertainty, and implied speed below 70 m/s. The site must be within range, within 55° of travel, farther than the current uncertainty and getting closer by more than 2 m and the reported uncertainty. Visual caution persists during approach. Voice uses browser speech synthesis when available with a one-minute per-site cooldown.

The prototype uses straight-line proximity. Adjacent roads, poor reception and background browser throttling may cause false or missed warnings. It cannot sense unconnected oncoming vehicles, determine legal limits or guarantee stopping distance. Validate route matching, latency, accessibility and alert timing before road use.
