import uuid
from functools import lru_cache
from pathlib import Path
import cv2
from fastapi import FastAPI, HTTPException, UploadFile
from fastapi.responses import FileResponse
from . import video as v
from .hybrid_api import router as hybrid_router
from .emergency_api import router as emergency_router
from .atlas_api import router as atlas_router
from .simulation import Scene, scenarios, assess, simulate
from .video import OUT, TEMP, CAMERAS, rows

app=FastAPI(title="CurveGuard AI")
from .control import router as control_router
app.include_router(control_router)
app.include_router(hybrid_router)
app.include_router(emergency_router)
app.include_router(atlas_router)

@app.get("/api/health")
def health()->dict[str,str]:
    return {"status":"ok","service":"CurveGuard"}

@app.get("/api/scenarios")
def presets()->list[Scene]:
    return scenarios

@app.post("/api/assess-risk")
def risk(scene:Scene)->dict:
    return assess(scene)

@app.post("/api/simulate")
def simulation(scene:Scene,sensor:bool=False)->list[dict]:
    return simulate(scene,sensor)

@app.get("/api/simulation-summary")
def summary()->list[dict]:
    return rows(OUT/"simulation/simulation_summary.csv")

@app.get("/api/test-results")
def tests()->dict:
    return {"Collision risk":rows(OUT/"risk/collision_scenario_results.csv","scenario risk_level expected_risk test_passed"),
            "Road hazards":rows(OUT/"hazard/hazard_test_results.csv","scenario mode expected_mode test_passed"),
            "Simulation · original runs":summary()}

@app.get("/api/model-metrics")
def metrics()->dict:
    data={"Detection · percentages and latency":rows(OUT/"evaluation/model_comparison.csv")}
    for c in CAMERAS:
        name="Camera "+c[-2:]
        prefix="" if c=="camera01" else c+"_"
        data[name+" · tracking ratios"]=[{"run":r[""],**{k:r[k] for k in ("idf1","recall","precision","mota","num_switches")}}
            for r in rows(OUT/f"tracking_evaluation/{prefix}optimized_tracking_comparison.csv")]
        data[name+" · speed agreement"]=rows(OUT/f"speed_validation/{c}_speed_accuracy_metrics.csv",
            "valid_speed_pairs mae_kmh rmse_kmh within_5_kmh_percent")
        data[name+" · trajectory error (m)"]=rows(OUT/f"hybrid_evaluation/{c}_hybrid_comparison.csv",
            "horizon_seconds CV CTRV Hybrid best_model")
    return data

@app.get("/api/cameras")
def cameras()->dict:
    return {c:v.samples(OUT,c) for c in CAMERAS}

@app.get("/api/videos")
def videos()->list[str]:
    return [c for c in CAMERAS if v.sources[c].is_file()]

@app.post("/api/videos/upload")
def upload(file:UploadFile)->dict[str,str]:
    ext=Path(file.filename or "").suffix.lower()
    if ext not in (".mp4",".mov",".avi",".webm"):
        raise HTTPException(415,"Use MP4, MOV, AVI or WebM")
    key=uuid.uuid4().hex
    path=TEMP/(key+ext)
    try:
        with path.open("xb") as f:
            while chunk:=file.file.read(1024*1024):
                if f.tell()+len(chunk)>250*1024**2:
                    raise HTTPException(413,"Maximum upload is 250 MiB")
                if not f.tell() and not (chunk[4:8]==b"ftyp" or chunk.startswith((b"RIFF",bytes.fromhex("1a45dfa3")))):
                    raise HTTPException(422,"Invalid video header")
                f.write(chunk)
        cap=cv2.VideoCapture(str(path))
        try:
            if not cap.isOpened() or not 0<cap.get(3)*cap.get(4)<=16777216 or not cap.read()[0]:
                raise HTTPException(422,"Cannot decode video")
        finally:
            cap.release()
        v.sources[key]=path
        return {"source":key}
    except Exception:
        path.unlink(missing_ok=True)
        raise

app.post("/api/analysis/start")(v.start)

@app.get("/api/analysis/{job_id}/status")
def status(job_id:str)->v.Status:
    if job_id not in v.jobs:
        raise HTTPException(404,"Unknown job")
    return v.jobs[job_id]

@app.get("/api/analysis/{job_id}/results")
def results(job_id:str)->dict:
    job=status(job_id)
    if job.state!="complete":
        raise HTTPException(409,"Results not ready")
    return job.results

@app.post("/api/analysis/{job_id}/cancel")
def cancel(job_id:str)->v.Status:
    job=status(job_id)
    if job.state in ("queued","running"):
        job.state="cancelled"
    return job

@app.get("/api/media/{key}")
def media(key:str):
    if key in CAMERAS:
        path=TEMP/(key+".mp4")
        if not path.exists():
            temp=TEMP/(uuid.uuid4().hex+".mp4")
            v.encode(OUT/f"tracking/{key}_optimized.mp4",temp)
            if not path.exists():
                temp.replace(path)
    else:
        results(key)
        path=TEMP/key/"result.mp4"
    return FileResponse(path,media_type="video/mp4")
