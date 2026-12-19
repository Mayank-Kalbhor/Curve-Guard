# CurveGuard AI · Hackathon release

The application is a local operator demonstration. Run one backend worker on loopback. No physical warning controller, live street camera, emergency dispatch or independently calibrated safety guarantee is provided.

## Reproduce the verification

Follow the [installation guide](../README.md) first. Use authorized RoundaboutHD inputs and calibrations, the pinned local RT-DETRv2 model and EGM recording for the full suite. See [accident setup](ACCIDENT_DETECTION.md). The synthetic exercise and offline map work without downloading those assets. Local incident reports, evidence and video frames stay on the operator machine.

    .\.venv\Scripts\python.exe -m pip check
    .\.venv\Scripts\python.exe -m backend.atlas_report
    npm.cmd run build --prefix frontend
    .\start_curveguard.ps1
    node frontend/check-release.mjs
    node frontend/check-atlas.mjs
    node frontend/check.mjs
    node frontend/check-emergency.mjs
    node frontend/check-recorded.mjs

Use Microsoft Edge. Set CURVE_URL to the printed frontend address if the launcher picked an alternate port. Browser checks create local demonstration records. Run the guided check against a fresh or resolved exercise. The automated Python report uses a separate temporary database. Results reflect this environment and available assets.

## Audit findings and fixes

- Ordinary branching nodes earned risk points and entered the budget pool. Connectivity uses unique neighbors keyed by OSM node ID, with exact shared coordinates for imported lines. Count each junction once. Inventory it separately from candidate sites. Node sharing can be incomplete and GeoJSON lacks grade separation.
- A curve and terminal node 5.59 m apart on the same road could receive two installations. Group terminal nodes within 12 m along the same way into the bend, retaining endpoint coordinates and both labels. This is a screening assumption. Three remaining pairs below 12 m lie on distinct ways. Review [these pairs](../outputs/release/georisk/nearby.json) in the field before buying equipment. Proximity cannot establish identical sites.
- The [original evaluation](../outputs/georisk/test_summary.json) counted 778 points. Separate 553 junctions and group one terminal pair to obtain [224 distinct screening points](../outputs/release/summary.json) over 403 ways. Scores span 9.60–40.03 at 45% completeness. The 149 sharp bends, 80 possible blind corners, 53 consecutive bends and 76 possible dead ends overlap. No crash hotspot is established. Legacy region records are preserved. Reanalyze the offline extract to use the new grouping.
- Cached regions could share an identifier across sources. The new identifier includes provenance and junction inventory. New outputs write under outputs/release to protect previous evaluations.
- The planner now rejects repeated location IDs. Compared multiple-choice knapsack results to exhaustive enumeration across six budgets and checked three-year costs, deferral, site feasibility and Tier 3 selection. The [illustrative comparison](../outputs/release/planner/comparison.csv) for one site selects T1 without power, T2 with power and servicing, and T3 with infrastructure, network and video evidence needs. These cost ₹20,500, ₹105,500 and ₹295,000 respectively. The [12-site example](../outputs/release/planner/deployment.txt) still selects eight T1 and four T2, spending ₹586,000 of ₹600,000. Utility has no calibrated relationship to crashes prevented.
- Routine heartbeats could clear an independently reported theft flag. Sentinel now requires an explicit update. Production would need authenticated devices, protected operator roles and independent verification.
- Opening model status initialized RT-DETR on the GPU. Overview checks file presence, Emergency checks checkpoint integrity and analysis initializes the detector. A present file alone does not establish inference readiness. The [recorded evaluation](../outputs/accidents/evaluation.md) documents false positives and missed detection.
- Added direct application dependencies, verified installed dependencies and audited registered HTTP method/path pairs. Existing media routes restrict evidence filenames and incident IDs. Keep this local prototype away from public networks.
- The operator overview reads the ledger, device freshness, saved plans and release summary. Cautions count open incident warnings, separate from transient simulation frames. Guided evidence consists of synthetic telemetry and an operator timeline. The impact is scripted. The independent RoundaboutHD recordings never form a paired conflict.
- All 116 automated checks passed, including the original 110. Edge verified desktop and mobile layouts, guided persistence, map, planner, fault recovery controls, GPS denial and simulation, collision and hybrid screens, synthetic SOS and recorded CCTV evidence playback. The production build passed.

## Demo sequence

Start the guided exercise in Overview, review both arrivals and open the evidence details. Verify, simulate SOS, acknowledge, respond and resolve. Then switch to Collision Prevention to scrub the road diagram. Show Emergency SOS separately for recorded review. Finish with the offline GeoRisk map and Planner. Use device simulations and GPS playback instead of claiming hardware integration.

Map data © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright), ODbL 1.0. Keep attribution with exported geometry.
