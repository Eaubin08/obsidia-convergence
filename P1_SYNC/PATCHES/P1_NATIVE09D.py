import sys,json,tempfile,os,shutil
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
MODULE="import json\nfrom pathlib import Path\nfrom .native_checkpoints import require,intent_ref,inspect_intent\nfrom .native_transaction import Continuity,L5\nfrom .native_operations import sid\n\ndef recover(s,q,e,expected,token):\n    ref=intent_ref(q,token)\n    x=e.lire(\"patrimoine_checkpoint_intent\",ref)[\"corps\"]\n    require(x[\"actor\"]==sid(q))\n    status=inspect_intent(s,q,e,token)\n    if status[\"state\"]==\"ATTACHED_VERIFIED\": return status\n    require(status[\"state\"]==\"HOLD_ORPHAN\")\n    b=Continuity(e); v,d=b.snapshot()\n    require(v==expected==x[\"version\"])\n    p=Path(x[\"path\"])\n    require(p.stat().st_size<=1024*1024)\n    proof=L5.reference(p)\n    doc=json.loads(p.read_text(encoding=\"utf-8\"))\n    require(L5.intact(proof))\n    def f(data):\n        d=data[\"lot05\"]; r=d[\"runs\"][x[\"args\"][\"rid\"]]\n        require(r[\"responsible_session\"]==sid(q) and L5.relation(d,r[\"chantier_id\"],sid(q))==\"ACTIVE_HERE\")\n        require(doc[\"schema\"]==\"lot05/checkpoint/1\" and doc[\"run\"]==r[\"id\"] and doc[\"chantier\"]==r[\"chantier_id\"] and doc[\"session\"]==sid(q))\n        require(doc[\"state\"]==r[\"state\"] and doc[\"steps_done\"]==[z[\"name\"] for z in r[\"steps\"][\"done\"]])\n        require(doc[\"summary\"]==x[\"args\"][\"summary\"] and doc[\"next_action\"]==x[\"args\"][\"next_action\"])\n        require(doc[\"git_checkpoint\"] is None and not r[\"repository\"] and not r[\"worktree\"])\n        require(L5.intact(proof))\n        r[\"checkpoints\"].append(proof); r[\"next_action\"]=doc[\"next_action\"]\n    b.mutate(v,\"checkpoint-recover\",f)\n    return inspect_intent(s,q,e,token)\n\nOPS={\"patrimoine.run.checkpoint.recuperer\":(recover,\"PILOTER\",(\"expected\",\"token\"),())}\n"
p=T/"p1_heritage_integration/native_recovery.py"
rt=T/"obsidia_p1_canonical_runtime_v1.py"
report={"status":"BLOCKED","release":"HOLD","checks":[]}
created=False
def check(n,c):
    if not c: raise AssertionError(n)
    report["checks"].append(n)
try:
    check("disk",shutil.disk_usage(T).free>4*1024**3)
    base=rt.read_bytes()
    check("native09b_present",b"_NATIVE09B_OPS" in base)
    check("target_absent",not p.exists())
    compile(MODULE,str(p),"exec")
    with p.open("x",encoding="utf-8") as f: f.write(MODULE)
    created=True
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_recovery import OPS
    check("no_collision",not set(OPS)&set(C.OPERATIONS))
    C.OPERATIONS.update(OPS)
    import subprocess
    check("fresh_native08",subprocess.run([sys.executable,"-B","-c","import obsidia_p1_canonical_runtime_v1; import obsidia_p1_client_service_v1 as C; assert 'patrimoine.run.creer' in C.OPERATIONS"],cwd=T).returncode==0)
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        db=Path(tmp)/"lab.db"
        svc=C.Service(db)
        try:
            org="org:native09d"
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
            mut("run.preparer",rid=r)
            mut("run.demarrer",rid=r)
            import uuid
            from unittest.mock import patch
            from p1_heritage_integration import native_checkpoints as NC
            from p1_heritage_integration.native_transaction import L5
            token=uuid.uuid4().hex
            kw=dict(rid=r,token=token,summary="recovery lab",next_action="continue")
            with patch.object(NC.Adapter,"mutate",side_effect=L5.Refused("injected")):
                check("fault",denied("run.checkpoint",**kw))
            check("orphan",call("run.checkpoint.etat",token=token)["state"]=="HOLD_ORPHAN")
            cp=mut("run.checkpoint.recuperer",token=token)
            check("recovered",cp["state"]=="ATTACHED_VERIFIED")
            check("idempotent",mut("run.checkpoint.recuperer",token=token)["reference"]==cp["reference"])
            check("single_attachment",len(call("run.lire",rid=r)["run"]["checkpoints"])==1)
            svc.fermer()
            svc=C.Service(db)
            a=svc.operateur(org,"actor:a")
            check("persisted",call("run.checkpoint.etat",token=token)["state"]=="ATTACHED_VERIFIED")
        finally: svc.fermer()
    suffix=b'\n# NATIVE09D run lifecycle\nfrom p1_heritage_integration.native_recovery import OPS as _NATIVE09D_OPS\nif set(_NATIVE09D_OPS) & set(S.OPERATIONS): raise RuntimeError("NATIVE09D_COLLISION")\nRUNTIME_OPERATIONS.update(_NATIVE09D_OPS)\nenregistrer_operations_canoniques()\n'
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
    (S/"REPORTS/NATIVE09D.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
