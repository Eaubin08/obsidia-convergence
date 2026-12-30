import pathlib,hashlib,subprocess,sys,os,tempfile,zipfile,json,traceback,shutil
from pathlib import Path
BASE='e94d57f5c49a597d72f270dcfa298c7cb1abce12c169ac8ce280f060ede557b3'
MODULE='from __future__ import annotations\nimport hashlib,json\nfrom pathlib import Path\nfrom p1_heritage_integration import native_archive as A\nimport obsidia_p1_canonical_runtime_v1 as C\nimport obsidia_p1_scheduler_v1 as Q\nimport obsidia_p1_resources_v1 as R\n\ndef sha(data): return hashlib.sha256(data).hexdigest()\n\ndef canon(value: Any) -> bytes: return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")\n\ndef seal(body: dict[str, Any]) -> str: return sha(canon({k: v for k, v in body.items() if k != "sha256"}))\n\ndef sealed(body: dict[str, Any]) -> bool: return body.get("sha256") == seal(body)\n\ndef classify(o: dict[str, Any]) -> str:\n    s, out = o["state"], o["outcome"]\n    if s == "COMPLETED" or out == "DONE": return "realisee"\n    if out == "PARTIAL": return "partiellement_realisee"\n    if s == "PLANNED" or out == "NOT_DONE" or s == "FAILED": return "rejouable" if o["replay"] == "REPLAYABLE" else "non_rejouable_automatiquement"\n    if o["external"] and not o["expects"]: return "effet_externe_inconnu"\n    return "a_verifier"\n\ndef controle(s,q,e):\n    raw=Path(A.__file__).with_name(\'B02_ARCHIVE.json\').read_bytes()\n    if sha(raw)!=A.DIGEST: raise ValueError(\'ARCHIVE_HASH\')\n    expected={x[\'mission_ref\']+\':\'+x[\'etape\']:x for x in A.rows(json.loads(raw))}\n    found=set(); conflicts=[]\n    for obj in e.lister(\'resultat_metier\'):\n        b=obj[\'corps\']; key=obj[\'ref\']\n        if key not in expected: continue\n        x=expected[key]; found.add(key)\n        if obj[\'version\']!=1 or b.get(\'mission\')!=x[\'mission_ref\'] or any(b.get(k)!=v for k,v in x.items() if k!=\'mission_ref\'): conflicts.append(key)\n    g=A.graphe(s,q,e)\n    missing=sorted(set(expected)-found)\n    complete=not missing and not conflicts and g[\'coverage_complete\']\n    return {\'expected\':428,\'found\':len(found),\'missing\':missing,\'conflicts\':conflicts,\'archive_complete\':complete,\'closure_authorized\':False,\'release\':\'HOLD\',\'scheduler_graph\':Q.graphe(e),\'resources_estimate\':R.estimer([]),\'scope\':\'ARCHIVE_CONTROL_ONLY\',**C._non_sovereign()}\n\nOPS={\'patrimoine.archive.controle\':(controle,\'LIRE\',(),())}\n'
SUFFIX='\n# NATIVE03A: read-only archive control\nfrom p1_heritage_integration.native_control import OPS as _CONTROL_OPS\nif set(_CONTROL_OPS) & set(S.OPERATIONS):\n    raise RuntimeError("CONTROL_OPERATION_COLLISION")\nRUNTIME_OPERATIONS.update(_CONTROL_OPS)\nenregistrer_operations_canoniques()\n'
TEST="import sys,json\nfrom pathlib import Path\nimport obsidia_p1_client_service_v1 as S\nimport obsidia_p1_canonical_runtime_v1 as C\nfrom p1_heritage_integration import native_control as N\nsvc=S.Service(Path(sys.argv[1]))\ntry:\n    org='org:native03-lab'; actor='actor:archive'\n    svc.inscrire(org,'principal:native03:archive',actor,['LIRE','PILOTER']); svc.fixer_quotas(org,requetes_par_minute=5000,requetes_par_minute_par_identite=5000)\n    q=svc.operateur(org,actor)\n    def call(op,**kw): return svc.appeler(q,op,kw)['resultat']\n    a=call('patrimoine.archive.controle'); assert a['found']==0 and not a['archive_complete']\n    for i in range(107): call('patrimoine.archive.importer',lot=i)\n    b=call('patrimoine.archive.controle'); assert b['found']==428 and b['archive_complete'] and not b['closure_authorized']; assert b['resources_estimate']['etat']=='INCONNUE'; assert b['scheduler_graph']['blocs']==['*']\n    assert N.classify(dict(state='STARTED',outcome='UNKNOWN',external=True,expects=[],replay='MANUAL'))=='effet_externe_inconnu'\n    print(json.dumps({'empty':a['found'],'complete':b['found'],'closure':b['closure_authorized'],'resources':b['resources_estimate'],'scheduler':b['scheduler_graph']}))\nfinally: svc.fermer()\n"
def main():
    d=Path.home()/'Downloads'; r=Path.home()/'OBSIDIA_CONSOLIDATION_P1_TMP'; rt=r/'assembly/g1_g2_runtime_v1'; c=rt/'obsidia_p1_canonical_runtime_v1.py'; m=rt/'p1_heritage_integration/native_control.py'
    w=Path(tempfile.mkdtemp(prefix='P1_NATIVE_03A_',dir=d)); report={'status':'BLOCKED','release':'HOLD'}; changes=[]
    try:
        assert shutil.disk_usage(d).free>3*1024**3
        assert subprocess.check_output(['git','-C',str(r),'branch','--show-current'],text=True).strip()=='p1-real-usage-01'
        original=c.read_bytes(); suffix=SUFFIX.encode(); body=MODULE.encode()
        base=original[:-len(suffix)] if original.endswith(suffix) else original
        assert hashlib.sha256(base).hexdigest()==BASE,'CANONICAL_SOURCE_CHANGED'
        assert not m.exists() or m.read_bytes()==body,'MODULE_CONFLICT'
        patched=base+suffix
        compile(patched,str(c),'exec'); compile(body,str(m),'exec'); compile(TEST,'test','exec')
        (w/'canonical.before.py').write_bytes(original)
        if not m.exists():
            with m.open('xb') as f: f.write(body)
            changes.append((m,None,body))
        if original!=patched:
            assert c.read_bytes()==original
            c.write_bytes(patched); changes.append((c,original,patched))
        t=w/'test.py'; t.write_text(TEST,encoding='utf-8')
        p=subprocess.run([sys.executable,'-B',str(t),str(w/'lab')],cwd=rt,env={**os.environ,'PYTHONPATH':os.pathsep.join([str(rt),str(r)]),'PYTHONUTF8':'1'},capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
        report.update(stdout=p.stdout,stderr=p.stderr,returncode=p.returncode); print(p.stdout,p.stderr)
        assert p.returncode==0,'QUALIFICATION_FAILED'
        report['status']='NATIVE03A_ARCHIVE_CONTROL_PASS'
    except Exception:
        report['error']=traceback.format_exc(); print(report['error'])
        for p,b,a in reversed(changes):
            if p.exists() and p.read_bytes()==a:
                if b is None: p.unlink()
                else: p.write_bytes(b)
            else: report.setdefault('rollback_conflicts',[]).append(str(p))
    finally:
        dest=d/(w.name+'_RETOUR.zip')
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('REPORT.json',json.dumps(report,indent=2)); z.writestr('native_control.py',MODULE); z.writestr('test.py',TEST)
        print(report['status']); print(dest)
if __name__=='__main__': main()
