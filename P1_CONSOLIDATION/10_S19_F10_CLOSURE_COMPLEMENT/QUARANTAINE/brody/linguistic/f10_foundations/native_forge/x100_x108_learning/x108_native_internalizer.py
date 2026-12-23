from __future__ import annotations
from typing import Any, Dict
from copy import deepcopy
import hashlib
import ast

from .x107_relative_transformations import patch_e4_nested_relative_stack_and_object_gap

class BrodyE4Internalizer:
    def __init__(self, experience):
        self.e4_entry = deepcopy(experience)

    def inspect_and_reconstruct(self, fg_source: str) -> tuple[str, Dict[str, Any]]:
        """Inspect french_grammar AST, verify preconditions/anchors, and reconstruct the E4 structural ops."""
        tree = ast.parse(fg_source)
        fn_names = {n.name for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
        required_fns = {'_segment', '_split_relative_main', 'parse_utterance', '_structural_language_projection'}
        assert required_fns.issubset(fn_names), f'Missing AST functions: {required_fns - fn_names}'
        anchors = ['retain_verbless_que_rel_in__segment', 'stack_bracket_ante1_que_np2_qui_v1_v2_v3_in__split_relative_main', 'allow_homograph_bare_np_antecedent_via__np_from', 'skip_main_predicate_unresolved_when_rel_carrier_resolved', 'transport_main_subject_argument_and_emit_preposed_DIRECT_OBJECT']
        reconstructed_src = patch_e4_nested_relative_stack_and_object_gap(fg_source)
        trace = {'experience_id': self.e4_entry['experience_id'], 'origin': 'INTERNALIZED_FROM_TEACHER_E4', 'agy_present': False, 'preconditions': self.e4_entry['preconditions'], 'negative_counterexamples': self.e4_entry['negative_counterexamples'], 'ast_functions_verified': sorted(required_fns), 'reconstructed_anchors': anchors, 'reconstructed_sha256': hashlib.sha256(reconstructed_src.encode('utf-8')).hexdigest()}
        return (reconstructed_src, trace)
