import sys,json,tempfile,os,shutil
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
MODULE="import hashlib\nfrom pathlib import Path\nfrom .native_operations import change,sid\nfrom .native_transaction import Continuity,L5\nfrom .native_checkpoints import require,intent_ref,Adapter\n\nclass PhysicalAdapter(Adapter):\n    def __init__(self,b,v,actor,command):\n        super().__init__(b,v,actor)\n        self.command=command\n    def mutate(self,command,actor,fn):\n        require(command==self.command and actor==self.actor)\n        return self.b.mutate(self.v,command,lambda d:fn(d[\"lot05\"]))\n\ndef owner(d,q,rid):\n    r=d[\"runs\"][rid]\n    require(r[\"responsible_session\"]==sid(q))\n    require(L5.relation(d,r[\"chantier_id\"],sid(q))==\"ACTIVE_HERE\")\n    return r\n\ndef heartbeat(s,q,e,expected,rid):\n    def f(d):\n        owner(d,q,rid)\n        return L5.heartbeat(d,rid,sid(q))\n    return change(q,e,expected,\"heartbeat\",f)\n\ndef physical(q,e,expected,rid,token,command,args,fn):\n    b=Continuity(e); v,d=b.snapshot()\n    r=owner(d[\"lot05\"],q,rid)\n    require(r[\"state\"] in (\"RUNNING\",\"PAUSED\"))\n    ref=intent_ref(q,token)\n    old=e.trouver(\"patrimoine_continuite_intent\",ref)\n    if old:\n        require(old[\"corps\"][\"args\"]==args and old[\"corps\"][\"command\"]==command and old[\"corps\"][\"rid\"]==rid)\n        return inspect(q,e,token)\n    require(v==expected)\n    root=Path.home()/\"P1_NATIVE_EVIDENCE\"/hashlib.sha256(q.org.encode()).hexdigest()\n    root.mkdir(parents=True,exist_ok=True)\n    out=root/(command+\"-\"+ref+\".json\")\n    require(not out.exists())\n    e.ecrire(\"patrimoine_continuite_intent\",ref,{\"rid\":rid,\"command\":command,\"args\":args,\"path\":str(out),\"actor\":sid(q),\"version\":v},attendu=0)\n    fn(PhysicalAdapter(b,v,sid(q),command),str(out))\n    return inspect(q,e,token)\n\ndef inspect(q,e,token):\n    x=e.lire(\"patrimoine_continuite_intent\",intent_ref(q,token))[\"corps\"]\n    require(x[\"actor\"]==sid(q))\n    v,d=Continuity(e).snapshot(); d=d[\"lot05\"]\n    refs=[h[\"document\"] for h in d[\"handoffs\"].values() if h[\"run\"]==x[\"rid\"]] if x[\"command\"]==\"handoff\" else d[\"runs\"][x[\"rid\"]][\"receipts\"]\n    matches=[p for p in refs if p[\"path\"]==x[\"path\"]]\n    state=\"ATTACHED_VERIFIED\" if len(matches)==1 and L5.intact(matches[0]) else \"HOLD_INTEGRITY\" if matches else \"HOLD_ORPHAN\" if Path(x[\"path\"]).exists() else \"HOLD_NO_FILE\"\n    return {\"state\":state,\"version\":v,\"reference\":matches[0] if state==\"ATTACHED_VERIFIED\" else None,\"authority\":\"NONE\"}\n\ndef status(s,q,e,token): return inspect(q,e,token)\n\ndef handoff(s,q,e,expected,rid,token,destination,next_action):\n    v,d=Continuity(e).snapshot()\n    target=d[\"lot05\"][\"sessions\"][destination]\n    require(destination!=sid(q) and target[\"state\"]==\"DECLARED\" and target[\"run\"] is None)\n    return physical(q,e,expected,rid,token,\"handoff\",{\"destination\":destination,\"next_action\":next_action},lambda st,out:L5.handoff(st,rid,sid(q),out,next_action,to_session=destination))\n\ndef accept(s,q,e,expected,hid):\n    def f(d):\n        h=d[\"handoffs\"][hid]; r=d[\"runs\"][h[\"run\"]]\n        require(h[\"to_session\"]==sid(q))\n        require(d[\"sessions\"][sid(q)][\"run\"] in (None,r[\"id\"]))\n        require(L5.relation(d,r[\"chantier_id\"],sid(q))==\"ACTIVE_HERE\")\n        require(L5.scope_check(d,sid(q))[\"verdict\"]!=\"REAL_COLLISION\")\n        return L5.resume(d,sid(q),hid=hid)\n    return change(q,e,expected,\"handoff-accept\",f)\n\ndef receipt(s,q,e,expected,rid,token,next_action):\n    # No caller-supplied PASS or arbitrary file paths. Partial receipt only.\n    return physical(q,e,expected,rid,token,\"receipt\",{\"next_action\":next_action},lambda st,out:L5.receipt(st,rid,sid(q),out,[],[],[\"qualification externe non attestee\"],next_action))\n\nOPS={\"patrimoine.run.\"+n:(f,\"LIRE\" if n==\"continuite.etat\" else \"PILOTER\",a,()) for n,f,a in [\n(\"heartbeat\",heartbeat,(\"expected\",\"rid\")),\n(\"passation.proposer\",handoff,(\"expected\",\"rid\",\"token\",\"destination\",\"next_action\")),\n(\"passation.accepter\",accept,(\"expected\",\"hid\")),\n(\"recu.partiel\",receipt,(\"expected\",\"rid\",\"token\",\"next_action\")),\n(\"continuite.etat\",status,(\"token\",))]}\n"
p=T/"p1_heritage_integration/native_handoff.py"
rt=T/"obsidia_p1_canonical_runtime_v1.py"
report={"status":"BLOCKED","release":"HOLD","checks":[]}
created=False
def check(n,c):
    if not c: raise AssertionError(n)
    report["checks"].append(n)
try:
    check("disk",shutil.disk_usage(T).free>4*1024**3)
    base=rt.read_bytes()
    check("native09_present",b"_NATIVE09_OPS" in base)
    check("target_absent",not p.exists())
    compile(MODULE,str(p),"exec")
    with p.open("x",encoding="utf-8") as f: f.write(MODULE)
    created=True
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_handoff import OPS
    check("no_collision",not set(OPS)&set(C.OPERATIONS))
    C.OPERATIONS.update(OPS)
    import subprocess
    check("fresh_native08",subprocess.run([sys.executable,"-B","-c","import obsidia_p1_canonical_runtime_v1; import obsidia_p1_client_service_v1 as C; assert 'patrimoine.run.creer' in C.OPERATIONS"],cwd=T).returncode==0)
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        db=Path(tmp)/"lab.db"
        svc=C.Service(db)
        try:
            org="org:native09b"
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
            h=mut("run.heartbeat",rid=r)
            check("heartbeat_native",h["run"]==r)
            token=uuid.uuid4().hex
            cp=mut("run.recu.partiel",rid=r,token=token,next_action="continue")
            check("partial_receipt_attached",cp["state"]=="ATTACHED_VERIFIED")
            body=json.loads(Path(cp["reference"]["path"]).read_text(encoding="utf-8"))
            check("no_false_completion",body["receipt"]["etat"]=="PARTIAL")
            check("replay",call("run.continuite.etat",token=token)["reference"]==cp["reference"])
            svc.fermer()
            svc=C.Service(db)
            a=svc.operateur(org,"actor:a")
            check("persisted_receipt",call("run.continuite.etat",token=token)["state"]=="ATTACHED_VERIFIED")
        finally: svc.fermer()
    suffix=b'\n# NATIVE09B run lifecycle\nfrom p1_heritage_integration.native_handoff import OPS as _NATIVE09B_OPS\nif set(_NATIVE09B_OPS) & set(S.OPERATIONS): raise RuntimeError("NATIVE09B_COLLISION")\nRUNTIME_OPERATIONS.update(_NATIVE09B_OPS)\nenregistrer_operations_canoniques()\n'
    check("runtime_unchanged",rt.read_bytes()==base)
    compile(base+suffix,str(rt),"exec")
    fd,tmp=tempfile.mkstemp(dir=rt.parent)
    try:
        with os.fdopen(fd,"wb") as f: f.write(base+suffix)
        os.replace(tmp,rt)
    finally:
        if os.path.exists(tmp): os.unlink(tmp)
    report["status"]="PASS"
    report["handoff_qualification"]="NOT_RUN"
    report["lot06_qualification"]="NOT_RUN"
    report["operations"]=sorted(OPS)
except Exception as exc:
    report["error_type"]=type(exc).__name__
    if isinstance(exc,AssertionError): report["failed_check"]=str(exc)
    if created and p.read_text(encoding="utf-8")==MODULE: p.unlink()
finally:
    (S/"REPORTS/NATIVE09B.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
