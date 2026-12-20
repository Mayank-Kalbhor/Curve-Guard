"""Optional outbound calls only to independently verified test phones."""
import os, re, time, uuid, math
from concurrent.futures import ThreadPoolExecutor
from threading import RLock
from typing import Literal
from xml.etree import ElementTree as ET
import requests
from fastapi import HTTPException
from pydantic import Field, model_validator
from .simulation import Schema
from .atlas_store import put, records
from . import emergency

pool=ThreadPoolExecutor(2)
lock=RLock()
PHONE=r"^\+[1-9][0-9]{9,14}$"
ACTIVE={"submitting","queued","initiated","ringing","in-progress"}
FINAL={"completed","busy","no-answer","failed","canceled"}

class Point(Schema):
    lat: float=Field(ge=-90,le=90)
    lon: float=Field(ge=-180,le=180)

class Contact(Schema):
    role: Literal["police","hospital"]
    phone: str=Field(pattern=PHONE)
    point: Point|None=None

class Settings(Schema):
    location: str=Field(min_length=3,max_length=100)
    point: Point|None=None
    language: Literal["en-IN","hi-IN"]="en-IN"
    contacts: list[Contact]=Field(min_length=2,max_length=12)
    consent: Literal[True]

    @model_validator(mode="after")
    def check(self):
        if not self.location.isprintable() or len(self.location.strip())<3:
            raise ValueError("Enter a spoken test address or landmark")
        if len(set(c.phone for c in self.contacts))!=len(self.contacts):
            raise ValueError("Use distinct consenting phones for each contact")
        for role in ("police","hospital"):
            group=[c for c in self.contacts if c.role==role]
            if not group:
                raise ValueError("Enter both police and hospital test contacts")
            if len(group)>1 and (not self.point or any(not c.point for c in group)):
                raise ValueError("Add site and contact coordinates to select the nearest phone")
        return self

def selected(cfg):
    def distance(c):
        if not cfg.point or not c.point:
            return 0
        a,b=map(math.radians,[cfg.point.lat,c.point.lat])
        return math.sin((a-b)/2)**2+math.cos(a)*math.cos(b)*math.sin(math.radians(cfg.point.lon-c.point.lon)/2)**2
    return [min((c for c in cfg.contacts if c.role==role),key=distance) for role in ("police","hospital")]

def message(cfg,seconds=None,simulation=False):
    place=cfg.location.strip()
    if cfg.point:
        place+=f", {cfg.point.lat:.5f}, {cfg.point.lon:.5f}"
    if simulation:
        if cfg.language=="hi-IN":
            return f"यह कर्व गार्ड का परीक्षण है। कोई आपातकालीन सहायता नहीं चाहिए। सिमुलेशन में चेतावनी के बाद दो गाड़ियों की टक्कर हुई। अभ्यास का स्थान {place}। यह वास्तविक दुर्घटना नहीं है।"
        return ("This is a CurveGuard test. No emergency response is requested. "
                f"Two vehicles collided after a warning in a simulation. Test location, {place}. "
                "There is no real accident. This was only a test.")
    if cfg.language=="hi-IN":
        stamp="" if seconds is None else f" वीडियो में समय {seconds:.1f} सेकंड।"
        return f"यह कर्व गार्ड का परीक्षण है। कोई आपातकालीन सहायता नहीं चाहिए। रिकॉर्डिंग में संभावित दुर्घटना दिखी है।{stamp} अभ्यास का स्थान {place}। घायलों की संख्या अज्ञात है। यह केवल परीक्षण है।"
    stamp="" if seconds is None else f" At {seconds:.1f} seconds into the video."
    return ("This is a CurveGuard test. No emergency response is requested. "
            f"The camera model flagged a possible collision in a recording.{stamp} "
            f"Test location, {place}. Injuries are unknown. This was only a test.")

session=None

def connect(data):
    global session
    if not isinstance(data,dict) or any(not isinstance(data.get(k),str) for k in ("sid","token","caller")):
        raise HTTPException(422,"Enter your account SID, token and Twilio phone number")
    sid,token,caller=(data[k].strip() for k in ("sid","token","caller"))
    if not re.fullmatch(r"AC[0-9a-fA-F]{32}",sid) or not re.fullmatch(r"[a-zA-Z0-9]{32}",token) or not re.fullmatch(PHONE,caller):
        raise HTTPException(422,"Check the Account SID, Auth Token and international caller number")
    try:
        result=provider("IncomingPhoneNumbers",(sid,token,caller),params={"PhoneNumber":caller})
        valid=any(n["phone_number"]==caller and n["capabilities"]["voice"] for n in result["incoming_phone_numbers"])
    except (requests.RequestException,ValueError,KeyError,TypeError):
        raise HTTPException(502,"Twilio connection failed. Check the account SID, token and network.") from None
    if not valid:
        raise HTTPException(422,"Use a voice-enabled phone number owned by this Twilio account")
    return configure((sid,token,caller))

def configure(value):
    global session
    with lock:
        session=value
        row=records("voice","settings")
        if row:
            put("voice","settings",row|{"revision":uuid.uuid4().hex})
        return settings()

def credentials():
    if session:
        return session
    sid,token,caller=(os.getenv("TWILIO_"+k,"").strip() for k in ("ACCOUNT_SID","AUTH_TOKEN","FROM_NUMBER"))
    if re.fullmatch(r"AC[a-fA-F0-9]{32}",sid) and token and re.fullmatch(PHONE,caller):
        return sid,token,caller

def provider(path,creds,**kwargs):
    sid,token,_=creds
    url=f"https://api.twilio.com/2010-04-01/Accounts/{sid}/{path}.json"
    response=requests.request("POST" if "data" in kwargs else "GET",url,auth=(sid,token),
                              timeout=(4,10),allow_redirects=False,**kwargs)
    if not 200<=response.status_code<300:
        raise ValueError("Provider rejected request")
    return response.json()

def save(cfg):
    with lock:
        put("voice","settings",dict(config=cfg.model_dump(),revision=uuid.uuid4().hex))
        return settings()

def clear():
    records("voice","settings")
    with lock, emergency.transaction() as db:
        db.execute("DELETE FROM atlas WHERE kind='voice' AND id='settings'")
    return settings()

def settings():
    row=records("voice","settings")
    cfg=Settings(**row["config"]) if row else None
    return dict(ready=bool(credentials()),connected=bool(session),simulation_preview=message(cfg,simulation=True) if cfg else "",revision=row["revision"] if row else None,
                config=row["config"] if row else None,preview=message(cfg) if cfg else "",
                targets=[dict(role=c.role,last=c.phone[-4:]) for c in selected(cfg)] if cfg else [])

def check(revision):
    row=records("voice","settings")
    creds=credentials()
    if not row or revision!=row["revision"] or not creds:
        raise HTTPException(409,"Save test contacts and configure Twilio before enabling calls")
    if any(time.time()-item["time"]<600 for item in records("voice_call")[:2]):
        raise HTTPException(409,"Test phones are cooling down. Wait 10 minutes or run with calls off.")
    cfg=Settings(**row["config"])
    for c in selected(cfg):
        try:
            ids=provider("OutgoingCallerIds",creds,params={"PhoneNumber":c.phone})
            valid=c.phone!=creds[2] and any(i["phone_number"]==c.phone for i in ids["outgoing_caller_ids"])
        except (requests.RequestException,ValueError,KeyError,TypeError):
            raise HTTPException(502,"Cannot verify test phones. Check Twilio credentials and connectivity.") from None
        if not valid:
            raise HTTPException(422,f"Verify the {c.role} test phone in Twilio and use a different caller ID")
    return cfg

def dial(key,c,cfg,revision,text):
    with lock:
        row=records("voice_call",key)
        if (records("voice","settings") or {}).get("revision")!=revision:
            put("voice_call",key,row|{"status":"canceled"})
            return
        creds=credentials()
    xml=ET.Element("Response")
    ET.SubElement(xml,"Say",language=cfg.language,voice="Polly.Aditi").text=text
    try:
        result=provider("Calls",creds,data={"To":c.phone,"From":creds[2],"Timeout":25,
                "Twiml":ET.tostring(xml,encoding="unicode")})
        if not re.fullmatch(r"CA[0-9a-fA-F]{32}",result["sid"]):
            raise ValueError
        row.update(sid=result["sid"],status=result["status"])
    except (ValueError,KeyError,TypeError,requests.RequestException):
        row.update(status="submission uncertain")
    put("voice_call",key,row)

def dispatch(revision,incident,simulation=False):
    with lock:
        data=records("voice","settings")
        if not data or data["revision"]!=revision or not credentials():
            return "Settings changed · calls skipped"
        eligible=(incident["simulated"] and incident.get("source")=="simulation" and
                  incident.get("category")=="SYNTHETIC_COLLISION" and incident["verification"]=="SIMULATED_IMPACT"
                  if simulation else not incident["simulated"] and incident["verification"]=="MODEL_TRIGGERED_UNVERIFIED")
        if not eligible or incident["status"]!="SIMULATED_DISPATCH":
            return "Ineligible incident"
        cfg=Settings(**data["config"])
        now=time.time()
        if any(r["incident"]==incident["id"] or now-r["time"]<600 for r in records("voice_call")):
            return "Duplicate or 10-minute cooldown · calls skipped"
        text=message(cfg,incident["event_time_seconds"],simulation)
        for c in selected(cfg):
            key=uuid.uuid4().hex
            put("voice_call",key,dict(id=key,role=c.role,last=c.phone[-4:],incident=incident["id"],
                time=now,status="submitting",message=text))
            pool.submit(dial,key,c,cfg,revision,text)
        return "Test call requests submitted"

def history():
    rows=records("voice_call")[:20]
    creds=credentials()
    for row in rows:
        if creds and row.get("sid") and row["status"] in ACTIVE and time.time()-row.get("checked",0)>5:
            try:
                state=provider("Calls/"+row["sid"],creds)["status"]
                if state in ACTIVE|FINAL:
                    row.update(status=state,refresh_error=False)
            except (ValueError,KeyError,TypeError,requests.RequestException):
                row["refresh_error"]=True
            row["checked"]=time.time()
            put("voice_call",row["id"],row)
    return [{k:v for k,v in row.items() if k!="sid"} for row in rows]

