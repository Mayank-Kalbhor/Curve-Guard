import json,os,sys,subprocess,tempfile,time,unittest
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend import emergency as e,accidents as a
from backend.hybrid_demo import simulate,Run

class Emergency(unittest.TestCase):
    def setUp(self):
        temp=tempfile.TemporaryDirectory(dir=e.TEMP)
        self.addCleanup(temp.cleanup)
        for name,value in [(e,"DB"),(e,"EVIDENCE"),(a,"MODEL")]:
            resource=patch.object(name,value,Path(temp.name)/value)
            resource.start()
            self.addCleanup(resource.stop)
        self.api=TestClient(app,headers={"X-Curve-Demo":"local-operator"})
        self.cfg=a.Analysis(source="synthetic")
        self.verify=a.Verify(self.cfg)
        self.r=self.make()
        self.url="/api/incidents/"+self.r["id"]

    def make(self,key="event"):
        return e.create(key,"camera","demo","SUSPECTED_ACCIDENT",1)

    def action(self,name,code=200):
        response=self.api.post(self.url+"/"+name,json={"operator":"demo","categories":["police","medical"]})
        self.assertEqual(response.status_code,code,response.text)
        return response.json()

    def test_model_blocked(self):
        self.assertFalse(self.api.get("/api/accidents/model-status").json()["available"])
        self.assertEqual(self.api.post("/api/accidents/analyze",json={"source":"camera01"}).status_code,503)

    def test_normal(self):
        self.assertEqual(self.verify.step(0,None),"NORMAL_TRAFFIC")

    def test_single(self):
        self.assertEqual(self.verify.step(0,.99),"SUSPECTED_ACCIDENT")
        self.assertFalse(self.verify.active)

    def test_repeat(self):
        self.assertEqual([self.verify.step(i,.7) for i in (0,.3,.6)][-1],"HIGH_CONFIDENCE_CANDIDATE")
        self.assertEqual(self.verify.step(.7,.8),"CONTINUING")

    def test_duration(self):
        for t in (0,.1,.2,2,5):
            self.assertNotEqual(self.verify.step(t,.99),"HIGH_CONFIDENCE_CANDIDATE")

    def test_support(self):
        flags=a.motion([dict(reliable=True,calibrated=True,acceleration_mps2=-7,
            stationary_seconds=5,abnormal_trajectory=True,occupancy="inside")],"HIGH")
        self.assertEqual(len(flags),5)
        self.assertEqual(self.verify.step(0,None,flags),"POTENTIAL_COLLISION")

    def test_recorded_context(self):
        self.assertFalse(a.recorded_motion("unrelated-upload"))
        for camera in ("camera01","camera02"):
            data=a.recorded_motion(camera)
            rows=next(iter(data.values()))
            self.assertTrue(a.nearby(rows,[{"box":[0,0,3840,2160]}]))
            self.assertFalse(a.nearby(rows,[]))

    def test_dedup(self):
        self.assertEqual(self.make()["id"],self.r["id"])

    def test_independent(self):
        self.assertNotEqual(self.make("second")["id"],self.r["id"])

    def test_sensor(self):
        self.api.post("/api/simulation/run",json={"mode":"ir","scenario":"missing-exit"})
        sensor=[r for r in e.records() if r["source"]=="sensor"]
        self.assertEqual(len(sensor),2)
        self.assertFalse(sensor[0]["evidence"])
        self.assertEqual(sensor[0]["verification"],"UNVERIFIED")

    def test_failure(self):
        item=simulate(Run(mode="radar",scenario="offline"))["incidents"][0]
        self.assertEqual(e.sensor_incident(item)["status"],"PENDING_VERIFICATION")

    def test_unknown_location(self):
        self.assertIsNone(self.r["location"])

    def test_location(self):
        loc=e.site(e.Location(location_id="example",road_name="Coordinate fixture",
               latitude=0,longitude=0,conflict_zone="synthetic"))
        self.assertIn("destination=",loc["navigation"])
        self.assertIsNone(e.location(None))

    def test_evidence(self):
        job=a.start(self.cfg)
        for _ in range(400):
            if job["state"] in ("complete","failed"):
                break
            time.sleep(.1)
        self.assertEqual(job["state"],"complete")
        self.assertEqual(len(job["incidents"]),1)
        key=job["incidents"][0]
        for name in a.FILES:
            response=self.api.get(f"/api/incidents/{key}/evidence/{name}")
            self.assertEqual(response.status_code,200)
            self.assertGreater(len(response.content),200)
        self.api.delete(f"/api/incidents/{key}/evidence")
        self.assertFalse(e.detail(key)["evidence"])

    def test_missing_evidence(self):
        self.assertEqual(self.api.get(self.url+"/evidence/annotated.jpg").status_code,404)

    def test_storage(self):
        self.assertEqual(e.records()[0],self.r)

    def test_restart(self):
        code="from backend import emergency as e;from pathlib import Path;e.DB=Path("+repr(str(e.DB))+");print(e.records()[0]['id'])"
        self.assertEqual(subprocess.check_output([sys.executable,"-c",code],text=True).strip(),self.r["id"])

    def test_verify(self):
        self.assertEqual(self.action("verify")["verification"],"OPERATOR_CONFIRMED")

    def test_reject(self):
        self.assertEqual(self.action("reject")["status"],"REJECTED")
        self.action("verify",409)

    def test_invalid(self):
        for action in ("sos","resolve","respond","acknowledge"):
            self.action(action,409)

    def test_dispatch(self):
        self.action("verify")
        self.assertTrue(self.action("sos")["notification"]["simulated"])

    def test_duplicate_sos(self):
        self.action("verify")
        self.assertEqual(self.action("sos"),self.action("sos"))

    def test_ack(self):
        self.action("verify")
        self.action("sos")
        self.assertEqual(self.action("acknowledge")["status"],"ACKNOWLEDGED")

    def test_resolve(self):
        for step in ("verify","sos","acknowledge","respond","resolve"):
            r=self.action(step)
        self.assertEqual(r["warning"],"MONITORING")
        self.assertEqual(r["status"],"RESOLVED")

    def test_warning(self):
        for action in ("defer","verify","sos","acknowledge"):
            self.assertEqual(self.action(action)["warning"],"SYSTEM_CAUTION")

    def test_report(self):
        self.assertIn(self.r["id"],self.api.get(self.url+"/report?download=true").text)
        self.assertEqual(self.api.get(self.url+"/report").json()["timeline"],self.r["timeline"])

    def test_validation(self):
        for body in ({"source":"../secret"},{"source":"sensor","threshold":2}):
            self.assertEqual(self.api.post("/api/accidents/analyze",json=body).status_code,422)
        self.assertEqual(self.api.post(self.url+"/verify",json={"operator":""}).status_code,422)

    def test_paths(self):
        for part in ("..%2Fsecret","secret.txt","%2E%2E%5Csecret"):
            self.assertNotEqual(self.api.get(self.url+"/evidence/"+part).status_code,200)

    def test_operator(self):
        self.assertEqual(TestClient(app).post(self.url+"/verify",json={"operator":"x"}).status_code,403)

    def test_cancel(self):
        with patch.object(a.video.pool,"submit"):
            job=a.start(self.cfg)
            self.api.post("/api/accidents/jobs/"+job["id"]+"/cancel")
            a.worker(self.cfg,job)
            self.assertEqual(job["state"],"cancelled")
            self.assertFalse(job["incidents"])
