import time
import unittest
import cv2
from fastapi.testclient import TestClient
from backend.main import app, v
from backend.simulation import assess, simulate, scenarios, Track, Scene

api=TestClient(app)

class Integration(unittest.TestCase):
    def test_endpoints(self):
        for endpoint in ("health","scenarios","test-results","model-metrics","simulation-summary","cameras","videos"):
            self.assertEqual(api.get("/api/"+endpoint).status_code,200)
        self.assertEqual(api.post("/api/simulate",json=scenarios[0].model_dump()).json()[150]["cars"][0]["phase"],"In zone")

    def test_scenarios(self):
        for scene,mode in zip(scenarios,["COLLISION_WARNING","MONITORING","COLLISION_WARNING","ROAD_HAZARD",
                "ROAD_HAZARD","ROAD_HAZARD","COLLISION_WARNING","MONITORING","SYSTEM_CAUTION","MONITORING"]):
            frames=simulate(scene)
            first=frames[0]
            self.assertTrue(all(c["position"]>first["camera"] for c in first["cars"]))
            self.assertGreater(first["camera"],first["signal"])
            if mode!="SYSTEM_CAUTION":
                self.assertEqual(first["warning"]["light"],"OFF")
            f=next((x for x in frames if x["warning"]["light"]!="OFF"),first)
            if scene==scenarios[-1]:
                self.assertEqual(f["time"],16)
                continue
            if mode in ("COLLISION_WARNING","ROAD_HAZARD"):
                for car in f["cars"]:
                    self.assertLessEqual(car["position"],f["camera"])
                    self.assertGreater(car["position"]-f["signal"],car["stop"])
            self.assertEqual(f["warning"]["mode"],mode)
            if mode=="COLLISION_WARNING":
                self.assertEqual([x["light"] for x in f["lights"].values()],["FLASHING_AMBER"]*2)
        for i,label in enumerate(["SHARP TURN","DEAD END","OVERSPEED"],3):
            self.assertIn(label,assess(scenarios[i],100*3.6/scenarios[i].tracks[0].speed)["warning"]["message"])
        self.assertEqual(assess(scenarios[-1],16)["risk"],"HIGH")
        self.assertEqual(assess(scenarios[2],9)["risk"],"MEDIUM")

    def test_zone(self):
        frames=simulate(scenarios[0])
        for f in frames:
            for c in f["cars"]:
                self.assertEqual(c["phase"]=="In zone",-12.5<=c["position"]<=0)
        self.assertEqual(frames[160]["risk"],"HIGH")
        self.assertEqual(frames[161]["risk"],"LOW")
        self.assertEqual(frames[163]["warning"]["light"],"OFF")

    def test_missing_stale_stationary_multiple(self):
        a=Track(side="A",speed=0,distance=-1)
        b=Track(side="B",speed=20,distance=20)
        for tracks in ([],[a],[a,b.model_copy(update={"age":2})]):
            self.assertEqual(assess(Scene(tracks=tracks))["risk"],"UNKNOWN")
        self.assertEqual(assess(Scene(tracks=[a,b,Track(side="A",distance=200,speed=12)]))["risk"],"HIGH")
        b.approaching=False
        self.assertEqual(assess(Scene(tracks=[a,b]))["risk"],"LOW")
        b.distance=-2
        b.speed=0
        self.assertEqual(assess(Scene(tracks=[a,b]))["risk"],"HIGH")

    def test_invalid(self):
        for body in ({},{"tracks":[{"side":"A","speed":-1,"distance":20}]}):
            self.assertEqual(api.post("/api/assess-risk",json=body).status_code,422)
        for name in ("bad.exe","bad.mp4"):
            self.assertGreaterEqual(api.post("/api/videos/upload",files={"file":(name,b"junk")}).status_code,400)
        self.assertEqual(api.post("/api/analysis/start",json={"source":"../bad"}).status_code,422)

    def test_real_upload(self):
        cap=cv2.VideoCapture(str(v.sources["camera01"]))
        path=v.TEMP/"test-input.mp4"
        out=cv2.VideoWriter(str(path),cv2.VideoWriter_fourcc(*"mp4v"),15,(1280,720))
        for _ in range(8):
            ok,image=cap.read()
            self.assertTrue(ok)
            out.write(cv2.resize(image,(1280,720)))
        cap.release()
        out.release()
        source=api.post("/api/videos/upload",files={"file":("test.mp4",path.read_bytes())}).json()
        def launch():
            return "/api/analysis/"+api.post("/api/analysis/start",json=source).json()["id"]
        url=launch()
        self.assertEqual(api.post(launch()+"/cancel").json()["state"],"cancelled")
        for _ in range(240):
            j=api.get(url+"/status").json()
            if j["state"] in ("failed","complete"):
                break
            time.sleep(1)
        print(j["device"],j["observations"],j["frames"])
        self.assertEqual(j["state"],"complete",j["error"])
        self.assertIs(v.model(),v.model())
        self.assertGreater(j["observations"],0)
        self.assertIn("uncalibrated",api.get(url+"/results").json()["measurements"])
        self.assertEqual(api.get("/api/media/"+j["id"],headers={"Range":"bytes=0-99"}).status_code,206)
