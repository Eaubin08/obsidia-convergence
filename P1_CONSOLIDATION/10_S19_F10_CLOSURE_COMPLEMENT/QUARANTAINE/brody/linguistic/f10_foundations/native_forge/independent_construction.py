"""X26 structural exclusion, using native X24 generator and frozen corpus keys."""
from pathlib import Path
from random import Random
import json, hashlib
from . import construction as native

def _hold(reason):
    return dict(schema="F10_NATIVE_CONSTRUCTION_V1",status="HOLD",reason=reason,verified_fact=False,memory_write=False,execution_authorized=False,decision_authority="KX108_ONLY")

def _index():
    raw=Path(__file__).with_name("x26_exclusion_index.json").read_bytes()
    if hashlib.sha256(raw).hexdigest()!=INDEX_HASH:raise ValueError("X26_INDEX_HASH")
    return {k:set(map(tuple,v)) for k,v in json.loads(raw).items()}

def independent_construct(*,language,seed,family=None,depth=None,count=1,series=1,attempt_limit=100000):
    from . import generate_x24_suite as engine
    if language not in ("fr","en") or type(seed) is not int or type(count) is not int or not 1<=count<=100 or type(series) is not int or series not in (1,2,3):return _hold("INPUT_INVALID")
    if type(attempt_limit) is not int or not count<=attempt_limit<=100000:return _hold("ATTEMPT_LIMIT_INVALID")
    if (family is None)==(depth is None):return _hold("EXACTLY_ONE_FAMILY_OR_DEPTH")
    if depth is not None and (type(depth) is not int or depth not in (2,3,4)):return _hold("DEPTH_INVALID")
    if family is not None and family not in engine.FAMILIES:return _hold("FAMILY_INVALID")
    fam=family if family is not None else f"cross_depth_{depth}"
    idx=_index(); seen=set().union(*idx.values()); rows=[]; attempts=0; rejected=0
    rng=Random(seed+sum(map(ord,fam+language)))
    while len(rows)<count and attempts<attempt_limit:
        attempts+=1
        tree,text,oracle=engine.make_single(family,language,rng) if depth is None else engine.make_cross(depth,language,rng)
        sig=hashlib.sha256(engine.signature(tree).encode()).hexdigest();key=(fam,language,sig)
        if key in seen:rejected+=1;continue
        row=dict(id=f"X26-DEV-{series}-{language}-{fam}-{sig}",family=fam,language=language,series=series,seed=seed,tree=tree,text=text,oracle=oracle,tree_signature_sha256=sig,family_status="HOLD" if fam in engine.HOLD else "SCORABLE",development_only=True)
        if depth is not None:row.update(composition_depth=depth,mechanisms=tree["active_mechanisms"])
        engine.forge.validate_record(row)
        seen.add(key);rows.append(row)
    if len(rows)!=count:return _hold("UNIQUE_AST_ATTEMPT_LIMIT")
    return native._envelope("NATIVE_X26_INDEPENDENT_CONSTRUCTION",dict(cases=rows,attempts=attempts,rejected_structures=rejected,excluded_scopes=sorted(idx),exclusion_key="family,language,sha256(canonical_AST)",historical_exam_equivalence=False,current_mastery_certified=False,semantic_novelty_certified=False))

INDEX_HASH='6247ef50c10a1baa3d53be5b99d82473fcf1c7497436ea1b0b16ccdd0076aadd'
