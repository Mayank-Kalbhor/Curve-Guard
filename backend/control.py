"""Local control centre. Read stored metrics without warming inference models."""
import json
from collections import Counter
from fastapi import APIRouter, Depends, HTTPException
from . import emergency as e, sentinel, accidents, video
from .atlas_store import records
from .emergency_api import local
from .simulation import assess, preset, SensorRun
from typing import Literal
from uuid import UUID
from .sensors import ZONE
from . import voice
from .simulation import Schema

class CallChoice(Schema):
    voice_revision: str|None=None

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

        plan=None if not plan else dict(spent=plan["spent"],budget=plan["settings"]["budget"],
            funded=len(plan["rows"])-plan["deferred"],total=len(plan["rows"])),
        models={"YOLO26n":(video.ROOT/"models/roundabout_yolo26n_v1.pt").is_file(),
                "RT-DETRv2 R50" if weights.parent.name=="v2" else "RT-DETR R18":weights.is_file()
                and (weights.parent/"config.json").is_file()},report=report)


Outcome=Literal["impact","brake","sensor"]

@router.get("/collision/{outcome}")
def replay(outcome:Outcome,sensor:bool=False):
    sensor=sensor or outcome=="sensor"
    scene=preset("Single-lane bend","",(150,36),(150,36))
    sensors=SensorRun(scene) if sensor else None
    frames=[]
    warning=None
    for tick in range(181):
        t=tick/10
        elapsed=max(0,t-warning-1.5) if warning is not None else 0
        braking=outcome=="brake" and elapsed>0
        dt=min(elapsed,10/3) if braking else 0
        speed=10-3*dt
        distance=150-10*(t-(elapsed if braking else 0)+dt)+1.5*dt**2
        impact=distance<=-4
        for track in scene.tracks:
            track.distance=max(distance,-4)
            track.speed=0 if impact else speed*3.6
        frame=assess(scene,sensors=sensors,clock=t)
        if warning is None and frame["risk"]=="HIGH":
            warning=t
        stopped=braking and speed==0
        phase=("Collision" if impact else "Collision prevented" if stopped else "Braking" if braking
               else "Warning ignored" if elapsed else "Warning active" if warning is not None
               else "Tracking" if distance<=100 else "Approaching sensors" if sensor else "Approaching cameras")
        if impact or stopped:
            light=dict(mode="SYSTEM_CAUTION" if impact else "MONITORING",
                       light="FLASHING_AMBER" if impact else "OFF",
                       message="COLLISION - ROAD BLOCKED" if impact else "STOPPED BEFORE THE BEND")
            frame.update(warning=light,lights=dict(A=light,B=light),risk="IMPACT" if impact else "LOW")
            for car in frame["cars"]:
                car.update(phase="At impact" if impact else "Stopped",eta=None)
        frame.update(time=t,phase=phase,impact=impact,warning_at=warning,
                     sensor=sensor,merge=max(0,min(1,(22-distance)/22)))
        frames.append(frame)
    return frames

@router.post("/collision/{outcome}/{run}")
def record(outcome:Outcome,run:UUID,choice:CallChoice=CallChoice()):
    frames=replay(outcome)
    hit=next((f for f in frames if f["impact"]),None)
    if not hit or hit["warning_at"] is None:
        raise HTTPException(409,"No collision after warning")
    sensor=hit["sensor"]
    if sensor and choice.voice_revision:
        raise HTTPException(422,"Sensor-only mode requires review")
    r=e.create("road:"+str(run),"sensor" if sensor else "simulation",
        "ir-radar-pair" if sensor else "camera-pair",
        "SUSPECTED_INCIDENT" if sensor else "SYNTHETIC_COLLISION",hit["time"],
        location_id=ZONE,observations=hit["cars"],risk="HIGH",
        support=["Synthetic single-lane conflict","Warning at %g s"%hit["warning_at"]],
        metadata=dict(visual_confirmation=False,approach=frames[round(hit["warning_at"]*10)]["cars"]))
    if sensor:
        return r
    created=False
    with e.transaction() as db:
        r=e.get(db,r["id"])
        if not r["notification"] and r["status"]=="PENDING_VERIFICATION":
            r["verification"]="SIMULATED_IMPACT"
            r["notification"]=e.MockDispatch.send(r,["medical","police"])
            e.log(r,"SIMULATED_DISPATCH","simulation","Local exercise only")
            e.save(db,r)
            created=True
    if choice.voice_revision and created:
        try:
            voice.check(choice.voice_revision)
            r["voice_status"]=voice.dispatch(choice.voice_revision,r,simulation=True)
        except HTTPException as exc:
            r["voice_status"]="Calls skipped · "+exc.detail
    return r
