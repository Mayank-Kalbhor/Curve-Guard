"""Regenerate only Batch 3 results. Runs all regression tests offline."""
import json,tempfile,unittest
from pathlib import Path
from collections import Counter
from . import atlas_api as api,emergency as db,drive,sentinel,planner,georisk
from .atlas_store import records

def save(name,body):
    path=db.OUT/"release"/name
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(body,encoding="utf8",newline="")

def main():
    with tempfile.TemporaryDirectory(dir=db.TEMP) as temp:
        db.DB=Path(temp)/"atlas.db"
        db.EVIDENCE=Path(temp)/"media"
        tests=unittest.defaultTestLoader.discover("tests")
        result=unittest.TextTestRunner(verbosity=2).run(tests)
        data=georisk.analyze(georisk.Region())
        hazards=data["hazards"]
        save("georisk/roads.geojson",json.dumps(api.features(data),ensure_ascii=False))
        save("georisk/candidates.csv",api.csv_text(hazards))
        save("georisk/score_explanation.csv",api.csv_text([dict(id=h["id"],score=h["score"],**h["points"]) for h in hazards]))
        config=planner.Conditions(power=True,network=True,infrastructure=True)
        plans=[api.optimize(planner.Plan(region=data["id"],budget=n,conditions=config)) for n in (600000,1000000,0)]
        save("planner/optimization.json",json.dumps(plans,indent=2))
        save("planner/recommendations.csv",api.csv_text(plans[0]["rows"]))
        save("planner/deployment.txt",api.report(plans[0]))
        health=[]
        for case in sentinel.SCENARIOS:
            r=sentinel.exercise(case)
            health.append(dict(scenario=case,fallback=r["fallback"],risk=r["risk"],delivery=r["delivery"],
                               **{x["kind"]:x["status"] for x in r["devices"]}))
        save("infrastructure/device_health.csv",api.csv_text(health))
        save("infrastructure/maintenance_timeline.csv",api.csv_text(records("device_event")[::-1]))
        import cv2
        from .video import sources
        checks={}
        for camera,path in sources.items():
            if path.is_file():
                cap=cv2.VideoCapture(str(path))
                try:
                    checks[camera]=sentinel.inspect_frames([cap.read()[1] for _ in range(5)])
                finally:
                    cap.release()
        save("infrastructure/frame_checks.json",json.dumps(checks,indent=2))
        route=drive.route(data)
        trip=[]
        prev=None
        notified={}
        for i,(lon,lat) in enumerate(route["points"]):
            fix=drive.Fix(lat=lat,lon=lon,time=i,accuracy=1)
            state=drive.nearby(drive.Trip(current=fix,previous=prev,notified=notified),[route["site"]])
            near=next(iter(state["hazards"]),{})
            if near.get("alert"):
                notified[near["id"]]=i
            trip.append(dict(simulated=True,time=i,lon=lon,lat=lat,heading=state["heading"],
                             distance=near.get("distance"),alert=near.get("alert",False)))
            prev=fix
        save("drive/route.csv",api.csv_text(trip))
        summary=dict(executed=result.testsRun,passed=result.testsRun-len(result.failures+result.errors+result.skipped),
            failed=[str(case) for case,_ in result.errors+result.failures],skipped=len(result.skipped),
            source=data["credit"],snapshot=data["as_of"],ways=len(data["segments"]),candidates=len(hazards),
            types=Counter(t for h in hazards for t in h["types"]),score_range=[hazards[-1]["score"],hazards[0]["score"]],
            completeness=Counter(h["completeness"] for h in hazards),device_scenarios=len(health),
            gps_alerts=sum(x["alert"] for x in trip))
        nearby=[]
        for i,a in enumerate(hazards):
            for b in hazards[:i]:
                gap=georisk.distance(a["point"],b["point"])
                if gap<12:
                    nearby.append(dict(first=a["id"],second=b["id"],meters=round(gap,2)))
        summary.update(junctions=len(data["junctions"]),nearby_pairs=len(nearby),
                       distinct_points=len({tuple(h["point"]) for h in hazards}))
        save("georisk/nearby.json",json.dumps(nearby,indent=2))
        save("georisk/junctions.csv",api.csv_text(data["junctions"]))
        options=[]
        for label,conditions in [("No power",{}),("Power only",dict(power=True)),
                ("Serviced site with evidence requirement",dict(power=True,network=True,infrastructure=True,evidence=True))]:
            example=planner.optimize(hazards,planner.Plan(region=data["id"],count=1,
                conditions=planner.Conditions(**conditions)))
            options.append(dict(scenario=label,**example["rows"][0]))
        save("planner/comparison.csv",api.csv_text(options))
        save("georisk/test_summary.json",json.dumps(summary,indent=2))
        save("summary.json",json.dumps(summary,indent=2))
        print(summary)
        if not result.wasSuccessful():
            raise SystemExit(1)

if __name__=="__main__":
    main()
