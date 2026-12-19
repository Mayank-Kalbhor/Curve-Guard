# GeoRisk

From C:\blind-corner-ai in PowerShell, run the following with the existing environment and model files.

    .\start_curveguard.ps1
    .\.venv\Scripts\python.exe -m backend.atlas_report
    npm.cmd run build --prefix frontend
    node frontend/check-atlas.mjs
    node frontend/check.mjs
    node frontend/check-emergency.mjs

The report runs discovery against a temporary database and writes corrected results under outputs/release and preserves the four Batch 3 output folders. Browser checks use Edge and the running local app, including simulated records. API schemas are at http://127.0.0.1:8000/docs.

## Sources

© [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Retain attribution and applicable database licensing when redistributing. The offline Jabalpur extract in configs/georisk/jabalpur.json uses 23.1701522 N, 79.9324505 E and a 1,200 m radius. Leaflet draws vector geometry locally. Select offline mode to reproduce this sample. User GeoJSON has separate provenance and requires its own licensing review.

Live place searches go to [Nominatim](https://operations.osmfoundation.org/policies/nominatim/). Coordinates skip geocoding. [Overpass](https://dev.overpass-api.de/overpass-doc/en/preface/commons.html) supplies highway ways in a buffered bounding box. Submit individual requests only. The local server spaces requests by two seconds and caches for seven days. Failure returns a matching stale cache when available or an error. Set CURVE_OSM_OFFLINE=1 before launch to disable external retrieval. To refresh the bundled extract intentionally, run .\.venv\Scripts\python.exe -m backend.roads separately. This uses the cache too. For scaled deployments arrange dedicated providers and shared rate limiting.

## Screening

See [the release audit](RELEASE.md) for junction exclusion and terminal grouping. Historical results remain in outputs/georisk.

Count each included road way once if a vertex falls within range. Length covers the polyline. Metric distances and headings use local geographic approximations. Shared vertices establish connectivity. Degree one suggests a possible dead end and branching suggests a junction. Incomplete extracts, coincident points at different heights and missing shared nodes can mislead. Way splits can hide bends.

Interpolate arms up to 18 and 45 m along the way, require 5 m on each side and keep the larger absolute wrapped heading change. Estimate curvature as twice the absolute sine of that angle divided by the chord, then invert for radius when defined. Degree-two bends start at 35°, potential blind corners at 55° and hairpins at 125°. Suppress nearby peaks within 30 m and flag neighboring retained bends within 150 m along a way. Categories overlap.

POST /api/georisk/analyze accepts weight overrides for WEIGHTS in backend/georisk.py. Each contribution is 100 × weight × normalized value divided by all weights. Unknowns stay null and earn no points. Completeness counts available factors out of eleven. Missing evidence can lower a score. Angle saturates at 135°, tagged speed at 100 km/h. Road class uses 1, 0.75 or 0.4. Junction, dead end and consecutive flags are binary. User-attested surveys can supply restricted visibility, pedestrian activity, traffic, crash count and absolute grade. The latter three saturate at 10,000, 5 and 10% respectively. Use consistent traffic and crash reporting periods across sites. No elevation is inferred.

This heuristic ranks survey candidates. Field teams must check sight distance, road width, speed regulations, grade, traffic, exposure and crash records before decisions. It cannot quantify crash probability or establish a safe speed.
