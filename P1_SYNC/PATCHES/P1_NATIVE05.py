"""Native05: scoped service integration candidate, isolated qualification."""
import sys,json,tempfile,hashlib
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
MODULE='''from .native_transaction import Continuity,L5
from obsidia_p1_client_service_v1 import Refus
import hashlib

def sid(q):
    if not q.principal: raise Refus("IDENTITE_REQUISE",403)
    return "ses-"+hashlib.sha256(q.principal.encode()).hexdigest()[:32]

def change(q,e,expected,command,fn):
    try:
        return Continuity(e).mutate(expected,command,lambda d:fn(d["lot05"]))
    except (L5.Refused,L5.StaleVersion) as exc:
        raise Refus("CONTINUITE_REFUSEE",409) from exc

def lire(s,q,e):
    v,d=Continuity(e).snapshot()
    return {"version":v,"chantiers":L5.chantier_list(d["lot05"],session=sid(q)),"authority":"NONE"}

def creer(s,q,e,expected,cid,name,objective):
    return change(q,e,expected,"chantier-create",lambda d:L5.chantier_create(d,cid,name,objective))

def session(s,q,e,expected):
    return change(q,e,expected,"session-register",lambda d:L5.session_register(d,"script",sid=sid(q)))

def selection(s,q,e,expected,cid):
    return change(q,e,expected,"chantier-select",lambda d:L5.chantier_select(d,cid,sid(q),"explicit selection"))

def consulter(s,q,e,expected,cid):
    return change(q,e,expected,"chantier-consult",lambda d:L5.chantier_consult(d,cid,sid(q),"explicit consultation"))

def campagne(s,q,e,expected,cid,mission):
    def action(d):
        if L5.relation(d,cid,sid(q))!="ACTIVE_HERE": raise Refus("CHANTIER_NON_SELECTIONNE",409)
        return L5.campaign_create(d,cid,mission)
    return change(q,e,expected,"campaign-create",action)

OPS={
"patrimoine.chantier.lister":(lire,"LIRE",(),()),
"patrimoine.chantier.creer":(creer,"ORGANISER",("expected","cid","name","objective"),()),
"patrimoine.session.declarer":(session,"PILOTER",("expected",),()),
"patrimoine.chantier.selectionner":(selection,"PILOTER",("expected","cid"),()),
"patrimoine.chantier.consulter":(consulter,"PILOTER",("expected","cid"),()),
"patrimoine.campagne.creer":(campagne,"PILOTER",("expected","cid","mission"),())
}
'''
report={"release":"HOLD","checks":[],"status":"BLOCKED"}
p=T/"p1_heritage_integration/native_operations.py"
rt=T/"obsidia_p1_canonical_runtime_v1.py"
base=rt.read_bytes()
suffix=b'\n# NATIVE05 scoped continuity operations\nfrom p1_heritage_integration.native_operations import OPS as _NATIVE05_OPS\nif set(_NATIVE05_OPS) & set(S.OPERATIONS): raise RuntimeError("NATIVE05_COLLISION")\nRUNTIME_OPERATIONS.update(_NATIVE05_OPS)\nenregistrer_operations_canoniques()\n'
created=False
def check(n,c):
    assert c,n
    report["checks"].append(n)
try:
    assert hashlib.sha256(base).hexdigest()=="eed3302b684989024cefe4aabf37f2900bea5832bdc62d704401e961e391ae73","BASE_CHANGED"
    assert not p.exists(),"TARGET_EXISTS"
    compile(MODULE,str(p),"exec")
    with p.open("x",encoding="utf-8",newline="\n") as f: f.write(MODULE)
    created=True
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_operations import OPS
    assert not set(OPS)&set(C.OPERATIONS)
    C.OPERATIONS.update(OPS)
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        svc=C.Service(Path(tmp)/"lab.db")
        try:
            org="org:native05"
            for a,rights in [("actor:a",["LIRE","PILOTER","ORGANISER"]),("actor:b",["LIRE","PILOTER"]),("actor:r",["LIRE"])]:
                svc.inscrire(org,"principal:"+a,a,rights)
            a,b,r=[svc.operateur(org,"actor:"+x) for x in ("a","b","r")]
            def call(q,op,**kw): return svc.appeler(q,"patrimoine."+op,kw)["resultat"]
            def refuse(q,op,**kw):
                try: call(q,op,**kw)
                except C.Refus: return True
                return False
            def version(): return call(a,"chantier.lister")["version"]
            check("readonly_denied",refuse(r,"chantier.creer",expected=0,cid="LAB-A",name="A",objective="test"))
            for cid in ("LAB-A","LAB-B"): call(a,"chantier.creer",expected=version(),cid=cid,name=cid,objective="test")
            call(a,"session.declarer",expected=version())
            call(b,"session.declarer",expected=version())
            call(a,"chantier.selectionner",expected=version(),cid="LAB-A")
            call(a,"chantier.consulter",expected=version(),cid="LAB-B")
            check("active_preserved",any(x["id"]=="LAB-A" and x["relation"]=="ACTIVE_HERE" for x in call(a,"chantier.lister")["chantiers"]))
            check("other_principal_not_active",refuse(b,"campagne.creer",expected=version(),cid="LAB-A",mission="test"))
            check("stale_version_denied",refuse(a,"chantier.selectionner",expected=0,cid="LAB-B"))
            call(a,"campagne.creer",expected=version(),cid="LAB-A",mission="test")
            svc.inscrire("org:other","principal:other","actor:other",["LIRE"])
            check("org_isolation",not call(svc.operateur("org:other","actor:other"),"chantier.lister")["chantiers"])
        finally: svc.fermer()
    assert rt.read_bytes()==base
    compile(base+suffix,str(rt),"exec")
    rt.write_bytes(base+suffix)
    report["status"]="PASS"
    report["operations"]=sorted(OPS)
except Exception as exc:
    report["error_type"]=type(exc).__name__
    report["error"]=str(exc)[:300]
    if created and p.read_text(encoding="utf-8")==MODULE: p.unlink()
finally:
    out=S/"REPORTS/NATIVE05.json"
    out.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
