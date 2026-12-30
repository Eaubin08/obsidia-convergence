import os,sys,subprocess,tempfile,zipfile,json,traceback,hashlib,shutil
from pathlib import Path
MODULE='"""Internal continuity storage bridge; not an authority or public mutation API."""\nfrom copy import deepcopy\nfrom .native_continuity import L6\nL5=L6.L5\nGENRE=\'patrimoine_continuite\'\nREF=\'registre\'\nclass Continuity:\n    def __init__(self, espace): self.e=espace\n    def snapshot(self):\n        x=self.e.trouver(GENRE,REF)\n        d=deepcopy(x[\'corps\']) if x else {\'lot05\':deepcopy(L5.EMPTY),\'lot06\':L6.Store.empty(None)}\n        self.validate(d)\n        return (x[\'version\'] if x else 0),d\n    @staticmethod\n    def validate(d):\n        if d[\'lot05\'][\'schema\']!=L5.SCHEMA or d[\'lot06\'][\'schema\']!=L6.SCHEMA: raise ValueError(\'SCHEMA\')\n        bad=L5.problems(d[\'lot05\'])\n        if bad: raise L5.Refused(str(bad))\n        L6.Store.check_objects(None,d[\'lot06\'])\n    def mutate(self, expected, command, fn):\n        v,d=self.snapshot()\n        if v!=expected: raise L5.StaleVersion(\'VERSION\')\n        before=deepcopy(d); result=fn(d)\n        self.validate(d)\n        if d!=before:\n            for k in (\'lot05\',\'lot06\'):\n                if d[k]!=before[k]: d[k][\'journal\'].append({\'at\':L5.stamp(),\'command\':command,\'actor\':self.e.auteur})\n            self.e.ecrire(GENRE,REF,d,attendu=v)\n        return result\nclass ConstraintStore:\n    """Narrow LOT06 protocol for constraint registration only; no file effects."""\n    def __init__(self, bridge, expected): self.bridge=bridge; self.expected=expected\n    def registry(self): return self.bridge.snapshot()[1][\'lot05\']\n    def mutate(self, command, actor, fn):\n        if command!=\'constraint-register\' or actor!=self.bridge.e.auteur: raise L5.Refused(\'SCOPE\')\n        return self.bridge.mutate(self.expected,command,lambda d:fn(d[\'lot06\']))\n'
TEST="import sys,json\nfrom datetime import datetime,timezone\nfrom pathlib import Path\nfrom obsidia_p1_service_store_v1 import Magasin,Espace\nfrom p1_heritage_integration.native_transaction import Continuity,ConstraintStore,L5,L6\nm=Magasin(Path(sys.argv[1])); e=Espace(m,'org:03c-lab','actor:lab',lambda:datetime.now(timezone.utc)); b=Continuity(e)\nmode=sys.argv[2]\nif mode=='first':\n    assert b.snapshot()[0]==0\n    b.mutate(0,'chantier-create',lambda d:L5.chantier_create(d['lot05'],'LAB','Lab','Qualification'))\n    L6.constraint_register(ConstraintStore(b,1),'LAB','INTERDICTION','push','CHANTIER','LAB',e.auteur)\n    assert b.snapshot()[0]==2\nelif mode=='resume':\n    v,d=b.snapshot(); assert v==2 and 'LAB' in d['lot05']['chantiers']\n    assert len(d['lot06']['constraints'])==1\n    assert L6.constraint_check(d['lot06'],'LAB',None,'push')['verdict']=='FORBIDDEN'\n    try: b.mutate(1,'stale',lambda d:None)\n    except L5.StaleVersion: pass\n    else: raise AssertionError('stale accepted')\n    try: b.mutate(2,'bad',lambda d:d['lot06']['constraints'].clear() or (_ for _ in ()).throw(ValueError('abort')))\n    except ValueError: pass\n    assert b.snapshot()[0]==2 and len(b.snapshot()[1]['lot06']['constraints'])==1\n    other=Continuity(Espace(m,'org:other','actor:other',lambda:datetime.now(timezone.utc)))\n    assert other.snapshot()[0]==0\n    assert len(e.versions('patrimoine_continuite','registre'))==2\nprint(json.dumps({'mode':mode,'version':b.snapshot()[0],'status':'PASS'}))\n"
BASE='f2b084c92f2d9c3c6ee019769455532e84c8d0a6b93b2a5afbd69c2002c893b7'
def main():
    d=Path.home()/'Downloads'; r=Path.home()/'OBSIDIA_CONSOLIDATION_P1_TMP'; rt=r/'assembly/g1_g2_runtime_v1'; pkg=rt/'p1_heritage_integration'; target=pkg/'native_transaction.py'
    w=Path(tempfile.mkdtemp(prefix='P1_NATIVE_03C_',dir=d)); report={'status':'BLOCKED','release':'HOLD','checks':[]}; created=False
    try:
        assert shutil.disk_usage(d).free>3*1024**3
        assert subprocess.check_output(['git','-C',str(r),'branch','--show-current'],text=True).strip()=='p1-real-usage-01'
        assert hashlib.sha256((pkg/'native_continuity.py').read_bytes()).hexdigest()==BASE,'BASE_CHANGED'
        body=MODULE.encode(); compile(body,str(target),'exec'); compile(TEST,'test','exec')
        if target.exists(): assert target.read_bytes()==body,'FILE_CONFLICT'
        else:
            with target.open('xb') as f: f.write(body)
            created=True
        t=w/'test.py'; t.write_text(TEST,encoding='utf-8')
        for mode in ('first','resume'):
            p=subprocess.run([sys.executable,'-B',str(t),str(w/'lab.db'),mode],cwd=rt,env={**os.environ,'PYTHONPATH':os.pathsep.join([str(rt),str(r)]),'PYTHONUTF8':'1'},capture_output=True,text=True,encoding='utf-8',errors='replace',timeout=120)
            report['checks'].append({'mode':mode,'stdout':p.stdout,'stderr':p.stderr,'returncode':p.returncode}); print(p.stdout,p.stderr)
            assert p.returncode==0,'QUALIFICATION_FAILED'
        report['status']='NATIVE03C_STORAGE_BRIDGE_PASS'
    except Exception:
        report['error']=traceback.format_exc(); print(report['error'])
        if created and target.read_bytes()==MODULE.encode(): target.unlink()
    finally:
        dest=d/(w.name+'_RETOUR.zip')
        with zipfile.ZipFile(dest,'w',zipfile.ZIP_DEFLATED) as z:
            z.writestr('REPORT.json',json.dumps(report,indent=2)); z.writestr('native_transaction.py',MODULE); z.writestr('test.py',TEST)
        print(report['status']); print(dest)
if __name__=='__main__': main()
