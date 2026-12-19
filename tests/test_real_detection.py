import unittest
import tempfile
from unittest.mock import patch
from pathlib import Path
from backend import accidents as a, video, road_detector
from backend.incident_motion import Movement
from backend.fetch_accident import SHA,V2_SHA
from fastapi.testclient import TestClient
from backend.main import app

class MotionChecks(unittest.TestCase):
    def rows(self,x,calibrated=False):
        return [dict(track_id=str(i),box=[left,10,left+40,40],reliable=True,
                     calibrated=calibrated,**({"speed_kmh":10} if calibrated else {}))
                for i,left in enumerate((x,200))]

    def test_image_stop_and_proximity(self):
        m=Movement()
        events=[m.step(i/10,self.rows(min(168,i*14))) for i in range(26)]
        self.assertTrue(any(events))
        self.assertFalse(any("speed_kmh" in row for event in events for row in event))

    def test_proximity_alone(self):
        m=Movement()
        for i in range(45):
            self.assertFalse(m.step(i/10,self.rows(170)))

    def test_unreliable(self):
        m=Movement()
        for i in range(40):
            self.assertFalse(m.step(i/10,[dict(row,reliable=False) for row in self.rows(min(i*14,168))]))

    def test_motion_without_model(self):
        cfg=a.Analysis(source="camera01",method="motion",limit_seconds=.4)
        with patch.object(a,"model_status",side_effect=AssertionError):
            job=dict(cancel=False,timeline=[],incidents=[])
            a.analyze(cfg,job)
        self.assertEqual(job["frames"],6)
        self.assertEqual(job["method"],"motion")

    def test_overdue(self):
        m=Movement()
        for i in range(20):
            event=m.step(i/10,[dict(self.rows(10,True)[0],overdue_occupancy=True)])
        self.assertTrue(event)

    def test_bad_hash(self):
        with patch.object(a,"MODEL",video.TEMP/"missing"/"approved.onnx"):
            self.assertFalse(a.model_status()["available"])

    def test_decode(self):
        result=road_detector.decode([.75],[(.5,.5,.5,.5)],800,400)
        self.assertEqual(result,[dict(box=[200,100,400,200],score=.75)])

class RealWeights(unittest.TestCase):
    @unittest.skipUnless(a.weights_path().parent.name=="v2" and video.sources["egm"].exists(),"Install V2 and the EGM sample")
    def test_recorded_review(self):
        with tempfile.TemporaryDirectory(dir=video.TEMP) as tmp, patch.object(a.ledger,"DB",Path(tmp)/"recorded.db"), patch.object(a.ledger,"EVIDENCE",Path(tmp)/"media"):
            job=dict(cancel=False,timeline=[],incidents=[])
            a.analyze(a.Analysis(source="egm",limit_seconds=9),job)
            self.assertEqual(len(job["incidents"]),1)
            incident=a.ledger.detail(job["incidents"][0])
            self.assertEqual(incident["status"],"PENDING_VERIFICATION")
            self.assertFalse(incident["simulated"])
            self.assertIsNone(incident["notification"])
            self.assertEqual(incident["warning"],"SYSTEM_CAUTION")
            self.assertEqual(incident["evidence"],list(a.FILES))
            for action in ("verify","sos"):
                incident=a.ledger.act(incident["id"],action,a.ledger.Decision(operator="isolated-test",categories=["police"]))
            self.assertTrue(incident["notification"]["simulated"])

    @unittest.skipUnless(a.weights_path().exists(),"Install pinned model first")
    def test_real_forward(self):
        client=TestClient(app)
        status=client.get("/api/accidents/model-status").json()
        self.assertIn(status["sha256"],(SHA,V2_SHA))
        cfg=a.Analysis(source="camera02",method="detector",limit_seconds=.2)
        job=dict(cancel=False,timeline=[],incidents=[],samples=[])
        a.analyze(cfg,job)
        self.assertEqual(len(job["samples"]),3)
        self.assertTrue(all(0<=r["score"]<=1 for r in job["samples"]))
