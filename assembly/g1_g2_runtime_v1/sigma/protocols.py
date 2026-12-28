from __future__ import annotations

from .aggregation import aggregate_bank, aggregate_ecom, aggregate_trading, aggregate_gps_defense_aviation, aggregate_tooling_build
from .contracts import BankState, CanonicalDecisionEnvelope, EcomState, TradingState, GpsDefenseAviationState, ToolingBuildState
from .domains.bank_agents import build_bank_agents
from .domains.meta_agents import build_meta_agents
from .domains.gps_defense_aviation_agents import build_gps_defense_aviation_agents
from .domains.tooling_build_agents import build_tooling_build_agents
from .domains.trading_agents import build_trading_agents
from .guard import GuardX108


def build_agent_registry():
    from .registry import build_agent_registry as _build_registry
    return _build_registry()


def _apply_meta_agents(aggregate):
    if not hasattr(aggregate, "agent_votes") or aggregate.agent_votes is None:
        aggregate.agent_votes = []
    for meta_agent in build_meta_agents():
        meta_vote = meta_agent.evaluate(aggregate)
        aggregate.agent_votes.append(meta_vote)
        aggregate.contradictions.extend(meta_vote.contradictions)
        aggregate.unknowns.extend(meta_vote.unknowns)
        aggregate.risk_flags.extend(meta_vote.risk_flags)
        aggregate.evidence_refs.append(f"meta:{meta_vote.agent_id}")
    aggregate.unknowns = sorted(set(aggregate.unknowns))
    aggregate.risk_flags = sorted(set(aggregate.risk_flags))
    aggregate.contradictions = sorted(set(aggregate.contradictions))
    aggregate.evidence_refs = sorted(set(aggregate.evidence_refs))
    return aggregate


def run_trading_pipeline(state: TradingState) -> CanonicalDecisionEnvelope:
    aggregate = aggregate_trading([a.evaluate(state) for a in build_trading_agents()])
    aggregate = _apply_meta_agents(aggregate)
    return GuardX108().decide(aggregate)


def run_bank_pipeline(state: BankState) -> CanonicalDecisionEnvelope:
    aggregate = aggregate_bank([a.evaluate(state) for a in build_bank_agents()])
    aggregate = _apply_meta_agents(aggregate)
    return GuardX108().decide(aggregate)


def run_ecom_pipeline(state: EcomState, *, nonce_store_path=None,
                      revocation_store_path=None) -> CanonicalDecisionEnvelope:
    from .domains.ecom_agents import evaluate_ecom_agents
    aggregate = aggregate_ecom(evaluate_ecom_agents(
        state, nonce_store_path=nonce_store_path,
        revocation_store_path=revocation_store_path))
    aggregate = _apply_meta_agents(aggregate)
    return GuardX108().decide(aggregate)

def run_gps_defense_aviation_pipeline(state: GpsDefenseAviationState) -> CanonicalDecisionEnvelope:
    aggregate = aggregate_gps_defense_aviation(
        [a.evaluate(state) for a in build_gps_defense_aviation_agents()]
    )
    aggregate = _apply_meta_agents(aggregate)
    return GuardX108().decide(aggregate)


def run_tooling_build_pipeline(
    state: ToolingBuildState, *, rule_measurements=None, expected_measurement_bindings=None,
    c132_replay_store=None, c132_expected_policy_sha256=None, c132_policy_predecessors=None,
    phase_rule_context=None,
) -> CanonicalDecisionEnvelope:
    """Pipeline formel pour le domaine tooling_build.

    DECISION_AUTHORITY=KX108_ONLY — le résultat ACT signifie READY_FOR_COMMIT_REVIEW,
    jamais un commit/push/merge automatique.
    """
    aggregate = aggregate_tooling_build(
        [a.evaluate(state) for a in build_tooling_build_agents()]
    )
    # Preserve caller-supplied state risk signals for the cross-domain META
    # controls. The domain agents may omit these on an otherwise clean vote;
    # dropping them here would prevent PolicyScopeAgent from exercising its
    # existing registered veto predicate.
    aggregate.risk_flags = list(dict.fromkeys(
        list(aggregate.risk_flags or []) + list(state.risk_flags or [])
    ))
    # Separate evidence channel: never append the nine measures to agent_votes.
    aggregate.rule_measurements = list(rule_measurements or [])
    if expected_measurement_bindings is not None:
        aggregate.extra_metrics["tooling_build_measurement_bindings"] = dict(expected_measurement_bindings)
    if phase_rule_context is not None:
        aggregate.extra_metrics["tooling_build_phase_rule_context"] = phase_rule_context
    aggregate = _apply_meta_agents(aggregate)
    return GuardX108(c132_replay_store=c132_replay_store,
                     c132_expected_policy_sha256=c132_expected_policy_sha256,
                     c132_policy_predecessors=c132_policy_predecessors).decide(aggregate)

