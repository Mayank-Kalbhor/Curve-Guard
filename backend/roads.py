"""OSM user-triggered retrieval, cached without fetching map tiles."""
import json,os,requests,time,threading,hashlib,math
from pathlib import Path
from fastapi import HTTPException
from .atlas_store import records,put

CACHE=Path(__file__).resolve().parents[1]/"configs/georisk/jabalpur.json"
CENTER=[79.9324505,23.1701522]
CREDIT="© OpenStreetMap contributors · ODbL 1.0 · https://www.openstreetmap.org/copyright"
PROVIDERS={"place":"https://nominatim.openstreetmap.org/search",
           "roads":"https://overpass-api.de/api/interpreter"}
lock=threading.Lock()
last=0

def fetch(kind,params):
    global last
    key=hashlib.sha256(json.dumps([kind,params],sort_keys=True).encode()).hexdigest()
    with lock:
        stored=records("osm",key)
        if stored and time.time()-stored["time"]<7*86400:
            return stored["data"],"cached"
        try:
            if os.getenv("CURVE_OSM_OFFLINE")=="1":
                raise ValueError("Offline")
            time.sleep(max(0,2-(time.monotonic()-last)))
            last=time.monotonic()
            with requests.get(PROVIDERS[kind],params=params,timeout=(6,35),allow_redirects=False,
                 stream=True,headers={"User-Agent":"CurveGuardGeoRisk/1.0 (https://github.com/Mayank-Kalbhor/Curve-Guard)"}) as r:
                if r.status_code!=200:
                    raise ValueError(str(r.status_code))
                body=bytearray()
                for block in r.iter_content(65536):
                    body.extend(block)
                    if len(body)>8_000_000:
                        raise ValueError("Response too large")
                data=json.loads(body)
                if kind=="roads" and ("remark" in data or "elements" not in data):
                    raise ValueError("Partial response")
            put("osm",key,dict(time=time.time(),data=data))
            return data,"online"
        except (requests.RequestException,ValueError) as exc:
            if stored:
                return stored["data"],"stale cache"
            raise HTTPException(503,f"{kind} provider unavailable. Choose an offline region or import GeoJSON.") from exc

def search(name):
    if name.casefold().strip() in ("jabalpur","jabalpur, madhya pradesh, india"):
        return CENTER
    if os.getenv("CURVE_GEOCODER","nominatim")!="nominatim":
        raise HTTPException(503,"Geocoder disabled. Use coordinates or a cached region.")
    result,_=fetch("place",dict(q=name.strip(),format="jsonv2",limit=1))
    if not result:
        raise HTTPException(404,"No matching place")
    return [float(result[0]["lon"]),float(result[0]["lat"])]

def retrieve(center,radius):
    lon,lat=center
    dy=(radius+100)/110500
    dx=dy/math.cos(math.radians(lat))
    query=f'[out:json][timeout:25];way["highway"]({lat-dy:.6f},{lon-dx:.6f},{lat+dy:.6f},{lon+dx:.6f});out geom;'
    data,source=fetch("roads",dict(data=query))
    if not data["elements"]:
        raise HTTPException(404,"No mapped roads in this area")
    return dict(center=center,radius=radius,source=source,credit=CREDIT,
                as_of=data.get("osm3s",{}).get("timestamp_osm_base"),elements=data["elements"])

if __name__=="__main__":
    demo=retrieve(CENTER,1200)
    print(demo["as_of"],demo["source"],len(demo["elements"]))
    CACHE.parent.mkdir(parents=True,exist_ok=True)
    CACHE.write_text(json.dumps(demo,ensure_ascii=False,separators=(",",":")),encoding="utf8")
