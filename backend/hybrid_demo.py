from typing import Literal,get_args
from pydantic import Field
from .hybrid import Controller,Snapshot
from .sensors import Geometry,BeamPair,Camera,Radar,ZONE

Mode=Literal["camera","ir","radar","camera+ir","camera+radar","camera+backup"]
Case=Literal["simultaneous","separated","near","overspeed","away","stopped","change-speed",
             "signal-loss","camera-failure","offline","missing-exit","missed","duplicate","ambiguous","multiple"]
MODES=get_args(Mode)
CASES=get_args(Case)

class Run(Geometry):
    mode: Mode="camera+ir"
    scenario: Case="simultaneous"
    noise: float=Field(0,ge=0,le=2)

def simulate(config):
    mode,case=config.mode,config.scenario
    controller=Controller(mode+"-"+case)
    pairs={s:BeamPair(s,config) for s in "AB"}
    queue=[]
    tracks=[]
    for side in "AB":
        source=mode.split("+")[-1 if side=="B" else 0]
        if mode=="camera+backup":
            source="camera"
        speed=15 if case=="overspeed" else 10
        delay={"near":1.8,"separated":5}.get(case,0) if side=="B" else 0
        away=(case=="away" and side=="A") or (case=="overspeed" and side=="B")
        start=config.inner_m+(0 if away else config.spacing_m)+delay*speed
        tracks.append((side,source,1,start,-speed if away else speed))
        if case=="multiple" and side=="A":
            tracks.append((side,source,2,start+25,8))
    for side,source,num,start,speed in tracks:
        if source!="ir":
            continue
        outer=config.inner_m+config.spacing_m
        first=(start-(outer if speed>0 else config.inner_m))/speed
        second=first+config.spacing_m/abs(speed)
        if case=="offline":
            queue.append((0,side,"offline"))
            continue
        queue.append((first,side,"outer" if speed>0 else "inner"))
        if case=="duplicate":
            queue.append((first+.001,side,"outer"))
        if case=="ambiguous":
            queue.append((first+.1,side,"outer"))
        if case!="missed":
            queue.append((second,side,"inner" if speed>0 else "outer"))
        if config.exit_sensor and speed>0 and case not in ("missing-exit","missed") and not (case=="stopped" and side=="A"):
            exit_time=(start+12.5)/speed
            if case=="change-speed" and side=="A":
                exit_time+=2
            queue.append((exit_time,side,"exit"))
    queue.sort()
    frames=[]
    raw=[]
    for tick in range(1+int(max(13,(config.inner_m+config.spacing_m)/8+9)*10)):
        t=tick/10
        while queue and queue[0][0]<=t+1e-10:
            when,side,beam=queue.pop(0)
            pairs[side].trigger(beam,max(0,when))
        observations=[]
        for side,source,num,start,speed in tracks:
            if source=="ir":
                if num==1:
                    observations.extend(pairs[side].read(t))
                continue
            d=start-speed*t
            velocity=speed
            if case=="stopped" and side=="A" and d<=-1:
                d,velocity=-1.,0.
            if case=="change-speed" and t>2 and side=="A":
                velocity=speed/2
                d=start-2*speed-(t-2)*velocity
            for device in (["camera","radar"] if mode=="camera+backup" else [source]):
                if case=="signal-loss" and side=="A" and 2<=t<4:
                    continue
                params=dict(observation_id=f"{device}-{side}{num}-{tick}",vehicle_id=f"{side}{num}",
                    device_id=device+"-"+side,location_id=ZONE,approach=side,timestamp=t,
                    speed_kmh=abs(velocity)*3.6,distance_m=d,length_m=4.5,length_estimated=True,
                    direction="toward" if velocity>0 else "away" if velocity<0 else "stationary",
                    reliable=True)
                if case=="offline" or (case=="camera-failure" and device=="camera"):
                    params.update(speed_kmh=None,distance_m=None,direction="unknown",reliable=False,
                                  issue="Disconnected",basis="unavailable")
                    obs=(Camera() if device=="camera" else Radar()).read(simulated=True,**params)
                elif device=="radar":
                    obs=Radar().generate(tick*100+ord(side)+num*7,config.noise,**params)
                else:
                    obs=Camera().read(simulated=True,**params)
                observations.append(obs)
        raw.extend(o.at(t).model_dump()|{"as_of":t} for o in observations)
        frame=controller.step(Snapshot(timestamp=t,observations=observations))
        frames.append(frame)
    events=sorted([e for pair in pairs.values() for e in pair.events],key=lambda e:e["time"])
    return dict(frames=frames,events=events,incidents=controller.incidents,raw=raw)
