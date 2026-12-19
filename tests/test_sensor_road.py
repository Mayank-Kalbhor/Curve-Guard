import unittest
from backend.main import app
from backend.control import replay
from backend.simulation import scenarios,simulate,preset
from fastapi.testclient import TestClient

class RoadSources(unittest.TestCase):
    def test_all_presets(self):
        for scene in [*scenarios,preset("Custom","",(120,72),(130,40))]:
            with self.subTest(name=scene.name):
                camera=simulate(scene)
                frames=simulate(scene,True)
                self.assertTrue(all(f["sensor"] for f in frames))
                self.assertEqual([f["lights"] for f in camera],[f["lights"] for f in frames])
                self.assertIsNone(frames[0]["cars"][0]["speed"])
                for i,track in enumerate(scene.tracks):
                    car=next(f["cars"][i] for f in frames if f["cars"][i]["position"]<=89)
                    if track.reliable:
                        self.assertAlmostEqual(car["ir_speed"],track.speed,places=2)
                    else:
                        self.assertEqual(car["radar"],"Offline")
                        self.assertIsNone(car["speed"])

    def test_prevention(self):
        frames=TestClient(app).get("/api/collision/brake?sensor=true").json()
        self.assertEqual(frames[70]["risk"],"HIGH")
        self.assertEqual(frames[70]["cars"][0]["edges"],[5,6])
        self.assertEqual(frames[-1]["phase"],"Collision prevented")
        for car in frames[-1]["cars"]:
            self.assertEqual(car["speed"],0)
            self.assertEqual(car["ir_speed"],36)
            self.assertGreater(car["position"],0)

    def test_impact(self):
        frames=replay("sensor")
        self.assertEqual(frames[50]["cars"][0]["edges"],[5])
        self.assertTrue(frames[154]["impact"])
        self.assertEqual(frames[154]["cars"][0]["speed"],0)

