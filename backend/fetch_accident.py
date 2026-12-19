"""Explicit installation only. No remote code or pickle files."""
from pathlib import Path
import hashlib
import requests

REV="aa82af22b2fec26c6c972c7bfc7a643f70ec809f"
SHA="7425919c63c87dba6287c55597ebd0d019b2e3ef3038f37e810b5bb63576643d"
ROOT=Path(__file__).resolve().parents[1]/"models/accident"
BASE="https://huggingface.co/dri11heaD/rtdetr-accident-cctv/resolve/"+REV+"/"
V2_SHA="5289e1b5970c1f33f58655e3bc5f7ed93437de20ca7eb5712d86051d4ee1c5e9"
V2_BASE="https://huggingface.co/dri11heaD/accident-detection-model/resolve/66b47b14ff8914d72b92ce8e93ddadfe8713bea2/"

if __name__=="__main__":
    import sys
    v2="--v2" in sys.argv
    if v2:
        ROOT=ROOT/"v2"
        BASE=V2_BASE
        SHA=V2_SHA
    ROOT.mkdir(parents=True,exist_ok=True)
    for name in ("config.json","preprocessor_config.json","README.md","model.safetensors"):
        if v2 and name=="preprocessor_config.json":
            continue
        response=requests.get(BASE+name,timeout=90)
        response.raise_for_status()
        data=response.content
        digest=hashlib.sha256(data).hexdigest()
        print(name,len(data),digest,flush=True)
        if name=="model.safetensors" and digest!=SHA:
            raise ValueError("Weight checksum mismatch")
        (ROOT/name).write_bytes(data)
