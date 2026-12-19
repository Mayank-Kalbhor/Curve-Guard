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
        r=self.api.post("/api/guided").json()
        self.assertEqual(r["related_risk"],"HIGH")
        self.assertEqual(r["id"],self.api.post("/api/guided").json()["id"])
        self.assertEqual(self.api.get("/api/overview").json()["pending"],1)
        path="/api/incidents/"+r["id"]+"/"
        payload={"operator":"trainer","categories":["medical"]}
        self.assertEqual(self.api.post(path+"sos",json=payload).status_code,409)
        for action in ["verify","sos","acknowledge","respond","resolve"]:
            result=self.api.post(path+action,json=payload)
            self.assertEqual(result.status_code,200,result.text)
        self.assertTrue(result.json()["notification"]["simulated"])
        self.assertEqual(self.api.get("/api/overview").json()["warnings"],{})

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
