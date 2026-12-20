"""Offline recorded video checks, deliberately isolated from synthetic results."""
import csv,json,time
import cv2
from . import accidents as a, emergency as e, video
from .fetch_accident import SHA,V2_SHA

def main():
    dest=video.OUT/"accidents"
    dest.mkdir(exist_ok=True)
    status=a.model_status()
    if status.get("sha256") not in (SHA,V2_SHA):
        raise RuntimeError(status)
    print(status,flush=True)
    video.sources["a"*32]=video.TEMP/"kranj.mp4"
    video.sources["b"*32]=video.TEMP/"highway.mp4"
    # Never assign calibration to the two public videos.
    cases=[("crash","egm",9),("normal","camera02",10),("stopped","a"*32,14),("highway","b"*32,30)]
    results=[]
    with (dest/"real_inference_results.csv").open("w",newline="") as f:
        writer=csv.writer(f)
        writer.writerow(["video","method","time_s","state","accident_score","inference_s","boxes_xywh"])
        for method in ("detector","motion"):
            for label,key,limit in cases:
                job=dict(samples=[],cancel=False,timeline=[],incidents=[])
                cfg=a.Analysis(source=key,method=method,limit_seconds=limit,threshold=.5,stride=1)
                start=time.perf_counter()
                a.analyze(cfg,job)
                elapsed=time.perf_counter()-start
                for s in job["samples"]:
                    writer.writerow([label,method,s["seconds"],s["state"],s["score"],s["inference_s"],json.dumps(s["boxes"])])
                f.flush()
                peak=max(job["samples"],key=lambda s:s["score"] or len(s["boxes"]))
                cap=cv2.VideoCapture(str(video.sources[key]))
                stamp=peak["seconds"] if method=="detector" or peak["boxes"] else (4 if label=="crash" else 2)
                cap.set(1,round(stamp*cap.get(5)))
                ok,img=cap.read()
                cap.release()
                if not ok:
                    raise ValueError(label)
                for box in peak["boxes"]:
                    x,y,w,h=box["box"]
                    cv2.rectangle(img,(x,y),(x+w,y+h),(0,190,255),3)
                img=cv2.resize(img,(960,540))
                caption=f"{label} | {method} | {stamp:.2f}s | "+(
                  f"peak raw score {peak['score']:.3f}" if peak["score"] is not None else "motion review" if peak["boxes"] else "no alert at this frame")
                cv2.rectangle(img,(0,0),(960,42),(22,23,29),-1)
                cv2.putText(img,caption,(12,28),0,.7,(255,255,255),2)
                if label=="stopped":
                    cv2.putText(img,"DivjaSvinja / CC BY 3.0 / cropped in time + annotated",(15,524),0,.55,(255,255,255),2)
                cv2.imwrite(str(dest/f"{label}_{method}.jpg"),img)
                reports=[e.detail(k) for k in job["incidents"]]
                data=dict(video=label,method=method,frames=job["frames"],positive_samples=len(job["timeline"]),
                    peak_score=peak["score"],candidates=len(reports),times=[r["event_time_seconds"] for r in reports],
                    processing_s=round(elapsed,3),compute_s=round(job["inference_s"],3),
                    compute_fps=round(job["frames"]/job["inference_s"],2),incident_ids=job["incidents"])
                results.append(data)
                print(data,flush=True)
                (dest/"real_summary.json").write_text(json.dumps(dict(model=status,runs=results),indent=2))
                for r in reports:
                    (dest/(r["id"]+".txt")).write_text(e.report(r),encoding="utf8")

if __name__=="__main__":
    main()
