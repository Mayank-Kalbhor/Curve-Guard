"""Local control centre. Read stored metrics without warming inference models."""
import json
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from . import emergency as e, sentinel, accidents, video
from .atlas_store import records
from .emergency_api import local
from .hybrid_demo import Run, simulate
from .sensors import ZONE

router=APIRouter(prefix="/api",dependencies=[Depends(local)])

@router.get("/overview")
def overview():
    with e.transaction() as conn:
        sites=conn.execute("SELECT COUNT(*) FROM sites").fetchone()[0]
    devices=sentinel.devices()
    incidents=e.records()
    active=[r for r in incidents if r["status"] not in e.CLOSED]
    plans=records("plan")
    plan=plans[0] if plans else None
    weights=accidents.weights_path()
    summary=e.OUT/"release/summary.json"
    try:
        report=json.loads(summary.read_text(encoding="utf8"))
    except (OSError,ValueError):
        report=None
    return dict(locations=sites,road_sites=len(records("road_site")),
        devices=Counter(d["status"] for d in devices),simulated=sum(d["simulated"] for d in devices),
        pending=sum(r["status"] in ("PENDING_VERIFICATION","UNRESOLVED") for r in active),
        warnings=Counter("synthetic" if r["simulated"] else "recorded" for r in active
                         if r["warning"]!="MONITORING"),
        guide=next((r for r in active if r["source"]=="guided"),None),
        plan=None if not plan else dict(spent=plan["spent"],budget=plan["settings"]["budget"],
            funded=len(plan["rows"])-plan["deferred"],total=len(plan["rows"])),
        models={"YOLO26n":(video.ROOT/"models/roundabout_yolo26n_v1.pt").is_file(),
                "RT-DETRv2 R50" if weights.parent.name=="v2" else "RT-DETR R18":weights.is_file()
                and (weights.parent/"config.json").is_file()},report=report)

@router.post("/guided")
def guided():
    location=e.Location(location_id=ZONE,road_name="Synthetic blind corner",conflict_zone=ZONE,
                        devices=["guide-camera-A","guide-radar-B"],approaches={"A":"camera","B":"radar"})
    with e.transaction() as conn:
        conn.execute("INSERT OR IGNORE INTO sites VALUES(?,?)",(ZONE,location.model_dump_json()))
        saved=json.loads(conn.execute("SELECT body FROM sites WHERE id=?",(ZONE,)).fetchone()[0])
        if saved!=location.model_dump():
            raise HTTPException(409,"The demonstration site ID is already in use. Existing registration preserved.")
    for device in location.devices:
        kind=device.split("-")[1]
        spec=sentinel.Device(id=device,kind=kind,location=ZONE)
        existing=records("device",device)
        if existing is None:
            sentinel.register(spec)
        elif not existing["simulated"] or existing["kind"]!=kind or existing["location"]!=ZONE:
            raise HTTPException(409,"Device ID reserved by another registration")
        sentinel.heartbeat(sentinel.Beat(id=device,connected=True,reliable=True,age=0,power=True))
    frames=simulate(Run(mode="camera+radar"))["frames"]
    for f in frames:
        for obs in f["observations"]:
            obs["device_id"]="guide-"+obs["device_id"]
    start=frames[0]
    entry=next((f for f in frames if len(f["observations"])==2 and
                all(-1<=o["distance_m"]<=0 for o in f["observations"])),None)
    if start["risk"]!="HIGH" or not entry or any(
            o["speed_kmh"]<initial["speed_kmh"] for f in frames if f["time"]<=entry["time"]
            for o,initial in zip(f["observations"],start["observations"])):
        raise HTTPException(409,"Replay did not meet the simultaneous entry condition")
    return e.create("guided-v1","guided","guide-camera-A+guide-radar-B","SYNTHETIC_ACCIDENT_CANDIDATE",
        entry["time"],location_id=ZONE,observations=start["observations"],risk=start["risk"],
        support=["Simultaneous zone entry without slowing","Scripted collision for operator training only"],
        metadata={"lights":start["lights"],"entry":entry["observations"],"visual_confirmation":False})
