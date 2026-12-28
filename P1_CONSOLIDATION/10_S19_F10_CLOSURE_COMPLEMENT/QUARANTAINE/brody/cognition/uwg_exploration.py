"""Deterministic exploration helpers over the canonical graph; no second store."""
from __future__ import annotations

import hashlib
import json
import re


_RECIPROCALS={
    "CAUSES":"CAUSED_BY", "CAUSED_BY":"CAUSES", "PRODUCES":"PRODUCED_BY",
    "PRODUCED_BY":"PRODUCES", "RESULTS_IN":"RESULTS_FROM", "RESULTS_FROM":"RESULTS_IN",
    "PART_OF":"HAS_PART", "HAS_PART":"PART_OF", "CONTAINS":"CONTAINED_BY",
    "CONTAINED_BY":"CONTAINS", "BEFORE":"AFTER", "AFTER":"BEFORE",
    "SUPPORTS":"SUPPORTED_BY", "SUPPORTED_BY":"SUPPORTS", "HAS_PROPERTY":"PROPERTY_OF",
    "PROPERTY_OF":"HAS_PROPERTY", "APPLIES_TO":"HAS_APPLICATION", "HAS_APPLICATION":"APPLIES_TO",
}


def canonical_fingerprint(value: object) -> str:
    """Normalize exact content fingerprints; does not claim paraphrase understanding."""
    text=" ".join(re.findall(r"[\w\u00c0-\u024f]+",str(value or "").casefold()))
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def dependency_lineage(store, source_ids: list[str], limit: int=200) -> dict:
    """Trace declared source ancestry and return document paths separately from roots."""
    paths=[]; all_roots=set(); truncated=False
    ancestry_cycles=[]
    def parents(source_id):
        record=store.get_node(source_id) or {}
        direct=list(record.get("parent_source_ids") or [])
        direct.extend(row[0] for row in store.db.execute("SELECT target FROM edges WHERE source=? AND predicate='DERIVED_FROM' LIMIT 100",(source_id,)).fetchall())
        unresolved=[item for item in direct if item and store.node_kind(item)!="source"]
        return list(dict.fromkeys(item for item in direct if item and store.node_kind(item)=="source")),unresolved
    def roots(source_id):
        found=set(); stack=[(source_id,[])]; seen=set(); unknown=False
        while stack and len(seen)<limit:
            current,trail=stack.pop()
            if current in trail:
                ancestry_cycles.append(trail[trail.index(current):]+[current]); unknown=True; continue
            if current in seen: continue
            seen.add(current); upstream,unresolved=parents(current); unknown=unknown or bool(unresolved)
            if not upstream:
                record=store.get_node(current) or {}
                if record.get("source_role")=="primary" or (record.get("metadata") or {}).get("lineage_complete") is True: found.add(current)
                else: unknown=True
            else:
                stack.extend((parent,[*trail,current]) for parent in upstream)
        return found,unknown
    for source_id in list(dict.fromkeys(source_ids))[:limit]:
        if store.node_kind(source_id)!="source": continue
        root_set,unknown=roots(source_id); root_ids=sorted(root_set); all_roots.update(root_ids)
        paths.append({"document_source_id":source_id,"root_source_ids":root_ids,"path_count":len(root_ids) or 1,"lineage_status":"declared_path" if root_ids and not unknown else "partial_lineage" if root_ids else "unknown"})
    if len(source_ids)>limit: truncated=True
    shared_roots={root for root in all_roots if sum(root in path["root_source_ids"] for path in paths)>1}
    distinct_leaf_paths=len(paths)
    if ancestry_cycles:
        classification="cyclic_source_dependency"; independence="unverified"
        reason="Declared source ancestry contains a cycle; lineage and corroboration require review."
    elif shared_roots:
        classification="shared_origin_known"
        independence="unverified"
        reason="Multiple document paths converge on a declared common origin; documents are not independent corroborations."
    elif any(path["lineage_status"]!="declared_path" for path in paths):
        classification="lineage_incomplete"; independence="unverified"
        reason="Some source ancestry is not recorded; independence cannot be established."
    else:
        classification="distinct_declared_roots"; independence="unverified"
        reason="Distinct declared roots do not by themselves prove independent methods or evidence."
    return {"document_paths":paths,"document_path_count":distinct_leaf_paths,"root_source_ids":sorted(all_roots),"shared_root_ids":sorted(shared_roots),"known_origin_count":len(all_roots),"source_dependency_cycles":ancestry_cycles,"lineage_classification":classification,"independent_corroboration":independence,"reason":reason,"truncated":truncated}


def reciprocal_candidate(relation: dict) -> dict:
    predicate=str(relation.get("predicate","related_to")).upper()
    inverse=_RECIPROCALS.get(predicate)
    return {"relation_id":relation.get("id"),"source_id":relation.get("object_id"),"target_id":relation.get("subject_id"),"original_predicate":relation.get("predicate"),"candidate_predicate":inverse,"direction":"reverse","status":"candidate" if inverse else "directional_inquiry_only","relationship_is_symmetric":False,"conditions":relation.get("compatibility_conditions",[]),"context":relation.get("context",{}),"provenance_ids":relation.get("provenance_ids",[]),"evidence_ids":relation.get("evidence_ids",[]),"limitations":[] if inverse else ["No reciprocal predicate mapping is defined; the inverse relation is not inferred."]}


def relation_cycles(store, *, limit=500) -> list[dict]:
    rows=store.db.execute("SELECT id,source,target,predicate,payload FROM edges ORDER BY rowid LIMIT ?",(max(1,min(int(limit),5000)),)).fetchall()
    adjacency={}
    for row in rows:
        if not row[1] or not row[2]: continue
        adjacency.setdefault(row[1],[]).append((row[2],row[0]))
    cycles=[]; emitted=set(); visiting=[]; active=set(); done=set()
    def walk(node):
        if node in active:
            start=visiting.index(node); cycle_nodes=visiting[start:]+[node]
            key=tuple(sorted(cycle_nodes))
            if key not in emitted:
                emitted.add(key); edges=[]
                for source,target in zip(cycle_nodes,cycle_nodes[1:]): edges.extend(edge_id for candidate,edge_id in adjacency.get(source,[]) if candidate==target)
                cycles.append({"classification":"RELATIONAL_CYCLE","node_ids":cycle_nodes,"edge_ids":edges,"cognitive_circularity":False,"interpretation":"A directed graph cycle exists; semantic function and epistemic validity require context review."})
            return
        if node in done: return
        active.add(node); visiting.append(node)
        for target,_ in adjacency.get(node,[]):
            if target in active or target not in done: walk(target)
        visiting.pop(); active.remove(node); done.add(node)
    for node in list(adjacency):
        if node not in done: walk(node)
        if len(cycles)>=50: break
    return cycles


def step_dependency_cycles(steps: list[dict]) -> list[list[str]]:
    by_id={item["id"]:item for item in steps if item.get("id")}; visiting=[]; active=set(); done=set(); found=[]; signatures=set()
    def walk(step_id):
        if step_id in active:
            cycle=visiting[visiting.index(step_id):]+[step_id]; signature=tuple(sorted(set(cycle)))
            if signature not in signatures: signatures.add(signature); found.append(cycle)
            return
        if step_id in done or step_id not in by_id: return
        active.add(step_id); visiting.append(step_id)
        for dependency in by_id[step_id].get("depends_on_step_ids",[]): walk(dependency)
        visiting.pop(); active.remove(step_id); done.add(step_id)
    for item in by_id.values(): walk(item["id"])
    return found


def reorientation_options(exploration: dict, *, source_lineage: dict|None=None, repeated: bool=False) -> list[dict]:
    options=[]
    if repeated:
        options.extend([
            {"action":"change_angle","direction":"reciprocal","applicability":{"requires":"at least one persisted graph anchor and a registered reciprocal/reverse traversal","preserves":"prior paths and source attributions"},"reason":"An equivalent path and obstacle were already recorded; examine the relation from its other end."},
            {"action":"change_direction","direction":"reciprocal","applicability":{"requires":"at least one persisted graph anchor and a registered reciprocal/reverse traversal","preserves":"prior paths and source attributions"},"reason":"Compatibility alias for reciprocal exploration of the recorded relation."},
            {"action":"change_scale","scale":"explicit_fractal_level","applicability":{"requires":"a persisted FractalStructure/FractalLevel with declared referenced_ids and an available target depth","does_not_imply":"physical scale invariance"},"reason":"The current route repeats; inspect a documented substructure or enclosing system."},
            {"action":"change_granularity","scale":"explicit_fractal_level","applicability":{"requires":"an explicit nested hierarchy and a declared target depth","does_not_infer":"unrecorded memberships"},"reason":"Inspect an already represented level at a different granularity."},
            {"action":"change_dimension","applicability":{"requires":"one of the fifteen registered optional questioning dimensions","selection_authority":"caller or Brody policy"},"reason":"Reframe the unresolved dependency using a registered optional question."},
            {"action":"change_method","applicability":{"requires":"a caller/Brody-selected registered method operation and all declared inputs","historical_notice_alone":"not executable"},"reason":"Try a different allowlisted method operation when its contract inputs are available."},
            {"action":"change_reference_frame","applicability":{"requires":"a persisted point record, an explicit nonsingular transform, compatible axes and target frame","automatic_transform_inference":False},"reason":"Re-express explicit multidimensional observations in a caller-declared reference frame."},
        ])
    if source_lineage and source_lineage.get("shared_root_ids"):
        options.append({"action":"seek_independent_source","reason":"Existing documents share a declared upstream origin; choose a different registered provider group if available."})
    if len(options)<3:
        options.extend([
            {"action":"change_representation","applicability":{"requires":"caller-selected persisted or registered representation"},"reason":"Try an explicitly named alternate representation and preserve its mapping conditions."},
            {"action":"request_human_review","reason":"Several candidate paths remain; a human can choose a direction without discarding history."},
        ])
    return options[:8]

