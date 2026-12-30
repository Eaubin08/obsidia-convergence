
"""Native archive observations, no mission or execution authority."""
import hashlib,json
from pathlib import Path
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

def importer(svc,q,e,*,lot):
    if not isinstance(lot,int) or isinstance(lot,bool) or not 0<=lot<107: raise ValueError('LOT_RANGE')
    raw=Path(__file__).with_name('B02_ARCHIVE.json').read_bytes()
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
OPS={'patrimoine.archive.importer':(importer,'PILOTER',('lot',),()),'patrimoine.archive.graphe':(graphe,'LIRE',(),())}
