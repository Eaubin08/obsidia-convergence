"""ReviewJoin V1: join every projection of the review component, resolve nothing.

JOIN != RESOLVE. Around the caller-chosen center event, V1 keeps the V0
envelope unchanged (component, perspective relations, lossless epistemic
contributions, unresolved targets, index conflicts) and adds, per member event,
every reading the other projections give of it, each with its dimension, its
native status (the projection's own vocabulary, never re-labelled), its
perspective and its provenance:

  occurrence    -- the sourced OccurrenceClaim and its derivation rule
  epistemic     -- one reading per V0 epistemic contribution (flow or relation)
  temporal      -- linguistic tense and BEFORE order of the temporal projection, and the
                   parser's TEMPORAL_ANCHOR / OVERLAPS relations (no order, condition or cause)
  causal        -- CAUSES / CONDITIONS / PREVENTS flows and their claim level
  exception     -- the parser's EXCEPTS(exception, host) relations (H17; never causal)
  purpose       -- EMBEDS(host -> purpose) whose content has role PURPOSE (D7; never causal)
  coordination  -- CoordinationRef membership (kind, construction, co-members); an argument
                   coordination (coordinated subject / object) is read on its host unit
  operator      -- OperatorScopeRef over a coordination the event belongs to
  contradiction -- frame contradictions naming the event
  ambiguity     -- parser ambiguity markers naming the event
  reference     -- unresolved intra-utterance references of the event

Readings coexist: several perspectives on one event are never merged, ranked
or voted, contradictory readings are both kept, and no truth scalar, winner,
world verification, memory write or authority is produced. A unified status
vocabulary across dimensions is deliberately not defined here.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Any, Mapping

from app.semantic.lattice.event_index import EventIndex, build_frame_event_index
from app.semantic.lattice.language_flow_projection import project_causal_flows, project_temporal_flows
from app.semantic.lattice.primitives import RelationKind, UtteranceFrame
from app.semantic.lattice.review_join import ReviewEnvelope, build_review_envelope

REVIEW_JOIN_V1_VERSION = "review_join_v1"
READING_DIMENSIONS = ("occurrence", "epistemic", "temporal", "causal", "exception", "purpose", "coordination",
                      "operator", "contradiction", "ambiguity", "reference")


@dataclass(frozen=True)
class ReviewJoinV1:
    envelope: ReviewEnvelope
    readings: tuple[Mapping[str, Any], ...] = ()
    open_items: Mapping[str, Any] = field(default_factory=dict)
    provenance: Mapping[str, Any] = field(default_factory=dict)
    metadata: Mapping[str, Any] = field(default_factory=dict)

    def __post_init__(self) -> None:
        object.__setattr__(self, "readings", tuple(MappingProxyType(dict(r)) for r in self.readings))
        for name in ("open_items", "provenance", "metadata"):
            object.__setattr__(self, name, MappingProxyType(dict(getattr(self, name))))

    def readings_for(self, event_id: str) -> tuple[Mapping[str, Any], ...]:
        return tuple(r for r in self.readings if r["event_id"] == event_id)

    def to_dict(self) -> dict[str, Any]:
        return {
            "envelope": self.envelope.to_dict(),
            "readings": [dict(r) for r in self.readings],
            "open_items": dict(self.open_items),
            "provenance": dict(self.provenance),
            "metadata": dict(self.metadata),
        }


def build_review_join_v1(frame: UtteranceFrame, center_event: str,
                         event_index: EventIndex | None = None) -> ReviewJoinV1:
    index = event_index if event_index is not None else build_frame_event_index(frame)
    envelope = build_review_envelope(frame, center_event, index)
    members = {e["predicate_ref"]: e["event_id"] for e in envelope.events}
    readings: list[dict[str, Any]] = []

    def add(predicate: str, dimension: str, status: Any, perspective: Any, provenance: Mapping[str, Any]) -> None:
        readings.append({"event_id": members[predicate], "predicate_ref": predicate, "dimension": dimension,
                         "status": status, "perspective": perspective, "provenance": dict(provenance)})

    for e in envelope.events:
        derivation = e["occurrence_derivation"] or {}
        add(e["predicate_ref"], "occurrence", e["occurrence_claim"], "speaker_utterance",
            {"source": "occurrence_projection", "rule": derivation.get("derivation", {}).get("rule")})
    for c in envelope.epistemic_contributions:
        if c["predicate_ref"] not in members:
            continue
        status = c["state"] if c["origin"] == "epistemic_flow" else c["relation_kind"]
        add(c["predicate_ref"], "epistemic", status, c["source_event"] or "speaker_utterance",
            {"source": c["origin"], "source_predicate": c["source_predicate"]})
    for flow in project_temporal_flows(frame):
        if flow.relation_type == "UTTERANCE_TIME" and flow.source_object in members:
            add(flow.source_object, "temporal", flow.metadata.get("linguistic_tense_aspect"), "utterance_time",
                {"source": "temporal_projection", "relation_type": "UTTERANCE_TIME",
                 "temporal_attachment": flow.metadata.get("temporal_attachment")})
        elif flow.relation_type == "BEFORE":
            for end, role, other in ((flow.source_object, "before", flow.target_object),
                                     (flow.target_object, "after", flow.source_object)):
                if end in members:
                    add(end, "temporal", f"BEFORE:{role}", other,
                        {"source": "temporal_projection", "relation_type": "BEFORE",
                         "evidence": flow.provenance.get("relation_evidence")})
    for flow in project_causal_flows(frame):
        ends = ((m, "source") for m in frame.relation_members(flow.source_object))
        for end, role in (*ends, (flow.target_object, "target")):
            if end in members:
                add(end, "causal", f"{flow.relation_type}:{role}",
                    flow.target_object if role == "source" else flow.source_object,
                    {"source": "causal_projection", "claim_level": flow.metadata.get("claim_level"),
                     "validated_proof": flow.metadata.get("validated_proof"),
                     "coordination": flow.metadata.get("coordination_members")})
    # D6: relations the flow projections do not carry are read from the frame itself, each in
    # its own native vocabulary: H05 TEMPORAL_ANCHOR / OVERLAPS (temporal) and H17 EXCEPTS
    # (exception: never causal, never a condition)
    for r in frame.relations:
        dimension = {RelationKind.TEMPORAL_ANCHOR.value: "temporal", RelationKind.OVERLAPS.value: "temporal",
                     RelationKind.EXCEPTS.value: "exception"}.get(r.kind)
        if dimension is None:
            continue
        for end, role, other in ((r.source, "source", r.target), (r.target, "target", r.source)):
            for m in frame.relation_members(end):
                if m in members:
                    add(m, dimension, f"{r.kind}:{role}", other,
                        {"source": "parser", "relation_kind": r.kind, "evidence": r.evidence})
    # D7: a purpose embedded under its host (role PURPOSE): read on both ends, never causal
    roles = {u.id: u.role for u in frame.units}
    for r in frame.relations:
        if r.kind != RelationKind.EMBEDS.value or roles.get(r.target) != "PURPOSE":
            continue
        for end, role, other in ((r.source, "host", r.target), (r.target, "purpose", r.source)):
            if end in members:
                add(end, "purpose", f"PURPOSE:{role}", other,
                    {"source": "parser", "relation_kind": r.kind, "evidence": r.evidence})
    for c in frame.coordinations:
        if c.member_kind == "argument":
            # "Paul et Nadia lancent P ou Q": an argument coordination is read on its host unit
            # (kind, construction, role and member texts kept; never fused into one argument)
            if c.host in members:
                add(c.host, "coordination", f"{c.kind}:{c.construction}", c.id,
                    {"source": "parser", "role": c.role, "members": list(c.members),
                     "member_texts": list(c.member_texts)})
            continue
        for m in c.members:
            if m in members:
                add(m, "coordination", f"{c.kind}:{c.construction}", c.id,
                    {"source": "parser", "co_members": [x for x in c.members if x != m]})
    for o in frame.operator_scopes:
        for m in frame.relation_members(o.scope):
            if m in members:
                add(m, "operator", f"{o.kind}:{o.speech_act}", o.id,
                    {"source": "parser", "scope": o.scope, "target": o.target, "operator_source": o.source})
    for text in frame.contradictions:
        pair = text.rsplit(":", 1)[-1].split("/")
        for m in pair:
            if m in members:
                add(m, "contradiction", text, [x for x in pair if x != m], {"source": "parser"})
    for marker in frame.ambiguities:
        for m in members:
            if marker.endswith(f":{m}") or f":{m}:" in marker:
                add(m, "ambiguity", marker, "parser", {"source": "parser"})
    for ref in frame.unresolved_references:
        m = ref.split(":", 1)[0]
        if m in members:
            add(m, "reference", f"UNRESOLVED:{ref.split(':', 1)[1]}", "parser", {"source": "parser"})

    order = {d: i for i, d in enumerate(READING_DIMENSIONS)}
    units = {u.id: i for i, u in enumerate(frame.units)}
    readings.sort(key=lambda r: (units[r["predicate_ref"]], order[r["dimension"]]))
    return ReviewJoinV1(
        envelope=envelope,
        readings=tuple(readings),
        open_items={
            "closure": frame.closure,
            "closure_blockers": list(frame.closure_blockers),
            "missing": list(frame.missing),
            "unresolved_targets": len(envelope.unresolved),
            "index_conflicts": len(envelope.conflicts),
        },
        provenance={
            "source": REVIEW_JOIN_V1_VERSION,
            "envelope": envelope.provenance["source"],
            "center_selected_by": "caller",
            "dimensions": list(READING_DIMENSIONS),
            "status_vocabulary": "native_per_dimension (no cross-dimension mapping)",
        },
        metadata={
            "truth": None,
            "winner": None,
            "conflict_resolution": "none",
            "consensus": "none",
            "fusion": "none",
            "MEMORY_WRITE": 0,
            "AUTHORIZED_FLOW_CREATED": 0,
            "EXECUTED_FLOW_CREATED": 0,
            "VERIFIED_FLOW_CREATED": 0,
            "KX108_CALLED": 0,
        },
    )


# Situated views extend the existing review surface; ReviewJoinV1 above is
# still JOIN != RESOLVE. Local attribution never changes its winner/truth.
CONTEXTUAL_REVIEW_SCHEMA = 'SENS_CONTEXTUAL_REVIEW_V1'
SITUATED_CONTEXT_SCHEMA = 'SENS_SITUATED_CONTEXT_V1'
MAX_CONTEXTUAL_BYTES = 60_000
MAX_CONTEXTUAL_HISTORY = 8
_FUNCTION_ROLES = {
    'ASSISTANCE_RESOURCE':'INSTRUMENT', 'JOINT_PARTICIPATION':'CO_PARTICIPANT',
    'DOCUMENTARY_CONTENT':'INFORMATION_SOURCE', 'MANNER_OF_EXECUTION':'MANNER',
    'REFERENCE_STANDARD':'REFERENCE_TARGET', 'ADDRESSEE':'RECIPIENT',
    'EXCLUSION':'EXCLUDED_RESOURCE', 'DECLARED_SOURCE':'SOURCE',
    'INSTRUMENTAL_EVENT':'INSTRUMENTAL_EVENT',
}
_CONTEXTUAL_BOUNDARY = {
    'readonly':True,'decision_authority':'KX108_ONLY','allowed_to_decide':False,
    'allowed_to_act':False,'memory_write':False,'canonical_write':False,
    'emits_act':False,'kernel_mutation':False,'verified_fact':False,
    'world_fact_established':False,'validated_causal_proof':False,
    'observation_performed':False,'publication_permitted':False,'human_review_required':True,
}


def contextual_digest(value):
    """Content identity, not source authentication or documentary qualification."""
    import hashlib,json
    return hashlib.sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,
        separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()


@dataclass(frozen=True)
class ContextualReview:
    """Deeply immutable snapshot using the existing canonical-JSON pattern."""
    payload_json: str

    def to_dict(self):
        import json
        return json.loads(self.payload_json)


def _contextual_relations(frame):
    """Project alternatives from retained SENS structures, never resolve nouns."""
    from dataclasses import asdict
    from app.semantic.lattice.french_grammar import _tokenize,_np_from,_feats
    relations=[]
    for b in frame.oblique_arguments:
        if b.role!='UNRESOLVED':roles=[b.role]
        elif b.marker=='avec':roles=['INSTRUMENT','CO_PARTICIPANT','INFORMATION_SOURCE','MANNER']
        elif b.marker in {'à','a'}:roles=['REFERENCE_TARGET','RECIPIENT','DESTINATION','ATTRIBUTE_RELATION']
        else:roles=['UNRESOLVED']
        relations.append({'relation_ref':b.id,'host':b.unit,'marker':b.marker,
            'argument':asdict(b.argument),'argument_sha256':contextual_digest(asdict(b.argument)),
            'roles':roles,'canonical_role':b.role,'basis':'SENS_OBLIQUE_ARGUMENT','span':b.span})
    toks,_,_=_tokenize(frame.raw)
    # An existing gerund remains an event. A possible means link is a separate
    # reading, not a replacement of that event or an occurrence assertion.
    for u in frame.units:
        at=next((i for i,t in enumerate(toks) if t.start==u.span[0]),None)
        if (at and toks[at-1].low=='en' and (u.verb_form=='GERUND'
                or (toks[at].low.endswith('ant') and _feats(toks[at]) & {'PP','PPR'}))):
            arg=[asdict(a) for a in u.objects]
            relations.append({'relation_ref':'gerund:'+u.id,'host':u.id,'marker':'en '+toks[at].low,
                'argument':arg,'argument_sha256':contextual_digest(arg),
                'roles':['INSTRUMENTAL_EVENT','CONCURRENT_EVENT'],'canonical_role':None,
                'basis':'SENS_RETAINED_PARTICIPIAL_EVENT','span':u.span})
    # A verbless sans span is retained by SENS as open content. Represent a
    # possible exclusion using its OWN tokenizer/NP reader; never clear missing.
    for i,t in enumerate(toks):
        if t.low!='sans' or i+1>=len(toks):continue
        arg,_=_np_from(toks,i+1)
        if arg is None:continue
        if any(r['marker']=='sans' and r['span'] and r['span'][0]==t.start for r in relations):continue
        relations.append({'relation_ref':'retained:'+str(t.start),'host':None,'marker':'sans',
            'argument':asdict(arg),'argument_sha256':contextual_digest(asdict(arg)),
            'roles':['EXCLUDED_RESOURCE'],'canonical_role':None,
            'basis':'SENS_RETAINED_NOMINAL_SPAN','span':(t.start,arg.span[1])})
    return relations


def contextualize_review(frame, *, context=None, previous=None, axes=None):
    """Situated hypotheses around existing review/projections, no second engine.

    Input bindings declare a function in a hypothetical situation. They do not
    establish world facts, validate B7 context, close C273 or call KX108.
    """
    import copy,hashlib,json
    from dataclasses import asdict
    from datetime import datetime
    from pathlib import Path
    from app.semantic.lattice.projections import ProjectionAxis,project
    from app.semantic.lattice.semantic_closure import semantic_closure
    if (frame.boundary.get('readonly') is not True or frame.boundary.get('decision_authority')!='KX108_ONLY'
            or frame.boundary.get('memory_write') is not False or frame.boundary.get('emits_act') is not False):
        raise ValueError('invalid SENS boundary')
    frame_sha=contextual_digest(asdict(frame));expression_sha=hashlib.sha256(frame.raw.encode()).hexdigest()
    defaults={'schema':SITUATED_CONTEXT_SCHEMA,'frame_sha256':frame_sha,'source_ref':None,'perspective_id':None,
        'participants':{'emitter':None,'receiver':None,'narrator':None},'intention':None,
        'situation':None,'location':None,'culture':None,
        'times':{'expression':None,'interpretation':None,'observation':None,'reevaluation':None},
        'functional_relations':[],'excluded_roles':[]}
    c=copy.deepcopy(defaults if context is None else context)
    def bounded(value,limit=512):return isinstance(value,str) and 0<len(value)<=limit
    if not isinstance(c,dict) or set(c)!=set(defaults) or c['schema']!=SITUATED_CONTEXT_SCHEMA or c['frame_sha256']!=frame_sha:
        raise ValueError('context schema or frame mismatch')
    if context is not None and not bounded(c['source_ref']):raise ValueError('context source absent')
    if c['perspective_id'] is not None and not bounded(c['perspective_id'],128):raise ValueError('invalid perspective')
    if not isinstance(c['participants'],dict) or set(c['participants'])!={'emitter','receiver','narrator'}:
        raise ValueError('invalid participants')
    if any(v is not None and not bounded(v,128) for v in c['participants'].values()):raise ValueError('invalid participant')
    for key in ('situation','location','culture'):
        if c[key] is not None and not bounded(c[key]):raise ValueError('invalid contextual dimension')
    if c['intention'] is not None:
        if (not isinstance(c['intention'],dict) or set(c['intention'])!={'value','source_ref'}
                or not all(bounded(v) for v in c['intention'].values())):raise ValueError('intent must be explicitly sourced')
    if not isinstance(c['times'],dict) or set(c['times'])!=set(defaults['times']):raise ValueError('invalid time dimensions')
    for value in c['times'].values():
        if value is not None:
            if not bounded(value,64):raise ValueError('invalid contextual time')
            try:instant=datetime.fromisoformat(value)
            except ValueError:raise ValueError('invalid contextual time') from None
            if instant.tzinfo is None:raise ValueError('contextual time requires explicit timezone')
    if (not isinstance(c['functional_relations'],list) or len(c['functional_relations'])>16
            or not isinstance(c['excluded_roles'],list) or len(c['excluded_roles'])>16):raise ValueError('context relation bound')
    relations=_contextual_relations(frame);by_ref={r['relation_ref']:r for r in relations}
    bindings={};exclusions={}
    for item in c['functional_relations']:
        if not isinstance(item,dict) or set(item)!={'relation_ref','argument_sha256','function','source_ref'}:
            raise ValueError('invalid functional binding')
        if (not isinstance(item['relation_ref'],str) or item['relation_ref'] not in by_ref
                or not isinstance(item['function'],str) or item['function'] not in _FUNCTION_ROLES
                or not bounded(item['source_ref']) or not bounded(c['perspective_id'],128)):
            raise ValueError('functional binding not scoped')
        r=by_ref[item['relation_ref']];role=_FUNCTION_ROLES[item['function']]
        if item['argument_sha256']!=r['argument_sha256'] or role not in r['roles']:
            raise ValueError('binding argument/function mismatch')
        bindings.setdefault(item['relation_ref'],[]).append({**item,'role':role})
    for item in c['excluded_roles']:
        if (not isinstance(item,dict) or set(item)!={'relation_ref','role','source_ref'}
                or not isinstance(item['relation_ref'],str) or item['relation_ref'] not in by_ref
                or item['role'] not in by_ref[item['relation_ref']]['roles'] or not bounded(item['source_ref'])):
            raise ValueError('invalid exclusion')
        exclusions.setdefault(item['relation_ref'],set()).add(item['role'])
    interpretations=[];selections=[];addressed=[];open_relations=[]
    for r in relations:
        ref=r['relation_ref'];declared={b['role'] for b in bindings.get(ref,[])}
        excluded=exclusions.get(ref,set());conflict=bool(declared&excluded)
        selected=next(iter(declared)) if len(declared)==1 and not conflict else None
        if not declared and r['canonical_role'] not in {None,'UNRESOLVED'} and r['canonical_role'] not in excluded:
            selected=r['canonical_role']
        for role in r['roles']:
            reading={'reading_id':'reading:'+contextual_digest([expression_sha,ref,role])[:24],
                'relation_ref':ref,'host':r['host'],'marker':r['marker'],'role':role,
                'argument':copy.deepcopy(r['argument']),'argument_sha256':r['argument_sha256'],
                'status':'INTERPRETATION_CONTEXTUALIZED' if role==selected else 'INTERPRETATION_POSSIBLE',
                'perspective_id':c['perspective_id'],'context_status':'EXCLUDED_IN_CONTEXT' if role in excluded else 'POSSIBLE_IN_CONTEXT',
                'scope':{'frame_sha256':frame_sha,'context_sha256':contextual_digest(c)},
                'provenance':{'basis':r['basis'],'span':r['span'],'context_sources':[b['source_ref'] for b in bindings.get(ref,[])],
                              'canonical_role':r['canonical_role']},'verified_fact':False}
            interpretations.append(reading)
            if role==selected:
                selections.append(copy.deepcopy(reading))
                if r['canonical_role']=='UNRESOLVED':addressed.append('oblique_role_unresolved:'+ref)
        if selected is None:open_relations.append(ref)
    index=build_frame_event_index(frame);closure=semantic_closure(frame,index)
    joins=[build_review_join_v1(frame,e.event_ref.event_id,index).to_dict() for e in index.events()]
    unaddressed=[x for x in frame.closure_blockers if x not in addressed]
    semantic_remaining=[x for x in closure.reasons if x not in {'frame:'+b for b in addressed}]
    inconsistent=bool(frame.contradictions or index.conflicts)
    chosen_axes=tuple(ProjectionAxis) if axes is None else tuple(axes)
    if not all(isinstance(x,ProjectionAxis) for x in chosen_axes) or len(set(chosen_axes))!=len(chosen_axes):
        raise ValueError('invalid presentation axes')
    snapshot={'expression_sha256':expression_sha,'frame_ref':index.frame_ref,'frame_sha256':frame_sha,
        'participants':copy.deepcopy(c['participants']),'perspective_id':c['perspective_id'],
        'intention':copy.deepcopy(c['intention']),'times':copy.deepcopy(c['times']),'context':c,
        'interpretations':interpretations,'local_selections':selections,'review_joins':joins,
        'presentation_axes':[x.value for x in chosen_axes],'universal_hierarchy':False,
        'projections':{x.value:project(frame,x) for x in chosen_axes},
        'local_coherence':{'grammar':'INCONSISTENT' if inconsistent else ('OPEN' if frame.missing else 'STRUCTURED'),
            'relation':'OPEN' if open_relations else 'COHERENT_RELATIVE_TO_CONTEXT',
            'corroboration':'NOT_ESTABLISHED','governance':'NON_SOVEREIGN_INTERPRETATION_ONLY'},
        'original_frame_closed':frame.closure,'original_closure_blockers':list(frame.closure_blockers),
        'original_semantic_reasons':list(closure.reasons),'contextually_addressed_blockers':addressed,
        'unaddressed_blockers':unaddressed,'unaddressed_semantic_reasons':semantic_remaining,
        'local_meaning_closed':bool(frame.units) and not (inconsistent or unaddressed or semantic_remaining or open_relations),
        'boundary':dict(_CONTEXTUAL_BOUNDARY),
        'provenance':{'source':'review_join_v1.contextualize_review','source_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
            'selection':'explicit scoped functional context; never a truth score',
            'history':'supplied snapshots; no physical chronology inferred'},'parent_revision_id':None}
    history=[]
    if previous is not None:
        if not isinstance(previous,ContextualReview):raise ValueError('invalid previous view')
        p=previous.to_dict()
        if p.get('schema')!=CONTEXTUAL_REVIEW_SCHEMA or set(p)!={'schema','snapshot','history'}:
            raise ValueError('invalid previous schema')
        previous_snapshots=[*p['history'],p['snapshot']]
        if len(previous_snapshots)>MAX_CONTEXTUAL_HISTORY:raise ValueError('context history bound exceeded')
        parent=None
        for prior in previous_snapshots:
            raw={k:v for k,v in prior.items() if k!='revision_id'}
            if (prior.get('revision_id')!='revision:'+contextual_digest(raw)
                    or prior.get('expression_sha256')!=expression_sha or prior.get('boundary')!=_CONTEXTUAL_BOUNDARY
                    or prior.get('parent_revision_id')!=parent):raise ValueError('previous view integrity mismatch')
            parent=prior['revision_id']
        history=previous_snapshots;snapshot['parent_revision_id']=parent
    snapshot['revision_id']='revision:'+contextual_digest(snapshot)
    payload={'schema':CONTEXTUAL_REVIEW_SCHEMA,'snapshot':snapshot,'history':history}
    encoded=json.dumps(payload,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False)
    if len(encoded.encode())>MAX_CONTEXTUAL_BYTES:raise ValueError('contextual representation exceeds bound')
    return ContextualReview(encoded)
