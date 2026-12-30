import sys,json
from pathlib import Path
import obsidia_p1_client_service_v1 as S
import obsidia_p1_canonical_runtime_v1 as C
from p1_heritage_integration import native_control as N
svc=S.Service(Path(sys.argv[1]))
try:
    org='org:native03-lab'; actor='actor:archive'
    svc.inscrire(org,'principal:native03:archive',actor,['LIRE','PILOTER']); svc.fixer_quotas(org,requetes_par_minute=5000,requetes_par_minute_par_identite=5000)
    q=svc.operateur(org,actor)
    def call(op,**kw): return svc.appeler(q,op,kw)['resultat']
    a=call('patrimoine.archive.controle'); assert a['found']==0 and not a['archive_complete']
    for i in range(107): call('patrimoine.archive.importer',lot=i)
    b=call('patrimoine.archive.controle'); assert b['found']==428 and b['archive_complete'] and not b['closure_authorized']; assert b['resources_estimate']['etat']=='INCONNUE'; assert b['scheduler_graph']['blocs']==['*']
    assert N.classify(dict(state='STARTED',outcome='UNKNOWN',external=True,expects=[],replay='MANUAL'))=='effet_externe_inconnu'
    print(json.dumps({'empty':a['found'],'complete':b['found'],'closure':b['closure_authorized'],'resources':b['resources_estimate'],'scheduler':b['scheduler_graph']}))
finally: svc.fermer()
