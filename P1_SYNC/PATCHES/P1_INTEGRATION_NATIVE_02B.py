"""Add native archive operations; qualify via existing service, no production store."""
import hashlib,json,os,shutil,subprocess,sys,tempfile,zipfile,traceback
from pathlib import Path
D=Path.home()/'Downloads'; R=Path.home()/'OBSIDIA_CONSOLIDATION_P1_TMP'; RT=R/'assembly/g1_g2_runtime_v1'
SHA='d23f0fe4556801809ec5f9ef5f3c54c12660f00722c42093b9e958363554ed16'
MODULE=r'''
"""Native archive observations, no mission or execution authority."""
import hashlib,json
import obsidia_p1_client_service_v1 as S
import obsidia_p1_canonical_runtime_v1 as C
STEPS=('inventorier','classer','comparer','proposer')
DIGEST='d23f0fe4556801809ec5f9ef5f3c54c12660f00722c42093b9e958363554ed16'
def rows(data):
    if len(data['lots'])!=107: raise ValueError('LOT_COUNT')
    result=[]
    for l in data['lots']:
        campaign=l['campagne']; archive=data[campaign]['sha256']; ref=f"archive:{campaign}:{l['lot']}:{archive}"
        if l['summary']['execution_authorized'] is not False: raise ValueError('AUTHORITY')
        for step in STEPS:
            v=l['steps'][step]
            result.append(dict(mission_ref=ref,etape=step,producteur='P1_NATIVE_HISTORICAL_EXPORT',version_producteur=l['mission_sha256'],entrees_effectives={'historical_input_sha256':v['entree_sha256'],'pair':l['pair']},sorties_effectives={'historical_step':v},provenance={'archive_sha256':archive,'b02_sha256':DIGEST,'historical_mission_ref':l['mission_ref'],'historical_mission_sha256':l['mission_sha256'],'summary':l['summary']},statut='ARCHIVE_OBSERVATION',contraintes=['NO_EXECUTION','NO_APPROVAL','NOT_A_LIVE_MISSION'],conditions_reutilisation=['Historical observation only'],conditions_invalidation=['Source or contract change requires review']))
    if len({(x['mission_ref'],x['etape']) for x in result})!=428: raise ValueError('COVERAGE')
    return result

def importer(svc,q,e,*,archive_hex,lot):
    if not isinstance(lot,int) or isinstance(lot,bool) or not 0<=lot<107: raise ValueError('LOT_RANGE')
    if len(archive_hex)>14000000: raise ValueError('SIZE')
    raw=bytes.fromhex(archive_hex)
    if hashlib.sha256(raw).hexdigest()!=DIGEST: raise ValueError('ARCHIVE_HASH')
    written=0; reused=0
    for kw in rows(json.loads(raw))[lot*4:lot*4+4]:
        key=kw['mission_ref']+':'+kw['etape']; old=e.trouver('resultat_metier',key)
        if old:
            body=old['corps']
            if old['version']!=1 or any(body.get(k)!=v for k,v in kw.items() if k!='mission_ref') or body.get('mission')!=kw['mission_ref']: raise S.Refus('ARCHIVE_CONFLICT',409)
            reused+=1
        else:
            C.op_resultat_enregistrer(svc,q,e,**kw); written+=1
    return {'written':written,'reused':reused,**C._non_sovereign()}

def graphe(svc,q,e):
    nodes=[]; edges=[]; groups={}
    for obj in e.lister('resultat_metier'):
        b=obj['corps']
        if b.get('statut')!='ARCHIVE_OBSERVATION' or b.get('provenance',{}).get('b02_sha256')!=DIGEST: continue
        if b['etape'] not in STEPS or obj['version']!=1: raise ValueError('ARCHIVE_STATE')
        groups.setdefault(b['mission'],{})[b['etape']]=obj['ref']
        nodes.append({'id':obj['ref'],'sha':obj['sha']})
    for g in groups.values():
        for a,b in zip(STEPS,STEPS[1:]):
            if b in g and a not in g: raise ValueError('MISSING_PREDECESSOR')
            if a in g and b in g: edges.append({'from':g[a],'to':g[b],'type':'DEPENDANCE_OBLIGATOIRE'})
    v=C.valider_graphe_generique(nodes,edges)
    return {'nodes':nodes,'edges':edges,'validation':v,'coverage_complete':len(nodes)==428 and len(groups)==107 and v['valide'],'scope':'HISTORICAL_ORDER_ONLY',**C._non_sovereign()}
OPS={'patrimoine.archive.importer':(importer,'PILOTER',('archive_hex','lot'),()),'patrimoine.archive.graphe':(graphe,'LIRE',(),())}
'''
# Avoid transferring a 13 MB payload through the service on every lot: use a single
# immutable archive resource installed with the module, verify it on every call.
MODULE=MODULE.replace('import hashlib,json','import hashlib,json\nfrom pathlib import Path').replace('*,archive_hex,lot','*,lot').replace("    if len(archive_hex)>14000000: raise ValueError('SIZE')\n    raw=bytes.fromhex(archive_hex)","    raw=Path(__file__).with_name('B02_ARCHIVE.json').read_bytes()").replace("('archive_hex','lot')","('lot',)")
TEST=r'''
import sys,json
from pathlib import Path
import obsidia_p1_client_service_v1 as S
import obsidia_p1_canonical_runtime_v1 as C
lab=Path(sys.argv[1]); mode=sys.argv[2]; svc=S.Service(lab)
try:
    org='org:native02-lab'; actor='actor:archive'
    if mode=='first':
        svc.inscrire(org,'principal:native02:archive',actor,['LIRE','PILOTER']); svc.fixer_quotas(org,requetes_par_minute=5000,requetes_par_minute_par_identite=5000)
    q=svc.operateur(org,actor)
    def call(op,**kw): return svc.appeler(q,op,kw)['resultat']
    total=0
    for i in (range(10) if mode=='first' else range(107)):
        r=call('patrimoine.archive.importer',lot=i); total+=r['written']; assert not r['execution_authorized']
    g=call('patrimoine.archive.graphe'); assert g['validation']['valide']; assert len(g['nodes'])==(40 if mode=='first' else 428); assert len(g['edges'])==(30 if mode=='first' else 321)
    assert total=={'first':40,'resume':388,'repeat':0}[mode]
    assert not svc.espace('org:native02-other',actor).lister('resultat_metier')
    print(json.dumps({'mode':mode,'written':total,'nodes':len(g['nodes']),'edges':len(g['edges']),'complete':g['coverage_complete']}))
finally: svc.fermer()
'''
def main():
    work=Path(tempfile.mkdtemp(prefix='P1_NATIVE_02B_',dir=D)); report={'status':'BLOCKED','release':'HOLD'}; changed=[]
    canonical=RT/'obsidia_p1_canonical_runtime_v1.py'; pkg=RT/'p1_heritage_integration'; module=pkg/'native_archive.py'; archive=pkg/'B02_ARCHIVE.json'; original=None; patched=None
    def run(args):
        p=subprocess.run([str(x) for x in args],cwd=RT,env={**os.environ,'PYTHONDONTWRITEBYTECODE':'1','PYTHONUTF8':'1','PYTHONPATH':os.pathsep.join([str(RT),str(R)])},capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=300)
        if p.returncode: raise RuntimeError(p.stdout+'\n'+p.stderr)
        return p.stdout.strip()
    try:
        assert run(['git','rev-parse','HEAD'])=='6f091febebfe0a17e1a74786629a75de64aa0cb0'
        assert run(['git','branch','--show-current'])=='p1-real-usage-01'
        assert shutil.disk_usage(D).free>6*1024**3 and pkg.is_dir()

        raw=(D/'P1_B02_CAPITALISATION.json').read_bytes(); assert hashlib.sha256(raw).hexdigest()==SHA
        original=canonical.read_bytes(); assert b'from p1_heritage_integration.native_archive' not in original
        patched=original+b'\n\n# NATIVE02: archive operations, existing service rights\nfrom p1_heritage_integration.native_archive import OPS as _ARCHIVE_OPS\nif set(_ARCHIVE_OPS) & set(S.OPERATIONS):\n    raise RuntimeError("ARCHIVE_OPERATION_COLLISION")\nRUNTIME_OPERATIONS.update(_ARCHIVE_OPS)\nenregistrer_operations_canoniques()\n'
        compile(patched,str(canonical),'exec'); compile(MODULE,str(module),'exec'); compile(TEST,'test','exec')
        (work/'canonical.before.py').write_bytes(original)
        for p,b in [(module,MODULE.encode()),(archive,raw)]:
            if p.exists() and p.read_bytes()!=b:
                raise RuntimeError('EXISTING_FILE_CONFLICT: '+str(p))
        for p,b in [(module,MODULE.encode()),(archive,raw)]:
            if p.exists():
                continue
            with p.open('xb') as f: f.write(b)
            changed.append((p,b))
        assert canonical.read_bytes()==original
        canonical.write_bytes(patched)
        test=work/'test.py'; test.write_text(TEST,encoding='utf-8'); report['checks']=[]
        for mode in ('first','resume','repeat'): report['checks'].append(json.loads(run([sys.executable,'-B',test,work/'lab',mode]).splitlines()[-1]))
        report['status']='CANONICAL_ARCHIVE_OPERATIONS_PASS'; report['remaining']=['LOT06','LIVE_SCHEDULER','RESOURCES','C04_FULL','C01_SERVICE_BINDING','B01_COMPLETE']; report['changed']={str(p.relative_to(R)):hashlib.sha256(b).hexdigest() for p,b in changed+[(canonical,patched)]}
    except Exception:
        report['error']=traceback.format_exc()
        if patched is not None and canonical.read_bytes()==patched: canonical.write_bytes(original)
        for p,b in changed:
            if p.exists() and p.read_bytes()==b: p.unlink()
    finally:
        zpath=D/(work.name+'_RETOUR.zip')
        with zipfile.ZipFile(zpath,'w',zipfile.ZIP_DEFLATED) as z: z.writestr('REPORT.json',json.dumps(report,indent=2)); z.writestr('native_archive.py',MODULE); z.writestr('test.py',TEST)
        print(report['status']); print(zpath)
if __name__=='__main__': main()
