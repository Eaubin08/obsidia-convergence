import sys, subprocess, tempfile, shutil, json, hashlib
from pathlib import Path
D=Path.home()/"Downloads"
S=Path(__file__).resolve().parents[1]
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
PIN="f1ad5a04f61e6085415a638c93a6f354745a2aa1"
report={"release":"HOLD","status":"BLOCKED","tooling_commit":PIN,"checks":[]}
def check(name,condition):
    if not condition: raise AssertionError(name)
    report["checks"].append(name)
try:
    check("disk_reserve",shutil.disk_usage(D).free>4*1024**3)
    with tempfile.TemporaryDirectory(prefix="P1_N07_",dir=D) as tmp:
        root=Path(tmp)/"tooling"
        subprocess.run(["git","init",str(root)],check=True,stdout=subprocess.DEVNULL)
        subprocess.run(["git","-C",str(root),"fetch","--depth=1","https://github.com/Eaubin08/obsidia-tooling.git",PIN],check=True)
        subprocess.run(["git","-C",str(root),"checkout","--detach","FETCH_HEAD"],check=True)
        check("pinned_commit",subprocess.check_output(["git","-C",str(root),"rev-parse","HEAD"],text=True).strip()==PIN)
        sys.path[:0]=[str(root),str(T)]
        from obsidia_tooling.harness import lot11_resources as R,lot12_scheduler as Q,lot12_obligations as O,lot14_io_optimizer as I
        from obsidia_p1_service_store_v1 import Magasin,Espace
        from datetime import datetime,timezone
        estimate=R.estimate_operation_resources(file_count=428,total_bytes=6490823)
        check("estimate_positive",estimate["estimated_ram_mb"]>0 and estimate["estimated_duration_sec"]>0)
        denied=Q.check_operation_admission(global_phase="P02",local_phase="P09",operation_nature="EDUCATION")
        check("phase_denied",denied["admitted"] is False)
        allowed=Q.check_operation_admission(global_phase="P01",local_phase="P01",operation_nature="AUDIT",mandate_allowed_natures=["AUDIT"])
        check("audit_compatible",allowed["admitted"] is True)
        def closure(store,expected):
            if not expected or set(store.get("obligations",{}))!=set(expected):
                return {"closure_allowed":False,"reason":"EXPECTED_REGISTER_INCOMPLETE"}
            return O.evaluate_closure_completeness(store)
        check("empty_register_denied",not closure({},[])["closure_allowed"])
        check("missing_obligation_denied",not closure({},["LAB-01"])["closure_allowed"])
        blocked=closure({"obligations":{"LAB-01":{"state":"ATTENDU","source_accessible":True}}},["LAB-01"])
        check("unresolved_denied",not blocked["closure_allowed"])
        raw="PASS 1\n"*100+"FAIL witness\n"
        io=I.optimize_io(raw_text=raw,returncode=1,mode="B")
        check("raw_preserved",io["raw_text"]==raw and io["raw_sha256"]==hashlib.sha256(raw.encode()).hexdigest())
        check("failure_preserved","FAIL witness" in io["output_text"])
        protected=I.optimize_io(raw_text=raw,mode="B",artifact_kind="contract")
        check("contract_preserved",protected["output_text"]==raw)
        result={"tooling_commit":PIN,"estimate":estimate,"phase_advice":allowed,"phase_refusal":denied,"closure":blocked,"io_metrics":io["metrics"],"authority":"NONE","release":"HOLD"}
        db=Path(tmp)/"lab.db"
        def space(): return Espace(Magasin(db),"org:native07","actor:lab",lambda:datetime.now(timezone.utc))
        e=space()
        e.ecrire("patrimoine_tooling","native07",result,attendu=0)
        check("canonical_persistence",space().lire("patrimoine_tooling","native07")["corps"]==result)
        report["results"]=result
        report["status"]="PASS_ISOLATED"
except Exception as exc:
    report["error_type"]=type(exc).__name__
    if isinstance(exc,AssertionError): report["failed_check"]=str(exc)
finally:
    (S/"REPORTS/NATIVE07.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS_ISOLATED" else 1)
