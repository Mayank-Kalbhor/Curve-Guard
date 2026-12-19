from collections import Counter
import json
from fastapi import APIRouter,Depends,HTTPException,Request
from fastapi.responses import FileResponse,PlainTextResponse
from . import emergency as e, accidents as a
from .sensors import ID
from . import voice

def local(request:Request):
    if not request.client or request.client.host not in ("127.0.0.1","::1","testclient"):
        raise HTTPException(403,"Local demonstration only")
    if request.method!="GET" and request.headers.get("x-curve-demo")!="local-operator":
        raise HTTPException(403,"Use the local demonstration controls")

router=APIRouter(prefix="/api",dependencies=[Depends(local)])

@router.post("/voice/connect")
async def connect_voice(request:Request):
    from starlette.concurrency import run_in_threadpool
    try:
        data=await request.json()
    except ValueError:
        raise HTTPException(422,"Invalid settings") from None
    return await run_in_threadpool(voice.connect,data)

@router.post("/voice/disconnect")
def disconnect_voice():
    return voice.configure(None)

@router.post("/voice/check/{revision}")
def check_voice(revision:ID):
    voice.check(revision)
    return {"verified":True}

@router.post("/voice/settings")
def voice_settings():
    return voice.settings()

@router.post("/voice/save")
def voice_save(config:voice.Settings):
    return voice.save(config)

@router.post("/voice/clear")
def voice_clear():
    return voice.clear()

@router.post("/voice/history")
def voice_history():
    return voice.history()

@router.get("/accidents/model-status")
def model_status():
    return a.model_status(load=False)

@router.post("/accidents/analyze")
def analyze(config:a.Analysis):
    return a.start(config)

@router.get("/accidents/jobs/{job_id}")
def status(job_id:ID):
    if job_id not in a.jobs:
        raise HTTPException(404,"Unknown analysis")
    return a.jobs[job_id]

@router.get("/accidents/jobs/{job_id}/playback")
def playback(job_id:ID):
    job=status(job_id)
    if not job.get("auto_demo") or job["state"]!="complete":
        raise HTTPException(409,"Annotated footage is not ready")
    path=a.cctv.path(job)
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404,"Recording unavailable")
    return FileResponse(path,media_type="video/mp4")

@router.post("/accidents/jobs/{job_id}/cancel")
def cancel(job_id:ID):
    job=status(job_id)
    if job["state"] in ("running","queued"):
        job.update(cancel=True,state="cancelled")
    return job

@router.get("/incidents")
def incidents():
    return e.records()

@router.get("/incidents/{key}")
def incident(key:ID):
    return e.detail(key)

@router.post("/emergency/locations")
def site(location:e.Location):
    return e.site(location)

@router.get("/emergency/statistics")
def stats():
    records=e.records()
    return dict(active=sum(r["status"] not in e.CLOSED for r in records),
                states=Counter(r["status"] for r in records),
                verified=sum(r["verification"]=="OPERATOR_CONFIRMED" for r in records),
                simulated_dispatches=sum(bool(r["notification"]) for r in records))

@router.get("/emergency/test-results")
def tests():
    path=e.OUT/"emergency/test_summary.json"
    if not path.exists():
        raise HTTPException(404,"No test run")
    return json.loads(path.read_text())

@router.get("/incidents/{key}/report")
def report(key:ID,download:bool=False):
    r=e.detail(key)
    if download:
        return PlainTextResponse(e.report(r),headers={"Content-Disposition":f'attachment; filename="{key}.txt"'})
    return r

@router.get("/incidents/{key}/evidence")
def evidence(key:ID):
    return e.detail(key)["evidence"]

@router.get("/incidents/{key}/evidence/{name}")
def media(key:ID,name:str):
    if name not in a.FILES or name not in evidence(key):
        raise HTTPException(404,"Evidence unavailable")
    path=a.folder(key)/name
    if path.is_symlink() or not path.is_file():
        raise HTTPException(404,"Evidence unavailable")
    return FileResponse(path)

@router.delete("/incidents/{key}/evidence")
def delete(key:ID):
    a.remove(key)
    return {"removed":True}

def endpoint(action):
    def transition(key:ID,decision:e.Decision):
        return e.act(key,action,decision)
    transition.__name__="incident_"+action
    return transition

for action in e.TRANSITIONS:
    router.add_api_route("/incidents/{key}/"+action,endpoint(action),methods=["POST"])
