import sys,json,tempfile,os,shutil
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
MODULE="from .native_operations import change,sid\nfrom .native_transaction import Continuity,L5\nfrom obsidia_p1_client_service_v1 import Refus\n\ndef require(c):\n    if not c: raise Refus(\"RUN_SCOPE_REFUSED\",409)\n\ndef active(d,q,cid):\n    require(L5.relation(d,cid,sid(q))==\"ACTIVE_HERE\")\n\ndef create(s,q,e,expected,campaign,steps_total):\n    def f(d):\n        active(d,q,d[\"campaigns\"][campaign][\"chantier_id\"])\n        require(type(steps_total) is int and 0<steps_total<=100000)\n        return L5.run_create(d,campaign,steps_total=steps_total,actor=sid(q))\n    return change(q,e,expected,\"run-create\",f)\n\ndef mutate(q,e,expected,rid,command,fn):\n    def f(d):\n        r=d[\"runs\"][rid]\n        active(d,q,r[\"chantier_id\"])\n        require(r[\"responsible_session\"] in (None,sid(q)))\n        return fn(d,r)\n    return change(q,e,expected,command,f)\n\ndef ready(s,q,e,expected,rid):\n    def f(d,r):\n        require(r[\"state\"]==\"DECLARED\")\n        return L5.transition(d,rid,\"READY\",sid(q),\"explicit preparation\",\"start\")\n    return mutate(q,e,expected,rid,\"run-ready\",f)\n\ndef start(s,q,e,expected,rid):\n    def f(d,r):\n        require(d[\"sessions\"][sid(q)][\"run\"] in (None,rid))\n        return L5.run_start(d,rid,sid(q),\"explicit start\",\"execute planned step\")\n    return mutate(q,e,expected,rid,\"run-start\",f)\n\ndef step(s,q,e,expected,rid,name):\n    def f(d,r):\n        require(r[\"state\"]==\"RUNNING\")\n        return L5.step(d,rid,sid(q),name)\n    return mutate(q,e,expected,rid,\"run-step\",f)\n\ndef pause(s,q,e,expected,rid):\n    def f(d,r):\n        require(r[\"state\"]==\"RUNNING\" and r[\"responsible_session\"]==sid(q))\n        return L5.transition(d,rid,\"PAUSED\",sid(q),\"explicit pause\",\"resume\")\n    return mutate(q,e,expected,rid,\"run-pause\",f)\n\ndef resume(s,q,e,expected,rid):\n    def f(d,r):\n        require(d[\"sessions\"][sid(q)][\"run\"] in (None,rid))\n        return L5.resume(d,sid(q),rid=rid)\n    return mutate(q,e,expected,rid,\"run-resume\",f)\n\ndef read(s,q,e,rid):\n    v,d=Continuity(e).snapshot()\n    return {\"version\":v,\"run\":L5.run_view(d[\"lot05\"],rid),\"authority\":\"NONE\"}\n\nOPS={\"patrimoine.run.\"+n:(f,\"LIRE\" if n==\"lire\" else \"PILOTER\",args,()) for n,f,args in [\n(\"creer\",create,(\"expected\",\"campaign\",\"steps_total\")),(\"preparer\",ready,(\"expected\",\"rid\")),(\"demarrer\",start,(\"expected\",\"rid\")),(\"etape\",step,(\"expected\",\"rid\",\"name\")),(\"pause\",pause,(\"expected\",\"rid\")),(\"reprendre\",resume,(\"expected\",\"rid\")),(\"lire\",read,(\"rid\",))]}\n"
p=T/"p1_heritage_integration/native_runs.py"
rt=T/"obsidia_p1_canonical_runtime_v1.py"
report={"status":"BLOCKED","release":"HOLD","checks":[]}
created=False
def check(n,c):
    if not c: raise AssertionError(n)
    report["checks"].append(n)
try:
    check("disk",shutil.disk_usage(T).free>4*1024**3)
    base=rt.read_bytes()
    check("native05_present",b"_NATIVE05_OPS" in base)
    check("target_absent",not p.exists())
    compile(MODULE,str(p),"exec")
    with p.open("x",encoding="utf-8") as f: f.write(MODULE)
    created=True
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_runs import OPS
    check("no_collision",not set(OPS)&set(C.OPERATIONS))
    C.OPERATIONS.update(OPS)
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        db=Path(tmp)/"lab.db"
        svc=C.Service(db)
        try:
            org="org:native08"
            svc.inscrire(org,"principal:a","actor:a",["LIRE","PILOTER","ORGANISER"])
            a=svc.operateur(org,"actor:a")
            def call(op,**kw): return svc.appeler(a,"patrimoine."+op,kw)["resultat"]
            def v(): return call("chantier.lister")["version"]
            def mut(op,**kw): return call(op,expected=v(),**kw)
            def denied(op,**kw):
                try: mut(op,**kw)
                except C.Refus: return True
                return False
            mut("chantier.creer",cid="LAB-A",name="A",objective="run lab")
            mut("session.declarer")
            mut("chantier.selectionner",cid="LAB-A")
            c=mut("campagne.creer",cid="LAB-A",mission="test")["id"]
            r=mut("run.creer",campaign=c,steps_total=2)["id"]
            check("premature_start_denied",denied("run.demarrer",rid=r))
            mut("run.preparer",rid=r)
            mut("run.demarrer",rid=r)
            check("step_one",mut("run.etape",rid=r,name="one")["done"]==1)
            check("duplicate_step",mut("run.etape",rid=r,name="one")["done"]==1)
            r2=mut("run.creer",campaign=c,steps_total=1)["id"]
            mut("run.preparer",rid=r2)
            check("active_run_preserved",denied("run.demarrer",rid=r2))
            mut("run.pause",rid=r)
            check("paused_step_denied",denied("run.etape",rid=r,name="two"))
            mut("run.reprendre",rid=r)
            check("resumed_progress",mut("run.etape",rid=r,name="two")["done"]==2)
            svc.fermer()
            svc=C.Service(db)
            a=svc.operateur(org,"actor:a")
            check("persisted_run",call("run.lire",rid=r)["run"]["state"]=="RUNNING")
        finally: svc.fermer()
    suffix=b'\n# NATIVE08 run lifecycle\nfrom p1_heritage_integration.native_runs import OPS as _NATIVE08_OPS\nif set(_NATIVE08_OPS) & set(S.OPERATIONS): raise RuntimeError("NATIVE08_COLLISION")\nRUNTIME_OPERATIONS.update(_NATIVE08_OPS)\nenregistrer_operations_canoniques()\n'
    check("runtime_unchanged",rt.read_bytes()==base)
    compile(base+suffix,str(rt),"exec")
    fd,tmp=tempfile.mkstemp(dir=rt.parent)
    try:
        with os.fdopen(fd,"wb") as f: f.write(base+suffix)
        os.replace(tmp,rt)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    report["status"]="PASS"
    report["operations"]=sorted(OPS)
except Exception as exc:
    report["error_type"]=type(exc).__name__
    if isinstance(exc,AssertionError): report["failed_check"]=str(exc)
    if created and p.read_text(encoding="utf-8")==MODULE: p.unlink()
finally:
    (S/"REPORTS/NATIVE08.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
