import unittest
from functools import lru_cache
from fastapi.testclient import TestClient
from backend.main import app
from backend.sensors import BeamPair,Geometry,Observation
from backend.hybrid_demo import Run,simulate
from backend.hybrid import Controller,Snapshot

@lru_cache(None)
def demo(case="simultaneous",mode="radar"):
    return simulate(Run(mode=mode,scenario=case))

def frame(case="simultaneous",mode="radar",index=10):
    return demo(case,mode)["frames"][index]

class HybridTests(unittest.TestCase):
    def setUp(self):
        self.p=BeamPair("A",Geometry(spacing_m=6))
        self.p.trigger("outer",0)

    def test_speed(self):
        self.p.trigger("inner",.6)
        o=self.p.read(1.6)[0]
        self.assertAlmostEqual(o.speed_kmh,36)
        self.assertEqual(o.distance_m,30)
        self.assertIsNone(o.confidence)

    def test_direction(self):
        self.p.trigger("inner",1)
        self.assertTrue(self.p.read(1)[0].approaching)
        self.assertEqual(frame("away","ir")["observations"][0]["direction"],"away")

    def test_simultaneous(self):
        self.assertEqual(frame(mode="ir")["risk"],"HIGH")

    def test_separated(self):
        self.assertEqual(frame("separated")["risk"],"MONITOR")
        self.assertEqual(frame("separated",index=20)["risk"],"LOW")

    def test_near(self):
        self.assertEqual(frame("near")["risk"],"MEDIUM")

    def test_overspeed(self):
        self.assertEqual(frame("overspeed")["lights"]["A"]["mode"],"ROAD_HAZARD")

    def test_away(self):
        self.assertEqual(frame("away")["risk"],"LOW")

    def test_camera_ir(self):
        self.assertEqual(frame(mode="camera+ir")["risk"],"HIGH")

    def test_camera_radar(self):
        self.assertEqual(frame(mode="camera+radar")["risk"],"HIGH")

    def test_missing_trigger(self):
        self.assertEqual(self.p.read(6)[0].issue,"Missing trigger")

    def test_duplicate(self):
        self.p.trigger("outer",.01)
        self.assertEqual(self.p.fault,"Duplicate trigger")
        self.assertEqual(len(demo("duplicate","ir")["incidents"]),2)

    def test_premature_exit(self):
        self.p.trigger("inner",.6)
        self.p.trigger("exit",1)
        self.assertFalse(self.p.read(1)[0].reliable)

    def test_prolonged(self):
        engine=Controller("prolonged")
        raw=demo()["raw"][0].copy()
        raw.pop("as_of")
        raw["distance_m"]=-1
        raw["occupancy"]="inside"
        for t in (0,4):
            raw["timestamp"]=t
            f=engine.step(Snapshot(timestamp=t,observations=[Observation(**raw)]))
        self.assertIn("Prolonged",f["incidents"][0]["reason"])

    def test_unavailable(self):
        raw=demo()["raw"][0].copy()
        raw.pop("as_of")
        raw["speed_kmh"]=None
        self.assertFalse(Observation(**raw).at(0).reliable)

    def test_timestamp(self):
        self.p.trigger("inner",-1)
        self.assertEqual(self.p.fault,"Invalid timestamp")

    def test_ambiguous(self):
        self.p.trigger("outer",.2)
        self.assertEqual(self.p.fault,"Ambiguous matching")

    def test_disconnect(self):
        self.p.trigger("offline",1)
        self.assertFalse(self.p.read(2)[0].reliable)

    def test_stale(self):
        self.p.trigger("inner",1)
        self.assertFalse(self.p.read(1)[0].at(12).reliable)

    def test_backup(self):
        f=frame("camera-failure","camera+backup")
        self.assertTrue(all(o["backup"] for o in f["observations"]))
        self.assertEqual(f["risk"],"HIGH")

    def test_complete_failure(self):
        self.assertEqual(frame("offline","camera+backup")["risk"],"UNKNOWN")

    def test_stationary(self):
        self.assertIn("Stationary",frame("stopped",index=-1)["incidents"][0]["reason"])

    def test_exit_missing(self):
        self.assertIn("Exit unverified",frame("missing-exit","ir",-1)["incidents"][0]["reason"])

    def test_normal_exit(self):
        f=frame(mode="ir",index=-1)
        self.assertFalse(f["incidents"])
        self.assertEqual(f["lights"]["A"]["mode"],"MONITORING")

    def test_hold(self):
        for f in demo("stopped")["frames"][58:]:
            self.assertTrue(all(l["light"]!="OFF" for l in f["lights"].values()))

    def test_unrelated(self):
        data=demo()["raw"][0].copy()
        data.pop("as_of")
        data["location_id"]="RoundaboutHD01"
        with self.assertRaises(ValueError):
            Snapshot(timestamp=1,observations=[Observation(**data)])

    def test_multiple(self):
        self.assertEqual(len(frame("multiple")["observations"]),3)
        self.assertEqual(len(frame("multiple","ir",40)["observations"]),3)

    def test_loss(self):
        self.assertIn("Signal lost",frame("signal-loss",index=25)["incidents"][0]["reason"])

    def test_delayed_exit(self):
        self.assertIsNotNone(demo("change-speed","ir")["incidents"][0]["resolved_at"])

    def test_optional_exit(self):
        result=simulate(Run(mode="ir",exit_sensor=False))
        self.assertEqual(result["frames"][-1]["risk"],"UNKNOWN")

    def test_noise(self):
        config=Run(mode="radar",noise=.3)
        a=simulate(config)["raw"][0]
        self.assertNotEqual(a["distance_m"],45)
        self.assertEqual(a,simulate(config)["raw"][0])

    def test_api(self):
        client=TestClient(app)
        for url in ("ingestion/sources","sensors/status","simulation/scenarios","incidents/suspected"):
            self.assertEqual(client.get("/api/"+url).status_code,200)
        sample=demo()["raw"][0].copy()
        sample.pop("as_of")
        self.assertEqual(client.post("/api/ingestion/observation",json=sample).status_code,200)
        self.assertEqual(client.post("/api/ingestion/observation",json=sample).status_code,409)
        response=client.post("/api/risk/assess",json=dict(timestamp=0,observations=[sample]))
        self.assertEqual(response.json()["risk"],"UNKNOWN")
        self.assertEqual(client.post("/api/simulation/run",json={"spacing_m":-1}).status_code,422)
        self.assertEqual(client.post("/api/simulation/run",json={}).status_code,200)
