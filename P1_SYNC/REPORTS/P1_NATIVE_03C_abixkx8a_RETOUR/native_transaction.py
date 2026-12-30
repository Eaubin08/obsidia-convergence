"""Internal continuity storage bridge; not an authority or public mutation API."""
from copy import deepcopy
from .native_continuity import L6
L5=L6.L5
GENRE='patrimoine_continuite'
REF='registre'
class Continuity:
    def __init__(self, espace): self.e=espace
    def snapshot(self):
        x=self.e.trouver(GENRE,REF)
        d=deepcopy(x['corps']) if x else {'lot05':deepcopy(L5.EMPTY),'lot06':L6.Store.empty(None)}
        self.validate(d)
        return (x['version'] if x else 0),d
    @staticmethod
    def validate(d):
        if d['lot05']['schema']!=L5.SCHEMA or d['lot06']['schema']!=L6.SCHEMA: raise ValueError('SCHEMA')
        bad=L5.problems(d['lot05'])
        if bad: raise L5.Refused(str(bad))
        L6.Store.check_objects(None,d['lot06'])
    def mutate(self, expected, command, fn):
        v,d=self.snapshot()
        if v!=expected: raise L5.StaleVersion('VERSION')
        before=deepcopy(d); result=fn(d)
        self.validate(d)
        if d!=before:
            for k in ('lot05','lot06'):
                if d[k]!=before[k]: d[k]['journal'].append({'at':L5.stamp(),'command':command,'actor':self.e.auteur})
            self.e.ecrire(GENRE,REF,d,attendu=v)
        return result
class ConstraintStore:
    """Narrow LOT06 protocol for constraint registration only; no file effects."""
    def __init__(self, bridge, expected): self.bridge=bridge; self.expected=expected
    def registry(self): return self.bridge.snapshot()[1]['lot05']
    def mutate(self, command, actor, fn):
        if command!='constraint-register' or actor!=self.bridge.e.auteur: raise L5.Refused('SCOPE')
        return self.bridge.mutate(self.expected,command,lambda d:fn(d['lot06']))
