"""Run regression tests with an isolated store and export synthetic examples only."""
import csv,json,tempfile,unittest
from pathlib import Path
from . import emergency as e,accidents as a

def export():
    root=e.OUT/"emergency"
    root.mkdir(exist_ok=True)
    folder=e.OUT/"accidents"
    folder.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=e.TEMP) as tmp:
        e.DB=Path(tmp)/"suite.db"
        e.EVIDENCE=Path(tmp)/"media"
        suite=unittest.defaultTestLoader.discover("tests")
        result=unittest.TextTestRunner().run(suite)
        summary=dict(executed=result.testsRun,passed=result.testsRun-len(result.failures+result.errors+result.skipped),
            failures=[str(t) for t,_ in result.failures+result.errors],skipped=len(result.skipped),
            real_accident_model_tested=False)
        (root/"test_summary.json").write_text(json.dumps(summary,indent=2))
        if not result.wasSuccessful():
            raise SystemExit(1)
        e.DB=Path(tmp)/"example.db"
        e.EVIDENCE=e.OUT/"incidents/evidence"
        job=dict(id="batch2_example",incidents=[],cancel=False,timeline=[],synthetic=True)
        a.worker(a.Analysis(source="synthetic"),job)
        key=job["incidents"][0]
        for step in ("verify","sos","acknowledge","respond","resolve"):
            r=e.act(key,step,e.Decision(operator="synthetic-test",categories=["medical","police","fire-rescue"]))
        (root/"mock_notification.json").write_text(json.dumps(r["notification"],indent=2))
        (root/"example_report.txt").write_text(e.report(r),encoding="utf8")
        with (e.OUT/"incidents/response_timeline.csv").open("w",newline="",encoding="utf8") as f:
            writer=csv.DictWriter(f,fieldnames=["incident_id","at","state","operator","note"])
            writer.writeheader()
            writer.writerows(dict(incident_id=key,**x) for x in r["timeline"])
        with (folder/"inference.csv").open("w",newline="") as f:
            writer=csv.writer(f)
            writer.writerow(["provenance","seconds","scripted_score","state","real_model_score"])
            for x in job["timeline"]:
                writer.writerow(["synthetic",x["seconds"],x["boxes"][0]["score"],x["state"],None])
        (folder/"synthetic_evaluation.md").write_text(
            "# Batch 2 evaluation\n\nNo approved accident model was available. Zero real accident-model videos and zero real inference frames were evaluated. Candidate counts, false alarms, latency, throughput, hardware, threshold and accuracy metrics are unavailable for real inference. No independent ground truth was supplied.\n\n"
            f"The synthetic example used {len(job['timeline'])} scripted positive samples at score 0.90 with a 0.50 threshold. It produced one candidate at {r['event_time_seconds']} s. The CSV contains only synthetic inputs. Evidence ID {key}. This exercises application logic only.\n",encoding="utf8")
        print(summary,key,r["evidence"])

if __name__=="__main__":
    export()
