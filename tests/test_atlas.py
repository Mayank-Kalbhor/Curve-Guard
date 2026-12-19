import unittest,tempfile,subprocess,sys,time
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from fastapi import HTTPException
import numpy as np
from backend.main import app
from backend import atlas_api as api,georisk as g,sentinel as s,planner as p,drive as d,emergency as e
from backend.atlas_store import records
from backend.sensors import Observation,ZONE

def fixture(*lines):
    data=dict(center=None,elements=[dict(id=i,tags={},geometry=[dict(lon=x/111195,lat=y/111195) for x,y in pts])
                                    for i,pts in enumerate(lines)])
    return g.screen(data,g.WEIGHTS)[1]

class Atlas(unittest.TestCase):
    def setUp(self):
        folder=tempfile.TemporaryDirectory(dir=e.TEMP)
        self.addCleanup(folder.cleanup)
        db=patch.object(e,"DB",Path(folder.name)/"test.db")
        db.start()
        self.addCleanup(db.stop)
        self.client=TestClient(app)
        self.rows=fixture([(0,0),(50,0),(50,50)])
        self.site={"point":[0.,0.],"id":"example","name":"Test"}

    def test_registered_fallback(self):
        for t,case,expected in [(1,"camera disconnected","radar"),(1.5,"device recovery","camera")]:
            s.exercise(case)
            observations=[Observation(observation_id=kind+side,device_id="demo-"+kind,
                vehicle_id=side+"1",source=kind,simulated=True,location_id=ZONE,approach=side,
                timestamp=t,speed_kmh=36,distance_m=40,direction="toward",length_m=4.5,
                length_estimated=True,reliable=True).model_dump() for side in "AB" for kind in ("camera","radar")]
            response=self.client.post("/api/risk/assess?session=sentinel-check",
                json=dict(timestamp=t,observations=observations))
            self.assertEqual(response.status_code,200,response.text)
            self.assertEqual({o["source"] for o in response.json()["observations"]},{expected})

    def test_straight(self):
        self.assertFalse(any("Sharp curve" in h["types"] for h in fixture([(0,0),(40,0),(80,0)])))

    def test_sharp(self):
        self.assertAlmostEqual(self.rows[0]["angle"],90,delta=.1)

    def test_hairpin(self):
        self.assertIn("Hairpin",fixture([(0,0),(50,0),(5,8)])[0]["types"])

    def test_loop(self):
        self.assertFalse(fixture([(0,0),(40,0),(40,40),(0,40),(0,0)]))

    def test_irregular(self):
        rows=fixture([(0,0),(40,0),(40.1,.1),(40,40)])
        self.assertEqual(sum("Sharp curve" in h["types"] for h in rows),1)

    def test_coordinates(self):
        self.assertEqual(self.client.post("/api/georisk/analyze",json={"lat":91}).status_code,422)

    def test_import(self):
        line=dict(type="Feature",geometry=dict(type="LineString",coordinates=[[0,0],[.01,0]]))
        result=self.client.post("/api/georisk/analyze",json=dict(mode="import",name="Fixture",geojson=dict(type="FeatureCollection",features=[line])))
        self.assertEqual(result.status_code,200)
        self.assertEqual(len(result.json()["hazards"]),2)

    def test_missing(self):
        self.assertIsNone(self.rows[0]["attributes"]["width"])
        self.assertIsNone(self.rows[0]["points"]["crashes"])

    def test_connectivity(self):
        rows=fixture([(0,0),(10,0)],[(10,0),(20,0)])
        self.assertEqual(len(rows),2)

    def test_junction(self):
        rows=fixture([(0,0),(10,0),(20,0)],[(10,0),(10,30)])
        self.assertEqual(sum("Intersection" in h["types"] for h in rows),1)

    def test_end(self):
        self.assertEqual(sum("Possible dead end" in h["types"] for h in self.rows),2)

    def test_score(self):
        for h in self.rows:
            self.assertTrue(0<=h["score"]<=100)
            self.assertLess(h["completeness"],100)
            self.assertAlmostEqual(sum(v or 0 for v in h["points"].values()),h["score"])

    def test_offline(self):
        with patch("requests.get",side_effect=AssertionError):
            result=g.analyze(g.Region())
        self.assertGreater(len(result["segments"]),100)

    def test_failure(self):
        with patch("backend.roads.requests.get",side_effect=g.roads.requests.Timeout),self.assertRaises(HTTPException):
            g.roads.search("Fixture")

    def test_tiers(self):
        req=p.Plan(region="x")
        self.assertEqual(len(p.options(self.rows[0],req)[0]),2)
        req.conditions=p.Conditions(power=True,network=True,evidence=True)
        self.assertEqual(len(p.options(self.rows[0],req)[0]),4)

    def test_budget(self):
        r=p.optimize(self.rows,p.Plan(region="x",budget=25000))
        self.assertLessEqual(r["spent"],25000)
        self.assertEqual(r["deferred"],2)
        self.assertEqual(len(set(x["id"] for x in r["rows"])),3)

    def test_zero(self):
        self.assertEqual(p.optimize(self.rows,p.Plan(region="x",budget=0))["spent"],0)

    def test_cost(self):
        with self.assertRaises(ValueError):
            p.Cost(install=-1,annual=0,protection=0)

    def test_register(self):
        spec=s.Device(id="cam",location="x",kind="camera")
        self.assertEqual(s.register(spec)["status"],"UNKNOWN")
        with self.assertRaises(HTTPException):
            s.register(spec)

    def test_timeout(self):
        s.register(s.Device(id="cam",location="x",kind="camera"))
        state=s.heartbeat(s.Beat(id="cam",connected=True,reliable=True,age=0),1)
        self.assertEqual(s.health(state,70),"OFFLINE")

    def test_obstruction(self):
        black=np.zeros((100,160,3),np.uint8)
        self.assertTrue(s.inspect_frames([black]*3)["obstructed"])
        self.assertNotIn("obstructed",s.inspect_frames([black]))

    def test_frozen(self):
        frame=np.random.default_rng(1).integers(0,256,(100,160,3),dtype=np.uint8)
        self.assertTrue(s.inspect_frames([frame]*4)["frozen"])
        self.assertFalse(s.inspect_frames([frame//2]*4,frame)["displaced"])
        self.assertFalse(s.inspect_frames([None])["connected"])

    def test_tamper(self):
        self.assertEqual(s.exercise("tamper switch")["devices"][0]["status"],"SUSPECTED_TAMPER")
        self.assertEqual(s.exercise("camera disconnected")["devices"][0]["status"],"OFFLINE")

    def test_radar(self):
        r=s.exercise("radar backup")
        self.assertEqual(r["fallback"],"radar backup")
        self.assertEqual(r["risk"],"HIGH")
        self.assertEqual(s.exercise("radar disconnected")["fallback"],"camera only")

    def test_association(self):
        r=s.exercise("radar backup")
        device=r["devices"][1]
        obs=Observation(**{k:v for k,v in r["observations"][0].items() if k in Observation.model_fields})
        for site,vehicle,t in [(ZONE,"different",0),("elsewhere","A1",0),(ZONE,"A1",5)]:
            self.assertFalse(s.usable(obs,site,"A",vehicle,r["time"]+t,device))

    def test_complete_failure(self):
        for name in ("complete failure","stale measurement"):
            r=s.exercise(name)
            self.assertEqual(r["risk"],"UNKNOWN")
            self.assertEqual(r["requested"]["A"]["mode"],"SYSTEM_CAUTION")

    def test_ack(self):
        self.assertIn("unverified",s.exercise("controller unacknowledged")["delivery"])

    def test_recovery(self):
        s.exercise("device recovery")
        self.assertTrue(any(x["recovered"] for x in records("device_event")))
        self.assertFalse(e.records())

    def test_restart(self):
        r=self.client.post("/api/georisk/analyze",json={}).json()
        self.client.post("/api/planner/optimize",json={"region":r["id"]})
        s.exercise("lens obstructed")
        code="from backend import emergency as e;from backend.atlas_store import records;e.DB="+repr(str(e.DB))+";assert all(records(k) for k in ['region','device_event','maintenance','device','plan']);print('ok')"
        self.assertIn(b"ok",subprocess.check_output([sys.executable,"-c",code]))

    def trip(self,a,b,**kw):
        return d.nearby(d.Trip(previous=d.Fix(lat=0,lon=a,time=0,accuracy=2),
            current=d.Fix(lat=0,lon=b,time=2,accuracy=2),**kw),[self.site])

    def test_gps(self):
        self.assertTrue(self.trip(.001,.0008)["hazards"][0]["alert"])

    def test_away(self):
        self.assertFalse(self.trip(.0008,.001)["hazards"][0]["alert"])

    def test_denied(self):
        self.assertFalse(self.trip(.001,.0008,simulated=False)["hazards"])

    def test_cooldown(self):
        self.assertFalse(self.trip(.001,.0008,notified={"example":1})["hazards"][0]["alert"])
