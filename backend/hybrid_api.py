import json
from threading import RLock
from pathlib import Path
from fastapi import APIRouter, HTTPException
from .hybrid import Snapshot,Controller
from .sensors import Observation,ZONE,TTL,ID
from .hybrid_demo import Run,simulate,MODES,CASES
from .emergency import sensor_incident
from .sentinel import filter_snapshot

router=APIRouter(prefix="/api")
lock=RLock()
sessions={}
latest={}
last_demo={}
summary_path=Path(__file__).resolve().parents[1]/"outputs/hybrid/test_summary.json"

@router.get("/ingestion/sources")
def sources():
    return {"ttl_seconds":TTL,"shared_zone":ZONE,"simulated_only":True,"hardware_connected":False}

@router.post("/ingestion/observation")
def ingest(o:Observation):
    # Telemetry may be recorded independently of a configured crossing.
    with lock:
        key=(o.location_id,o.device_id,o.approach,o.vehicle_id)
        if key in latest and latest[key].timestamp>=o.timestamp:
            raise HTTPException(409,"Duplicate or out-of-order observation")
        latest[key]=o
        return o.at(o.timestamp)

@router.get("/sensors/status")
def status():
    with lock:
        return dict(hardware_connected=False,last_samples=[o.model_dump() for o in latest.values()],
                    demo=last_demo.get("devices",[]))

@router.get("/simulation/scenarios")
def scenarios():
    return dict(modes=MODES,scenarios=CASES)

@router.post("/simulation/run")
def run(config:Run):
    result=simulate(config)
    result.pop("raw")
    for item in result["incidents"]:
        frame=next(f for f in result["frames"] if f["time"]>=item["timestamp"])
        sensor_incident(item,frame["observations"])
    with lock:
        last_demo.update(devices=result["frames"][-1]["observations"],incidents=result["incidents"])
    return result

@router.post("/risk/assess")
def assess(snapshot:Snapshot,session:ID="default"):
    with lock:
        controller=sessions.setdefault(session,Controller(session))
        try:
            frame=controller.step(filter_snapshot(snapshot))
            frame["delivery"]="Simulated request only · physical acknowledgment unavailable"
            for item in frame["incidents"]:
                sensor_incident(item,frame["observations"])
            return frame
        except ValueError as exc:
            raise HTTPException(422,str(exc)) from exc

@router.get("/incidents/suspected")
def incidents():
    with lock:
        return {"demo":last_demo.get("incidents",[]),
                "sessions":{k:v.incidents for k,v in sessions.items()}}

@router.get("/hybrid/test-results")
def results():
    if not summary_path.exists():
        raise HTTPException(404,"Run python -m backend.hybrid_report first")
    return json.loads(summary_path.read_text(encoding="utf8"))
