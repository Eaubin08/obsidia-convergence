"""Paired comparison of externally produced F10 development observations.
No parser monkeypatch, no causal certification, no historical replay.
"""
from collections import Counter
from . import construction as native
from . import x20_metrics


def _hash(value):
    return isinstance(value, str) and len(value) == 64 and all(c in '0123456789abcdef' for c in value)


def _hold(reason):
    return {"schema":"F10_NATIVE_CONSTRUCTION_V1", "status":"HOLD", "reason":reason,
            "verified_fact":False, "memory_write":False, "execution_authorized":False,
            "decision_authority":"KX108_ONLY"}


def compare_paired_configurations(*, configurations):
    # Input contract: independently obtained observations, never self-generated evidence.
    if not isinstance(configurations, dict) or set(configurations) != {"BASE", "A", "B", "AB"}:
        return _hold("FOUR_CONFIGURATIONS_REQUIRED")
    indexed = {}
    config_hashes = {}
    shared = ("source_sha256", "oracle_sha256", "scorer_sha256", "projection_sha256", "family", "language", "series")
    counts = ("tp", "fp", "fn")
    for label, config in configurations.items():
        if not isinstance(config, dict) or not _hash(config.get("configuration_sha256")):
            return _hold("CONFIGURATION_IDENTITY_REQUIRED")
        config_hashes[label] = config["configuration_sha256"]
        rows = config.get("rows")
        if not isinstance(rows, list) or not 1 <= len(rows) <= 256:
            return _hold("PAIRED_ROWS_LIMIT")
        by_id = {}
        for row in rows:
            if not isinstance(row, dict): return _hold("ROW_INVALID")
            ident = row.get("id")
            if not isinstance(ident, str) or not ident or ident in by_id: return _hold("CASE_ID_INVALID")
            if not all(_hash(row.get(k)) for k in shared[:4]): return _hold("CASE_PROVENANCE_REQUIRED")
            if not isinstance(row.get("family"), str) or not row["family"] or row.get("language") not in {"fr","en"} or type(row.get("series")) is not int or row["series"] not in (1,2,3): return _hold("CELL_IDENTITY_INVALID")
            if row.get("status") not in {"PASS","PARTIAL","FAIL","HOLD"}: return _hold("CASE_STATUS_INVALID")
            relation = row.get("relation")
            if row["status"] == "HOLD" and relation is None: pass
            elif not isinstance(relation, dict) or any(type(relation.get(k)) is not int or relation[k] < 0 for k in counts): return _hold("RELATION_COUNTS_INVALID")
            by_id[ident] = row
        indexed[label] = by_id
    if len(set(config_hashes.values())) != 4: return _hold("DISTINCT_CONFIGURATION_IDENTITIES_REQUIRED")
    base = indexed["BASE"]
    for label, rows in indexed.items():
        if rows.keys() != base.keys(): return _hold("CASE_SET_DIVERGENCE")
        for ident, row in rows.items():
            if any(row[k] != base[ident][k] for k in shared): return _hold("FIXED_CONDITION_DIVERGENCE:"+label+":"+ident)
    eligible = [i for i in base if base[i]["status"] != "HOLD"]
    comparable = [i for i in eligible if all(rows[i]["status"] != "HOLD" for rows in indexed.values())]
    summaries = {}
    for label, rows in indexed.items():
        transitions = Counter(base[i]["status"]+"->"+rows[i]["status"] for i in eligible)
        status = Counter(rows[i]["status"] for i in eligible)
        relations = {k:sum(rows[i]["relation"][k] for i in comparable) for k in counts}
        families = Counter(base[i]["family"] for i in comparable if rows[i]["status"] != base[i]["status"] or any(rows[i]["relation"][k] != base[i]["relation"][k] for k in counts))
        summaries[label] = {"transitions":dict(transitions), "fixed_baseline_status_counts":dict(status), "affected_comparable_families":dict(families), "common_resolved_metrics":x20_metrics._prf(**relations)}
    def interaction(values):
        if any(v is None for v in values.values()): return None
        return values["AB"]-values["A"]-values["B"]+values["BASE"]
    pass_counts = {k:v["fixed_baseline_status_counts"].get("PASS",0) for k,v in summaries.items()}
    result = {"configuration_sha256":config_hashes, "observation_sha256":native._digest(configurations),
              "total_paired_cases":len(base), "baseline_eligible_cases":len(eligible),
              "baseline_hold_cases":len(base)-len(eligible), "common_resolved_cases":len(comparable),
              "excluded_due_to_new_hold":len(eligible)-len(comparable), "configurations":summaries,
              "pass_count_interaction":interaction(pass_counts) if eligible else None,
              "relation_count_interaction":{k:interaction({label:s["common_resolved_metrics"][k] for label,s in summaries.items()}) if comparable else None for k in counts},
              "f_beta_interaction":{k:interaction({label:s["common_resolved_metrics"]["f_beta"][k] for label,s in summaries.items()}) for k in ("F0","F0.5","F1","F2","F3")},
              "fixed_condition_identifiers_match":True, "observation_authenticity_verified":False,
              "isolated_ablation_execution_proven":False, "causal_attribution_proven":False,
              "historical_exam_equivalence":False, "method_promotion":False}
    return native._envelope("NATIVE_PAIRED_DIFFERENTIAL_RESULT",result)
