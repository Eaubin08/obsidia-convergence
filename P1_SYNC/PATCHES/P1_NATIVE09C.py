import sys,json,tempfile,os,shutil
from pathlib import Path
T=Path.home()/"OBSIDIA_CONSOLIDATION_P1_TMP"/"assembly/g1_g2_runtime_v1"
S=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(T))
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
    import obsidia_p1_client_service_v1 as C
    import obsidia_p1_canonical_runtime_v1
    from p1_heritage_integration.native_handoff import OPS
    from p1_heritage_integration.native_transaction import Continuity,L5
    from p1_heritage_integration.native_operations import sid
    check("installed",set(OPS)<=set(C.OPERATIONS))
    with tempfile.TemporaryDirectory(dir=Path.home()/"Downloads") as tmp:
        db=Path(tmp)/"lab.db"
        svc=C.Service(db)
        try:
            org="org:native09c"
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
            svc.inscrire(org,"principal:b","actor:b",["LIRE","PILOTER"])
            dest=svc.operateur(org,"actor:b")
            def destcall(op,**kw): return svc.appeler(dest,"patrimoine."+op,kw)["resultat"]
            destcall("session.declarer",expected=v())
            destcall("chantier.selectionner",expected=v(),cid="LAB-A")
            # Bind a real lab instruction using the native reference contract.
            instruction=Path(tmp)/"instruction.txt"
            instruction.write_text("Lab continuity qualification",encoding="utf-8")
            e=svc.espace(org,a.acteur)
            Continuity(e).mutate(v(),"lab-instruction",lambda d:d["lot05"]["campaigns"][c].update(instruction=L5.reference(instruction)))
            kw=dict(rid=r,token=uuid.uuid4().hex,summary="fault lab",next_action="continue")
            with patch.object(NC.Adapter,"mutate",side_effect=L5.Refused("injected")):
                check("write_then_failure",denied("run.checkpoint",**kw))
            check("orphan_detected",call("run.checkpoint.etat",token=kw["token"])["state"]=="HOLD_ORPHAN")
            check("orphan_replay_hold",mut("run.checkpoint",**kw)["state"]=="HOLD_ORPHAN")
            kw["token"]=uuid.uuid4().hex
            with patch.object(L5,"checkpoint",side_effect=L5.Refused("injected before write")):
                check("before_write_failure",denied("run.checkpoint",**kw))
            check("missing_file_detected",call("run.checkpoint.etat",token=kw["token"])["state"]=="HOLD_NO_FILE")
            token=uuid.uuid4().hex
            h=mut("run.passation.proposer",rid=r,token=token,destination=sid(dest),next_action="continue")
            check("handoff_attached",h["state"]=="ATTACHED_VERIFIED")
            hid=json.loads(Path(h["reference"]["path"]).read_text(encoding="utf-8"))["id"]
            check("source_accept_denied",denied("run.passation.accepter",hid=hid))
            destcall("run.passation.accepter",expected=v(),hid=hid)
            check("ownership_transferred",call("run.lire",rid=r)["run"]["responsible_session"]==sid(dest))
            check("old_owner_denied",denied("run.heartbeat",rid=r))
            try:
                destcall("run.passation.accepter",expected=v(),hid=hid)
            except C.Refus: report["checks"].append("double_accept_denied")
            else: raise AssertionError("double_accept_denied")
        finally: svc.fermer()
    report["status"]="PASS"
    report["handoff_qualification"]="PASS_ISOLATED"
    report["lot06_qualification"]="NOT_RUN"
    report["recovery"]="DETECTION_AND_HOLD_ONLY"
except Exception as exc:
    report["error_type"]=type(exc).__name__
    if isinstance(exc,AssertionError): report["failed_check"]=str(exc)
    pass
finally:
    (S/"REPORTS/NATIVE09C.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report))
sys.exit(0 if report["status"]=="PASS" else 1)
