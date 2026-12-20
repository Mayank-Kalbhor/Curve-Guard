"""Stateful risk reduction for one configured synthetic conflict zone."""
from itertools import product
from typing import Literal
from pydantic import Field,model_validator
from .sensors import Observation,ZONE,ID
from .simulation import Schema,priority,modes
from collision_risk_engine import Vehicle,arrival_window,assess_collision
from road_hazard_engine import assess_road_hazard,warning_controller

class Snapshot(Schema):
    timestamp: float=Field(ge=0)
    observations: list[Observation]=Field(max_length=48)
    road: Literal["blind_corner","sharp_turn","dead_end"]="blind_corner"
    night: bool=False

    @model_validator(mode="after")
    def zone(self):
        for o in self.observations:
            if o.location_id!=ZONE or not o.simulated or o.device_id.lower().replace("_","").replace("-","") in ("camera01","camera02"):
                raise ValueError("Only registered synthetic demo-bend observations may be paired")
            if o.timestamp>self.timestamp:
                raise ValueError("Observation is in the future")
        return self

class Controller:
    def __init__(self,session):
        self.session=session
        self.last=-1
        self.open={}
        self.incidents=[]
        self.deadlines={}
        self.high=set()
        self.previous={}
        self.hold=-1

    def report(self,key,t,o,reason):
        if key in self.open:
            return
        incident=dict(incident_id=f"{self.session}-{len(self.incidents)+1}",location_id=ZONE,
            timestamp=t,source=o.source,reason=reason,vehicle_id=o.vehicle_id,approach=o.approach,
            supporting_observations=[o.observation_id],verification="suspected · unverified",
            action="Maintain caution and request local visual verification",resolved_at=None)
        self.incidents.append(incident)
        self.open[key]=incident

    def step(self,snap):
        t=snap.timestamp
        if t<=self.last:
            raise ValueError("Snapshots must advance in time")
        self.last=t
        grouped={}
        for raw in snap.observations:
            o=raw.at(t)
            grouped.setdefault((o.approach,o.vehicle_id),[]).append(o)
        cars={"A":[],"B":[]}
        levels=[]
        hazards={"A":[],"B":[]}
        display=[]
        for key,old in list(self.previous.items()):
            if key not in grouped:
                grouped[key]=[old.model_copy(update={"reliable":False,"issue":"Signal lost",
                    "basis":"unavailable","distance_m":None,"speed_kmh":None,"occupancy":"unknown"}).at(t)]
        for index,(key,group) in enumerate(grouped.items()):
            # Same-side, same-ID redundant tracks only. A fresh camera wins ties.
            o=max(group,key=lambda item:(bool(item.reliable),item.source=="camera",item.timestamp))
            if len({item.source for item in group})!=len(group):
                o.reliable=False
                o.issue="Ambiguous duplicate track"
            side=o.approach
            eta=None
            if o.reliable and o.source=="ir" and o.occupancy=="cleared" and o.basis!="exit":
                o.reliable=False
                o.issue="Exit unverified"
            if not o.reliable:
                levels.append("UNKNOWN")
                reason=o.issue
                if key in self.high:
                    reason="Movement unresolved after high risk · "+reason
                if reason!="Awaiting beam pair":
                    self.report(key,t,o,reason)
            else:
                if o.basis=="exit" and o.source=="ir":
                    self.previous.pop(key,None)
                    self.high.discard(key)
                    self.deadlines.pop(key,None)
                    if key in self.open:
                        self.open.pop(key)["resolved_at"]=t
                    display.append(dict(**o.model_dump(),eta=None,backup=False))
                    continue
                v=Vehicle(side,index,o.distance_m,o.speed_kmh,o.approaching,True,o.length_m)
                cars[side].append(v)
                window=arrival_window(v) if o.approaching else None
                if window:
                    eta=round(window[0],3)
                if o.occupancy=="cleared" or (o.direction=="away" and o.occupancy=="outside"):
                    self.previous.pop(key,None)
                    self.high.discard(key)
                    self.deadlines.pop(key,None)
                    if key in self.open:
                        self.open.pop(key)["resolved_at"]=t
                else:
                    self.previous[key]=o
                    if o.occupancy=="inside":
                        deadline=self.deadlines.setdefault(key,t+((window[1] if window else 3)+1))
                        if t>deadline:
                            self.report(key,t,o,"Prolonged occupancy · possible congestion or obstruction")
                    if o.speed_kmh==0:
                        self.report(key,t,o,"Stationary vehicle · check for congestion or obstruction")
                    if o.approaching:
                        hazards[side].append(assess_road_hazard(o.speed_kmh,max(o.distance_m,0),
                            snap.road,"LOW_LIGHT" if snap.night else "NORMAL_LIGHT"))
            display.append(dict(**o.model_dump(),eta=eta,backup=len(group)>1 and o.source=="radar"))
        if {o["approach"] for o in display if o["reliable"]}!={"A","B"} or self.open:
            levels.append("UNKNOWN")
        for a,b in product(cars["A"],cars["B"]):
            risk=assess_collision(a,b)["risk_level"]
            levels.append(risk)
            if risk=="HIGH":
                self.high.update((s,display[v.track_id]["vehicle_id"]) for s,v in (("A",a),("B",b)))
        risk=max(levels or ["LOW"],key=priority.index)
        if risk in ("HIGH","MEDIUM"):
            self.hold=t+.5
        unresolved=any(k in self.previous for k in self.high)
        signal=risk
        if risk not in ("HIGH","MEDIUM") and (t<self.hold or unresolved or self.open):
            signal="UNKNOWN"
        lights={}
        for side,options in hazards.items():
            choices=[warning_controller(h,signal) for h in options or
                     [{"message":"", "hazard_warning":False}]]
            lights[side]=max(choices,key=lambda x:modes.index(x["mode"]))
        return dict(time=t,risk=risk,lights=lights,observations=display,
                    incidents=[dict(i) for i in self.open.values()])
