"""Articles 91 à 99 : ce qui EXISTE réellement (candidats non souverains) et ce qui est ABSENT (examen contradictoire, mesures, décision, application).

Aucun régime de sanction n'est inventé ; une qualification de laboratoire n'est jamais un pouvoir de sanction.
"""
import ast
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / "scripts")]
import obsidia_constitutional_jurisdiction_v1 as J  # noqa: E402

NO_POWER = ("fault_assigned", "legal_violation_determined", "sanction_selected", "execution_authorized", "legal_liability_determined", "criminal_responsibility_determined")


def _no_power(res):
    for k in NO_POWER:
        assert res.get(k, False) is False, (k, res)
    assert res.get("decision_authority") == "KX108_ONLY"


def test_stage1_facts_incident_classification_never_assigns_fault_or_sanction():
    """Art. 91 : signalement, état de preuve et revue compétente sont séparés ; sans preuve vérifiée le statut reste inconnu."""
    r = J.classify_incident_candidate(incident_ref="incident:fictif-1", reported_class="NEGLIGENCE", evidence_state="UNVERIFIED", competent_review_state="NOT_REVIEWED")
    assert r["status"] == "UNKNOWN_PENDING_EVIDENCE" and r["reported_class_is_finding"] is False
    _no_power(r)
    r = J.classify_incident_candidate(incident_ref="incident:fictif-1", reported_class="CORRUPTION", evidence_state="VERIFIED", competent_review_state="NOT_REVIEWED")
    assert r["status"] == "DETAILED_CLASS_REQUIRES_COMPETENT_REVIEW"                      # même prouvée, une catégorie grave exige une revue compétente
    _no_power(r)
    r = J.classify_incident_candidate(incident_ref="incident:fictif-1", reported_class="CORRUPTION", evidence_state="VERIFIED", competent_review_state="REVIEWED")
    assert r["status"] == "REVIEWED_CLASSIFICATION_CANDIDATE" and r["fault_assigned"] is False and r["correction_or_appeal_preserves_history"] is True
    assert J.classify_incident_candidate(incident_ref="incident:fictif-1", reported_class="INVENTE", evidence_state="VERIFIED", competent_review_state="REVIEWED")["status"] == "HOLD"
    # les huit situations de l'article 91 sont reconnues, jamais confondues automatiquement
    for classe in ("HUMAN_ERROR", "TECHNICAL_ERROR", "COMPETENCE_INSUFFICIENCY", "NEGLIGENCE", "ABUSE_OF_AUTHORITY", "CAPABILITY_MISUSE", "CORRUPTION", "INTENTIONAL_HARMFUL_ACT"):
        assert J.classify_incident_candidate(incident_ref="incident:f", reported_class=classe, evidence_state="PARTIAL", competent_review_state="NOT_REVIEWED")["status"] == "UNKNOWN_PENDING_EVIDENCE"


def test_stage1b_error_is_a_right_not_a_fault_and_history_is_kept():
    """Art. 92 : droit à l'erreur : correction préparée, historique conservé, aucune faute attribuée."""
    r = J.prepare_error_correction_record(incident_ref="incident:fictif-2", correction_ref="correction:fictive-2", evidence_refs=["evidence:fictive"])
    assert r["status"] == "CORRECTION_CANDIDATE_RECORDED" and r["historical_record_erased"] is False
    _no_power(r)
    assert J.prepare_error_correction_record(incident_ref="incident:fictif-2", correction_ref="correction:fictive-2", evidence_refs=[])["status"] == "HOLD"


def test_stage2_contextual_qualification_requires_context_authority_and_policy():
    """Art. 97 : aucune qualification hors contexte ; sans autorité compétente ni version de politique : HOLD."""
    env = J.build_context_envelope(context_ref="context:fictif-3", referents={"juridiction": ["jur:fictive"], "acteurs": ["actor:a"], "circonstances": ["circ:1"], "causalite": ["cause:1"]},
                                   required_axes=["juridiction", "acteurs", "circonstances", "causalite"])
    assert env["status"] == "CANDIDATE_CONTEXT_REFERENCES_COMPLETE" and env["world_or_personal_data_collected"] is False
    assert J.build_context_envelope(context_ref="context:x", referents={"juridiction": ["jur:fictive"]}, required_axes=["juridiction", "intentions"])["status"] == "HOLD"   # axe manquant
    ok = J.prepare_contextual_review(context_envelope=env, applicable_jurisdiction_ref="jur:fictive", competent_authority_ref="authority:fictive", policy_version_ref="policy:fictive-v1")
    assert ok["status"] == "CONTEXT_BOUND_REVIEW_CANDIDATE" and ok["context_precedes_generalization"] is True
    _no_power(ok)
    assert J.prepare_contextual_review(context_envelope=env, applicable_jurisdiction_ref="jur:fictive", competent_authority_ref=None, policy_version_ref="policy:fictive-v1")["status"] == "HOLD"
    assert J.prepare_contextual_review(context_envelope=env, applicable_jurisdiction_ref="jur:fictive", competent_authority_ref="authority:fictive", policy_version_ref=None)["status"] == "HOLD"
    envb = dict(env, context_envelope_sha256="0" * 64)
    assert J.prepare_contextual_review(context_envelope=envb, applicable_jurisdiction_ref="jur:fictive", competent_authority_ref="authority:fictive", policy_version_ref="policy:fictive-v1")["status"] == "HOLD"   # altération détectée


def test_stage3_responsibility_attribution_preserves_causality_without_blame_or_liability():
    """Art. 89 : la causalité est conservée ; ni répartition égale, ni responsabilité de toute la hiérarchie, ni effacement du délégant ou du délégué."""
    r = J.evaluate_causal_responsibility(contributions=[{"actor_ref": "actor:delegant", "causal_role": "delegation", "evidence_refs": ["evidence:d1"]}, {"actor_ref": "actor:delegue", "causal_role": "execution", "evidence_refs": ["evidence:e1"]}])
    assert r["status"] == "CAUSAL_CHAIN_REPRESENTED_CANDIDATE" and r["equal_allocation_assumed"] is False and r["hierarchy_wide_liability_assumed"] is False
    assert r["delegator_erasure"] is False and r["delegate_erasure"] is False
    _no_power(r)
    assert J.evaluate_causal_responsibility(contributions=[{"actor_ref": "actor:a", "causal_role": "x", "evidence_refs": []}])["status"] == "HOLD"     # sans preuve : aucune chaîne
    assert J.evaluate_causal_responsibility(contributions=[])["status"] == "HOLD"


def test_serious_harm_routing_forbids_autonomous_surveillance_pursuit_and_sanction():
    """Art. 94 : l'enveloppe prépare une revue compétente ; toute demande de surveillance, de poursuite ou de sanction autonomes est refusée."""
    base = dict(event_ref="event:fictif-4", jurisdiction_ref="jur:fictive", evidence_refs=["evidence:f"], victim_protection_ref="protection:f", lawful_preservation_basis_ref="basis:f", competent_reporting_route_ref="route:f")
    r = J.prepare_serious_harm_response_candidate(**base)
    assert r["status"] == "COMPETENT_REVIEW_REQUIRED" and r["external_report_sent"] is False and r["sanction_selected"] is False and r["surveillance_enabled"] is False
    for flag in ("autonomous_surveillance_requested", "autonomous_pursuit_requested", "autonomous_sanction_requested"):
        res = J.prepare_serious_harm_response_candidate(**base, **{flag: True})
        assert res["status"] == "HOLD" and res["reason"] == "AUTONOMOUS_SURVEILLANCE_PURSUIT_OR_SANCTION_FORBIDDEN"


def test_absent_stages_are_really_absent_no_sanction_regime_no_adversarial_hearing_no_application():
    """Inventaire négatif : aucune fonction du module constitutionnel ne décide, ne mesure, n'entend contradictoirement ni n'applique une sanction ; ce test échouera si l'une apparaît sans décision."""
    src = (ROOT / "scripts" / "obsidia_constitutional_jurisdiction_v1.py").read_text(encoding="utf-8")
    noms = {n.name.lower() for n in ast.walk(ast.parse(src)) if isinstance(n, ast.FunctionDef)}
    interdits = ("apply_sanction", "impose_sanction", "select_sanction", "choose_sanction", "penalt", "punish", "revoke_authority_for_fault", "adversarial", "hearing", "contradictory_examination", "right_to_reply", "enforce_measure")
    trouves = sorted(n for n in noms if any(k in n for k in interdits))
    assert trouves == [], trouves
    # tout ce qui touche à la sanction porte un drapeau « jamais choisie »
    assert src.count('"sanction_selected": False') >= 8
    # rien dans la CLI unique n'expose une sanction
    cli = (ROOT / "scripts" / "obsidia_p1_functions_cli_v1.py").read_text(encoding="utf-8").lower()
    assert "sanctionner" not in cli and "appliquer_sanction" not in cli
