import sys,json,tempfile,os,shutil
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
MODULE="from .native_transaction import Continuity,L5,L6\nfrom .native_operations import sid\nfrom .native_checkpoints import require\n\nclass Adapter:\n    dry_run=False\n    def __init__(self,b,v,actor):\n        self.b,self.v,self.actor=b,v,actor\n    def snapshot(self):\n        v,d=self.b.snapshot()\n        require(v==self.v)\n        return d\n    def registry(self): return self.snapshot()[\"lot05\"]\n    def read(self): return self.snapshot()[\"lot06\"]\n    def mutate(self,command,actor,fn):\n        require(command==\"operation-start\" and actor==self.actor)\n        return self.b.mutate(self.v,command,lambda d:fn(d[\"lot06\"]))\n\ndef plan(s,q,e,expected,rid,intention):\n    b=Continuity(e); v,d=b.snapshot()\n    require(v==expected)\n    r=d[\"lot05\"][\"runs\"][rid]\n    require(r[\"responsible_session\"]==sid(q) and L5.relation(d[\"lot05\"],r[\"chantier_id\"],sid(q))==\"ACTIVE_HERE\")\n    require(isinstance(intention,str) and 0<len(intention)<=2048)\n    return L6.operation_start(Adapter(b,v,sid(q)),rid,sid(q),intention,\"P1_PLAN\",[],replay=\"MANUAL\",planned=True)\n\ndef read(s,q,e,rid):\n    v,d=Continuity(e).snapshot()\n    r=d[\"lot05\"][\"runs\"][rid]\n    rows=[L6.operation_status(d[\"lot06\"],k) for k,o in d[\"lot06\"][\"operations\"].items() if o[\"run\"]==rid]\n    return {\"version\":v,\"operations\":rows,\"authority\":\"NONE\",\"execution\":\"NOT_GRANTED\"}\n\nOPS={\"patrimoine.operation.planifier\":(plan,\"PILOTER\",(\"expected\",\"rid\",\"intention\"),()),\"patrimoine.operation.lister\":(read,\"LIRE\",(\"rid\",),())}\n"
p=T/"p1_heritage_integration/native_lot06.py"
rt=T/"obsidia_p1_canonical_runtime_v1.py"
report={"status":"BLOCKED","release":"HOLD","checks":[]}
created=False
def check(n,c):
    if not c: raise AssertionError(n)
    report["checks"].append(n)
try:
    check("disk",shutil.disk_usage(T).free>4*1024**3)
    base=rt.read_bytes()
    check("native09d_present",b"_NATIVE09D_OPS" in base)
    check("target_absent",not p.exists())
    compile(MODULE,str(p),"exec")
    with p.open("x",encoding="utf-8") as f: f.write(MODULE)
    created=True
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_lot06 import OPS
    check("no_collision",not set(OPS)&set(C.OPERATIONS))
    C.OPERATIONS.update(OPS)
    import subprocess
    check("fresh_native08",subprocess.run([sys.executable,"-B","-c","import obsidia_p1_canonical_runtime_v1; import obsidia_p1_client_service_v1 as C; assert 'patrimoine.run.creer' in C.OPERATIONS"],cwd=T).returncode==0)
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        db=Path(tmp)/"lab.db"
        svc=C.Service(db)
        try:
            org="org:native09e"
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
            o=mut("operation.planifier",rid=r,intention="lab operation")
            check("native_planned",o["state"]=="PLANNED")
            rows=call("operation.lister",rid=r)["operations"]
            check("native_classification",len(rows)==1 and rows[0]["classification"]=="non_rejouable_automatiquement")
            svc.fermer()
            svc=C.Service(db)
            a=svc.operateur(org,"actor:a")
            check("persisted_operation",call("operation.lister",rid=r)["operations"][0]["id"]==o["id"])
        finally: svc.fermer()
    suffix=b'\n# NATIVE09E run lifecycle\nfrom p1_heritage_integration.native_lot06 import OPS as _NATIVE09E_OPS\nif set(_NATIVE09E_OPS) & set(S.OPERATIONS): raise RuntimeError("NATIVE09E_COLLISION")\nRUNTIME_OPERATIONS.update(_NATIVE09E_OPS)\nenregistrer_operations_canoniques()\n'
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
    (S/"REPORTS/NATIVE09E.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
