import csv, os, shutil, subprocess, sys, traceback, uuid
from collections import defaultdict, deque
from concurrent.futures import ThreadPoolExecutor
from functools import lru_cache
from pathlib import Path
import cv2
import imageio_ffmpeg
import numpy as np
from fastapi import HTTPException
from pydantic import Field
from .simulation import Schema

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT/"outputs"
import tempfile
TEMP = Path(tempfile.gettempdir())/"curveguard-demo"
TEMP.mkdir(exist_ok=True)
CAMERAS = ["camera01","camera02"]
def raw(cam):
    return Path("data/raw/RoundaboutHD")/("imagesc0"+cam[-2:])
sources = {c:ROOT/raw(c)/"video.mp4" for c in CAMERAS}
sources["egm"]=TEMP/"egm.mp4"
jobs = {}
pool = ThreadPoolExecutor(1)
columns = "camera_id frame_id timestamp_seconds track_id class_id class_name confidence x1 y1 x2 y2 ground_x_px ground_y_px".split()

def rows(path, keys="", limit=None):
    from itertools import islice
    with path.open(encoding="utf-8-sig") as f:
        return [{k:r[k] for k in keys.split()} if keys else r
                for r in islice(csv.DictReader(f),limit)]

def samples(base,c):
    return {
        "Tracks": rows(base/f"tracking/{c}_optimized_tracks.csv","frame_id track_id class_name confidence",8),
        "Speed": rows(base/f"speed/{c}_vehicle_speed_summary.csv","track_id class_name mean_speed_kmh median_speed_kmh"),
        "Road ROI · ground coordinates": rows(base/f"calibration/{c}_world_tracks.csv",
            "frame_id track_id world_x_m world_y_m distance_from_camera_m projection_valid",8),
        "Motion reliability": rows(base/f"motion/{c}_reliability_summary.csv"),
        "Prediction selection": rows(base/f"prediction/{c}_hybrid_prediction_summary.csv"),
        "Trajectory": rows(base/f"prediction/{c}_hybrid_predictions.csv",
            "source_frame track_id selected_model horizon_seconds predicted_x_m predicted_y_m",12)
    }

class Request(Schema):
    source: str = Field(pattern="^(camera0[12]|[a-f0-9]{32})$")
    seconds: int = Field(default=10,ge=1,le=300)

class Status(Schema):
    id: str
    state: str = "queued"
    stage: str = "Waiting for worker"
    progress: int = 0
    frames: int = 0
    observations: int = 0
    device: str = ""
    history: list[str] = []
    error: str = ""
    results: dict = {}

@lru_cache(maxsize=1)
def model():
    from ultralytics import YOLO
    return YOLO(str(ROOT/"models/roundabout_yolo26n_v1.pt"))

def stage(job, label, progress):
    if job.state=="cancelled":
        raise InterruptedError
    job.stage,job.progress=label,progress
    job.history.append(label)

def encode(source,target):
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-i",str(source),
        "-an","-c:v","libx264","-threads","4","-preset","veryfast","-pix_fmt","yuv420p",
        "-movflags","+faststart",str(target)],check=True,timeout=600)

def pipeline(folder,cam,job):
    shutil.copytree(ROOT/"configs",folder/"configs")
    calibration = raw(cam)/"geo-mapping"/f"cam{cam[-2:]}_fitted_cam.json"
    (folder/calibration).parent.mkdir(parents=True)
    shutil.copyfile(ROOT/calibration,folder/calibration)
    second = cam=="camera02"
    scripts = ["filter_camera02_tracks" if second else "filter_optimized_tracks"]
    scripts += [s+("_camera02" if second else "") for s in
        ("pixel_to_world","estimate_speed","assess_motion_reliability","predict_trajectories","predict_ctrv","predict_hybrid")]
    with (folder/"processing.log").open("w") as log:
        for i,script in enumerate(scripts):
            stage(job,script,65+4*i)
            subprocess.run([sys.executable,str(ROOT/"src"/(script+".py"))],cwd=folder,
                stdout=log,stderr=subprocess.STDOUT,check=True,timeout=240,
                env=dict(os.environ,MPLBACKEND="Agg",PYTHONUTF8="1"))
    return samples(folder/"outputs",cam)

def process(req,job):
    import torch
    from road_hazard_engine import detect_visibility
    folder=TEMP/job.id
    folder.mkdir()
    calibrated=req.source in CAMERAS
    cam=req.source if calibrated else "upload"
    trackdir=folder/"outputs/tracking"
    trackdir.mkdir(parents=True)
    path=trackdir/f"{cam}_optimized_tracks.csv"
    stage(job,"Loading YOLO26n",1)
    detector=model()
    for tracker in getattr(detector.predictor,"trackers",[]):
        tracker.reset()
    gpu=torch.cuda.is_available()
    job.device="CUDA" if gpu else "CPU"
    cap=cv2.VideoCapture(str(sources[req.source]))
    writer=None
    trails=defaultdict(lambda:deque(maxlen=30))
    try:
        fps=cap.get(5)
        w,h=int(cap.get(3)),int(cap.get(4))
        if not cap.isOpened() or not 1<=fps<=120 or min(w,h)<16 or not .25<=w/h<=5:
            raise ValueError("Unsupported video dimensions or frame rate")
        if calibrated and ((w,h)!=(3840,2160) or abs(fps-15)>.01):
            raise ValueError("Sample does not match calibration")
        n=min(int(cap.get(7)),round(fps*req.seconds))
        size=(1280,2*round(640*h/w))
        writer=cv2.VideoWriter(str(folder/"tracks.mp4"),cv2.VideoWriter_fourcc(*"mp4v"),fps,size)
        if not writer.isOpened():
            raise ValueError("Video encoder unavailable")
        stage(job,"YOLO detection + ByteTrack",3)
        with path.open("w",newline="") as f:
            out=csv.writer(f)
            out.writerow(columns)
            for i in range(n):
                if job.state=="cancelled":
                    raise InterruptedError
                ok,image=cap.read()
                if not ok:
                    break
                if i==0:
                    visibility=detect_visibility(image)[0]
                boxes=detector.track(image,persist=True,tracker=str(ROOT/"configs/bytetrack_custom.yaml"),
                    device=0 if gpu else "cpu",quantize=16 if gpu else None,imgsz=960,conf=.1,classes=[2,3,5,7],verbose=False)[0].boxes.cpu()
                frame=cv2.resize(image,size)
                scale=1280/w
                for box in boxes:
                    x,y,r,b=box.xyxy[0].tolist()
                    label=detector.names[int(box.cls.item())]
                    score=box.conf.item()
                    tid=int(box.id.item()) if box.id is not None else None
                    if tid is not None:
                        out.writerow([cam,i,i/fps,tid,int(box.cls.item()),label,score,x,y,r,b,(x+r)/2,b])
                        trails[tid].append((int((x+r)*scale/2),int(b*scale)))
                        cv2.polylines(frame,[np.array(trails[tid],np.int32)],False,(255,200,30),2)
                        job.observations+=1
                    x,y,r,b=[int(k*scale) for k in (x,y,r,b)]
                    cv2.rectangle(frame,(x,y),(r,b),(0,190,255),2)
                    text=f"#{tid or '-'} {label} {score:.2f}"
                    cv2.rectangle(frame,(x,max(0,y-20)),(x+len(text)*10,y),(0,190,255),-1)
                    cv2.putText(frame,text,(x,max(14,y-4)),0,.49,(0,0,0),1,cv2.LINE_AA)
                writer.write(frame)
                job.frames=i+1
                job.progress=3+int(60*(i+1)/n)
    finally:
        cap.release()
        if writer is not None:
            writer.release()
    if not job.frames:
        raise ValueError("No decodable frames")
    result={"visibility":visibility,"tracks":len(trails),
        "warnings":"Unavailable · no mapped conflict zone or hazard distances",
        "measurements":"Unavailable · uncalibrated upload","tables":{"Tracks":rows(path,"frame_id track_id class_name confidence",12)}}
    if calibrated:
        try:
            result["tables"]=pipeline(folder,cam,job)
            result["measurements"]="Road ROI · calibrated estimates"
        except (subprocess.CalledProcessError,FileNotFoundError) as exc:
            result["measurements"]=f"Stopped at {job.stage} · check calibration, track duration and processing.log"
            speeds=folder/f"outputs/speed/{cam}_vehicle_speed_summary.csv"
            if speeds.exists():
                result["tables"]["Speed"]=rows(speeds)
            traceback.print_exc()
    stage(job,"Encoding browser video",95)
    encode(folder/"tracks.mp4",folder/"result.mp4")
    job.results=result

def run(req,job):
    try:
        stage(job,"Starting",0)
        job.state="running"
        process(req,job)
        stage(job,"Complete",100)
        job.state="complete"
    except InterruptedError:
        job.state="cancelled"
    except Exception as exc:
        traceback.print_exc()
        job.error=str(exc)
        job.state="failed"

def start(req:Request)->Status:
    if req.source not in sources or not sources[req.source].is_file():
        raise HTTPException(404,"Source unavailable")
    job=Status(id=uuid.uuid4().hex)
    jobs[job.id]=job
    pool.submit(run,req,job)
    return job
