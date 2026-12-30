from __future__ import annotations
import hashlib,json
from pathlib import Path
from p1_heritage_integration import native_archive as A
import obsidia_p1_canonical_runtime_v1 as C
import obsidia_p1_scheduler_v1 as Q
import obsidia_p1_resources_v1 as R

def sha(data): return hashlib.sha256(data).hexdigest()

def canon(value: Any) -> bytes: return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode("utf-8")

def seal(body: dict[str, Any]) -> str: return sha(canon({k: v for k, v in body.items() if k != "sha256"}))

def sealed(body: dict[str, Any]) -> bool: return body.get("sha256") == seal(body)

def classify(o: dict[str, Any]) -> str:
    s, out = o["state"], o["outcome"]
    if s == "COMPLETED" or out == "DONE": return "realisee"
    if out == "PARTIAL": return "partiellement_realisee"
    if s == "PLANNED" or out == "NOT_DONE" or s == "FAILED": return "rejouable" if o["replay"] == "REPLAYABLE" else "non_rejouable_automatiquement"
    if o["external"] and not o["expects"]: return "effet_externe_inconnu"
    return "a_verifier"

def controle(s,q,e):
    raw=Path(A.__file__).with_name('B02_ARCHIVE.json').read_bytes()
    if sha(raw)!=A.DIGEST: raise ValueError('ARCHIVE_HASH')
    expected={x['mission_ref']+':'+x['etape']:x for x in A.rows(json.loads(raw))}
    found=set(); conflicts=[]
    for obj in e.lister('resultat_metier'):
        b=obj['corps']; key=obj['ref']
        if key not in expected: continue
        x=expected[key]; found.add(key)
        if obj['version']!=1 or b.get('mission')!=x['mission_ref'] or any(b.get(k)!=v for k,v in x.items() if k!='mission_ref'): conflicts.append(key)
    g=A.graphe(s,q,e)
    missing=sorted(set(expected)-found)
    complete=not missing and not conflicts and g['coverage_complete']
    return {'expected':428,'found':len(found),'missing':missing,'conflicts':conflicts,'archive_complete':complete,'closure_authorized':False,'release':'HOLD','scheduler_graph':Q.graphe(e),'resources_estimate':R.estimer([]),'scope':'ARCHIVE_CONTROL_ONLY',**C._non_sovereign()}

OPS={'patrimoine.archive.controle':(controle,'LIRE',(),())}
