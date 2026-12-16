"""BUILD08 structural analysis and governed optimization contracts.

Pure, deterministic, non-authorizing data transformations. This is not a
world graph or cognitive engine; producer interfaces remain consultative.
"""
from __future__ import annotations

import hashlib
import json
from typing import Any

from obsidia_product_governed_execution_v1 import validate_mission_contract

ANALYSIS_SCHEMA = "P1_STRUCTURAL_ANALYSIS_V1"
PROPOSAL_SCHEMA = "P1_CONSULTATIVE_PROPOSAL_V1"
CANDIDATE_SCHEMA = "P1_OPTIMIZATION_CANDIDATE_V1"
EVIDENCE_STATES = {"DECLARED", "OBSERVED", "MEASURED", "VERIFIED", "UNKNOWN", "CONTRADICTORY"}


def _digest(obj: Any) -> str:
    raw = json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    return hashlib.sha256(raw).hexdigest()


def validate_model(model: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(model, dict) or not isinstance(model.get("entities"), list) or not isinstance(model.get("relations", []), list):
        return {"valid": False, "reason": "MODEL_SHAPE_INVALID"}
    ids = [e.get("id") for e in model["entities"] if isinstance(e, dict)]
    if len(ids) != len(model["entities"]) or len(set(ids)) != len(ids) or any(not x for x in ids):
        return {"valid": False, "reason": "ENTITY_IDS_INVALID_OR_DUPLICATED"}
    known = set(ids)
    for relation in model.get("relations", []):
        if not isinstance(relation, dict) or relation.get("source") not in known or relation.get("target") not in known:
            return {"valid": False, "reason": "RELATION_ENDPOINT_UNKNOWN"}
    for fact in model.get("facts", []):
        if fact.get("epistemic_state") not in EVIDENCE_STATES:
            return {"valid": False, "reason": "EPISTEMIC_STATE_INVALID"}
        if fact.get("epistemic_state") not in {"UNKNOWN", "CONTRADICTORY"} and not fact.get("sources"):
            return {"valid": False, "reason": "FACT_SOURCE_REQUIRED"}
    return {"valid": True, "model_sha256": _digest(model)}


def analyze_structure(model: dict[str, Any]) -> dict[str, Any]:
    check = validate_model(model)
    if not check["valid"]:
        return {"status": "REJECTED", **check}
    entities = {e["id"]: e for e in model["entities"]}
    edges = [(r["source"], r["target"], r) for r in model.get("relations", []) if r.get("kind") == "DEPENDS_ON"]
    graph = {key: [] for key in entities}
    for src, dst, rel in edges: graph[src].append((dst, rel))
    cycles, visiting, visited, stack = [], set(), set(), []
    def visit(node):
        if node in visiting:
            cyc = stack[stack.index(node):] + [node]
            if cyc not in cycles: cycles.append(cyc)
            return
        if node in visited: return
        visiting.add(node); stack.append(node)
        for nxt, _ in graph[node]: visit(nxt)
        stack.pop(); visiting.remove(node); visited.add(node)
    for node in graph: visit(node)
    findings = []
    for cycle in cycles:
        findings.append({"kind": "DEPENDENCY_CYCLE", "status": "VERIFIED", "entities": cycle,
                         "sources": [r.get("source_ref") for s,d,r in edges if s in cycle and d in cycle]})
    for entity in model["entities"]:
        if not entity.get("source_refs"):
            findings.append({"kind": "PROVENANCE_MISSING", "status": "UNVERIFIED_INSUFFICIENT_PROVENANCE",
                             "entity": entity["id"], "sources": []})
        if entity.get("kind") == "task" and entity.get("status") == "BLOCKED":
            sources=entity.get("source_refs",[])
            findings.append({"kind":"TASK_BLOCKED","status":"VERIFIED" if sources else "UNVERIFIED_INSUFFICIENT_PROVENANCE","entity":entity["id"],"sources":sources})
        if entity.get("kind") == "resource" and entity.get("availability") == "UNAVAILABLE":
            sources=entity.get("source_refs",[])
            findings.append({"kind":"RESOURCE_UNAVAILABLE","status":"VERIFIED" if sources else "UNVERIFIED_INSUFFICIENT_PROVENANCE","entity":entity["id"],"sources":sources})
        if entity.get("kind") == "responsibility" and not entity.get("assignee"):
            sources=entity.get("source_refs",[])
            findings.append({"kind":"RESPONSIBILITY_UNASSIGNED","status":"VERIFIED" if sources else "UNVERIFIED_INSUFFICIENT_PROVENANCE","entity":entity["id"],"sources":sources})
    for group in model.get("similarity_groups", []):
        findings.append({"kind":"POSSIBLE_REDUNDANCY","status":"SUSPECTED_NOT_VERIFIED","entities":group.get("entities",[]),
                         "reason":"similarity alone does not demonstrate functional equivalence","sources":group.get("sources",[])})
    for fact in model.get("facts", []):
        if fact.get("epistemic_state") == "CONTRADICTORY":
            findings.append({"kind":"CONTRADICTORY_INFORMATION","status":"CONTRADICTORY","subject":fact.get("subject"),"sources":fact.get("sources",[])})
    return {"status":"ANALYZED","schema":ANALYSIS_SCHEMA,"model_sha256":check["model_sha256"],"scope":model.get("scope"),
            "findings":findings,"unknowns":[f for f in model.get("facts",[]) if f.get("epistemic_state")=="UNKNOWN"],
            "authorizing":False}


def consult_producer(*, producer: str, producer_version: str | None, callable_ref=None, request: dict[str, Any] | None = None) -> dict[str, Any]:
    if callable_ref is None:
        return {"schema":PROPOSAL_SCHEMA,"status":"PRODUCER_UNAVAILABLE","producer":producer,"producer_version":producer_version,
                "proposal":None,"authorizing":False,"reason":"NO_QUALIFIED_INTERFACE"}
    result = callable_ref(request or {})
    return {"schema":PROPOSAL_SCHEMA,"status":"PROPOSAL_RECEIVED","producer":producer,"producer_version":producer_version,
            "request":request or {},"proposal":result,"authorizing":False}


def make_candidate(*, candidate_id: str, objective: str, baseline: dict[str, Any], transformation: dict[str, Any],
                   resources: list, dependencies: list, constraints: list, preserve: list, expected_effects: dict,
                   adverse_effects: list, validation_method: str, rollback: dict | None = None, provenance: dict | None = None) -> dict[str, Any]:
    record = {"schema":CANDIDATE_SCHEMA,"candidate_id":candidate_id,"objective":objective,"baseline":baseline,
              "transformation":transformation,"resources":resources,"dependencies":dependencies,"constraints":constraints,
              "preserve":preserve,"expected_effects":expected_effects,"adverse_effects":adverse_effects,
              "validation_method":validation_method,"rollback":rollback,"provenance":provenance or {},"status":"CANDIDATE",
              "authorizing":False}
    record["candidate_sha256"] = _digest(record)
    return record


def verify_candidate(candidate: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(candidate, dict) or candidate.get("schema") != CANDIDATE_SCHEMA:
        return {"valid": False, "reason": "CANDIDATE_SCHEMA_INVALID"}
    supplied = candidate.get("candidate_sha256")
    material = {key: value for key, value in candidate.items() if key != "candidate_sha256"}
    valid = isinstance(supplied, str) and supplied == _digest(material)
    return {"valid": valid, "reason": None if valid else "CANDIDATE_HASH_MISMATCH"}


def compare_candidates(candidates: list[dict[str,Any]], *, criteria: list[dict[str,Any]]) -> dict[str,Any]:
    rows=[]
    for c in candidates:
        metrics=c.get("expected_effects",{})
        violated=[x["id"] for x in c.get("constraints",[]) if x.get("non_negotiable") and not x.get("satisfied",False)]
        evaluated={}
        for criterion in criteria:
            key=criterion["id"]
            evaluated[key]={"value":metrics.get(key),"origin":criterion.get("origin","caller"),
                            "weight":criterion.get("weight"),"status":"KNOWN" if key in metrics else "UNKNOWN"}
        rows.append({"candidate_id":c["candidate_id"],"criteria":evaluated,"incompatible_constraints":violated,
                     "admissible_for_review":not violated,"authorizing":False})
    return {"schema":"P1_OPTIMIZATION_COMPARISON_V1","criteria":criteria,"candidates":rows,
            "ranking":None,"ranking_reason":"NO_UNIVERSAL_WEIGHTS_OR_OBJECTIVE_AUTHORIZATION","authorizing":False}


def evaluate_synthetic_effects(*, baseline: dict[str,Any], projected: dict[str,Any], measured: dict[str,Any],
                               required_preserve: list[str]) -> dict[str,Any]:
    lost=sorted(set(required_preserve)-set(measured.get("preserved",[])))
    delta={}
    for key,value in measured.get("metrics",{}).items():
        if key in baseline.get("metrics",{}): delta[key]=value-baseline["metrics"][key]
    return {"schema":"P1_OPTIMIZATION_MEASUREMENT_V1","baseline":baseline,"projected":projected,
            "measured_lab":measured,"delta":delta,"lost_preserved":lost,
            "integration_status":"REJECTED_CONSERVATION_VIOLATION" if lost else "ELIGIBLE_FOR_GOVERNED_REVIEW",
            "evidence_class":"LAB_MEASURED","authorizing":False}


def to_mission_candidate(candidate: dict[str,Any], *, tasks: list, tools: list, skills: list, resources: list,
                         environment: str, acceptance: list, resume_conditions: list) -> dict[str,Any]:
    mission={"mission_id":candidate["candidate_id"],"objective":candidate["objective"],"scope":candidate.get("preserve",[]),
             "agent":"UNASSIGNED_PENDING_GOVERNANCE","tools":tools,"skills":skills,"resources":resources,
             "environment":environment,"source_refs":candidate.get("provenance",{}).get("sources",[]),
             "effect_policy":"NO_CLIENT_REAL_EFFECT","tasks":tasks,"dependencies":candidate.get("dependencies",[]),
             "controls":candidate.get("constraints",[]),"acceptance":acceptance,"resume_conditions":resume_conditions,
             "candidate_sha256":candidate["candidate_sha256"],"authorization":"NOT_GRANTED"}
    check=validate_mission_contract({k:mission[k] for k in ("mission_id","objective","scope","agent","tools","skills","resources","environment","source_refs","effect_policy")})
    return {"status":"MISSION_CANDIDATE" if check["valid"] else "REJECTED","mission":mission,"validation":check,"authorizing":False}
