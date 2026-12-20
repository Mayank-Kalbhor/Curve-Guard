"""Small, attributed evaluation clips only. See docs/ACCIDENT_DETECTION.md."""
import hashlib,subprocess,requests,imageio_ffmpeg
from .video import TEMP

for key,name in [("highway","Multiple_cars_rear-end_collision_on_highway.webm"),
                 ("egm","EGM_TEMMUZ_2022_Kaza_1.webm"),
                 ("kranj","Car_accident_in_Kranj_(Slovenia)_Rover_400_vs_Renault_Clio.webm")]:
    target=TEMP/(key+".mp4")
    if target.exists():
        continue
    h=hashlib.md5(name.encode()).hexdigest()
    url=f"https://upload.wikimedia.org/wikipedia/commons/{h[0]}/{h[:2]}/{name}"
    r=requests.get(url,headers={"User-Agent":"CurveGuardEvaluation/1.0 (https://github.com/Mayank-Kalbhor/Curve-Guard)"},timeout=90)
    r.raise_for_status()
    (TEMP/name).write_bytes(r.content)
    print(url,hashlib.sha256(r.content).hexdigest())
    subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(),"-loglevel","error","-y","-i",str(TEMP/name),
        "-an","-vf","fps=10","-c:v","libx264","-threads","4","-preset","veryfast",str(target),
        "-vf","fps=1,scale=240:135,tile=4x4","-frames:v","1",str(TEMP/(key+".jpg"))],check=True)
