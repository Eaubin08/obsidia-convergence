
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
