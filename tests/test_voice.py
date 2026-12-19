import tempfile,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from xml.etree import ElementTree as ET
from fastapi import HTTPException
from fastapi.testclient import TestClient
from backend.main import app
from backend import emergency,voice,accidents

class VoiceTests(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=emergency.TEMP)
        self.addCleanup(tmp.cleanup)
        self.enterContext(patch.object(emergency,"DB",Path(tmp.name)/"test.db"))
        self.enterContext(patch.object(voice,"credentials",return_value=("AC"+"a"*32,"fake","+12025550199")))
        self.enterContext(patch.object(voice.pool,"submit",side_effect=lambda fn,*args:fn(*args)))
        self.client=TestClient(app,headers={"x-curve-demo":"local-operator"})
        self.cfg=voice.Settings(location="Test & Cross Road",consent=True,contacts=[
            dict(role="police",phone="+12025550101"),dict(role="hospital",phone="+12025550102")])
        self.rev=voice.save(self.cfg)["revision"]
        self.incident=dict(id="demo",simulated=False,status="SIMULATED_DISPATCH",
                           verification="MODEL_TRIGGERED_UNVERIFIED",event_time_seconds=5.4)
        self.network=self.enterContext(patch.object(voice.requests,"request"))

    def test_dispatch_and_cooldown(self):
        def respond(method,url,**kw):
            if "OutgoingCallerIds" in url:
                payload=dict(outgoing_caller_ids=[dict(phone_number=kw["params"]["PhoneNumber"])])
            elif method=="POST":
                payload=dict(sid="CA"+"1"*32,status="queued")
            else:
                payload=dict(status="completed")
            result=Mock(status_code=200)
            result.json.return_value=payload
            return result
        self.network.side_effect=respond
        voice.check(self.rev)
        voice.dispatch(self.rev,self.incident)
        voice.dispatch(self.rev,self.incident)
        voice.dispatch(self.rev,self.incident|{"id":"another"})
        posts=[c.kwargs["data"] for c in self.network.call_args_list if c.args[0]=="POST"]
        self.assertEqual(len(posts),2)
        self.assertEqual({d["To"] for d in posts},{c.phone for c in self.cfg.contacts})
        text=ET.fromstring(posts[0]["Twiml"]).find("Say").text
        for part in ("test","Test & Cross Road","5.4","Injuries are unknown"):
            self.assertIn(part,text)
        self.assertTrue(all(item["status"]=="completed" for item in voice.history()))

    def test_impact_only(self):
        import uuid
        def provider(method,url,**kw):
            result=Mock(status_code=200)
            if method=="GET":
                result.json.return_value={"outgoing_caller_ids":[{"phone_number":kw["params"]["PhoneNumber"]}]}
            else:
                result.json.return_value=dict(sid="CA"+"2"*32,status="queued")
            return result
        self.network.side_effect=provider
        data={"voice_revision":self.rev}
        for outcome in ["sensor","brake"]:
            self.assertGreaterEqual(self.client.post(f"/api/collision/{outcome}/{uuid.uuid4()}",json=data).status_code,400)
        self.client.post(f"/api/collision/impact/{uuid.uuid4()}",json={})
        self.network.assert_not_called()
        path=f"/api/collision/impact/{uuid.uuid4()}"
        result=self.client.post(path,json=data).json()
        self.assertEqual(result["event_time_seconds"],15.4)
        self.assertIn("submitted",result["voice_status"])
        self.client.post(path,json=data)
        posts=[c.kwargs["data"] for c in self.network.call_args_list if c.args[0]=="POST"]
        self.assertEqual(len(posts),2)
        self.assertIn("simulation",posts[0]["Twiml"])
        self.assertIn("Test &amp; Cross Road",posts[0]["Twiml"])

    def test_connect(self):
        self.enterContext(patch.object(voice,"session",None))
        self.network.return_value=Mock(status_code=200)
        self.network.return_value.json.return_value={"incoming_phone_numbers":[{"phone_number":"+12025550199","capabilities":{"voice":True}}]}
        data=dict(sid="AC"+"1"*32,token="b"*32,caller="+12025550199")
        result=self.client.post("/api/voice/connect",json=data)
        self.assertTrue(result.json()["connected"])
        self.assertNotIn(data["token"],result.text)
        self.assertFalse(self.client.post("/api/voice/disconnect").json()["connected"])

    def test_invalid(self):
        for number in ("112","+91112","911","1234567890"):
            data=self.cfg.model_dump()
            data["contacts"][0]["phone"]=number
            self.assertEqual(self.client.post("/api/voice/save",json=data).status_code,422)
        self.assertEqual(self.client.post("/api/voice/save",json=self.cfg.model_dump()|{"consent":False}).status_code,422)
        with self.assertRaises(ValueError):
            accidents.Analysis(source="sensor",voice_revision=self.rev)
        self.network.assert_not_called()

    def test_verification(self):
        self.network.return_value=Mock(status_code=200)
        self.network.return_value.json.return_value={"outgoing_caller_ids":[]}
        with self.assertRaises(HTTPException):
            voice.check(self.rev)
        self.assertEqual(self.network.call_count,1)
        self.assertEqual(self.network.call_args.args[0],"GET")

    def test_provider_timeout(self):
        self.network.side_effect=voice.requests.Timeout()
        voice.dispatch(self.rev,self.incident)
        self.assertEqual([r["status"] for r in voice.history()],["submission uncertain"]*2)
        self.assertEqual(self.network.call_count,2)

    def test_disarmed(self):
        voice.dispatch(self.rev,self.incident|{"simulated":True})
        voice.save(self.cfg)
        voice.dispatch(self.rev,self.incident)
        self.network.assert_not_called()

    @unittest.skipUnless(accidents.video.sources["egm"].is_file() and accidents.weights_path().parent.name=="v2","EGM and R50 required")
    def test_real_clip_mock_calls(self):
        tmp=Path(emergency.DB).parent
        self.enterContext(patch.object(emergency,"EVIDENCE",tmp/"media"))
        self.enterContext(patch.object(accidents.video,"TEMP",tmp))
        def respond(method,url,**kw):
            result=Mock(status_code=200)
            if method=="GET":
                result.json.return_value={"outgoing_caller_ids":[{"phone_number":kw["params"]["PhoneNumber"]}]}
            else:
                result.json.return_value=dict(sid="CA"+"1"*32,status="queued")
            return result
        self.network.side_effect=respond
        with patch.object(accidents.video.pool,"submit",side_effect=lambda fn,*args:fn(*args)):
            job=self.client.post("/api/accidents/analyze",json=dict(source="egm",auto_demo=True,
                limit_seconds=9,voice_revision=self.rev)).json()
        self.assertEqual(job["state"],"complete",job.get("error"))
        self.assertEqual(len(job["events"]),1)
        self.assertEqual(len(voice.records("voice_call")),2)
        self.assertEqual([c.args[0] for c in self.network.call_args_list],["GET","GET","POST","POST"])
        self.assertEqual(self.client.post("/api/voice/clear").json()["config"],None)

    def test_nearest(self):
        self.cfg.point=voice.Point(lat=23,lon=80)
        self.cfg.contacts[0].point=voice.Point(lat=25,lon=82)
        self.cfg.contacts.append(voice.Contact(role="police",phone="+12025550103",point=voice.Point(lat=23.01,lon=80)))
        self.assertEqual(voice.selected(self.cfg)[0].phone,"+12025550103")
        self.cfg.language="hi-IN"
        self.assertIn("परीक्षण",voice.message(self.cfg))

