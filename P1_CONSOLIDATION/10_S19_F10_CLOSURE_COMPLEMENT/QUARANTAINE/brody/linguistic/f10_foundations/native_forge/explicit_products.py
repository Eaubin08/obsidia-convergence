"""Explicit X36 products: ordered distinct focuses, native realization."""
from random import Random
from itertools import permutations, islice
from . import generate_x36_suite as engine
from .generate_x36_suite import make_single, integrity, _shift, mechanisms, _bind_surface_text
from . import construction as native
from . import x36_cross_geometry as geometry
from . import x36_cross_roles as roles
from copy import deepcopy

def make_explicit_cross(families, lang, rng, topology, clause_families=None):
    focuses = list(families)
    depth = len(focuses)
    chosen = list(clause_families) if clause_families is not None else list(focuses)
    count = len(chosen)
    children = []
    for focus in chosen:
        child, text, oracle = make_single(focus, lang, rng, simple=True)
        children.append((child, text.rstrip(".!?"), oracle))
    pieces = []; joiners = []
    offsets = []
    cursor = 0
    if topology == "SUBORD_CHAIN":
        prefix = "When " if lang == "en" else "Quand "
        pieces.append(prefix); cursor += len(prefix)
    for i, (_, chunk, _) in enumerate(children):
        if i:
            separator = ", " if topology == "SUBORD_CHAIN" and i == 1 else (
                rng.choice((" and ", " but ")) if lang == "en" else rng.choice((" et ", " mais ")))
            joiners.append(separator); pieces.append(separator); cursor += len(separator)
        # The first clause follows the subordinator ("When"/"Quand"), so it
        # is not sentence-initial and must be lowercase too. Later clauses
        # after a comma/coordinator are likewise lowercase.
        surface = (chunk[0].lower() + chunk[1:]
                   if topology == "SUBORD_CHAIN" or i > 0 else chunk)
        offsets.append(cursor)
        pieces.append(surface); cursor += len(surface)
    text = "".join(pieces) + "."
    integrity(text)
    features=[]; relations=[]; roles=[]; clause_spans=[]
    for (child, _, oracle), off in zip(children, offsets):
        shifted = _shift(oracle, off)
        features.extend(shifted.get("features", []))
        relations.extend(shifted.get("relations", []))
        roles.extend(shifted.get("grammatical_roles", []))
        clause_spans.extend(shifted.get("clause_spans", []))
    tree = {
        "type": topology, "lang": lang, "composition_depth": depth,
        "clause_count": count, "focus_families": focuses,
        "connectors": joiners, "clauses": [c[0] for c in children],
        "active_mechanisms": sorted(set().union(*(mechanisms(c[0]) for c in children)) | {"clause_composition"}),
        "oracle_basis": "child ASTs plus deterministic realization and offset shifts; parser not consulted",
    }
    oracle = {
        "status": "SCORABLE", "relations": relations, "grammatical_roles": roles,
        "clause_spans": clause_spans, "features": features,
        "focus": "cross_composition", "mechanisms": tree["active_mechanisms"],
        "composition_depth": depth,
        "oracle_basis": "independent child ASTs and surface realization; no parser output",
        "complete_interaction_oracle": "HOLD: X18 relation schema only certifies clause subject/head pairs",
    }
    _bind_surface_text(text, oracle)
    return tree, integrity(text), oracle

def hold(reason):
    return {"schema":"F10_NATIVE_CONSTRUCTION_V1","status":"HOLD","reason":reason,"verified_fact":False,"memory_write":False,"execution_authorized":False,"decision_authority":"KX108_ONLY"}

def explicit_cross(*, language, families, seed, topology="COORD_CHAIN", clause_families=None):
    if language not in ("fr","en") or type(seed) is not int:
        return hold("LANGUAGE_OR_SEED_INVALID")
    if not isinstance(families,list) or not 2 <= len(families) <= 4 or any(not isinstance(f,str) or f not in engine.COMPOSABLE for f in families) or len(set(families))!=len(families):
        return hold("DISTINCT_NATIVE_FAMILIES_REQUIRED")
    if topology not in ("COORD_CHAIN","SUBORD_CHAIN"):
        return hold("TOPOLOGY_INVALID")
    if clause_families is not None:
        if not isinstance(clause_families,list) or any(not isinstance(f,str) or f not in families for f in clause_families) or list(dict.fromkeys(clause_families))!=families or not (len(clause_families)==len(families) if len(families)<4 else 4<=len(clause_families)<=6):
            return hold("CLAUSE_FAMILY_CONSTRAINT_INVALID")
    tree,text,oracle=make_explicit_cross(families,language,Random(seed),topology,clause_families)
    row={"id":"X36-EXPLICIT-"+native._digest([language,families,seed,topology,clause_families])[:24],"tree":tree,"text":text,"oracle":oracle,"family":f"cross_depth_{len(families)}","language":language,"series":1}
    result={"case":row,"case_sha256":native._digest(row),"full_interaction_certified":False}
    try:
        ref=geometry.expected(deepcopy(row))
        result.update(status="LOCAL_REFERENCE_AVAILABLE",geometry=ref,local_roles=roles.expected_row(deepcopy(row),ref))
    except (AssertionError,ValueError,KeyError,IndexError,TypeError) as exc:
        result.update(status="HOLD",reason="X36_REFERENCE_UNRESOLVED",detail=str(exc))
    return native._envelope("NATIVE_X36_EXPLICIT_CROSS",result)

def ordered_product(*, language, depth, seed, topology="COORD_CHAIN", offset=0, limit=16):
    if language not in ("fr","en") or type(seed) is not int or type(depth) is not int or depth not in (2,3,4) or topology not in ("COORD_CHAIN","SUBORD_CHAIN"):
        return hold("INPUT_INVALID")
    if type(offset) is not int or offset<0 or type(limit) is not int or not 1<=limit<=100:
        return hold("PAGE_INVALID")
    from math import perm
    total=perm(len(engine.COMPOSABLE),depth)
    if offset>=total:return hold("OFFSET_OUT_OF_RANGE")
    rows=[]
    for i,focus in enumerate(islice(permutations(engine.COMPOSABLE,depth),offset,offset+limit),offset):
        result=explicit_cross(language=language,families=list(focus),seed=seed+i,topology=topology)
        rows.append({"index":i,"families":list(focus),"construction":result})
    return native._envelope("NATIVE_X36_ORDERED_PRODUCT",{"depth":depth,"total_ordered_focus_tuples":total,"offset":offset,"next_offset":offset+len(rows) if offset+len(rows)<total else None,"cases":rows,"full_interaction_certified":False,"historical_exam_equivalence":False})
