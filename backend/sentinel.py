"""Local telemetry, maintenance records and synthetic failover exercises."""
import time,uuid
from typing import Literal,get_args
import numpy as np
import cv2
from fastapi import HTTPException
from pydantic import Field
from .simulation import Schema
from .sensors import ID,Observation,ZONE
from .hybrid import Controller,Snapshot
from .atlas_store import put,records

Scenario=Literal["camera disconnected","lens obstructed","camera displaced","radar backup","complete failure",
                 "device recovery","stale measurement","controller unacknowledged","radar disconnected","tamper switch"]
SCENARIOS=get_args(Scenario)
class Device(Schema):
    id: ID
    location: ID
    kind: Literal["camera","radar","ir","controller","edge"]
    timeout: int=Field(60,ge=1,le=86400)
    fresh_limit: float=Field(3,gt=0,le=3600)
    simulated: bool=True

class Beat(Schema):
    id: ID
    connected: bool|None=None
    power: bool|None=None
    reliable: bool|None=None
    age: float|None=Field(None,ge=0)
    obstructed: bool|None=None
    displaced: bool|None=None
    frozen: bool|None=None
    tamper: bool|None=None
    ack: bool|None=None
    theft_verified: bool=False

class Exercise(Schema):
    scenario: Scenario

def inspect_frames(frames,reference=None,night=False):
    if len(frames)<3 or any(frame is None for frame in frames):
        return {"connected":False if any(frame is None for frame in frames) else None}
    def gray(img):
        return cv2.resize(cv2.cvtColor(img,cv2.COLOR_BGR2GRAY),(160,100))
    images=[gray(img) for img in frames[-5:]]
    dark=all(im.mean()<(4 if night else 18) for im in images)
    blocked=all(im.std()<2 for im in images)
    blur=all(cv2.Laplacian(im,cv2.CV_64F).var()<18 for im in images)
    frozen=all(np.array_equal(images[0],im) for im in images[1:])
    moved=None
    if reference is not None and not (dark or blocked or blur):
        ref=gray(reference)
        if ref.std()>5:
            moved=all(float(cv2.matchTemplate(im,ref,cv2.TM_CCOEFF_NORMED)[0,0])<.35 for im in images)
    return dict(connected=True,obstructed=blocked or (dark and blur),displaced=moved,
                frozen=frozen,dark=dark,blur=blur)

def health(d,t):
    if d.get("theft_verified"):
        return "THEFT_CONFIRMED"
    if d.get("tamper"):
        return "SUSPECTED_TAMPER"
    if d.get("last") is None:
        return "UNKNOWN"
    elapsed=max(0,t-d["last"])
    if elapsed>d["timeout"] or d["connected"] is False or d["power"] is False:
        return "OFFLINE"
    if d["obstructed"]:
        return "OBSTRUCTED"
    if d["displaced"] or d["frozen"]:
        return "MAINTENANCE_REQUIRED"
    if d["connected"] is None:
        return "UNKNOWN"
    if d["kind"]=="controller" and d["ack"] is not True:
        return "DEGRADED"
    if d["kind"] in ("camera","ir","radar"):
        if d["reliable"] is not True or d["age"] is None or d["age"]+elapsed>d.get("fresh_limit",d["timeout"]):
            return "DEGRADED"
    return "ONLINE"

def update(d,t):
    status=health(d,t)
    old=d.get("status")
    if old!=status:
        d["status"]=status
        recovery=status=="ONLINE" and old not in (None,"UNKNOWN","ONLINE")
        if recovery:
            d["recovered_at"]=t
        event=dict(id=uuid.uuid4().hex,device=d["id"],location=d["location"],timestamp=t,
            previous=old,status=status,recovered=recovery,simulated=d["simulated"])
        put("device_event",event["id"],event)
        if status!="UNKNOWN":
            put("maintenance",d["id"],event|{"open":status!="ONLINE"})
    return put("device",d["id"],d)

def register(spec):
    if records("device",spec.id):
        raise HTTPException(409,"Device ID already registered")
    return update(spec.model_dump()|dict(last=None),time.time())

def heartbeat(beat,t=None):
    d=records("device",beat.id)
    if not d:
        raise HTTPException(404,"Register the device first")
    t=time.time() if t is None else t
    sample=beat.model_dump()
    # A routine heartbeat cannot clear an independently verified theft.
    if "theft_verified" not in beat.model_fields_set:
        sample["theft_verified"]=d.get("theft_verified",False)
    return update(d|sample|dict(last=t),t)

def devices():
    t=time.time()
    return [update(d,t) if d["status"]!=health(d,t) else d for d in records("device")]

def filter_snapshot(snapshot):
    """Apply registered health before the hybrid engine chooses among matching tracks."""
    hardware={d["id"]:d for d in devices()}
    tracks=[]
    for o in snapshot.observations:
        d=hardware.get(o.device_id)
        if d and (d["status"]!="ONLINE" or d["location"]!=o.location_id or
                  d["kind"]!=o.source or d["simulated"]!=o.simulated):
            o=o.model_copy(update={"reliable":False,"issue":"Sentinel unavailable or mismatched"})
        tracks.append(o)
    return snapshot.model_copy(update={"observations":tracks})

def usable(obs,site,side,vehicle,now,device):
    return (obs.location_id==site==device["location"] and obs.vehicle_id==vehicle and obs.approach==side
        and obs.device_id==device["id"] and obs.source==device["kind"] and obs.simulated==device["simulated"]
        and health(device,now)=="ONLINE" and bool(obs.at(now).reliable))

def exercise(case):
    t=time.time()
    hardware={}
    rng=np.random.default_rng(3)
    ref=rng.integers(0,256,(100,160,3),dtype=np.uint8)
    for kind in ("camera","radar","controller","ir","edge"):
        key="demo-"+kind
        if not records("device",key):
            register(Device(id=key,location=ZONE,kind=kind,timeout=300,fresh_limit=300))
        d=records("device",key)
        if not d["simulated"] or d["location"]!=ZONE or d["kind"]!=kind:
            raise HTTPException(409,"Reserved demonstration ID is occupied")
        args=dict(id=key,connected=True,power=True,reliable=True,age=0.,ack=True if kind=="controller" else None)
        if case=="complete failure":
            args.update(connected=False,power=False,ack=None)
        elif kind=="camera":
            if case in ("camera disconnected","radar backup"):
                args.update(connected=False)
            if case=="device recovery":
                heartbeat(Beat(id=key,connected=False),t-.1)
            if case=="lens obstructed":
                check=inspect_frames([np.zeros_like(ref)]*4,ref)
                args.update(obstructed=check["obstructed"])
            if case=="camera displaced":
                check=inspect_frames([np.roll(ref,i,axis=1) for i in range(20,24)],ref)
                args.update(displaced=check["displaced"])
            if case=="tamper switch":
                args.update(tamper=True)
        elif kind=="radar" and case=="radar disconnected":
            args.update(connected=False)
        if case=="stale measurement" and kind in ("camera","radar","ir"):
            args.update(age=400.)
        if kind=="controller" and case=="controller unacknowledged":
            args.update(ack=None)
        hardware[kind]=heartbeat(Beat(**args),t)
    observations=[]
    for side in "AB":
        for kind in ("camera","radar"):
            device=hardware[kind]
            obs=Observation(observation_id="sample-"+side+kind,device_id=device["id"],vehicle_id=side+"1",
                source=kind,simulated=True,location_id=ZONE,approach=side,timestamp=t-device["age"],
                speed_kmh=36,distance_m=40,direction="toward",length_m=4.5,length_estimated=True,reliable=True)
            if usable(obs,ZONE,side,side+"1",t,device):
                observations.append(obs)
    frame=Controller("sentinel").step(Snapshot(timestamp=t,observations=observations))
    selected={o["source"] for o in frame["observations"]}
    fallback="radar backup" if selected=={"radar"} else "camera only" if selected and hardware["radar"]["status"]!="ONLINE" else "camera primary" if selected else "monitoring unavailable"
    ack=hardware["controller"]["status"]=="ONLINE"
    result=dict(scenario=case,time=t,simulated=True,devices=list(hardware.values()),fallback=fallback,
                risk=frame["risk"],requested=frame["lights"],delivery="simulated acknowledgment" if ack else "unverified · maintain caution",
                observations=frame["observations"])
    return put("exercise","latest",result)
