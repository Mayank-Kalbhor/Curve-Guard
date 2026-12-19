import math,json,hashlib,re
from collections import defaultdict
from typing import Literal,Annotated
from pydantic import Field,model_validator
from fastapi import HTTPException
from .simulation import Schema
from . import roads
from .atlas_store import put,records

Lat=Annotated[float,Field(ge=-85,le=85)]
Lon=Annotated[float,Field(ge=-180,le=180)]
WEIGHTS=dict(curve=34,road=9,consecutive=9,junction=8,dead_end=6,speed=7,visibility=8,
             gradient=4,crashes=6,traffic=5,pedestrians=4)

class Survey(Schema):
    visibility: Literal["restricted","clear"]|None=None
    gradient: float|None=Field(None,ge=-60,le=60)
    crashes: int|None=Field(None,ge=0)
    traffic: int|None=Field(None,ge=0)
    pedestrians: bool|None=None
    verified: bool=False

class Region(Schema):
    mode: Literal["offline","search","coordinates","import"]="offline"
    name: str=Field("Jabalpur",min_length=1,max_length=120)
    lat: Lat|None=None
    lon: Lon|None=None
    radius: int=Field(1200,ge=100,le=3000)
    geojson: dict|None=None
    weights: dict[str,Annotated[float,Field(ge=0,le=100)]]={}

    @model_validator(mode="after")
    def valid(self):
        if self.mode=="coordinates" and None in (self.lon,self.lat):
            raise ValueError("Coordinates required")
        if self.mode=="import" and not self.geojson:
            raise ValueError("GeoJSON required")
        if self.weights.keys()-WEIGHTS.keys() or not sum((WEIGHTS|self.weights).values()):
            raise ValueError("Invalid screening weights")
        return self

def xy(point,origin):
    return ((point[0]-origin[0])*111195*math.cos(math.radians(origin[1])),(point[1]-origin[1])*111195)

def distance(a,b):
    return math.hypot(*xy(a,b))

def heading(a,b):
    x,y=xy(b,a)
    return math.degrees(math.atan2(x,y))%360

def turn(coords,index):
    # Interpolate points at common arc lengths to suppress short-node jitter.
    def arm(step,span):
        j=index
        total=0
        while 0<=j+step<len(coords):
            a,b=coords[j],coords[j+step]
            d=distance(a,b)
            if total+d>=span:
                return [x+(y-x)*(span-total)/d for x,y in zip(a,b)],span
            total+=d
            j+=step
        return coords[j],total
    p=coords[index]
    options=[]
    for span in (18,45):
        a,da=arm(-1,span)
        b,db=arm(1,span)
        if min(da,db)<5:
            continue
        change=(heading(p,b)-heading(a,p)+180)%360-180
        chord=distance(a,b)
        curvature=2*abs(math.sin(math.radians(change)))/chord if chord>.1 else 0
        options.append((abs(change),change,curvature,span))
    return max(options,default=(0,0,0,0))

def score(item,weights):
    tags=item["attributes"]
    survey=item.get("survey",{})
    kind=tags["highway"]
    limit=tags["maxspeed"]
    mph=re.fullmatch(r"(\d+(?:\.\d+)?)\s*(mph|km/h)?",str(limit))
    speed=float(mph[1])*(1.609344 if mph[2]=="mph" else 1) if mph else None
    values=dict(curve=min(1,item["angle"]/135),road=None if not kind else
        (1 if kind in ("primary","motorway","trunk") else .75 if kind in ("secondary","tertiary") else .4),
        consecutive=int("Consecutive curves" in item["types"]),junction=int("Intersection" in item["types"]),
        dead_end=int("Possible dead end" in item["types"]),speed=None if speed is None else min(speed/100,1))
    for k,scale in (("traffic",10000),("crashes",5),("gradient",10),("visibility",1),("pedestrians",1)):
        val=survey.get(k)
        if k=="visibility" and val is not None:
            val=int(val=="restricted")
        values[k]=min(1,abs(val)/scale) if survey.get("verified") and val is not None else None
    total=sum(weights.values())
    points={k:round(weights[k]*v*100/total,2) if v is not None else None for k,v in values.items()}
    item.update(points=points,score=min(100,round(sum(v or 0 for v in points.values()),2)),
                completeness=round(100*sum(v is not None for v in values.values())/len(values)))
    return item

def imported(data):
    try:
        if data["type"]!="FeatureCollection" or not isinstance(data["features"],list):
            raise ValueError
        out=[]
        count=0
        for index,feature in enumerate(data["features"]):
            line=feature["geometry"]
            if line["type"]!="LineString" or len(line["coordinates"])<2:
                raise ValueError
            geometry=[]
            for x,y,*_ in line["coordinates"]:
                if type(x) not in (int,float) or type(y) not in (int,float) or not (-180<=x<=180 and -85<=y<=85):
                    raise ValueError
                geometry.append(dict(lon=x,lat=y))
            count+=len(geometry)
            if count>30000 or not isinstance(feature.get("properties") or {},dict):
                raise ValueError
            out.append(dict(id=index,geometry=geometry,tags=feature.get("properties") or {}))
        return out
    except (KeyError,ValueError,TypeError):
        raise HTTPException(422,"Use a local WGS84 FeatureCollection of LineStrings, up to 30,000 vertices")

def screen(data,weights):
    links=defaultdict(set)
    ways=[]
    for way in data["elements"]:
        tags=way.get("tags",{})
        if tags.get("highway") in ("steps","footway","cycleway","path","construction","proposed","bridleway","pedestrian","corridor","platform"):
            continue
        pts=[]
        ids=[]
        for i,node in enumerate(way["geometry"]):
            p=[node["lon"],node["lat"]]
            if pts and distance(p,pts[-1])<.05:
                continue
            node_id=way["nodes"][i] if "nodes" in way else tuple(p)
            if ids:
                links[node_id].add(ids[-1])
                links[ids[-1]].add(node_id)
            pts.append(p)
            ids.append(node_id)
        if len(pts)>1:
            ways.append((way["id"],pts,ids,tags))
    segments=[]
    hazards=[]
    used=set()
    center=data["center"]
    for wid,pts,ids,tags in ways:
        attributes={k:str(tags[k])[:160] if k in tags else None for k in ("name","highway","lanes","width","maxspeed","incline")}
        length=[0.]
        for a,b in zip(pts,pts[1:]):
            length.append(length[-1]+distance(a,b))
        inside=[i for i,p in enumerate(pts) if center is None or distance(p,center)<=data["radius"]]
        if not inside:
            continue
        segment=str(wid)
        segments.append(dict(id=segment,coords=pts[max(0,inside[0]-1):inside[-1]+2],attributes=attributes,
                             length_m=round(length[-1],1)))
        bends=[]
        for i in inside:
            types=[]
            degree=len(links[ids[i]])
            if degree>=3 and ids[i] not in used:
                types.append("Intersection")
                used.add(ids[i])
            if degree==1 and i in (0,len(pts)-1) and tags.get("noexit")!="no":
                types.append("Possible dead end")
            angle,change,k,span=turn(pts,i) if 0<i<len(pts)-1 else (0,0,0,0)
            if tags.get("junction") in ("roundabout","circular") or ids[0]==ids[-1]:
                angle=change=k=span=0
            if angle>=35 and degree==2:
                types.append("Hairpin" if angle>=125 else "Sharp curve")
                if angle>=55:
                    types.append("Potential blind corner")
            if not types:
                continue
            row=dict(id=segment+"-"+str(i),segment=segment,point=pts[i],types=types,
                     attributes=attributes,length_m=round(length[-1],1),angle=round(angle,1),
                     heading_change=round(change,1),curvature=round(k,6) if span else None,
                     radius_m=round(1/k,1) if k>1e-6 else None,degree=degree,survey=Survey().model_dump(),
                     station=round(length[i],2),verified=False)
            if degree==2:
                if bends and row["station"]-bends[-1]["station"]<30:
                    if bends[-1]["angle"]<row["angle"]:
                        bends[-1]=row
                else:
                    bends.append(row)
            else:
                hazards.append(row)
        for prev,nxt in zip(bends,bends[1:]):
            if nxt["station"]-prev["station"]<=150:
                for b in (prev,nxt):
                    if "Consecutive curves" not in b["types"]:
                        b["types"].append("Consecutive curves")
        hazards.extend(bends)
    if not segments:
        raise HTTPException(404,"No road vertices within this region")
    for row in hazards:
        row["terminal_points"]=[]
        score(row,weights)
    return segments,sorted(hazards,key=lambda r:-r["score"])

def analyze(req):
    name=req.name
    if req.mode=="offline":
        if not roads.CACHE.exists():
            raise HTTPException(503,"Offline extract missing")
        data=json.loads(roads.CACHE.read_text(encoding="utf8"))
        name="Jabalpur"
        data["source"]="offline OSM"
    elif req.mode=="import":
        data=dict(center=None,radius=None,source="user GeoJSON",credit="User import",elements=imported(req.geojson))
    else:
        center=roads.search(name) if req.mode=="search" else [req.lon,req.lat]
        if req.mode=="coordinates":
            name=f"{req.lat}, {req.lon}"
        data=roads.retrieve(center,req.radius)
    w=WEIGHTS|req.weights
    segments,hazards=screen(data,w)
    # A connected junction is inventory, not evidence of a hazard.
    junctions=[dict(id=h["id"],point=h["point"],degree=h["degree"]) for h in hazards
               if h["types"]==["Intersection"]]
    data["junctions"]=junctions
    hazards=[h for h in hazards if h["types"]!=["Intersection"]]
    # One planning site for a bend immediately before a terminal node on the same way.
    bends=defaultdict(list)
    for h in hazards:
        if h["degree"]==2:
            bends[h["segment"]].append(h)
    retained=[]
    for h in hazards:
        if h["degree"]==1:
            adjacent=next((b for b in bends[h["segment"]] if abs(b["station"]-h["station"])<12),None)
            if adjacent:
                if "Possible dead end" not in adjacent["types"]:
                    adjacent["types"].append("Possible dead end")
                adjacent.setdefault("terminal_points",[]).append(h["point"])
                score(adjacent,w)
                continue
        retained.append(h)
    hazards=sorted(retained,key=lambda h:-h["score"])
    data.pop("elements")
    key=hashlib.sha256(json.dumps([name,data["source"],segments,w,hazards,junctions]).encode()).hexdigest()[:16]
    existing=records("region",key)
    if existing:
        hazards=existing["hazards"]
    return put("region",key,dict(**data,id=key,name=name,segments=segments,hazards=hazards,weights=w))
