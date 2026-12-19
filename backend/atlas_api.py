import csv,io,json,uuid,time
from typing import Literal
from fastapi import APIRouter,HTTPException
from fastapi.responses import Response
from pydantic import Field
from . import georisk as geo,planner,sentinel,drive,roads,emergency
from .atlas_store import records,put
from .sensors import ID
from .simulation import Schema

router=APIRouter(prefix="/api")
def region(key):
    result=records("region",key)
    if result is None:
        raise HTTPException(404,"Analyze this region first")
    return result

def find(data,key):
    h=next((h for h in data["hazards"] if h["id"]==key),None)
    if not h:
        raise HTTPException(404,"Candidate unavailable")
    return h

@router.get("/georisk/regions")
def regions():
    return [dict(id=d["id"],name=d["name"],radius=d["radius"],source=d["source"]) for d in records("region")]

@router.post("/georisk/analyze")
def analyze(req:geo.Region):
    return geo.analyze(req)

@router.get("/georisk/hazards")
def hazards(region_id:ID):
    return region(region_id)["hazards"]

@router.get("/georisk/hazards/{key}")
def detail(region_id:ID,key:ID):
    return find(region(region_id),key)

@router.get("/georisk/data/{key}")
def cached(key:ID):
    return region(key)

class Registration(Schema):
    region: ID
    candidate: ID|None=None
    name: str=Field(min_length=1,max_length=120)
    lat: geo.Lat
    lon: geo.Lon
    survey: geo.Survey=geo.Survey()

@router.post("/georisk/register")
def register_site(req:Registration):
    data=region(req.region)
    point=[req.lon,req.lat]
    if req.candidate:
        h=find(data,req.candidate)
        if geo.distance(point,h["point"])>1:
            raise HTTPException(422,"Location differs from selected candidate")
        h.update(survey=req.survey.model_dump(),verified=req.survey.verified)
        geo.score(h,data["weights"])
        data["hazards"].sort(key=lambda r:-r["score"])
        put("region",data["id"],data)
    key=req.region+"-"+(req.candidate or uuid.uuid4().hex)
    return put("road_site",key,dict(id=key,point=point,**req.model_dump()))

@router.get("/georisk/sites")
def sites():
    return records("road_site")

def csv_text(rows):
    buf=io.StringIO()
    if rows:
        w=csv.DictWriter(buf,fieldnames=list(rows[0]))
        w.writeheader()
        for row in rows:
            w.writerow({k:("'"+v if isinstance(v,str) and v.lstrip().startswith(("=","+","-","@")) else v) for k,v in row.items()})
    return buf.getvalue()

def features(data):
    lines=[dict(type="Feature",geometry=dict(type="LineString",coordinates=s["coords"]),
                properties={k:v for k,v in s.items() if k!="coords"}) for s in data["segments"]]
    points=[dict(type="Feature",geometry=dict(type="Point",coordinates=h["point"]),properties=h)
            for h in data["hazards"]]
    return dict(type="FeatureCollection",features=lines+points,attribution=data["credit"])

@router.get("/georisk/export")
def export(region_id:ID,format:Literal["geojson","csv"]="geojson"):
    data=region(region_id)
    body=csv_text(data["hazards"]) if format=="csv" else json.dumps(features(data))
    return Response(body,media_type="text/csv" if format=="csv" else "application/geo+json",
        headers={"Content-Disposition":f'attachment; filename="screening.{format}"'})

@router.post("/planner/recommend")
def recommend(req:planner.Plan):
    data=region(req.region)
    if set(req.ids)-{h["id"] for h in data["hazards"]}:
        raise HTTPException(422,"Unknown candidate")
    result=planner.optimize(data["hazards"],req)
    return put("recommendation",req.region,result["rows"])

def report(plan):
    return "\n".join(["CurveGuard | Illustrative deployment plan",plan["objective"],
        "Source: "+plan["credit"],"Field verification and professional design required.",
        f"Period {plan['settings']['years']} years | Budget INR {plan['settings']['budget']}",
        f"Installation {plan['install']} | Protection {plan['protection']} | Maintenance {plan['maintenance']}",
        f"Total {plan['spent']} | Remaining {plan['remaining']} | Deferred {plan['deferred']}",
        csv_text(plan["rows"])])

@router.post("/planner/optimize")
def optimize(req:planner.Plan):
    data=region(req.region)
    if set(req.ids)-{h["id"] for h in data["hazards"]}:
        raise HTTPException(422,"Unknown candidate")
    plan=planner.optimize(data["hazards"],req)
    plan.update(id=uuid.uuid4().hex,created=time.time(),credit=data["credit"])
    return put("plan",plan["id"],plan)

@router.get("/planner/plans")
def plans():
    return records("plan")

@router.get("/planner/plans/{key}")
def download(key:ID):
    data=records("plan",key)
    if not data:
        raise HTTPException(404,"Plan not found")
    return Response(report(data),media_type="text/plain",headers={"Content-Disposition":'attachment; filename="deployment.txt"'})

@router.post("/infrastructure/register")
def register(req:sentinel.Device):
    return sentinel.register(req)

@router.post("/infrastructure/heartbeat")
def heartbeat(req:sentinel.Beat):
    return sentinel.heartbeat(req)

@router.post("/infrastructure/simulate")
def simulate(req:sentinel.Exercise):
    return sentinel.exercise(req.scenario)

@router.get("/infrastructure/devices")
def devices():
    return sentinel.devices()

@router.get("/infrastructure/events")
def events():
    return records("device_event")

@router.get("/infrastructure/status")
def status():
    ds=devices()
    return dict(devices=ds,scenarios=sentinel.SCENARIOS,last=records("exercise","latest"),
                events=events()[:100],maintenance=records("maintenance"))

@router.post("/drive/nearby-hazards")
def nearby(req:drive.Trip):
    return drive.nearby(req,sites())

@router.get("/drive/route")
def demo_route():
    return drive.route(geo.analyze(geo.Region()))

@router.get("/georisk/test-results")
def results():
    path=emergency.OUT/"release/georisk/test_summary.json"
    if not path.is_file():
        raise HTTPException(404,"Run backend.atlas_report")
    return json.loads(path.read_text())
