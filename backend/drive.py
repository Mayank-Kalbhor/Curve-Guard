from pydantic import Field
from .georisk import Lat,Lon,distance,heading
from .simulation import Schema
from .sensors import ID

class Fix(Schema):
    lat: Lat
    lon: Lon
    time: float=Field(ge=0)
    accuracy: float=Field(ge=0)

class Trip(Schema):
    current: Fix
    previous: Fix|None=None
    threshold: float=Field(150,ge=10,le=1000)
    cooldown: float=Field(60,ge=10,le=3600)
    notified: dict[ID,float]={}
    permitted: bool=False
    simulated: bool=True

def nearby(trip,sites):
    if not trip.simulated and not trip.permitted:
        return dict(status="Permission denied",hazards=[],heading=None)
    now,prev=trip.current,trip.previous
    p=[now.lon,now.lat]
    angle=None
    if prev:
        old=[prev.lon,prev.lat]
        dt=now.time-prev.time
        movement=distance(old,p)
        if 0<dt<=15 and max(3,prev.accuracy+now.accuracy)<movement<dt*70 and max(now.accuracy,prev.accuracy)<=30:
            angle=heading(old,p)
    result=[]
    for h in sites:
        d=distance(p,h["point"])
        if d>trip.threshold:
            continue
        toward=angle is not None and d>now.accuracy and distance(old,h["point"])-d>max(2,now.accuracy) and abs((heading(p,h["point"])-angle+180)%360-180)<55
        alert=toward and now.time-trip.notified.get(h["id"],-1e12)>=trip.cooldown
        result.append(dict(id=h["id"],name=h["name"],distance=round(d,1),approaching=toward,alert=alert))
    return dict(status="Direction uncertain" if angle is None else "Tracking",heading=angle,
                hazards=sorted(result,key=lambda r:r["distance"]))

def route(region):
    for h in region["hazards"]:
        if "Sharp curve" not in h["types"] and "Hairpin" not in h["types"]:
            continue
        pts=next(s["coords"] for s in region["segments"] if s["id"]==h["segment"])
        i=pts.index(h["point"])
        if i<1 or distance(pts[0],pts[i])<100:
            continue
        path=[pts[0]]
        for a,b in zip(pts,pts[1:i+1]):
            n=max(1,round(distance(a,b)/8))
            path.extend([[x+(y-x)*j/n for x,y in zip(a,b)] for j in range(1,n+1)])
        return dict(points=path[-35:],site=dict(id="route-demo",name="Mapped curve · unverified",point=h["point"]))
    return None
