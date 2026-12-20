"""Pinned RT-DETR R18vd. No remote Python, pickle or auto-downloaded backbones."""
from functools import lru_cache
import hashlib
import cv2
import numpy as np
from .fetch_accident import SHA,V2_SHA

def decode(scores,boxes,width,height):
    found=[]
    for prob,(cx,cy,w,h) in zip(scores,boxes):
        x1,x2=np.clip([(cx-w/2)*width,(cx+w/2)*width],0,width).astype(int)
        y1,y2=np.clip([(cy-h/2)*height,(cy+h/2)*height],0,height).astype(int)
        if x2>x1 and y2>y1:
            found.append(dict(box=list(map(int,(x1,y1,x2-x1,y2-y1))),score=float(prob)))
    return sorted(found,key=lambda b:-b["score"])

class Detector:
    def __init__(self,path):
        import torch
        from transformers import RTDetrForObjectDetection,RTDetrV2ForObjectDetection
        from safetensors.torch import load_file
        v2=path.parent.name=="v2"
        architecture=RTDetrV2ForObjectDetection if v2 else RTDetrForObjectDetection
        config_hash="201e9a7cc83ddcf10dcd41e3d9099ba151d7300d1bfe71d01805d855531d3c70" if v2 else "15230785b71c9eaf08343e8d9d6de06a3bacabdd7bda0cb04b6560bd5ce9cfd9"
        for file,expected in [(path,V2_SHA if v2 else SHA),(path.parent/"config.json",config_hash)]:
            if hashlib.sha256(file.read_bytes()).hexdigest()!=expected:
                raise ValueError("Accident artifact mismatch")
        config=architecture.config_class.from_json_file(str(path.parent/"config.json"))
        if config.id2label!={0:"accident",1:"vehicle" if v2 else "non-accident"}:
            raise ValueError("Label mismatch")
        config.disable_custom_kernels=True
        self.model=architecture(config)
        state=load_file(str(path))
        # SafeTensors stores shared decoder heads once. Restore only true aliases.
        for name,param in self.model.named_parameters(remove_duplicate=False):
            alias="model.decoder."+name
            if name not in state and alias in state and self.model.get_parameter(alias) is param:
                state[name]=state[alias]
        self.model.load_state_dict(state,strict=True)
        self.model.eval()
        self.device="cuda" if torch.cuda.is_available() else "cpu"
        try:
            self.model.to(self.device)
            self.predict(np.zeros((640,640,3),np.uint8),.5)
        except RuntimeError:
            if self.device=="cpu":
                raise
            self.device="cpu"
            self.model.cpu()
            self.predict(np.zeros((640,640,3),np.uint8),.5)

    def predict(self,frame,threshold):
        import torch
        from PIL import Image
        rgb=Image.fromarray(cv2.cvtColor(frame,cv2.COLOR_BGR2RGB)).resize((640,640),Image.Resampling.BILINEAR)
        pixels=torch.from_numpy(np.array(rgb)).permute(2,0,1).unsqueeze(0).to(self.device,dtype=torch.float32)/255
        with torch.inference_mode():
            output=self.model(pixel_values=pixels)
            probs=output.logits[0].sigmoid()
            if probs.shape!=(300,2) or not torch.isfinite(probs).all() or not torch.isfinite(output.pred_boxes).all():
                raise ValueError("Invalid RT-DETR outputs")
            mask=(probs[:,0]>=threshold)&(probs[:,0]>probs[:,1])
            self.raw_score=float(probs[:,0].max())
            return decode(probs[mask,0].cpu().numpy(),output.pred_boxes[0,mask].cpu().numpy(),frame.shape[1],frame.shape[0])

@lru_cache(maxsize=1)
def load(path,mtime,config_mtime):
    return Detector(path)

def detector(path):
    return load(path,path.stat().st_mtime_ns,(path.parent/"config.json").stat().st_mtime_ns)
