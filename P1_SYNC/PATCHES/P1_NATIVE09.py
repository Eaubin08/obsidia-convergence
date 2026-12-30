import sys,json,tempfile,os,shutil
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
MODULE="from copy import deepcopy\nimport hashlib,json,uuid\nfrom pathlib import Path\nfrom .native_transaction import Continuity,L5\nfrom .native_operations import sid\nfrom obsidia_p1_client_service_v1 import Refus\n\ndef require(c):\n    if not c: raise Refus(\"CHECKPOINT_REFUSED\",409)\n\nclass Adapter:\n    dry_run=False\n    def __init__(self,b,v,actor):\n        self.b,self.v,self.actor=b,v,actor\n    def read(self):\n        v,d=self.b.snapshot()\n        require(v==self.v)\n        return d[\"lot05\"]\n    def mutate(self,command,actor,fn):\n        require(command==\"checkpoint\" and actor==self.actor)\n        return self.b.mutate(self.v,command,lambda d:fn(d[\"lot05\"]))\n\ndef intent_ref(q,token):\n    require(isinstance(token,str) and len(token)==32 and all(c in \"0123456789abcdef\" for c in token))\n    return \"cp-\"+hashlib.sha256((sid(q)+token).encode()).hexdigest()\n\ndef checkpoint(s,q,e,expected,rid,token,summary,next_action):\n    ref=intent_ref(q,token)\n    b=Continuity(e)\n    v,d=b.snapshot()\n    r=d[\"lot05\"][\"runs\"][rid]\n    require(r[\"responsible_session\"]==sid(q) and L5.relation(d[\"lot05\"],r[\"chantier_id\"],sid(q))==\"ACTIVE_HERE\")\n    require(r[\"state\"] in (\"RUNNING\",\"PAUSED\"))\n    args={\"rid\":rid,\"summary\":summary,\"next_action\":next_action}\n    old=e.trouver(\"patrimoine_checkpoint_intent\",ref)\n    if old:\n        body=old[\"corps\"]\n        require(body[\"args\"]==args)\n        return inspect_intent(s,q,e,token)\n    require(v==expected)\n    root=Path.home()/\"P1_NATIVE_EVIDENCE\"/hashlib.sha256(q.org.encode()).hexdigest()\n    root.mkdir(parents=True,exist_ok=True)\n    out=root/(ref+\".json\")\n    require(not out.exists())\n    body={\"args\":args,\"path\":str(out),\"version\":v,\"state\":\"PENDING\",\"actor\":sid(q)}\n    e.ecrire(\"patrimoine_checkpoint_intent\",ref,body,attendu=0)\n    try:\n        L5.checkpoint(Adapter(b,v,sid(q)),rid,sid(q),str(out),summary,next_action)\n    except (L5.Refused,L5.StaleVersion) as exc:\n        raise Refus(\"CHECKPOINT_PENDING_REVIEW\",409) from exc\n    return inspect_intent(s,q,e,token)\n\ndef inspect_intent(s,q,e,token):\n    ref=intent_ref(q,token)\n    x=e.lire(\"patrimoine_checkpoint_intent\",ref)\n    body=x[\"corps\"]\n    require(body[\"actor\"]==sid(q))\n    v,d=Continuity(e).snapshot()\n    r=d[\"lot05\"][\"runs\"][body[\"args\"][\"rid\"]]\n    matches=[p for p in r[\"checkpoints\"] if p[\"path\"]==body[\"path\"]]\n    state=\"ATTACHED_VERIFIED\" if len(matches)==1 and L5.intact(matches[0]) else \"HOLD_INTEGRITY\" if matches else \"HOLD_ORPHAN\" if Path(body[\"path\"]).exists() else \"HOLD_NO_FILE\"\n    return {\"state\":state,\"version\":v,\"reference\":matches[0] if state==\"ATTACHED_VERIFIED\" else None,\"authority\":\"NONE\"}\n\nOPS={\n\"patrimoine.run.checkpoint\":(checkpoint,\"PILOTER\",(\"expected\",\"rid\",\"token\",\"summary\",\"next_action\"),()),\n\"patrimoine.run.checkpoint.etat\":(inspect_intent,\"LIRE\",(\"token\",),())\n}\n"
p=T/"p1_heritage_integration/native_checkpoints.py"
rt=T/"obsidia_p1_canonical_runtime_v1.py"
report={"status":"BLOCKED","release":"HOLD","checks":[]}
created=False
def check(n,c):
    if not c: raise AssertionError(n)
    report["checks"].append(n)
try:
    check("disk",shutil.disk_usage(T).free>4*1024**3)
    base=rt.read_bytes()
    check("native08_present",b"_NATIVE08_OPS" in base)
    check("target_absent",not p.exists())
    compile(MODULE,str(p),"exec")
    with p.open("x",encoding="utf-8") as f: f.write(MODULE)
    created=True
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_checkpoints import OPS
    check("no_collision",not set(OPS)&set(C.OPERATIONS))
    C.OPERATIONS.update(OPS)
    import subprocess
    check("fresh_native08",subprocess.run([sys.executable,"-B","-c","import obsidia_p1_canonical_runtime_v1; import obsidia_p1_client_service_v1 as C; assert 'patrimoine.run.creer' in C.OPERATIONS"],cwd=T).returncode==0)
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        db=Path(tmp)/"lab.db"
        svc=C.Service(db)
        try:
            org="org:native09"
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
            token=uuid.uuid4().hex
            kw=dict(rid=r,token=token,summary="lab checkpoint",next_action="continue")
            cp=mut("run.checkpoint",**kw)
            check("checkpoint_attached",cp["state"]=="ATTACHED_VERIFIED")
            check("replay",mut("run.checkpoint",**kw)["reference"]==cp["reference"])
            svc.fermer()
            svc=C.Service(db)
            a=svc.operateur(org,"actor:a")
            check("persisted_checkpoint",call("run.checkpoint.etat",token=token)["state"]=="ATTACHED_VERIFIED")
        finally: svc.fermer()
    suffix=b'\n# NATIVE09 run lifecycle\nfrom p1_heritage_integration.native_checkpoints import OPS as _NATIVE09_OPS\nif set(_NATIVE09_OPS) & set(S.OPERATIONS): raise RuntimeError("NATIVE09_COLLISION")\nRUNTIME_OPERATIONS.update(_NATIVE09_OPS)\nenregistrer_operations_canoniques()\n'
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
    (S/"REPORTS/NATIVE09.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
