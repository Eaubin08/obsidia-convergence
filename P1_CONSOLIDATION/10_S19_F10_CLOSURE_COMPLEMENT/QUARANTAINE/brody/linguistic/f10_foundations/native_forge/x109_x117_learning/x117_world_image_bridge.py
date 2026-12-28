from __future__ import annotations
from typing import Any, Dict, List
from brody.world import contextual_scene_graph_p165c as csg
from app.world_model import WorldHypothesisSet, WorldMaterialRef, WorldStateHypothesis


def evaluate_hypothesis_with_world_image(*, hypothesis_id: str, family: str, antecedent_node: str, rel_verb_node: str, proposed_edges: List[tuple[str, str, str]], missing_nodes: List[str] | None=None) -> Dict[str, Any]:
    """Project a Brody structural hypothesis into World Image (contextual_scene_graph_p165c + M41).

    World Image checks structural consistency (contradictions / dangling edges).
    It NEVER replaces Brody's grammar parser, NEVER imposes an interpretation, and NEVER mutates KX108.
    """
    missing = set(missing_nodes or [])
    nodes = [csg.node(n) for n in (antecedent_node, rel_verb_node) if n not in missing]
    edges = [csg.edge(a, b, rel, source='SIMULATED', evidence=[hypothesis_id]) for a, b, rel in proposed_edges]
    assessment = csg.assess(nodes, edges)
    mat = WorldMaterialRef(ref_kind='g8.hypothesis', ref_id=hypothesis_id, source_label=family)
    hyp = WorldStateHypothesis(hypothesis_kind='STATE_OF_PRESUMED_REFERENT', presumed_referent_ref=mat, material_refs=(mat,), modality_label='g8.structural_graph')
    hyp_alt = WorldStateHypothesis(hypothesis_kind='REFERENT_IDENTITY', presumed_referent_ref=mat, material_refs=(mat,), modality_label='g8.alternative_hold')
    hset = WorldHypothesisSet(subject_ref=mat, members=(hyp, hyp_alt))
    return {'hypothesis_id': hypothesis_id, 'family': family, 'world_image_module': 'contextual_scene_graph_p165c + m41_world_model', 'csg_status': assessment['status'], 'contradictions': assessment.get('contradictions', []), 'reason': assessment.get('reason', 'NONE'), 'm41_set_id': hset.hypothesis_set_id if hasattr(hset, 'hypothesis_set_id') else getattr(hyp, 'hypothesis_id', hypothesis_id), 'admissible': assessment['status'] == 'SCENE_CANDIDATE', 'decision': 'ADMITTED_FOR_SANDBOX' if assessment['status'] == 'SCENE_CANDIDATE' else f"REJECTED_OR_HOLD_{assessment['status']}"}
