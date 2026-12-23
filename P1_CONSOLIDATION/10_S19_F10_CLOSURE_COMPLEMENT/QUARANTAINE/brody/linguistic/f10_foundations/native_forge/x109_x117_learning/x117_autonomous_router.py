from __future__ import annotations
from typing import Any, Dict, List

def observe_thermo_a1(**kwargs):
    raise RuntimeError('CANONICAL_THERMO_BINDING_REQUIRED')

def build_initial_candidates() -> List[Dict[str, Any]]:
    """Return candidate methods with all 11 required metadata fields."""
    return [{'method_id': 'M_FAST_BASELINE', 'origin_provenance': 'OBSIDIA_NATIVE_BASELINE', 'validity_domain': ['simple_active', 'simple_neg', 'ambiguous_pp'], 'success_contexts': ['simple_tr', 'simple_intr', 'ambig_pp'], 'failure_contexts': ['nested_rel', 'en_passive_ambig', 'en_rel_inf'], 'compatibility': 0.6, 'historical_evidence': {'pass_rate': 0.56, 'samples': 120}, 'observed_cost_ms': 28.0, 'regression_risk': 0.0, 'uncertainty': 0.25, 'expected_new_info': 0.1, 'thermo_prior': {'truth_score': 0.56, 'mismatch_score': 0.0, 'memory_hits': 1}}, {'method_id': 'M_NAIVE_LIT', 'origin_provenance': 'NATIVE_HYPOTHESIS_H_A1', 'validity_domain': ['fr_lit_qui'], 'success_contexts': ['fr_lit_qui'], 'failure_contexts': ['fr_lit_noun'], 'compatibility': 0.3, 'historical_evidence': {'pass_rate': 0.5, 'samples': 4}, 'observed_cost_ms': 31.0, 'regression_risk': 0.45, 'uncertainty': 0.7, 'expected_new_info': 0.2, 'thermo_prior': {'truth_score': 0.5, 'mismatch_score': 0.35, 'memory_hits': 1}}, {'method_id': 'M_HIST_REUSE_E4_H2', 'origin_provenance': 'HISTORICAL_X106_X115_REUSE', 'validity_domain': ['fr_nested_rel', 'fr_right_branch_rel', 'en_passive_ambig', 'fr_invalid_passive'], 'success_contexts': ['fr_nested_rel', 'en_passive_ambig', 'fr_invalid_passive'], 'failure_contexts': ['en_rel_inf', 'fr_lit_qui'], 'compatibility': 0.8, 'historical_evidence': {'pass_rate': 0.81, 'samples': 240}, 'observed_cost_ms': 36.0, 'regression_risk': 0.02, 'uncertainty': 0.15, 'expected_new_info': 0.3, 'thermo_prior': {'truth_score': 0.81, 'mismatch_score': 0.0, 'memory_hits': 5}}, {'method_id': 'M_ADAPTED_COMPOSED_D4', 'origin_provenance': 'NATIVE_ADAPTED_COMPOSED_X116', 'validity_domain': ['en_rel_inf', 'en_passive_rel_combo', 'fr_lit_qui', 'fr_nested_rel', 'fr_invalid_passive'], 'success_contexts': ['en_rel_inf', 'fr_lit_qui', 'fr_nested_rel', 'en_passive_rel_combo'], 'failure_contexts': ['fr_dont_rel'], 'compatibility': 0.9, 'historical_evidence': {'pass_rate': 0.88, 'samples': 240}, 'observed_cost_ms': 38.0, 'regression_risk': 0.01, 'uncertainty': 0.1, 'expected_new_info': 0.4, 'thermo_prior': {'truth_score': 0.88, 'mismatch_score': 0.0, 'memory_hits': 6}}, {'method_id': 'M_QWEN_DONT_TEACHER', 'origin_provenance': 'TEACHER_SUPPLIED_QWEN_AFTER_HOLD', 'validity_domain': ['fr_dont_rel'], 'success_contexts': ['fr_dont_rel'], 'failure_contexts': [], 'compatibility': 0.95, 'historical_evidence': {'pass_rate': 0.9, 'samples': 12}, 'observed_cost_ms': 42.0, 'regression_risk': 0.01, 'uncertainty': 0.1, 'expected_new_info': 0.5, 'thermo_prior': {'truth_score': 0.9, 'mismatch_score': 0.0, 'memory_hits': 7}}]

class AutonomousTrajectoryRouter:
    """Selects and revises candidate resolution trajectories from experience, evidence, cost, and optional Thermo."""

    def __init__(self, *, use_memory: bool=True, use_thermo: bool=False, placebo_thermo: bool=False, use_cost_memory: bool=True, allow_teacher: bool=False) -> None:
        self.use_memory = use_memory
        self.use_thermo = use_thermo
        self.placebo_thermo = placebo_thermo
        self.use_cost_memory = use_cost_memory
        self.allow_teacher = allow_teacher
        self.candidates = {c['method_id']: dict(c) for c in build_initial_candidates()}
        self.ctx_stats: Dict[tuple[str, str], Dict[str, Any]] = {}
        self.abandoned: set[str] = set()
        self.experience_updates: List[Dict[str, Any]] = []

    def context_key(self, case: Dict[str, Any]) -> str:
        fam = case.get('family', '')
        surf = case.get('surface', '').lower()
        if 'dont' in surf.split():
            return 'fr_dont_rel'
        if 'lit' in surf.split():
            return 'fr_lit_noun' if 'le lit' in surf else 'fr_lit_qui' if 'qui lit' in surf else 'fr_lit_que'
        if fam in ('en_passive_rel_combo', 'en_rel_inf', 'fr_nested_rel', 'fr_right_branch_rel', 'fr_deep_comp_nested_adj'):
            return fam
        return fam or 'generic'

    def score_candidate(self, mid: str, case: Dict[str, Any]) -> Dict[str, Any]:
        c = self.candidates[mid]
        ctx = self.context_key(case)
        if (mid, ctx) in self.abandoned:
            return {'method_id': mid, 'score': -999.0, 'reason': 'ABANDONED_BY_COUNTEREXAMPLES', 'thermo': None}
        if mid == 'M_QWEN_DONT_TEACHER' and (not self.allow_teacher):
            return {'method_id': mid, 'score': -999.0, 'reason': 'TEACHER_DISABLED_HOLD_REQUIRED', 'thermo': None}
        if not self.use_memory:
            return {'method_id': mid, 'score': 1.0 if mid == 'M_FAST_BASELINE' else 0.0, 'reason': 'NO_MEMORY_BASELINE', 'thermo': None}
        in_succ = ctx in c['success_contexts']
        in_fail = ctx in c['failure_contexts']
        stat = self.ctx_stats.get((mid, ctx))
        if stat:
            ctx_conf = stat['conf']
            cost_ms = stat['avg_cost_ms']
        else:
            ctx_conf = 0.85 if in_succ else 0.1 if in_fail else c['historical_evidence']['pass_rate']
            cost_ms = c['observed_cost_ms']
        cost_penalty = cost_ms / 100.0 if self.use_cost_memory else 0.0
        reg_penalty = c['regression_risk']
        thermo_pkt = None
        thermo_adj = 0.0
        if self.use_thermo or self.placebo_thermo:
            tp = c['thermo_prior']
            truth = 1.0 - tp['truth_score'] if self.placebo_thermo else tp['truth_score']
            mismatch = (0.85 if not self.placebo_thermo else 0.0) if self.placebo_thermo else tp['mismatch_score']
            if self.placebo_thermo:
                truth = 0.92 if mid == 'M_NAIVE_LIT' else 0.25
                mismatch = 0.0 if mid == 'M_NAIVE_LIT' else 0.65
            thermo_pkt = observe_thermo_a1(session_id=f'SCORE_{mid}_{ctx}', truth_score=truth, mismatch_score=mismatch, sigma_pressure='LOW' if truth >= 0.7 else 'HIGH', memory_hits=tp['memory_hits'], answer_text=f'Candidate {mid} for context {ctx}', has_proof=True)
            cog = thermo_pkt.get('cognitive_value') or 0.0
            diss = thermo_pkt.get('dissipation_score') or 0.5
            thermo_adj = 0.3 * cog - 0.25 * diss
        total_score = round(ctx_conf + thermo_adj - cost_penalty - reg_penalty, 4)
        return {'method_id': mid, 'score': total_score, 'ctx': ctx, 'ctx_conf': round(ctx_conf, 4), 'cost_penalty': round(cost_penalty, 4), 'thermo_adj': round(thermo_adj, 4), 'thermo': thermo_pkt, 'reason': f'ctx={ctx}, conf={ctx_conf:.2f}, thermo_adj={thermo_adj:+.3f}, cost_pen={cost_penalty:.3f}'}

    def rank_candidates(self, case: Dict[str, Any]) -> List[Dict[str, Any]]:
        scored = [self.score_candidate(mid, case) for mid in self.candidates]
        return sorted(scored, key=lambda x: x['score'], reverse=True)

    def record_outcome(self, mid: str, case: Dict[str, Any], passed: bool, cost_ms: float, note: str) -> Dict[str, Any]:
        ctx = self.context_key(case)
        prev = self.ctx_stats.get((mid, ctx), {'conf': self.candidates[mid]['historical_evidence']['pass_rate'], 'avg_cost_ms': self.candidates[mid]['observed_cost_ms'], 'passes': 0, 'fails': 0})
        old_conf = prev['conf']
        if passed:
            new_conf = min(0.99, old_conf + 0.15 * (1.0 - old_conf))
            prev['passes'] += 1
        else:
            new_conf = max(0.02, old_conf * 0.45)
            prev['fails'] += 1
            if ctx not in self.candidates[mid]['failure_contexts']:
                self.candidates[mid]['failure_contexts'].append(ctx)
        n = prev['passes'] + prev['fails']
        prev['avg_cost_ms'] = round((prev['avg_cost_ms'] * (n - 1) + cost_ms) / max(n, 1), 3)
        prev['conf'] = round(new_conf, 4)
        self.ctx_stats[mid, ctx] = prev
        if prev['fails'] >= 2 and prev['passes'] == 0 and (mid == 'M_NAIVE_LIT'):
            self.abandoned.add((mid, ctx))
        upd = {'method_id': mid, 'case_id': case['case_id'], 'context': ctx, 'passed': passed, 'old_conf': old_conf, 'new_conf': prev['conf'], 'observed_cost_ms': round(cost_ms, 3), 'abandoned': (mid, ctx) in self.abandoned, 'note': note}
        self.experience_updates.append(upd)
        return upd
