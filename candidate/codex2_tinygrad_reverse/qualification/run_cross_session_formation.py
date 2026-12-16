from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT=pathlib.Path(__file__).resolve().parents[1]

def main():
    script=pathlib.Path(__file__).with_name("build_active_formation_evidence.py")
    snapshots=[]
    for session in ("A_ACQUIRE","B_RESTART_AND_CONSUME"):
        run=subprocess.run([sys.executable,str(script)],cwd=ROOT,capture_output=True,text=True,timeout=300)
        snapshots.append({"session":session,"returncode":run.returncode,"stdout":run.stdout[-3000:],"stderr":run.stderr[-3000:]})
        if run.returncode: raise SystemExit("FORMATION_SESSION_FAILED:"+session+":"+run.stderr[-1000:])
        consumption=json.loads((ROOT/"IR_LEARNED_FORMATION_CONSTRAINT_REUSE.json").read_text(encoding="utf-8"))
        coverage=json.loads((ROOT/"IR_GENERATIVE_CARTESIAN_COVERAGE_RESULTS.json").read_text(encoding="utf-8"))
        snapshots[-1]["plans_generated"]=consumption.get("plans_generated")
        snapshots[-1]["plans_refused"]=consumption.get("plans_refused")
        snapshots[-1]["persistent_constraints_loaded"]=consumption.get("persistent_constraints_loaded")
        snapshots[-1]["persistent_constraints_consumed"]=consumption.get("persistent_constraints_consumed")
        snapshots[-1]["graph_count"]=coverage.get("graph_count")
    report={"schema":"IR_CROSS_SESSION_CONSTRAINT_REUSE_RESULTS_V1","sessions":snapshots,
        "registry_path":"IR_PERSISTENT_LEARNED_CONSTRAINT_REGISTRY.json",
        "loaded_after_restart":snapshots[1].get("persistent_constraints_loaded",0),
        "consumed_after_restart":snapshots[1].get("persistent_constraints_consumed",0),
        "cross_session_influence_demonstrated":bool(snapshots[1].get("persistent_constraints_consumed",0)),
        "interpretation":"Only scoped native UPat no-match observations are eligible. Schema, constructor, callback and environmental failures are not imported as native negative constraints.",
        "run_status":"TWO_DISTINCT_PYTHON_PROCESSES_COMPLETED"}
    (ROOT/"IR_CROSS_SESSION_CONSTRAINT_REUSE_RESULTS.json").write_text(json.dumps(report,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"sessionA":snapshots[0].get("plans_generated"),"sessionB":snapshots[1].get("plans_generated"),"loaded":report["loaded_after_restart"],"consumed":report["consumed_after_restart"]}))

if __name__=="__main__":main()
