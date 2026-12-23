"""X45R double exclusion against recovered historical sealed contents."""
from pathlib import Path
from functools import lru_cache
from random import Random
import gzip, hashlib, json
from . import construction as native

def _sha(b): return hashlib.sha256(b).hexdigest()
def _canonical(x): return json.dumps(x,sort_keys=True,ensure_ascii=True,separators=(',',':'))
def _hold(reason):
    return dict(schema="F10_NATIVE_CONSTRUCTION_V1",status="HOLD",reason=reason,verified_fact=False,memory_write=False,execution_authorized=False,decision_authority="KX108_ONLY")

@lru_cache(maxsize=1)
def _index():
    raw=Path(__file__).with_name("x45r_exclusion_index.json.gz").read_bytes()
    if _sha(raw)!=INDEX_HASH: raise ValueError("X45R_INDEX_HASH")
    data=json.loads(gzip.decompress(raw))
    return frozenset(data["ast_keys"]),frozenset(data["text_hashes"]),tuple(data["missing"])

def bounds_and_slices(value, text):
    if isinstance(value, dict):
        for key, item in value.items():
            if key.endswith("_span"):
                start, end = item
                assert 0 <= start < end <= len(text), (key, item, text)
                surface = value.get(key.removesuffix("_span") + "_text")
                assert surface is None or surface == text[start:end], (key, item, text)
            elif isinstance(item, (dict, list)):
                bounds_and_slices(item, text)
    elif isinstance(value, list):
        for item in value:
            bounds_and_slices(item, text)

def x45r_independent_construct(*,language,seed,family=None,depth=None,count=1,series=1,max_attempts=10000):
    from . import generate_x45r_native as engine
    if language not in ("fr","en") or type(seed) is not int or type(count) is not int or not 1<=count<=100 or type(series) is not int or series not in (1,2,3): return _hold("INPUT_INVALID")
    if type(max_attempts) is not int or not 1<=max_attempts<=100000: return _hold("ATTEMPT_BUDGET_INVALID")
    if (family is None)==(depth is None): return _hold("EXACTLY_ONE_FAMILY_OR_DEPTH")
    if depth is not None and (type(depth) is not int or depth not in (2,3,4)): return _hold("DEPTH_INVALID")
    if family is not None and family not in engine.FAMILIES: return _hold("FAMILY_INVALID")
    fam=family if family is not None else f"cross_depth_{depth}"
    old_ast,old_text,missing=_index(); local_ast=set();local_text=set();rows=[];attempts=ast_rejected=text_rejected=0
    rng=Random(seed+sum(map(ord,fam+language)) if depth is None else seed+depth*100000+sum(map(ord,language)))
    while len(rows)<count and attempts<max_attempts:
        attempts+=1
        tree,text,oracle=engine.make_single(family,language,rng) if depth is None else engine.make_cross(depth,language,rng)
        sig=_sha(engine.signature(tree).encode()); key=_canonical([fam,language,sig]); text_hash=_sha(text.encode("utf-8"))
        ast_seen=key in old_ast or key in local_ast
        text_seen=text_hash in old_text or text_hash in local_text
        ast_rejected+=int(ast_seen);text_rejected+=int(text_seen)
        if ast_seen or text_seen: continue
        row=dict(id=f"X45R-DEV-{series}-{language}-{fam}-{sig}",family=fam,language=language,series=series,seed=seed,tree=tree,text=text,oracle=oracle,tree_signature_sha256=sig,family_status="HOLD" if fam in engine.HOLD else "SCORABLE",development_only=True)
        if depth is not None: row.update(composition_depth=depth,mechanisms=tree["active_mechanisms"])
        engine.forge.validate_record(row)
        engine.integrity(text)
        bounds_and_slices(oracle,text)
        local_ast.add(key);local_text.add(text_hash);rows.append(row)
    if len(rows)!=count: return _hold("DOUBLE_EXCLUSION_BUDGET_EXHAUSTED")
    return native._envelope("NATIVE_X45R_INDEPENDENT_CONSTRUCTION",dict(cases=rows,attempts=attempts,ast_rejected=ast_rejected,text_rejected=text_rejected,excluded_index_sha256=INDEX_HASH,missing_historical_sha256=list(missing),sealed_historical_index_complete=not missing,independent_relative_to_index=True,historical_exam_equivalence=False,semantic_novelty_certified=False,current_mastery_certified=False))

INDEX_HASH='cf62169dbc517292c61eb07d303a805a4ab0c11b074793dc733b9b6fa6b5bf46'
