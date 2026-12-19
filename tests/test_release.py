import unittest,tempfile,itertools
from pathlib import Path
from unittest.mock import patch
from fastapi.testclient import TestClient
from backend.main import app
from backend import emergency as e, planner as p, georisk as g, sentinel as s
from backend.atlas_store import records

class Release(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory(dir=e.TEMP)
        self.addCleanup(tmp.cleanup)
        db=patch.object(e,"DB",Path(tmp.name)/"local.db")
        db.start()
        self.addCleanup(db.stop)
        self.api=TestClient(app,headers={"x-curve-demo":"local-operator"})
        self.h=[dict(id=str(i),score=v,verified=True,survey={"traffic":8000},point=[0,i])
                for i,v in enumerate([65,43,25])]

    def test_routes(self):
        def endpoints(routes):
            for r in routes:
                if hasattr(r,"original_router"):
                    yield from endpoints(r.original_router.routes)
                else:
                    yield from ((r.path,m) for m in r.methods)
        pairs=list(endpoints(app.routes))
        self.assertEqual(len(pairs),len(set(pairs)))
        self.assertTrue(app.openapi()["paths"])

    def test_demo(self):
        from uuid import uuid4
        path="/api/collision/impact/"+str(uuid4())
        frames=self.api.get("/api/collision/impact").json()
        self.assertEqual(e.records(),[])
        self.assertEqual(frames[70]["warning"]["light"],"FLASHING_AMBER")
        self.assertFalse(frames[153]["impact"])
        self.assertTrue(frames[154]["impact"])
        self.assertTrue(all(c["position"]==-4 and c["speed"]==0 for c in frames[-1]["cars"]))
        r=self.api.post(path).json()
        self.assertTrue(r["notification"]["simulated"])
        self.assertEqual(r["event_time_seconds"],15.4)
        self.assertEqual(self.api.post(path).json()["id"],r["id"])
        self.assertEqual(len(e.records()),1)

    def test_prevention(self):
        frames=self.api.get("/api/collision/brake").json()
        self.assertTrue(all(not f["impact"] for f in frames))
        self.assertTrue(all(c["position"]>0 and c["speed"]==0 for c in frames[-1]["cars"]))
        self.assertEqual(frames[-1]["warning"]["light"],"OFF")
        self.assertEqual(e.records(),[])

    def test_sensor_review(self):
        from uuid import uuid4
        r=self.api.post("/api/collision/sensor/"+str(uuid4())).json()
        self.assertIsNone(r["notification"])
        self.assertEqual(r["status"],"PENDING_VERIFICATION")

    def test_archive(self):
        region=g.analyze(g.Region())
        self.assertTrue(region["junctions"])
        self.assertFalse(any(h["types"]==["Intersection"] for h in region["hazards"]))
        self.assertEqual(len({tuple(h["point"]) for h in region["hazards"]}),len(region["hazards"]))

    def test_hybrid(self):
        for traffic in [0,8000]:
            self.h[0]["survey"]["traffic"]=traffic
            req=p.Plan(region="demo",count=1,budget=295000,
                conditions=p.Conditions(power=True,network=True,infrastructure=True,evidence=True))
            plan=p.optimize(self.h,req)
            self.assertEqual(plan["rows"][0]["tier"],3)
            self.assertEqual(plan["spent"],200000+25000*3+20000)
            req.conditions.network=False
            self.assertEqual(p.optimize(self.h,req)["rows"][0]["tier"],2)

    def test_optimum(self):
        for budget in [0,20500,211000,330000,590000,950000]:
            req=p.Plan(region="demo",budget=budget,conditions=p.Conditions(power=True,network=True,evidence=True))
            plan=p.optimize(self.h,req)
            opts=itertools.product(*(p.options(h,req)[0] for h in self.h))
            best=max(sum(c["utility"] for c in opt) for opt in opts if sum(c["total"] for c in opt)<=budget)
            self.assertAlmostEqual(best,plan["utility"])
            self.assertEqual(len({r["id"] for r in plan["rows"]}),3)
            self.assertEqual(plan["spent"]+plan["remaining"],budget)
            self.assertGreaterEqual(plan["remaining"],0)

    def test_theft(self):
        s.register(s.Device(id="unit",kind="edge",location="test"))
        s.heartbeat(s.Beat(id="unit",theft_verified=True))
        self.assertEqual(s.heartbeat(s.Beat(id="unit",connected=True))["status"],"THEFT_CONFIRMED")
