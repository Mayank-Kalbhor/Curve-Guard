"""Rebuild deterministic Batch 1 examples and run the integration suite."""
import csv
import json
import unittest
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from .hybrid_demo import Run,simulate,MODES
from .hybrid_api import summary_path

OUT=summary_path.parents[1]

def save(name,records):
    path=OUT/name
    path.parent.mkdir(exist_ok=True)
    with path.open("w",encoding="utf8",newline="") as f:
        writer=csv.DictWriter(f,fieldnames=list(records[0]))
        writer.writeheader()
        writer.writerows(records)

def main():
    tests=unittest.defaultTestLoader.discover("tests")
    result=unittest.TextTestRunner(verbosity=2).run(tests)
    observations,events,incidents,runs=[],[],[],[]
    cases=[(m,"simultaneous") for m in MODES]
    cases.extend(("ir",s) for s in ("missing-exit","missed","ambiguous","duplicate","multiple","change-speed"))
    cases.extend(("radar",s) for s in ("near","separated","stopped","signal-loss","overspeed","away","multiple"))
    cases.extend(("camera+backup",s) for s in ("camera-failure","offline"))
    for mode,scenario in cases:
        data=simulate(Run(mode=mode,scenario=scenario))
        frames=data["frames"]
        labels=dict(mode=mode,scenario=scenario)
        for target,key in ((observations,"raw"),(events,"events"),(incidents,"incidents")):
            target.extend(labels|r for r in data[key])
        conflicts=[f for f in frames if f["risk"] in ("HIGH","MEDIUM")]
        runs.append(dict(**labels,frames=len(frames),high=sum(f["risk"]=="HIGH" for f in frames),
            medium=sum(f["risk"]=="MEDIUM" for f in frames),unknown=sum(f["risk"]=="UNKNOWN" for f in frames),
            first_conflict_warning_s=conflicts[0]["time"] if conflicts else None,
            final_warning=frames[-1]["lights"]["A"]["mode"],incident_count=len(data["incidents"])))
        if mode=="camera+ir":
            fig,axes=plt.subplots(2,1,figsize=(10,5),sharex=True,layout="constrained")
            ts=[f["time"] for f in frames]
            for side,label in (("A","Camera A"),("B","IR B · extrapolated")):
                axes[0].plot(ts,[next((o["distance_m"] for o in f["observations"] if o["approach"]==side),None)
                                 for f in frames],label=label,linewidth=2,linestyle="--" if side=="B" else "-")
            axes[0].axhspan(-12.5,0,alpha=.18,color="orange",label="Occupancy interval")
            axes[0].legend()
            axes[0].set_ylabel("Signed distance (m)")
            axes[0].set_title("Synthetic bend · simultaneous arrival")
            levels=["MONITORING","SYSTEM_CAUTION","ROAD_HAZARD","COLLISION_WARNING"]
            axes[1].step(ts,[levels.index(f["lights"]["A"]["mode"]) for f in frames],where="post",color="#b96503")
            axes[1].set_yticks(range(4),["Off","Caution","Hazard","Collision warning"])
            axes[1].set_xlabel("Elapsed seconds")
            for ax in axes:
                ax.set_xlim(0,8)
                ax.grid(alpha=.2)
            summary_path.parent.mkdir(exist_ok=True)
            fig.savefig(summary_path.parent/"timeline.png",dpi=150)
            plt.close(fig)
    save("hybrid/observations.csv",observations)
    save("sensors/ir_events.csv",events)
    save("sensors/radar_observations.csv",[o for o in observations if o["source"]=="radar"])
    save("incidents/suspected.csv",incidents)
    save("hybrid/scenarios.csv",runs)
    summary=dict(executed=result.testsRun,passed=result.testsRun-len(result.failures+result.errors+result.skipped),
        failed=[str(test) for test,_ in result.failures+result.errors],skipped=len(result.skipped),
        scenarios=len(runs),incident_records=len(incidents),observation_rows=len(observations))
    summary_path.write_text(json.dumps(summary,indent=2),encoding="utf8")
    print(summary)
    if not result.wasSuccessful():
        raise SystemExit(1)

if __name__=="__main__":
    main()
