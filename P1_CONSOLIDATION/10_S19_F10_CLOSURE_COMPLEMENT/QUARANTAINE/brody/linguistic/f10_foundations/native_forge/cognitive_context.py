"""Read-only F10 exploration from current P4 observations, not a user oracle."""
from copy import deepcopy
import hashlib
import json

# Explicit structural correspondences, not lexical keyword matching or R11 preconditions.
_RELATION_FAMILIES = {
    "SUBJECT": "subject_predicate",
    "DIRECT_OBJECT": "objects_recipients",
    "PREPOSED_DIRECT_OBJECT": "objects_recipients",
    "INDIRECT_OBJECT": "objects_recipients",
    "OBLIQUE": "prepositions_complements",
    "OBLIQUE_COMPLEMENT": "prepositions_complements",
    "NOMINAL_COMPLEMENT": "noun_groups",
    "CONSTITUENT_NEGATION": "negation_interrogation",
    "AGENT": "active_passive",
}

def _hash(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False,
                                     allow_nan=False).encode("utf-8")).hexdigest()

def _hold(reason):
    return dict(schema="BRODY_F10_COGNITIVE_CONTEXT_V1", status="HOLD", reason=reason,
                advisory_only=True, decision_authority="KX108_ONLY", verified_fact=False,
                memory_write=False, execution_authorized=False)

def consume_structural_context(request, context):
    """One bounded exploratory composition; never certify or alter the input graph."""
    from . import construction as native
    from . import matrix_interactions as matrices
    from . import dependency_graph as graphs
    from . import generate_x36_suite as engine
    graph=context.get("structural_graph")
    diag=context.get("structural_diagnostics")
    language=context.get("language")
    if not isinstance(request,str) or not isinstance(graph,dict) or not isinstance(diag,dict):
        return _hold("NATIVE_CONTEXT_REQUIRED")
    raw_hash=hashlib.sha256(request.encode("utf-8")).hexdigest()
    if (language not in ("fr","en") or context.get("source_text")!=request
        or context.get("readonly") is not True or context.get("decision_authority")!="KX108_ONLY"
        or graph.get("schema")!="BRODY_STRUCTURAL_DECIPHERING_V0"
        or graph.get("original_expression")!=request
        or graph.get("provenance",{}).get("p1_source_sha256")!=raw_hash
        or diag.get("schema")!="NATIVE_STRUCTURAL_DIAGNOSTICS_V1"
        or diag.get("provenance",{}).get("raw_sha256")!=raw_hash
        or diag.get("provenance",{}).get("graph_sha256")!=_hash(graph)):
        return _hold("SOURCE_BINDING_INVALID")
    b=graph.get("boundary",{})
    if (b.get("readonly") is not True or b.get("decision_authority")!="KX108_ONLY"
        or any(b.get(k) is not False for k in ("memory_write","verified_fact","execution_authorized"))):
        return _hold("BOUNDARY_INVALID")
    if len(request)>4096: return _hold("EXPLORATION_INPUT_BOUND")
    groups={}
    for g in graph.get("groups",[]):
        if not isinstance(g,dict): continue
        s=g.get("span")
        if (isinstance(g.get("id"),str) and isinstance(s,(tuple,list)) and len(s)==2
            and all(type(i) is int for i in s) and 0<=s[0]<s[1]<=len(request)
            and request[s[0]:s[1]]==g.get("raw")):
            groups[g["id"]]=g
    evidence=[]
    def add(family, record, anchor):
        if family in engine.COMPOSABLE and anchor in groups:
            evidence.append(dict(family=family, anchor=anchor, span=list(groups[anchor]["span"]), record=deepcopy(record)))
    for g in groups.values():
        if g.get("kind")=="NP": add("noun_groups",g,g["id"])
    topology=None
    for d in graph.get("dependencies",[]):
        if not isinstance(d,dict): continue
        h,k=d.get("head"),d.get("dependent")
        if h not in groups or k not in groups: continue
        relation=d.get("relation")
        if relation in _RELATION_FAMILIES: add(_RELATION_FAMILIES[relation],d,k)
        if relation=="SUBORDINATION": topology="SUBORD_CHAIN"
        elif relation=="COORDINATION" and topology is None: topology="COORD_CHAIN"
    for a in graph.get("native_agreements",[]):
        if isinstance(a,dict) and a.get("kind") in ("SUBJECT_VERB","NOUN_ADJECTIVE","DETERMINER_NOUN","SUBJECT_PARTICIPLE"):
            add("agreement",a,a.get("dependent"))
    evidence.sort(key=lambda e:(e["span"][0],e["span"][1],e["family"]))
    families=list(dict.fromkeys(e["family"] for e in evidence))
    if not families: return _hold("NO_SOURCE_BOUND_COMPOSABLE_FAMILY")
    selected=families[:4]
    def checked(envelope):
        if (not isinstance(envelope,dict) or envelope.get("status")!="STRUCTURAL_RESULT_AVAILABLE"
            or envelope.get("decision_authority")!="KX108_ONLY"
            or any(envelope.get(k) is not False for k in ("verified_fact","memory_write","execution_authorized"))):
            return None
        result=envelope.get("result")
        return result if native._digest(result)==envelope.get("result_sha256") else None
    matrix=matrices.matrix_context(families=selected,language=language)
    m=checked(matrix)
    if m is None: return _hold("MATRIX_CONTEXT_UNAVAILABLE")
    exploration=None
    reason="NO_STRUCTURAL_EXPLORATION_TRIGGER"
    # Only current structural ambiguity or an observed clause relation triggers a probe.
    # Topology default is an experimental choice, not a claim about the user sentence.
    if (len(selected)>=2 and m.get("eligible_for_explicit_x36_product") is True
        and (topology is not None or diag.get("ambiguity_count",0)>0)):
        candidate=graphs.dependency_graph(families=selected,language=language,
            seed=int(raw_hash[:16],16),topology=topology or "COORD_CHAIN",observe=True)
        result=checked(candidate)
        if result is not None:
            exploration=candidate
            reason="EXPLORATORY_GRAPH_AVAILABLE"
        else:
            reason="EXPLORATORY_GRAPH_HOLD"
    return dict(schema="BRODY_F10_COGNITIVE_CONTEXT_V1",status="CONTEXT_AVAILABLE",
        source_sha256=raw_hash,graph_sha256=_hash(graph),observed_families=families,
        selected_exploration_families=selected,deferred_families=families[4:],
        structural_evidence=evidence,matrix_context=matrix,exploration=exploration,
        exploration_status=reason,probe_is_user_oracle=False,probe_is_user_graph=False,
        r11_preconditions_modified=False,current_mastery_certified=False,
        advisory_only=True,decision_authority="KX108_ONLY",verified_fact=False,
        memory_write=False,execution_authorized=False)
