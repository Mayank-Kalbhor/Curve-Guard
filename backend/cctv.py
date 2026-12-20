"""Encode model detections on the original time base for browser playback."""
import cv2
from . import video

def path(job):
    return video.TEMP/(job["id"]+"-cctv.mp4")

def render(frame,boxes,t,alerted):
    height,width=frame.shape[:2]
    scale=min(1280/width,720/height)
    w,h=max(2,int(width*scale)//2*2),max(2,int(height*scale)//2*2)
    image=cv2.resize(frame,(w,h))
    for det in boxes:
        x,y,bw,bh=det["box"]
        x1,y1=int(x*w/width),int(y*h/height)
        color=(30,80,255) if alerted else (0,195,255)
        cv2.rectangle(image,(x1,y1),(int((x+bw)*w/width),int((y+bh)*h/height)),color,3)
        left=max(0,min(x1,w-170))
        top=max(26,y1)
        cv2.rectangle(image,(left,top-26),(left+166,top),color,-1)
        cv2.putText(image,f"Accident {det['score']:.0%}",(left+4,top-6),0,.6,(0,0,0),2,cv2.LINE_AA)
    label="SIMULATED SOS" if alerted else "Candidate" if boxes else "Scanning"
    cv2.rectangle(image,(0,h-32),(min(w,330),h),(26,30,39),-1)
    cv2.putText(image,f"{t:05.2f}s  |  {label}",(10,h-9),0,.6,(255,255,255),1,cv2.LINE_AA)
    return image

def encoder(job,image):
    writer=video.imageio_ffmpeg.write_frames(str(path(job)),(image.shape[1],image.shape[0]),
        fps=job["fps"],pix_fmt_in="bgr24",codec="libx264",macro_block_size=1,
        output_params=["-threads","2","-preset","veryfast","-movflags","+faststart"])
    writer.send(None)
    return writer

