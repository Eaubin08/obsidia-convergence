"""brody/math — Noyau mathématique natif Obsidia.

Sources historiques : periphery/math_core/ (MATH_MEMORY_INDEX — CANONICAL_CANDIDATE)
Toutes les fonctions sont deterministes, non-décisionnelles, advisory_only.
KX108_ONLY pour toute décision de gouvernance.

Modules :
  phi_graph            : Phi(t) = (V, E, tau, w) — graphe de sens
  omega_space          : Omega = espace des invariants observés
  ist                  : IST = Intention-State Transformer
  drift_classifier     : Classifieur de dérive delta(s,s')
  decision_ticket      : DT = ticket formel de décision
  causal_chain         : Chaîne causale complète A1/A2/A3
  obsidia_system       : O = (S, Phi, I, tau, L) — quintuplet formel
  governed_state       : X = L x Theta x Omega, GovernedStateVector
  lyapunov             : L(x) = alpha*dE + beta*dC + gamma*V_inst + delta*dtau - eta*I
  governance_partition : X_A/X_H/X_B partitioning
  multi_agent_consensus: Consensus BLOCK > HOLD > ALLOW
  proof_of_governance  : POG — spec Python (non Lean-prouvé)
  trust_path           : Chaîne de confiance OS3 -> Lyapunov -> POG
"""
from __future__ import annotations

from brody.math.phi_graph import (
    PhiEdge,
    PhiGraph,
    build_phi_graph,
)
from brody.math.omega_space import (
    OmegaState,
    project_state_to_omega,
    OMEGA_0,
)
from brody.math.ist import (
    IntentFamily,
    IntentionToken,
    classify_intent,
)
from brody.math.drift_classifier import (
    DriftClass,
    DriftReport,
    classify_drift,
    omega_distance,
    decision_allowed,
    DELTA_1, DELTA_2, DELTA_3,
)
from brody.math.decision_ticket import (
    DecisionTicket,
    create_ticket,
)
from brody.math.causal_chain import (
    CausalStep,
    CausalChain,
)
from brody.math.obsidia_system import (
    ObsidiaState,
    ObsidiaQuintuplet,
    build_quintuplet,
)
from brody.math.governed_state import (
    GovernedStateVector,
    DecisionEnvelopeTheta,
    build_state_vector,
)
from brody.math.lyapunov import (
    LyapunovResult,
    compute_lyapunov,
)
from brody.math.governance_partition import (
    partition_to_gate,
    is_admissible,
)
from brody.math.multi_agent_consensus import (
    ConsensusResult,
    multi_agent_consensus,
)
from brody.math.proof_of_governance import (
    ProofOfGovernanceResult,
    proof_of_governance,
    verify_ticket_integrity,
)
from brody.math.trust_path import (
    TrustPathNode,
    TrustPath,
    build_trust_path,
)

__all__ = [
    # Phi-graphe
    "PhiEdge", "PhiGraph", "build_phi_graph",
    # Omega-espace
    "OmegaState", "project_state_to_omega", "OMEGA_0",
    # IST
    "IntentFamily", "IntentionToken", "classify_intent",
    # Dérive
    "DriftClass", "DriftReport", "classify_drift", "omega_distance",
    "decision_allowed", "DELTA_1", "DELTA_2", "DELTA_3",
    # Ticket décision
    "DecisionTicket", "create_ticket",
    # Chaîne causale
    "CausalStep", "CausalChain",
    # Système Obsidia
    "ObsidiaState", "ObsidiaQuintuplet", "build_quintuplet",
    # Espace gouverné
    "GovernedStateVector", "DecisionEnvelopeTheta", "build_state_vector",
    # Lyapunov
    "LyapunovResult", "compute_lyapunov",
    # Partition
    "partition_to_gate", "is_admissible",
    # Consensus multi-agents
    "ConsensusResult", "multi_agent_consensus",
    # ProofOfGovernance
    "ProofOfGovernanceResult", "proof_of_governance", "verify_ticket_integrity",
    # TrustPath
    "TrustPathNode", "TrustPath", "build_trust_path",
]
