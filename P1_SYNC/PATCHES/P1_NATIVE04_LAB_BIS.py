import json, tempfile, sys, traceback
from pathlib import Path
from datetime import datetime, timezone
D=Path.home()/"Downloads"
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
report={"release":"HOLD","scope":"isolated native lifecycle laboratory","checks":[]}
def check(name,condition):
    assert condition,name
    report["checks"].append(name)
try:
    from obsidia_p1_service_store_v1 import Magasin,Espace
    from p1_heritage_integration.native_transaction import Continuity,L5
    with tempfile.TemporaryDirectory(prefix="P1_NATIVE04_",dir=D) as tmp:
        db=Path(tmp)/"lab.db"
        def bridge():
            return Continuity(Espace(Magasin(db),"org:native04-lab","actor:lab",lambda:datetime.now(timezone.utc)))
        b=bridge()
        def mutate(name,fn):
            return b.mutate(b.snapshot()[0],name,lambda d:fn(d["lot05"]))
        mutate("chantier-create",lambda d:L5.chantier_create(d,"LAB-A","A","Qualification"))
        mutate("chantier-create",lambda d:L5.chantier_create(d,"LAB-B","B","Qualification"))
        session=mutate("session-register",lambda d:L5.session_register(d,"script"))
        sid=next(iter(b.snapshot()[1]["lot05"]["sessions"]))
        mutate("chantier-select",lambda d:L5.chantier_select(d,"LAB-A",sid,"qualification"))
        before=b.snapshot()[1]["lot05"]
        mutate("chantier-consult",lambda d:L5.chantier_consult(d,"LAB-B",sid,"qualification"))
        after=b.snapshot()[1]["lot05"]
        check("consultation_preserves_active_chantier",L5.relation(after,"LAB-A",sid)=="ACTIVE_HERE")
        check("active_relation_before",L5.relation(before,"LAB-A",sid)=="ACTIVE_HERE")
        b=bridge()
        check("reopened_storage",L5.relation(b.snapshot()[1]["lot05"],"LAB-A",sid)=="ACTIVE_HERE")
        mutate("campaign-create",lambda d:L5.campaign_create(d,"LAB-A","qualification"))
        check("campaign_persisted",len(b.snapshot()[1]["lot05"]["campaigns"])==1)
        report["version"]=b.snapshot()[0]
        report["status"]="PASS"
except Exception:
    report["status"]="BLOCKED"
    report["error"]=traceback.format_exc()
finally:
    p=S/"REPORTS"/"NATIVE04_LAB_BIS.json"
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
