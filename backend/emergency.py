"""Local SQLite ledger. Every notification stays inside this process."""
import json, os, sqlite3, uuid
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal
from fastapi import HTTPException
from pydantic import Field, model_validator
from .sensors import ID
from .simulation import Schema
from .video import TEMP, OUT

DB=TEMP/"incidents.sqlite3"
EVIDENCE=OUT/"incidents/evidence"
CLOSED={"RESOLVED","REJECTED"}
Category=Literal["medical","police","fire-rescue","maintenance"]

class Location(Schema):
    location_id: ID
    road_name: str=Field(min_length=1,max_length=120)
    latitude: float|None=Field(None,ge=-90,le=90)
    longitude: float|None=Field(None,ge=-180,le=180)
    approaches: dict[str,str]={}
    devices: list[ID]=[]
    conflict_zone: ID
    demonstration: bool=True

    @model_validator(mode="after")
    def paired(self):
        if (self.latitude is None)!=(self.longitude is None):
            raise ValueError("Provide both coordinates or neither")
        return self

    def details(self):
        url=None if self.latitude is None else f"https://www.google.com/maps/dir/?api=1&destination={self.latitude},{self.longitude}"
        return dict(**self.model_dump(),navigation=url)

class Decision(Schema):
    operator: ID
    note: str=Field(default="",max_length=500)
    categories: list[Category]=Field(default_factory=list,max_length=4)

def now():
    return datetime.now(timezone.utc).isoformat()

@contextmanager
def transaction():
    with_close=sqlite3.connect(DB,timeout=15)
    try:
        with with_close as db:
            db.execute("CREATE TABLE IF NOT EXISTS ledger(id TEXT PRIMARY KEY, fingerprint TEXT, body TEXT)")
            db.execute("CREATE TABLE IF NOT EXISTS sites(id TEXT PRIMARY KEY, body TEXT)")
            db.execute("BEGIN IMMEDIATE")
            yield db
    finally:
        with_close.close()

def site(loc):
    with transaction() as db:
        db.execute("INSERT OR REPLACE INTO sites VALUES(?,?)",(loc.location_id,loc.model_dump_json()))
    return loc.details()

def location(key):
    with transaction() as db:
        row=db.execute("SELECT body FROM sites WHERE id=?",(key,)).fetchone()
    if row:
        return Location.model_validate_json(row[0]).details()
    if key=="demo-bend":
        return Location(location_id=key,road_name="Synthetic blind corner",conflict_zone=key).details()
    return None

def get(db,key):
    row=db.execute("SELECT body FROM ledger WHERE id=?",(key,)).fetchone()
    if not row:
        raise HTTPException(404,"Unknown incident")
    return json.loads(row[0])

def detail(key):
    with transaction() as db:
        return get(db,key)

def records():
    with transaction() as db:
        return [json.loads(r[0]) for r in db.execute("SELECT body FROM ledger ORDER BY rowid DESC")]

def log(record,state,operator="system",note=""):
    record["updated"]=now()
    record["status"]=state
    record["timeline"].append(dict(at=record["updated"],state=state,operator=operator,note=note))

def save(db,r):
    db.execute("UPDATE ledger SET body=? WHERE id=?",(json.dumps(r),r["id"]))

def create(fingerprint,source,device,category,seconds,*,simulated=True,location_id=None,
           confidence=None,observations=None,risk=None,support=None,detections=None,metadata=None,auto_demo=False):
    loc=location(location_id)
    with transaction() as db:
        for row in db.execute("SELECT body FROM ledger WHERE fingerprint=? ORDER BY rowid DESC",(fingerprint,)):
            old=json.loads(row[0])
            if old["status"] not in CLOSED or not simulated or fingerprint.startswith("road:"):
                return old
        key=uuid.uuid4().hex
        stamp=now()
        r=dict(id=key,created=stamp,detected_at=stamp,event_time_seconds=seconds,event_utc=None,
               source=source,device_id=device,location_id=location_id,location=loc,simulated=simulated,
               category=category,verification="UNVERIFIED",vehicles=observations,model_confidence=confidence,
               supporting_evidence=support or [],related_risk=risk,obstruction=None,warning="SYSTEM_CAUTION",
               recommended=["police","maintenance"] if source=="sensor" else ["medical","police"],
               notification=None,timeline=[],detections=detections or [],metadata=metadata,evidence=[])
        log(r,"DETECTED")
        if auto_demo:
            if simulated or source!="camera" or category!="HIGH_CONFIDENCE_CANDIDATE":
                raise ValueError("Automatic demo requires a recorded camera candidate")
            r["verification"]="MODEL_TRIGGERED_UNVERIFIED"
            r["notification"]=MockDispatch.send(r,["medical","police"])
            log(r,"SIMULATED_DISPATCH","camera-model","Automatic local demonstration only. No human verification.")
        else:
            log(r,"PENDING_VERIFICATION")
        db.execute("INSERT INTO ledger VALUES(?,?,?)",(key,fingerprint,json.dumps(r)))
        return r

class MockDispatch:
    @staticmethod
    def send(r,categories):
        return dict(simulated=True,delivery="LOCAL ONLY",dispatch_id=r["id"],timestamp=now(),
                    location=r["location"],incident_id=r["id"],categories=sorted(set(categories)),
                    warning=r["warning"],category=r["category"])

TRANSITIONS={
    "verify":({"PENDING_VERIFICATION","UNRESOLVED"},"VERIFIED"),
    "reject":({"PENDING_VERIFICATION","UNRESOLVED"},"REJECTED"),
    "defer":({"PENDING_VERIFICATION"},"UNRESOLVED"),
    "sos":({"SOS_READY"},"SIMULATED_DISPATCH"),
    "acknowledge":({"SIMULATED_DISPATCH"},"ACKNOWLEDGED"),
    "respond":({"ACKNOWLEDGED"},"RESPONDING"),
    "resolve":({"ACKNOWLEDGED","RESPONDING","SOS_READY"},"RESOLVED")
}

def act(key,action,decision):
    with transaction() as db:
        r=get(db,key)
        if action=="sos" and r["notification"]:
            return r
        if action not in TRANSITIONS or r["status"] not in TRANSITIONS[action][0]:
            raise HTTPException(409,"Invalid response transition")
        if action=="sos":
            if not decision.categories:
                raise HTTPException(422,"Select at least one service")
            r["notification"]=MockDispatch.send(r,decision.categories)
        log(r,TRANSITIONS[action][1],decision.operator,decision.note)
        if action=="verify":
            r["verification"]="OPERATOR_CONFIRMED"
            log(r,"SOS_READY")
        if action=="reject":
            r["verification"]="REJECTED"
        if r["status"] in CLOSED:
            r["warning"]="MONITORING"
        save(db,r)
        return r

def sensor_incident(item,observations=None):
    reason=item["reason"]
    return create("sensor:"+item["incident_id"],"sensor",
        item["source"]+"-"+item["approach"],"SUSPECTED_INCIDENT",item["timestamp"],
        location_id=item["location_id"],observations=observations,
        support=[reason,*item["supporting_observations"]],
        risk="HIGH" if "high risk" in reason else None,
        metadata={"source":item["source"],"vehicle_id":item["vehicle_id"],
                  "sensor_clearance_s":item["resolved_at"],"visual_confirmation":False})

def report(r):
    lines=["CurveGuard AI | LOCAL DEMONSTRATION | NO EXTERNAL DISPATCH",
           "Source times are relative seconds. Absolute event time is unknown unless supplied.",
           "A model score is not an accident probability. Operator actions are local demo decisions."]
    for k,v in r.items():
        lines.append(k.replace("_"," ").title()+"  "+("Unavailable" if v is None else
            json.dumps(v,indent=2,ensure_ascii=False) if isinstance(v,(list,dict)) else str(v)))
    return "\n\n".join(lines)
