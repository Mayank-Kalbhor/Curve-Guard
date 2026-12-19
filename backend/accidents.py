"""RT-DETR, independent motion review, optional ONNX and synthetic replay."""
import hashlib, os, uuid, time, math
from collections import deque
from threading import RLock
from functools import lru_cache
from typing import Literal
import cv2
import numpy as np
from fastapi import HTTPException
from . import cctv, voice
from pydantic import Field, model_validator
from . import emergency as ledger, video
from .simulation import Schema
from . import road_detector, incident_motion
from .hybrid_demo import simulate,Run

MODEL=video.ROOT/"models/accident/approved.onnx"
def weights_path():
    base=MODEL.parent
    if (base/"v2/model.safetensors").exists() and os.getenv("CURVE_DETECTOR")!="r18":
        return base/"v2/model.safetensors"
    return base/"model.safetensors"
FILES=("annotated.jpg","surrounding.mp4")
jobs={}
lock=RLock()

class Analysis(Schema):
    source: str=Field(pattern=r"^(synthetic|sensor|egm|camera0[12]|[a-f0-9]{32})$")
    method: Literal["auto","motion","detector"]="detector"
    threshold: float=Field(.5,ge=.01,le=1)
    duration: float=Field(.5,ge=.1,le=30)
    hits: int=Field(3,ge=2,le=100)
    stride: int=Field(1,ge=1,le=60)
    limit_seconds: float|None=Field(None,gt=0,le=300)
    pre: int=Field(3,ge=0,le=30)
    post: int=Field(3,ge=0,le=30)
    auto_demo: bool=False
    voice_revision: str|None=Field(None,pattern=r"^[a-f0-9]{32}$",exclude=True)

    @model_validator(mode="after")
    def validate_demo(self):
        if self.voice_revision and not self.auto_demo:
            raise ValueError("Test calls require automated CCTV analysis")
        if self.auto_demo and (self.source in ("synthetic","sensor") or self.method!="detector"
                or self.limit_seconds is None or self.limit_seconds>30 or self.stride!=1
                or self.threshold!=.5 or self.duration!=.5 or self.hits!=3):
            raise ValueError("Use recorded CCTV, default detection settings and up to 30 seconds")
        return self

def model_status(load=True):
    weights=weights_path()
    if weights.exists():
        try:
            if not load:
                v2=weights.parent.name=="v2"
                digest=road_detector.V2_SHA if v2 else road_detector.SHA
                if not (weights.parent/"config.json").is_file() or hashlib.sha256(weights.read_bytes()).hexdigest()!=digest:
                    raise ValueError("Missing configuration or incorrect weights")
                return dict(available=True,sha256=digest,sample=video.sources["egm"].is_file(),
                            message=("RT-DETRv2 R50" if v2 else "RT-DETR R18")+" | Weights verified · loads on analysis")
            with lock:
                net=road_detector.detector(weights)
            v2=weights.parent.name=="v2"
            return dict(available=True,sha256=road_detector.V2_SHA if v2 else road_detector.SHA,device=net.device,sample=video.sources["egm"].is_file(),
                        message=("RT-DETRv2 R50" if v2 else "RT-DETR R18")+" | "+net.device.upper()+" | Recorded video only")
        except Exception as exc:
            return dict(available=False,sha256=None,message="RT-DETR unavailable ("+type(exc).__name__+"). Motion review available.")
    digest=os.getenv("CURVE_APPROVED_ONNX_SHA256","")
    ok=MODEL.is_file() and len(digest)==64 and hashlib.sha256(MODEL.read_bytes()).hexdigest()==digest
    if ok:
        try:
            detect(network(digest),np.zeros((640,640,3),np.uint8),.5)
        except Exception:
            ok=False
    return dict(available=ok,sha256=digest if ok else None,
                message="Approved ONNX configured" if ok else "No approved accident model. Real inference disabled.")

@lru_cache(maxsize=1)
def network(digest):
    if not digest or hashlib.sha256(MODEL.read_bytes()).hexdigest()!=digest:
        raise ValueError("Approval mismatch")
    net=cv2.dnn.readNetFromONNX(str(MODEL))
    gpu=cv2.cuda.getCudaEnabledDeviceCount()>0 and bool(cv2.dnn.getAvailableTargets(cv2.dnn.DNN_BACKEND_CUDA))
    if gpu:
        net.setPreferableBackend(cv2.dnn.DNN_BACKEND_CUDA)
        net.setPreferableTarget(cv2.dnn.DNN_TARGET_CUDA)
    return net

def detect(net,frame,threshold):
    h,w=frame.shape[:2]
    net.setInput(cv2.dnn.blobFromImage(frame,1/255,(640,640),swapRB=True))
    try:
        out=net.forward()
    except cv2.error:
        net.setPreferableBackend(cv2.dnn.DNN_BACKEND_OPENCV)
        net.setPreferableTarget(cv2.dnn.DNN_TARGET_CPU)
        out=net.forward()
    if out.ndim!=3 or out.shape[0:2]!=(1,7):
        raise ValueError("Expected raw YOLOv8 output [1,7,N]")
    boxes,scores=[],[]
    for x,y,bw,bh,car,score,truck in out[0].T:
        if threshold<=score<=1 and score>max(car,truck):
            boxes.append([int((x-bw/2)*w/640),int((y-bh/2)*h/640),int(bw*w/640),int(bh*h/640)])
            scores.append(float(score))
    return [dict(box=boxes[i],score=scores[i]) for i in np.asarray(
        cv2.dnn.NMSBoxes(boxes,scores,threshold,.45)).flatten()]

class Verify:
    def __init__(self,config):
        self.cfg=config
        self.history=deque(maxlen=4000)
        self.last=None
        self.active=False

    def step(self,t,score,support=(),gap=1):
        if self.last is not None and t-self.last>gap:
            self.history.clear()
            self.active=False
        if score is None or score<self.cfg.threshold:
            return "POTENTIAL_COLLISION" if "HIGH" in support else "NORMAL_TRAFFIC"
        if self.last is not None and t<=self.last:
            raise ValueError("Repeated frame time")
        self.last=t
        self.history.append(t)
        if self.active:
            return "CONTINUING"
        minimum=max(2,self.cfg.hits-int(bool(support)))
        if len(self.history)>=minimum and t-self.history[0]>=self.cfg.duration:
            self.active=True
            return "HIGH_CONFIDENCE_CANDIDATE"
        return "SUSPECTED_ACCIDENT"

def motion(rows,risk=None):
    flags=set()
    if risk=="HIGH":
        flags.add("HIGH")
    for r in rows:
        if not r.get("reliable"):
            continue
        if r.get("occupancy")=="inside":
            flags.add("zone occupancy")
        if r.get("stationary_seconds",0)>=3:
            flags.add("prolonged stationary")
        if r.get("calibrated") and (r.get("acceleration_mps2") or 0)<-5:
            flags.add("rapid deceleration")
        if r.get("abnormal_trajectory"):
            flags.add("trajectory change")
    return sorted(flags)

def recorded_motion(source):
    """Index existing calibrated samples for the exact recording only."""
    if source not in video.CAMERAS:
        return {}
    path=video.OUT/f"motion/{source}_motion_tracks.csv"
    if not path.exists():
        return {}
    index={}
    previous={}
    for row in video.rows(path):
        if row["motion_reliability"] not in ("high","medium") or row["speed_valid"]!="True":
            continue
        identity=(row["track_id"],row["segment_id"])
        stamp=float(row["timestamp_seconds"])
        speed=float(row["speed_kmh"])
        heading=float(row["heading_deg"]) if row["heading_reliable"]=="True" and row["heading_deg"] else None
        accel=float(row["acceleration_mps2"]) if row["acceleration_mps2"] else None
        old,angle,stop=previous.get(identity,(-1,None,None))
        if stamp-old>.3:
            angle=stop=None
        stop=(stamp if stop is None else stop) if speed<1 else None
        changed=angle is not None and heading is not None and abs((heading-angle+180)%360-180)>45
        previous[identity]=(stamp,heading,stop)
        if not math.isfinite(speed):
            continue
        index.setdefault(int(row["frame_id"]),[]).append(dict(track_id=identity[0],
            calibrated=True,reliable=True,speed_kmh=speed,
            acceleration_mps2=accel if accel is not None and math.isfinite(accel) else None,
            stationary_seconds=stamp-stop if stop is not None else 0,abnormal_trajectory=changed,
            box=[float(row[k]) for k in ("x1","y1","x2","y2")]))
    return index

def nearby(rows,boxes):
    return [row for row in rows if any(x<=sum(row["box"][::2])/2<=x+w and
        y<=sum(row["box"][1::2])/2<=y+h for x,y,w,h in (b["box"] for b in boxes))]

def folder(key):
    if len(key)!=32 or any(c not in "0123456789abcdef" for c in key):
        raise HTTPException(404,"Unknown evidence")
    base=ledger.EVIDENCE.resolve()
    path=base/key
    if path.resolve()!=path:
        raise HTTPException(404,"Invalid evidence directory")
    return path

def remove(key):
    with lock:
        with ledger.transaction() as db:
            r=ledger.get(db,key)
            for name in FILES:
                path=folder(key)/name
                if path.is_file() and not path.is_symlink():
                    path.unlink()
            r["evidence"]=[]
            ledger.log(r,r["status"],"local-demo","Evidence removed")
            ledger.save(db,r)

def expire():
    cutoff=time.time()-86400*float(os.getenv("CURVE_RETAIN_DAYS","7"))
    for r in ledger.records():
        if any(p.is_file() and p.stat().st_mtime<cutoff for p in
               (folder(r["id"])/n for n in r["evidence"])):
            remove(r["id"])

def capture(key,frame,boxes,source,t,cfg,synthetic=False):
    with lock:
        expire()
        root=folder(key)
        root.mkdir(parents=True,exist_ok=True)
        if ledger.detail(key)["evidence"]:
            return
        image=frame.copy()
        for det in boxes:
            x,y,w,h=det["box"]
            cv2.rectangle(image,(x,y),(x+w,y+h),(0,180,255),3)
            cv2.putText(image,("Motion review" if det["score"] is None else ("Synthetic" if synthetic else "Candidate")+f" {det['score']:.2f}"),
                        (max(x,0),max(25,y-8)),0,.7,(0,180,255),2)
        limit=int(os.getenv("CURVE_EVIDENCE_MB","250"))*1048576
        used=sum(p.stat().st_size for p in ledger.EVIDENCE.glob("*/*") if p.is_file())
        stored=[]
        for name in FILES:
            dest=root/name
            if dest.exists() or dest.is_symlink():
                continue
            if name.endswith("jpg"):
                if not cv2.imwrite(str(dest),image):
                    continue
            else:
                if not source or not source.exists() or cfg.pre+cfg.post==0:
                    continue
                start=max(0,t-cfg.pre)
                args=[video.imageio_ffmpeg.get_ffmpeg_exe(),"-v","error","-nostdin","-ss",str(start),
                      "-i",str(source),"-t",str(t+cfg.post-start),"-an","-c:v","libx264","-threads","2",
                      "-preset","veryfast","-pix_fmt","yuv420p","-movflags","+faststart",str(dest)]
                if video.subprocess.run(args,timeout=120).returncode:
                    dest.unlink(missing_ok=True)
                    continue
            size=dest.stat().st_size
            if size and used+size<=limit:
                stored.append(name)
                used+=size
            else:
                dest.unlink()
        with ledger.transaction() as db:
            r=ledger.get(db,key)
            r["evidence"]=stored
            ledger.save(db,r)

def synthetic_frame(t):
    image=np.full((360,640,3),(38,47,58),np.uint8)
    cv2.line(image,(0,180),(640,180),(180,185,200),2)
    cv2.putText(image,f"SYNTHETIC REPLAY   {t:.1f}s",(18,38),0,.75,(245,245,245),2)
    offset=int(max(0,4.5-t)*58)
    for x,y,color in [(267-offset,140,(238,150,60)),(320+offset,175,(50,120,255))]:
        cv2.rectangle(image,(x,y),(x+53,y+38),color,-1)
    cv2.putText(image,"Simulated impact" if t>=4.5 else "HIGH | Both warning lights active",
                (18,329),0,.65,(20,195,255),2)
    return image

def replay(cfg,job):
    result=simulate(Run(mode="ir" if cfg.source=="sensor" else "radar",
                        scenario="missing-exit" if cfg.source=="sensor" else "stopped"))
    job["events"]=[dict(time=f["time"],risk=f["risk"],lights=f["lights"]) for f in result["frames"][::10]]
    if cfg.source=="sensor":
        item=result["incidents"][0]
        f=next(f for f in result["frames"] if f["incidents"])
        r=ledger.sensor_incident(item,f["observations"])
        job["incidents"].append(r["id"])
        return
    # Synthetic positive scores are test inputs, never model observations.
    history=deque(maxlen=1+10*cfg.pre)
    verify=Verify(cfg)
    record=None
    path=video.TEMP/(job["id"]+".mp4")
    writer=None
    try:
        for i in range(101+cfg.post*10):
            if job["cancel"]:
                return
            t=i/10
            frame=synthetic_frame(t)
            f=result["frames"][min(i,len(result["frames"])-1)]
            if i%cfg.stride==0:
                support=motion(f["observations"],f["risk"])
                state=verify.step(t,.9 if t>=4.5 else None,support,max(1,cfg.stride/5))
                if t>=4.5:
                    boxes=[dict(box=[245,111,150,125],score=.9)]
                    job["timeline"].append(dict(seconds=t,boxes=boxes,state=state,simulated=True))
                    if state=="HIGH_CONFIDENCE_CANDIDATE":
                        record=ledger.create("demo-camera","camera","synthetic-A",state,t,
                            location_id="demo-bend",observations=f["observations"],risk="HIGH",
                            support=["Synthetic impact at 4.5 s",*support],detections=list(job["timeline"]),
                            metadata={"model":None,"input":"scripted scores","settings":cfg.model_dump()})
                        job["incidents"].append(record["id"])
                        snapshot=frame
                        writer=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"mp4v"),10,(640,360))
                        for prior in history:
                            writer.write(prior)
            if writer:
                writer.write(frame)
            history.append(frame)
            job["progress"]=int(95*i/(100+cfg.post*10))
            time.sleep(.018)
    finally:
        if writer:
            writer.release()
    if record:
        capture(record["id"],snapshot,boxes,path,min(record["event_time_seconds"],cfg.pre+.1),cfg,True)

def analyze(cfg,job):
    status=model_status() if cfg.method!="motion" else {"available":False}
    use_model=cfg.method!="motion" and status["available"]
    net=None
    if use_model:
        net=road_detector.detector(weights_path()) if status["sha256"] in (road_detector.SHA,road_detector.V2_SHA) else network(status["sha256"])
    job["method"]="detector" if use_model else "motion"
    movement=incident_motion.Movement()
    last_motion=-10
    start_clock=time.perf_counter()
    source=video.sources[cfg.source]
    context=recorded_motion(cfg.source)
    if not use_model and not context:
        incident_motion.reset_tracks()
    loc=ledger.location(cfg.source) if cfg.source in video.CAMERAS else None
    cap=cv2.VideoCapture(str(source))
    verifier=Verify(cfg)
    writer=None
    if cfg.auto_demo:
        if not isinstance(net,road_detector.Detector):
            cap.release()
            raise ValueError("RT-DETR required")
        job.update(samples=[],device=net.device,model="RT-DETRv2 R50" if status["sha256"]==road_detector.V2_SHA else "RT-DETR R18")
    try:
        fps=cap.get(5)
        count=int(cap.get(7))
        if not 1<=fps<=120 or count<1:
            raise ValueError("Invalid clip")
        total=min(count,round(fps*cfg.limit_seconds)) if cfg.limit_seconds else count
        job.update(fps=fps,total=total)
        for i in range(total):
            if job["cancel"]:
                return
            ok,frame=cap.read()
            if not ok:
                if i==0:
                    raise ValueError("No frames")
                break
            job["progress"]=int(100*i/total)
            if i%cfg.stride:
                continue
            t=i/fps
            begin=time.perf_counter()
            if use_model:
                boxes=net.predict(frame,cfg.threshold) if isinstance(net,road_detector.Detector) else detect(net,frame,cfg.threshold)
                score=max((x["score"] for x in boxes),default=None)
                vehicles=nearby(context.get(i,[]),boxes)
                support=motion(vehicles)
                state=verifier.step(t,score,() if cfg.auto_demo else support,gap=max(1,2*cfg.stride/fps))
            else:
                rows=context.get(i,[]) if context else incident_motion.track_frame(frame)
                vehicles=movement.step(t,rows)
                support=sorted({s for row in vehicles for s in row["signals"]})
                score=None
                boxes=[]
                for vehicle in vehicles:
                    x,y,r,b=map(int,vehicle["box"])
                    boxes.append(dict(box=[x,y,r-x,b-y],score=None))
                state="NO_MOTION_ALERT"
                if vehicles:
                    state="SUSPECTED_MOTION" if t-last_motion>4 else "CONTINUING"
                    last_motion=t
            elapsed=time.perf_counter()-begin
            job["frames"]=job.get("frames",0)+1
            job["inference_s"]=job.get("inference_s",0)+elapsed
            if "samples" in job:
                job["samples"].append(dict(seconds=t,score=getattr(net,"raw_score",score),state=state,inference_s=elapsed,boxes=boxes))
            if boxes:
                job["timeline"].append(dict(seconds=t,boxes=boxes,state=state,simulated=False))
            if state in ("HIGH_CONFIDENCE_CANDIDATE","SUSPECTED_MOTION"):
                if job["cancel"]:
                    return
                fingerprint=f"{cfg.source}-{job['method']}-{i}"
                if cfg.auto_demo:
                    fingerprint=("voice-test:"+job["id"]+":" if cfg.voice_revision else "cctv-demo:")+fingerprint
                r=ledger.create(fingerprint,"camera",cfg.source,state,t,simulated=False,auto_demo=cfg.auto_demo,
                    support=support,observations=vehicles or None,
                    location_id=cfg.source if loc and not loc["demonstration"] and cfg.source in loc["devices"] else None,
                    confidence=score,detections=job["timeline"][-len(verifier.history):] if use_model else job["timeline"][-1:],
                    metadata=dict(model=status["sha256"] if use_model else None,method=job["method"],settings=cfg.model_dump()))
                job["incidents"].append(r["id"])
                if cfg.auto_demo:
                    job["events"].append(dict(seconds=t,id=r["id"],score=score,status=r["status"],
                        delivery=r["notification"]["delivery"],dispatch_id=r["notification"]["dispatch_id"]))
                    if cfg.voice_revision and len(job["events"])==1 and not job["cancel"]:
                        job["voice_status"]=voice.dispatch(cfg.voice_revision,r)
                capture(r["id"],frame,boxes,source,t,cfg)
            if cfg.auto_demo:
                output=cctv.render(frame,boxes,t,bool(job["events"]))
                if writer is None:
                    writer=cctv.encoder(job,output)
                writer.send(output.tobytes())
            job["elapsed_s"]=time.perf_counter()-start_clock
    finally:
        cap.release()
        if writer is not None:
            writer.close()

def worker(cfg,job):
    try:
        if job["cancel"]:
            return
        job["state"]="running"
        (replay if job["synthetic"] else analyze)(cfg,job)
        if not job["cancel"]:
            job.update(state="complete",progress=100)
    except Exception:
        job.update(state="failed",error="Analysis failed. Check input, encoder and approved model compatibility.")
    finally:
        if job["cancel"]:
            job["state"]="cancelled"

def start(cfg):
    synthetic=cfg.source in ("synthetic","sensor")
    if not synthetic and cfg.method=="detector" and not model_status(load=False)["available"]:
        raise HTTPException(503,"No approved accident model")
    if not synthetic and (cfg.source not in video.sources or not video.sources[cfg.source].is_file()):
        if cfg.method=="auto" and not model_status()["available"]:
            raise HTTPException(503,"No approved accident model or usable video")
        raise HTTPException(404,"Source unavailable")
    if cfg.voice_revision:
        voice.check(cfg.voice_revision)
    key=uuid.uuid4().hex
    job=dict(id=key,synthetic=synthetic,auto_demo=cfg.auto_demo,state="queued",progress=0,cancel=False,timeline=[],incidents=[],events=[])
    jobs[key]=job
    video.pool.submit(worker,cfg,job)
    return job
