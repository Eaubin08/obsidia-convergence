import sys,json
from datetime import datetime,timezone
from pathlib import Path
from obsidia_p1_service_store_v1 import Magasin,Espace
from p1_heritage_integration.native_transaction import Continuity,ConstraintStore,L5,L6
m=Magasin(Path(sys.argv[1])); e=Espace(m,'org:03c-lab','actor:lab',lambda:datetime.now(timezone.utc)); b=Continuity(e)
mode=sys.argv[2]
if mode=='first':
    assert b.snapshot()[0]==0
    b.mutate(0,'chantier-create',lambda d:L5.chantier_create(d['lot05'],'LAB','Lab','Qualification'))
    L6.constraint_register(ConstraintStore(b,1),'LAB','INTERDICTION','push','CHANTIER','LAB',e.auteur)
    assert b.snapshot()[0]==2
elif mode=='resume':
    v,d=b.snapshot(); assert v==2 and 'LAB' in d['lot05']['chantiers']
    assert len(d['lot06']['constraints'])==1
    assert L6.constraint_check(d['lot06'],'LAB',None,'push')['verdict']=='FORBIDDEN'
    try: b.mutate(1,'stale',lambda d:None)
    except L5.StaleVersion: pass
    else: raise AssertionError('stale accepted')
    try: b.mutate(2,'bad',lambda d:d['lot06']['constraints'].clear() or (_ for _ in ()).throw(ValueError('abort')))
    except ValueError: pass
    assert b.snapshot()[0]==2 and len(b.snapshot()[1]['lot06']['constraints'])==1
    other=Continuity(Espace(m,'org:other','actor:other',lambda:datetime.now(timezone.utc)))
    assert other.snapshot()[0]==0
    assert len(e.versions('patrimoine_continuite','registre'))==2
print(json.dumps({'mode':mode,'version':b.snapshot()[0],'status':'PASS'}))
