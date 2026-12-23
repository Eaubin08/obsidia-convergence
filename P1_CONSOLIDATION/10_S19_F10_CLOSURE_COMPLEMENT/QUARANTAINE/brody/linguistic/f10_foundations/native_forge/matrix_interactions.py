"""X36 historical matrices; constraints bound to native explicit products."""
from pathlib import Path
import csv, io, hashlib
from . import construction as native
from . import explicit_products as products
from . import generate_x36_suite as engine
MATRICES = {'family_contracts': '243e9ceb98bb652f8865b43ffb4b969ea0b09eb0de3bce8b71e99eb89b03997c', 'cross_cells': '4be4f966568930ee6fe885b5c266aebea984f3d695b13cc9b5e01c683379beea', 'dependency_metrics': '15dd6c702290eeb03e58589a7e64b74356e0fbeefa7469c0e26aa00892792014', 'local_roles': '760236f9e00d8dfa02ef00d617c421e736ac27d8199023b62943c4ccc3127f71', 'interaction_probes': '5d7af858a9face760378440be030d8e2bd1620f4ac253f6cc315d27bfdc6400e'}

def _rows(name):
    raw=(Path(__file__).parent / "x36_matrices" / (name+".csv")).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=MATRICES[name]:
        raise ValueError("HISTORICAL_MATRIX_HASH_MISMATCH:"+name)
    return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))

def matrix_context(*, families, language, series=1):
    if language not in ("fr","en") or type(series) is not int or series not in (1,2,3):
        return products.hold("LANGUAGE_OR_SERIES_INVALID")
    if not isinstance(families,list) or not 1<=len(families)<=4 or any(not isinstance(f,str) for f in families) or len(set(families))!=len(families):
        return products.hold("FAMILY_SELECTION_INVALID")
    contracts={r["famille"]:r for r in _rows("family_contracts")}
    if any(f not in contracts or f=="cross_depth_2_3_4plus" for f in families):
        return products.hold("UNKNOWN_FAMILY")
    depth=len(families)
    def cell(name):
        return [r for r in _rows(name) if r["family"]==f"cross_depth_{depth}" and r["language"]==language and r["series"]==str(series)]
    probes=[r for r in _rows("interaction_probes") if r["language"]==language and r["depth"]==str(depth)]
    return native._envelope("NATIVE_X36_MATRIX_CONTEXT", {
        "families":families,"language":language,"series":series,
        "family_contracts":[contracts[f] for f in families],
        "historical_cross_contract":contracts["cross_depth_2_3_4plus"] if depth>1 else None,
        "eligible_for_explicit_x36_product":depth in (2,3,4) and all(f in engine.COMPOSABLE for f in families),
        "historical_cells":{k:cell(k) for k in ("cross_cells","dependency_metrics","local_roles")},
        "historical_probes_same_depth_language":probes,
        "probe_matches_exact_family_tuple":False,
        "historical_matrix_hashes":MATRICES,
        "historical_evidence_only":True,"full_interaction_certified":False,
        "current_mastery_certified":False})

def constrained_cross(*, families, language, seed, topology="COORD_CHAIN", clause_families=None):
    context=matrix_context(families=families,language=language,series=1)
    if context.get("status")!="STRUCTURAL_RESULT_AVAILABLE":return context
    evidence=context["result"]
    if native._digest(evidence)!=context["result_sha256"]:return products.hold("MATRIX_CONTEXT_HASH_MISMATCH")
    if not evidence["eligible_for_explicit_x36_product"]:return products.hold("FAMILIES_NOT_COMPOSABLE_IN_X36")
    construction=products.explicit_cross(language=language,families=families,seed=seed,topology=topology,clause_families=clause_families)
    if construction.get("status")!="STRUCTURAL_RESULT_AVAILABLE":return construction
    result=construction["result"]
    if native._digest(result)!=construction["result_sha256"]:return products.hold("CONSTRUCTION_HASH_MISMATCH")
    return native._envelope("NATIVE_X36_MATRIX_BOUND_CROSS",{
        "construction":construction,"matrix_context":context,
        "local_reference_available":result.get("status")=="LOCAL_REFERENCE_AVAILABLE",
        "historical_scores_are_current_scores":False,
        "full_interaction_certified":False,"method_promotion":False})
