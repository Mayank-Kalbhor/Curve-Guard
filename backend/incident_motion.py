"""Temporal cues for operator review. No physical units for image-space tracks."""
from collections import defaultdict,deque
from itertools import combinations
import numpy as np
from . import video

def track_frame(frame):
    import torch
    gpu=torch.cuda.is_available()
    boxes=video.model().track(frame,persist=True,tracker=str(video.ROOT/"configs/bytetrack_custom.yaml"),
        device=0 if gpu else "cpu",quantize=16 if gpu else None,imgsz=960,conf=.1,
        classes=[2,3,5,7],verbose=False)[0].boxes.cpu()
    return [dict(track_id=str(int(b.id.item())),box=b.xyxy[0].tolist(),reliable=True,
                 calibrated=False,confidence=float(b.conf.item())) for b in boxes
            if b.id is not None and b.conf.item()>=.45]

def reset_tracks():
    for tracker in getattr(video.model().predictor,"trackers",[]):
        tracker.reset()

class Movement:
    def __init__(self):
        self.paths=defaultdict(lambda:deque(maxlen=240))
        self.alerts={}
        self.stationary={}
        self.first={}
        self.last={}

    def step(self,t,rows):
        tracks=[]
        for row in rows:
            if not row.get("reliable"):
                continue
            key=row["track_id"]
            x,y,r,b=row["box"]
            p=np.array([(x+r)/2,(y+b)/2])
            size=max(8,r-x,b-y)
            path=self.paths[key]
            if path and t-path[-1][0]>.6:
                path.clear()
                self.stationary.pop(key,None)
                self.alerts.pop(key,None)
            path.append((t,p))
            old=next((a for a in reversed(path) if t-a[0]>=.35),None)
            if old is None or len(path)<4:
                continue
            v=(p-old[1])/(t-old[0])
            speed=np.linalg.norm(v)/size
            cues=[]
            calibrated=row.get("calibrated")
            if calibrated:
                if (row.get("acceleration_mps2") or 0)<-5:
                    cues.append("estimated rapid deceleration")
                if row.get("abnormal_trajectory"):
                    cues.append("abrupt heading change")
            else:
                prior=next((a for a in reversed(path) if old[0]-a[0]>=.35),None)
                if prior:
                    u=(old[1]-prior[1])/(old[0]-prior[0])
                    before=np.linalg.norm(u)/size
                    if before>.65 and speed<.28*before:
                        cues.append("image displacement dropped")
                    if min(before,speed)>.4 and u@v<.35*np.linalg.norm(u)*np.linalg.norm(v):
                        cues.append("image direction changed")
            if cues:
                self.alerts[key]=(t,cues)
            if key in self.alerts and t-self.alerts[key][0]<=4:
                cues=list(self.alerts[key][1])
            stopped=(row["speed_kmh"]<1 if calibrated else speed<.06)
            if stopped:
                self.stationary.setdefault(key,t)
                if t-self.stationary[key]>=3:
                    cues.append("persistent stop" if calibrated else "persistent image stillness")
            else:
                self.stationary.pop(key,None)
            if row.get("overdue_occupancy"):
                cues.append("overdue occupancy")
            tracks.append((row,p,v,size,cues))
        # A projected crossing alone cannot trigger an incident.
        for a,b in combinations(tracks,2):
            delta=a[1]-b[1]
            relative=a[2]-b[2]
            scale=(a[3]+b[3])/2
            when=np.clip(-delta@relative/(relative@relative+1e-6),0,1)
            if np.linalg.norm(delta)<1.35*scale and np.linalg.norm(delta+when*relative)<.85*scale:
                for q in (a,b):
                    q[4].append("image proximity")
                    if when>.05:
                        q[4].append("projected crossing")
        active=[]
        for row,_,_,_,signals in tracks:
            key=row["track_id"]
            cues=set(signals)
            anomaly=cues-{"image proximity","projected crossing"}
            if anomaly in ({"persistent image stillness"},{"persistent stop"}):
                continue
            if not anomaly or not ("image proximity" in cues or len(anomaly)>=2 or "overdue occupancy" in cues):
                continue
            if t-self.last.get(key,-10)>.6:
                self.first[key]=t
            self.last[key]=t
            if t-self.first[key]>=.5:
                active.append(dict(row,signals=sorted(cues)))
        return active
