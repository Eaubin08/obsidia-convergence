import sys,json
from pathlib import Path
import obsidia_p1_client_service_v1 as S
import obsidia_p1_canonical_runtime_v1
from p1_heritage_integration.native_continuity import L6
svc=S.Service(Path(sys.argv[1]))
try:
    org='org:native03b-lab'; actor='actor:archive'
    svc.inscrire(org,'principal:native03b:archive',actor,['LIRE'])
    q=svc.operateur(org,actor)
    a=svc.appeler(q,'patrimoine.continuite.controle',{})['resultat']
    assert a['unknown_external_effect']=='effet_externe_inconnu' and not a['resume_authorized']
    o={'id':'lab','state':'ACTIVE'}; o['sha256']=L6.seal(o); assert L6.sealed(o); o['state']='OTHER'; assert not L6.sealed(o)
    assert L6.contradictions([{'id':'a','type':'PRINCIPALE','clauses':[{'key':'push','mode':'AUTORISE'}]},{'id':'b','type':'ADDENDUM','clauses':[{'key':'push','mode':'INTERDIT'}]}])
    print(json.dumps(a))
finally: svc.fermer()
