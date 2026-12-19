import unittest,tempfile,uuid
from pathlib import Path
from unittest.mock import patch
import cv2
from fastapi.testclient import TestClient
from backend.main import app
from backend import accidents as a,video

class CCTV(unittest.TestCase):
    def test_restrictions(self):
        for override in [{"source":"sensor"},{"source":"synthetic"},{"method":"motion"},{"hits":2},{"threshold":.1}]:
            with self.assertRaises(ValueError):
                a.Analysis(**(dict(source="egm",auto_demo=True,limit_seconds=9)|override))

    @unittest.skipUnless(a.weights_path().parent.name=="v2" and video.sources["egm"].exists(),"Needs R50 and EGM")
    def test_automatic(self):
        with tempfile.TemporaryDirectory(dir=video.TEMP) as tmp, patch.object(a.ledger,"DB",Path(tmp)/"local.db"), patch.object(a.ledger,"EVIDENCE",Path(tmp)/"media"),patch.object(video,"TEMP",Path(tmp)):
            cfg=a.Analysis(source="egm",auto_demo=True,limit_seconds=9)
            job=dict(id=uuid.uuid4().hex,cancel=False,timeline=[],incidents=[],events=[],synthetic=False,auto_demo=True)
            a.analyze(cfg,job)
            self.assertEqual(len(job["events"]),1)
            incident=a.ledger.detail(job["events"][0]["id"])
            self.assertEqual(incident["status"],"SIMULATED_DISPATCH")
            self.assertEqual(incident["verification"],"MODEL_TRIGGERED_UNVERIFIED")
            self.assertTrue(incident["notification"]["simulated"])
            self.assertFalse(incident["simulated"])
            self.assertEqual(incident["notification"]["delivery"],"LOCAL ONLY")
            self.assertGreaterEqual(len(incident["detections"]),3)
            self.assertGreaterEqual(incident["event_time_seconds"]-incident["detections"][0]["seconds"],.5)
            cap=cv2.VideoCapture(str(a.cctv.path(job)))
            try:
                self.assertEqual(int(cap.get(7)),job["frames"])
                self.assertTrue(cap.read()[0])
            finally:
                cap.release()
            job["state"]="complete"
            with patch.dict(a.jobs,{job["id"]:job}):
                self.assertEqual(TestClient(app).get("/api/accidents/jobs/"+job["id"]+"/playback",headers={"Range":"bytes=0-30"}).status_code,206)

