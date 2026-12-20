"""Device adapters. Times are seconds on one monotonic scenario clock."""
from typing import Literal, Annotated
from math import isfinite
from random import Random
from pydantic import Field, model_validator
from .simulation import Schema
from collision_risk_engine import CONFLICT_LENGTH_M

ID = Annotated[str, Field(min_length=1,max_length=80,pattern=r"^[a-zA-Z0-9_.:-]+$")]
Side = Literal["A","B"]
Source = Literal["camera","ir","radar"]
ZONE = "demo-bend"
TTL = {"camera":1., "radar":1., "ir":10.}

class Observation(Schema):
    observation_id: ID
    vehicle_id: ID
    device_id: ID
    source: Source
    simulated: bool
    location_id: ID
    approach: Side
    timestamp: float = Field(ge=0)
    speed_kmh: float|None = Field(None, ge=0, le=300)
    distance_m: float|None = Field(None, ge=-10000, le=10000)
    direction: Literal["toward","away","stationary","unknown"]="unknown"
    approaching: bool|None=None
    length_m: float|None=Field(None,gt=0,le=40)
    length_estimated: bool|None=None
    confidence: float|None=Field(None,ge=0,le=1)
    reliable: bool|None=None
    freshness: Literal["fresh","stale","unknown"]="unknown"
    occupancy: Literal["outside","inside","cleared","unknown"]="unknown"
    basis: Literal["sample","extrapolated","exit","unavailable"]="sample"
    issue: str=""

    @model_validator(mode="after")
    def consistency(self):
        if self.basis=="exit" and (self.source!="ir" or self.occupancy!="cleared"
                or self.distance_m is not None or self.speed_kmh is not None):
            raise ValueError("Exit edges must identify an IR clearance without speed or position")
        if self.direction!="unknown":
            toward=self.direction=="toward"
            if self.approaching is not None and self.approaching!=toward:
                raise ValueError("Direction contradicts approaching flag")
            self.approaching=toward
        if self.direction=="stationary" and self.speed_kmh not in (None,0):
            raise ValueError("Stationary track has nonzero speed")
        return self

    def at(self,now):
        o=self.model_copy()
        age=now-self.timestamp
        if (o.source=="ir" and o.basis=="exit" and o.occupancy=="cleared"
                and o.reliable and age>=0):
            o.freshness="fresh" if age<=TTL[o.source] else "stale"
            return o
        o.freshness="fresh" if 0<=age<=TTL[o.source] else "stale"
        if o.reliable is not True or o.freshness!="fresh" or o.direction=="unknown" or None in (
            o.speed_kmh,o.distance_m,o.length_m
        ):
            o.reliable=False
            o.issue=o.issue or ("Expired or future sample" if o.freshness=="stale" else "Incomplete or unreliable track")
        if o.reliable:
            state=("outside" if o.distance_m>0 else "inside" if
                   o.distance_m>=-CONFLICT_LENGTH_M-o.length_m else "cleared")
            if o.occupancy not in ("unknown",state) or (o.speed_kmh==0 and o.direction!="stationary"):
                o.reliable=False
                o.issue="Inconsistent occupancy or motion"
            o.occupancy=state
        return o

class Camera:
    def read(self,**raw):
        return Observation(source="camera",**raw)

class Radar:
    def read(self,**raw):
        return Observation(source="radar",**raw)

    def generate(self,seed,noise,**raw):
        rng=Random(seed)
        raw["distance_m"]+=rng.uniform(-noise,noise)
        if raw["speed_kmh"]:
            raw["speed_kmh"]=max(0,raw["speed_kmh"]+rng.uniform(-noise,noise))
        return self.read(simulated=True,**raw)

class Geometry(Schema):
    spacing_m: float=Field(5,gt=0,le=50)
    inner_m: float=Field(40,gt=0,le=200)
    exit_sensor: bool=True

class BeamPair:
    """Anonymous beam edges. Never select between competing candidates."""
    def __init__(self,side,geometry):
        self.side=side
        self.g=geometry
        self.pending=None
        self.last=-1
        self.tracks={}
        self.events=[]
        self.fault=""
        self.counter=0

    def trigger(self,beam,t):
        if not isinstance(t,(int,float)) or not isfinite(t) or t<0:
            self.fault="Invalid timestamp"
            return
        event=dict(time=t,approach=self.side,beam=beam,result="pending")
        self.events.append(event)
        if self.fault:
            event["result"]="Ignored after "+self.fault
            return
        if beam=="offline":
            self.fault="Disconnected"
        elif t<=self.last:
            self.fault="Duplicate trigger" if t==self.last else "Invalid timestamp"
        elif beam=="exit" and self.g.exit_sensor:
            eligible=[k for k,(start,d,s) in self.tracks.items()
                      if s>0 and t+1e-8>=start+(d+CONFLICT_LENGTH_M+4.5)/s]
            if len(eligible)!=1:
                self.fault="Ambiguous exit"
            else:
                self.tracks[eligible[0]]=(t,0.,0.)
                event["result"]="Exit verified"
        elif beam not in ("outer","inner"):
            self.fault="Invalid beam"
        elif not self.pending:
            self.pending=(beam,t)
        else:
            first,start=self.pending
            if first==beam:
                self.fault="Duplicate trigger" if t-start<.08 else "Ambiguous matching"
            elif t-start>5:
                self.fault="Missing trigger"
            else:
                speed=self.g.spacing_m/(t-start)
                if speed*3.6>300:
                    self.fault="Invalid interval"
                else:
                    toward=first=="outer"
                    self.counter+=1
                    self.tracks[f"{self.side}{self.counter}"]=(t,self.g.inner_m+(0 if toward else self.g.spacing_m),
                                                                speed if toward else -speed)
                    event["result"]=f"{'Toward' if toward else 'Away'} {speed*3.6:.2f} km/h"
                self.pending=None
        self.last=max(self.last,t)
        if self.fault:
            event["result"]=self.fault

    def read(self,now):
        if self.pending and now-self.pending[1]>5:
            self.fault="Missing trigger"
        result=[]
        for key,(start,d,s) in self.tracks.items():
            estimate=d-s*(now-start)
            overdue=s>0 and estimate < -CONFLICT_LENGTH_M-4.5
            issue=self.fault or ("Exit unverified" if overdue else "")
            result.append(Observation(observation_id=f"ir-{key}-{start:.6f}",vehicle_id=key,
                device_id="ir-"+self.side,location_id=ZONE,approach=self.side,source="ir",
                simulated=True,timestamp=start,speed_kmh=abs(s)*3.6 if s else None,
                distance_m=estimate if s else None,direction="toward" if s>=0 else "away",
                length_m=4.5,length_estimated=True,reliable=not issue,issue=issue,
                basis="extrapolated" if s else "exit",occupancy="unknown" if s else "cleared"))
        if self.pending or self.fault or not result:
            result.append(Observation(observation_id=f"pending-{self.side}-{self.last}",vehicle_id=self.side+"-unmatched",
                source="ir",device_id="ir-"+self.side,location_id=ZONE,approach=self.side,
                simulated=True,timestamp=max(0,self.last),reliable=False,basis="unavailable",
                issue=self.fault or "Awaiting beam pair"))
        return result
