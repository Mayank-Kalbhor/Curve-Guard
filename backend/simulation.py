from typing import Literal
from pydantic import BaseModel, Field, ConfigDict, model_validator
from collision_risk_engine import Vehicle, assess_collision, arrival_window, CONFLICT_LENGTH_M
from road_hazard_engine import assess_road_hazard, warning_controller

class Schema(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)

class Track(Schema):
    side: Literal["A","B"]
    distance: float = Field(ge=-300, le=300)
    speed: float = Field(ge=0, le=160)
    reliable: bool = True
    age: float = Field(default=0, ge=0)
    approaching: bool = True

class Scene(Schema):
    name: str = "Custom"
    expected: str = ""
    road: Literal["blind_corner","sharp_turn","dead_end"] = "blind_corner"
    night: bool = False
    tracks: list[Track] = Field(max_length=12)
    single: bool = False

    @model_validator(mode="after")
    def geometry(self):
        if (self.single or self.road=="dead_end") and any(t.side=="B" for t in self.tracks):
            raise ValueError("Single approach requires A only")
        return self

def preset(name, expected, a, b=None, road="blind_corner", night=False, reliable=True):
    return Scene(name=name, expected=expected, road=road, night=night, single=b is None,
                 tracks=[Track(side=s,distance=d,speed=v,reliable=s=="A" or reliable)
                         for s,(d,v) in zip("AB",[a,b] if b else [a])])

CAMERA_M = 100
SIGNAL_M = 12

scenarios = [
    preset("Simultaneous arrival","Collision on both approaches",(150,36),(187.5,45)),
    preset("Different arrival times","Monitor separated vehicles",(150,24),(192,24)),
    preset("Near collision","Buffered conflict",(150,36),(168,36)),
    preset("Night · Sharp turn","Sharp turn warning",(150,18),road="sharp_turn",night=True),
    preset("Night · Dead end","Dead end warning",(150,12),road="dead_end",night=True),
    preset("Day · Overspeed","Overspeed warning",(150,54),road="sharp_turn"),
    preset("Night · Oncoming vehicles","Collision overrides hazards",(150,36),(187.5,45),night=True),
    preset("Normal approach","Monitor",(150,24)),
    preset("Camera failure","Caution on both sides",(150,36),(187.5,45),reliable=False),
    preset("Distant vehicles","Monitor then collision at 8 s ETA",(240,36),(240,36))
]
priority = ["LOW","MONITOR","UNKNOWN","MEDIUM","HIGH"]
modes = ["MONITORING","ROAD_HAZARD","SYSTEM_CAUTION","COLLISION_WARNING"]

class SensorRun:
    """Two IR edges validate approach direction. Radar follows subsequent speed changes."""
    def __init__(self,scene):
        from .sensors import BeamPair,Geometry,Radar
        self.radar=Radar()
        self.beams=[BeamPair(t.side,Geometry(inner_m=90,spacing_m=10)) for t in scene.tracks]
        self.previous=[None]*len(scene.tracks)

    def sample(self,i,t,d,speed,now,reliable):
        pair=self.beams[i]
        prev=self.previous[i]
        self.previous[i]=(now,d)
        if reliable and t.approaching:
            for name,line in (("outer",100),("inner",90)):
                if prev and prev[1]>line>=d:
                    pair.trigger(name,prev[0]+(now-prev[0])*(prev[1]-line)/(prev[1]-d))
                elif not prev and d==line:
                    pair.trigger(name,now)
        edges=[round(e["time"],3) for e in pair.events]
        ir_speed=None
        if pair.tracks:
            ir=pair.read(pair.last)[0]
            ir_speed=round(ir.speed_kmh,2)
            reliable=reliable and ir.direction=="toward"
            if now-pair.last<.101:
                reliable=reliable and abs(ir_speed-speed)<1
        status="Offline" if not reliable else "Waiting" if d>100 else "Tracking"
        if reliable and d<=100:
            obs=self.radar.generate(i,0,observation_id=f"sample-{i}",vehicle_id=f"car-{i}",
                device_id="radar-"+t.side,location_id="demo-bend",approach=t.side,timestamp=now,
                speed_kmh=speed,distance_m=d,length_m=4.5,reliable=True,
                direction="stationary" if not speed else "toward" if t.approaching else "away").at(now)
            speed,d,reliable=obs.speed_kmh,obs.distance_m,obs.reliable
            if obs.occupancy=="cleared":
                status="Cleared"
        return d,speed,reliable,dict(radar=status,edges=edges,ir_speed=ir_speed)

def assess(scene: Scene, seconds=0, sensors=None, clock=None):
    readings={}
    now=seconds if clock is None else clock
    cars = []
    dead = scene.road=="dead_end"
    for i,t in enumerate(scene.tracks):
        d = round(t.distance + t.speed/3.6*seconds*(-1 if t.approaching else 1),6)
        if dead:
            d = max(0,d)
        speed=0 if dead and d==0 else t.speed
        reliable=t.reliable and t.age<=1
        if sensors:
            d,speed,reliable,readings[i+1]=sensors.sample(i,t,d,speed,now,reliable)
        cars.append(Vehicle(t.side,i+1,d,speed,t.approaching,reliable))
    sides = "A" if scene.single or dead else "AB"
    # Outside the instrumented approach the vehicles are simulation ground truth only.
    levels = [assess_collision(a,b)["risk_level"] for a in cars for b in cars
              if a.camera_id=="A" and b.camera_id=="B"
              and max(a.distance_m,b.distance_m)<=CAMERA_M]
    if any(v.distance_m>CAMERA_M for v in cars):
        levels.append("MONITOR")
    if any(not v.reliable or (v.approaching and v.distance_m>0 and 0<v.speed_mps<0.5)
           for v in cars) or set(sides)!={v.camera_id for v in cars}:
        levels.append("UNKNOWN")
    risk = max(levels or ["LOW"],key=priority.index)
    states = []
    lights = {}
    for side in sides:
        options = [warning_controller(assess_road_hazard(0,0,scene.road,"NORMAL_LIGHT",False),risk)]
        for v in cars:
            if v.camera_id!=side:
                continue
            d = v.distance_m
            phase = "Before camera" if d>CAMERA_M else "Approaching" if d>0 else "In zone" if d>=-CONFLICT_LENGTH_M-v.length_m else "Cleared"
            if sensors and d>CAMERA_M:
                phase="Before sensors"
            if d>0 and not v.approaching:
                phase="Departing"
            if dead and d==0:
                phase="Stopped"
            h = assess_road_hazard(v.speed_kmh,max(0,d),scene.road,
                "LOW_LIGHT" if scene.night else "NORMAL_LIGHT",v.approaching and d<=CAMERA_M and phase!="Cleared",v.reliable)
            options.append(warning_controller(h,risk,v.reliable))
            window = arrival_window(v) if v.approaching else None
            states.append(dict(side=side,position=d,speed=v.speed_kmh if v.reliable else None,
                               reliable=v.reliable,phase=phase,stop=h["stopping_distance_m"],
                               eta=round(window[0],2) if window else None))
            if sensors:
                info=readings[v.track_id]
                states[-1].update(info)
                if info["radar"]!="Tracking":
                    states[-1].update(speed=None,stop=None,eta=None)
        lights[side]=max(options,key=lambda x:modes.index(x["mode"]))
    return dict(sensor=bool(sensors),camera=CAMERA_M,signal=SIGNAL_M,time=seconds,cars=states,lights=lights,risk=risk,
                warning=max(lights.values(),key=lambda x:modes.index(x["mode"])))

def simulate(scene:Scene,sensor=False):
    sensors=SensorRun(scene) if sensor else None
    duration=max([10]+[min(90,int((v.distance+13)*3.6/v.speed)+3) for v in scene.tracks if v.speed])
    return [assess(scene,i/10,sensors) for i in range(duration*10+1)]
