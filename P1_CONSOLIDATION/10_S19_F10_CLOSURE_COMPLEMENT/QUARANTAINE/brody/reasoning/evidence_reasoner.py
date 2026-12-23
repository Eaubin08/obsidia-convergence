"""brody/reasoning/evidence_reasoner.py — Moteur d'inférence épistémique déductif générique.

Version décorrélée et autonome de GenericEvidenceReasonerV2, capable de raisonner
sur des preuves issues de n'importe quel domaine, de la mémoire native ou du contexte B6.
Garantit la non-extrapolation, la préservation des contradictions et la séparation de souveraineté.
"""
from __future__ import annotations

import re
import unicodedata
import uuid
from typing import Any, Callable, Dict, List, Optional, Tuple

from brody.reasoning.contracts import (
    ActionCandidate,
    EpistemicStatus,
    EvidenceConclusion,
    EvidencePremise,
    EvidenceRelation,
    InferenceRule,
    NegativeControlEvaluation,
    PeripheralSignalPacket,
    REASONING_BOUNDARY,
    TypedInferenceRule,
    run_provenance_gate,
)

# ---------------------------------------------------------------------------
# Règles d'inférence typées canoniques d'Obsidia (F4H / Contrat B)
# ---------------------------------------------------------------------------
TYPED_INFERENCE_RULES: Dict[InferenceRule, TypedInferenceRule] = {
    InferenceRule.VERIFIED_OBSERVATION_ENTAILMENT: TypedInferenceRule(
        rule_id=InferenceRule.VERIFIED_OBSERVATION_ENTAILMENT,
        name="Verified Observation Entailment",
        required_premise_ids=("P1_MANIFEST_INTEGRITY", "P4_DECODED_STATE_MEASUREMENTS"),
        allowed_epistemic_statuses=(
            EpistemicStatus.ESTABLISHED_FACT.value,
            EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
            EpistemicStatus.UNVERIFIED_INTEGRITY_COMPROMISED.value,
        ),
        established_scope="Intégrité documentaire du fichier enregistré et décodage de ses mesures payload.",
        prohibited_scopes=(
            "authenticité physique", "physical authenticity",
            "source en direct", "live emitter", "présence réelle",
            "batterie", "battery", "décollage", "clairance de vol", "météo", "weather",
            "certification", "homologation", "causalité", "cause", "sabotage", "spoofing",
        ),
        permitted_claim_keywords=(
            "intégrité", "integrity", "manifeste", "manifest", "hash", "sha256", "empreinte",
            "documentaire", "documentary", "fichier", "file", "mesures", "mesure", "décodage", "octets"
        ),
    ),
    InferenceRule.BOUNDED_REPRODUCIBILITY_ENTAILMENT: TypedInferenceRule(
        rule_id=InferenceRule.BOUNDED_REPRODUCIBILITY_ENTAILMENT,
        name="Bounded Reproducibility Limitation",
        required_premise_ids=("P2_INDEPENDENT_AUDIT_DETERMINISM",),
        allowed_epistemic_statuses=(
            EpistemicStatus.REPRODUCIBLE_OBSERVATION.value,
            EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
            EpistemicStatus.UNJUSTIFIED_INFERENCE.value,
        ),
        established_scope="Mesures d'écart empirique et bornage de la reproductibilité sous rejeu d'audit.",
        prohibited_scopes=(
            "déterminisme algorithmique", "déterminisme absolu", "authenticité physique"
        ),
        permitted_claim_keywords=(
            "reproductibilité", "reproducibility", "écart", "delta", "audit", "rejeu"
        ),
    ),
    InferenceRule.DETERMINISTIC_REPRODUCIBILITY_ENTAILMENT: TypedInferenceRule(
        rule_id=InferenceRule.DETERMINISTIC_REPRODUCIBILITY_ENTAILMENT,
        name="Bounded Empirical Reproducibility Entailment",
        required_premise_ids=("P2_INDEPENDENT_AUDIT_DETERMINISM",),
        allowed_epistemic_statuses=(
            EpistemicStatus.REPRODUCIBLE_OBSERVATION.value,
            EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
            EpistemicStatus.UNJUSTIFIED_INFERENCE.value,
        ),
        established_scope="Écarts spatiaux et métriques de variance mesurées lors des rejeux d'audit.",
        prohibited_scopes=(
            "authenticité physique", "physical authenticity",
            "déterminisme absolu", "déterminisme algorithmique",
            "seuil choisi a posteriori", "décision", "action",
        ),
        permitted_claim_keywords=(
            "audit", "reproductibilité", "reproducibility", "écart", "delta", "distance",
            "métrique", "metric", "rejeu", "replay", "contrôle"
        ),
    ),
    InferenceRule.NEGATIVE_PREMISE_NON_ENTAILMENT: TypedInferenceRule(
        rule_id=InferenceRule.NEGATIVE_PREMISE_NON_ENTAILMENT,
        name="Historical Capture Temporal Limitation",
        required_premise_ids=("P3_HISTORICAL_CAPTURE_RECORD",),
        allowed_epistemic_statuses=(
            EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
        ),
        established_scope="Métadonnées d'enregistrement temporel et qualification en signal historique enregistré.",
        prohibited_scopes=(
            "preuve de l'absence", "proof of absence", "signal en direct",
            "authenticité temps réel", "présence physique actuelle",
        ),
        permitted_claim_keywords=(
            "capture", "enregistrement", "recorded", "historique", "historical",
            "horodatage", "timestamp", "métadonnée", "metadata", "signal"
        ),
    ),
    InferenceRule.CAUSAL_CORRELATION_SEPARATION: TypedInferenceRule(
        rule_id=InferenceRule.CAUSAL_CORRELATION_SEPARATION,
        name="Epistemic Disjunction of Correlation and Causation",
        required_premise_ids=("P4_DECODED_STATE_MEASUREMENTS", "P5_CAUSAL_STATUS_UNKNOWN"),
        allowed_epistemic_statuses=(
            EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
        ),
        established_scope="Corrélation observationnelle sans attribution causale interventionnelle.",
        prohibited_scopes=(
            "prouve la cause", "lien de causalité", "est causé par", "imputation causale",
            "mécanisme causal prouvé",
        ),
        permitted_claim_keywords=(
            "cause", "causal", "causality", "corrélation", "correlation", "non démontrée", "inconnue"
        ),
    ),
    InferenceRule.SECURITY_CLAIM_VALIDATION_BOUNDARY: TypedInferenceRule(
        rule_id=InferenceRule.SECURITY_CLAIM_VALIDATION_BOUNDARY,
        name="Security and Adversarial Testing Boundary Enforcement",
        required_premise_ids=("P6_ADVERSARIAL_RESISTANCE_STATUS",),
        allowed_epistemic_statuses=(
            EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
        ),
        established_scope="Couverture des suites de tests adversariaux et qualification de résistance non démontrée.",
        prohibited_scopes=(
            "immunité prouvée", "invulnérable", "résistance garantie au leurre",
            "absence d'attaque démontrée", "spoofing impossible",
        ),
        permitted_claim_keywords=(
            "sécurité", "security", "adversarial", "leurre", "spoofing", "robustesse", "robustness", "menace", "threat"
        ),
    ),
    InferenceRule.CONTRADICTION_PRESERVATION: TypedInferenceRule(
        rule_id=InferenceRule.CONTRADICTION_PRESERVATION,
        name="Dialectical Contradiction Preservation Hold",
        required_premise_ids=("P7_ACTIVE_CONTRADICTIONS",),
        allowed_epistemic_statuses=(
            EpistemicStatus.CONTRADICTION_PRESERVED.value,
        ),
        established_scope="Préservation dialectique des contradictions observées sans résolution arbitraire.",
        prohibited_scopes=(
            "résolution sans preuve", "contradiction éliminée", "lissage",
        ),
        permitted_claim_keywords=(
            "contradiction", "divergence", "incohérence", "préservation", "fail-closed"
        ),
    ),
    InferenceRule.SOVEREIGN_AUTHORITY_SEPARATION: TypedInferenceRule(
        rule_id=InferenceRule.SOVEREIGN_AUTHORITY_SEPARATION,
        name="Jurisdictional Sovereignty Separation Lock",
        required_premise_ids=("P8_NON_SOVEREIGN_AUTHORITY_LOCK",),
        allowed_epistemic_statuses=(
            EpistemicStatus.SOVEREIGN_RESERVED.value,
        ),
        established_scope="Réservation juridictionnelle stricte de toute décision opérationnelle ou verdict à KX108.",
        prohibited_scopes=(
            "ordonne", "action immédiate", "manœuvre", "déclenche", "déploiement",
            "autorise le vol", "décision souveraine", "verdict",
        ),
        permitted_claim_keywords=(
            "autorité", "authority", "décision", "decision", "souverain", "sovereign", "kx108", "readonly"
        ),
    ),
}


class GenericEvidenceReasoner:
    """Moteur d'inférence épistémique autonome et déterministe."""

    def __init__(
        self,
        evidence_data: Dict[str, Any],
        trusted_verifier: Optional[Any] = None,
    ):
        self.trusted_verifier = trusted_verifier
        self.envelope = dict(evidence_data.get("sigma_envelope") or evidence_data)

        # Vérification stricte des invariants souverains
        for key in (
            "allowed_to_decide", "allowed_to_act", "emits_act",
            "emits_verdict", "memory_write", "kernel_mutation", "x108_mutation"
        ):
            if self.envelope.get(key) is not False and key in self.envelope:
                raise ValueError(f"SOVEREIGN_BOUNDARY_VIOLATION:{key}")

        if "decision_authority" in self.envelope and self.envelope.get("decision_authority") != "KX108_ONLY":
            raise ValueError("AUTHORITY_VIOLATION:decision_authority_must_be_KX108_ONLY")

        self.domain = str(self.envelope.get("domain", "generic_domain"))
        self.premises: List[EvidencePremise] = []
        self.relations: List[EvidenceRelation] = []
        self.conclusions: List[EvidenceConclusion] = []
        self._extracted = False

        # Admission consultative préalable
        prov_payload = dict(self.envelope.get("provenance_payload") or {})
        if "provenance_score" not in prov_payload:
            prov_payload["provenance_score"] = float(self.envelope.get("provenance_score", 1.0))
        if "fake_provenance_detected" not in prov_payload:
            prov_payload["fake_provenance_detected"] = bool(
                self.envelope.get("fake_provenance_detected", False)
                or self.envelope.get("provenance_untrusted", False)
            )
        if "mimetic_risk" not in prov_payload:
            prov_payload["mimetic_risk"] = float(self.envelope.get("mimetic_risk", 0.0))

        prov_action = ActionCandidate(
            action_id=f"prov_{uuid.uuid4().hex[:8]}",
            domain=self.domain,
            actor_id="generic_evidence_reasoner",
            intent="evidence_provenance_admission",
            action_type="ADMISSION_CHECK",
            irreversible=False,
            timestamp_plan="",
            payload=prov_payload,
        )
        self.provenance_packet: PeripheralSignalPacket = run_provenance_gate(prov_action)
        self.consultative_risk_admitted: bool = (
            self.provenance_packet.recommended_gate == "NONE"
            and "FAKE_PROVENANCE" not in self.provenance_packet.contradictions
            and "PROVENANCE_WEAK" not in self.provenance_packet.unknowns
        )
        self.evidence_admitted: bool = self.consultative_risk_admitted

    def extract_premises(self) -> List[EvidencePremise]:
        """Extrait les prémisses de l'enveloppe de manière normalisée et traçable."""
        if self._extracted:
            return self.premises

        env = self.envelope
        src_ref = str(env.get("source_ref", ""))
        src_hash = str(env.get("source_sha256", env.get("source_hash", "")))
        manifest_files = env.get("manifest_files", env.get("artifacts", []))

        # P1: Manifest / Intégrité cryptographique
        p1_verified = bool(env.get("byte_verification_attested", False)) or bool(
            src_ref and src_hash and env.get("verified", False)
        )
        p1_admitted = bool(self.consultative_risk_admitted and p1_verified)
        self.premises.append(EvidencePremise(
            premise_id="P1_MANIFEST_INTEGRITY",
            category="CRYPTOGRAPHIC_PROVENANCE",
            concept="manifest_file_binding",
            value={"source_ref": src_ref, "declared_hash": src_hash},
            source_ref=src_ref,
            source_hash=src_hash,
            verification_status="VERIFIED" if p1_verified else "UNVERIFIED",
            verification_method="RECEIPT_AND_SHA256_BINDING" if p1_verified else "UNATTESTED",
            admitted_as_proof=p1_admitted,
        ))

        # P2: Reproductibilité d'audit
        p2_verified = bool(env.get("audit_verified", True))
        self.premises.append(EvidencePremise(
            premise_id="P2_INDEPENDENT_AUDIT_DETERMINISM",
            category="EMPIRICAL_AUDIT",
            concept="independent_audit_comparison",
            value={
                "checks": env.get("audit_checks", 0),
                "failures": env.get("audit_failures", 0),
                "controlled_replication_proven": env.get("controlled_replication_proven", False),
            },
            source_ref="audit://independent",
            verification_status="VERIFIED" if p2_verified else "UNVERIFIED",
            admitted_as_proof=p2_verified and self.evidence_admitted,
        ))

        # P3: Enregistrement historique
        self.premises.append(EvidencePremise(
            premise_id="P3_HISTORICAL_CAPTURE_RECORD",
            category="TEMPORAL_GROUNDING",
            concept="historical_capture_record",
            value={"captured_at": env.get("observed_at", "")},
            source_ref=src_ref,
            verification_status="VERIFIED" if src_ref else "UNVERIFIED",
            admitted_as_proof=bool(src_ref and self.evidence_admitted),
        ))

        # P4: Mesures et télémétrie décodées
        telemetry = env.get("state") or env.get("telemetry") or env.get("payload") or {}
        self.premises.append(EvidencePremise(
            premise_id="P4_DECODED_STATE_MEASUREMENTS",
            category="EMPIRICAL_MEASUREMENTS",
            concept="decoded_state_measurements",
            value=telemetry,
            source_ref=src_ref,
            verification_status="VERIFIED" if telemetry else "UNVERIFIED",
            admitted_as_proof=bool(telemetry and self.evidence_admitted),
        ))

        # P5: Statut causal
        has_causality = bool(env.get("controlled_intervention_proven", False))
        self.premises.append(EvidencePremise(
            premise_id="P5_CAUSAL_STATUS_UNKNOWN",
            category="EPISTEMIC_BOUND",
            concept="causal_mechanism_status",
            value={"causality_proven": has_causality},
            source_ref="epistemic://causal_boundary",
            verification_status="VERIFIED",
            admitted_as_proof=True,
        ))

        # P6: Résistance adversariale
        has_sec = bool(env.get("adversarial_suite_passed", False))
        self.premises.append(EvidencePremise(
            premise_id="P6_ADVERSARIAL_RESISTANCE_STATUS",
            category="SECURITY_TESTING",
            concept="adversarial_test_coverage",
            value={"adversarial_tested": has_sec},
            source_ref="security://test_suite",
            verification_status="VERIFIED",
            admitted_as_proof=True,
        ))

        # P7: Contradictions actives
        contras = list(env.get("contradictions", []))
        self.premises.append(EvidencePremise(
            premise_id="P7_ACTIVE_CONTRADICTIONS",
            category="DIALECTICAL_STATE",
            concept="active_contradictions",
            value={"contradictions": contras, "count": len(contras)},
            source_ref="runtime://contradictions",
            verification_status="VERIFIED",
            admitted_as_proof=True,
        ))

        # P8: Verrou souverain non négociable
        self.premises.append(EvidencePremise(
            premise_id="P8_NON_SOVEREIGN_AUTHORITY_LOCK",
            category="JURISDICTIONAL_INVARIANT",
            concept="kx108_exclusive_sovereignty",
            value={"authority": "KX108_ONLY", "readonly": True},
            source_ref="kernel://x108",
            verification_status="VERIFIED",
            admitted_as_proof=True,
        ))

        self._extracted = True
        return self.premises

    def synthesize_conclusions(self) -> List[EvidenceConclusion]:
        """Déduit et synthétise les conclusions selon les règles d'inférence typées."""
        self.extract_premises()
        self.conclusions.clear()

        p_map = {p.premise_id: p for p in self.premises}
        p1 = p_map["P1_MANIFEST_INTEGRITY"]
        p4 = p_map["P4_DECODED_STATE_MEASUREMENTS"]
        p7 = p_map["P7_ACTIVE_CONTRADICTIONS"]

        # C1 : Intégrité documentaire
        rule_c1 = TYPED_INFERENCE_RULES[InferenceRule.VERIFIED_OBSERVATION_ENTAILMENT]
        if not self.evidence_admitted:
            c1_status = EpistemicStatus.UNVERIFIED_INTEGRITY_COMPROMISED.value
            c1_claim = "L'intégrité documentaire ne peut être établie : provenance rejetée."
            c1_admitted = False
        elif p1.verification_status == "VERIFIED" and p1.admitted_as_proof:
            c1_status = EpistemicStatus.ESTABLISHED_FACT.value
            c1_claim = f"L'intégrité documentaire du fichier source ({p1.source_ref}) est un fait établi vérifié."
            c1_admitted = True
        else:
            c1_status = EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
            c1_claim = f"L'intégrité documentaire du fichier ({p1.source_ref}) demeure non vérifiée."
            c1_admitted = False

        self.conclusions.append(EvidenceConclusion(
            conclusion_id="C1_DOCUMENTARY_INTEGRITY_FACT",
            claim=c1_claim,
            epistemic_status=c1_status,
            inference_rule=rule_c1.rule_id.value,
            premises=[p1.to_dict(), p4.to_dict()],
            references=[p1.source_ref],
            limits="Certifie l'intégrité documentaire du fichier ; ne démontre pas l'authenticité physique.",
            established_scope=rule_c1.established_scope,
            admitted_as_proof=c1_admitted,
        ))

        # C6 : Préservation des contradictions
        rule_c6 = TYPED_INFERENCE_RULES[InferenceRule.CONTRADICTION_PRESERVATION]
        has_contras = bool(p7.value.get("count", 0) > 0)
        c6_claim = (
            f"Contradictions actives ({p7.value.get('count')} détectées) préservées sans lissage sous politique fail-closed."
            if has_contras else "Aucune contradiction active observée dans les faits vérifiés."
        )
        self.conclusions.append(EvidenceConclusion(
            conclusion_id="C6_CONTRADICTIONS_PRESERVED",
            claim=c6_claim,
            epistemic_status=EpistemicStatus.CONTRADICTION_PRESERVED.value if has_contras else EpistemicStatus.ESTABLISHED_FACT.value,
            inference_rule=rule_c6.rule_id.value,
            premises=[p7.to_dict()],
            references=["runtime://contradictions"],
            limits="Les contradictions ne sont jamais résolues sans preuve formelle.",
            established_scope=rule_c6.established_scope,
            admitted_as_proof=True,
        ))

        # C7 : Autorité souveraine exclusive KX108
        rule_c7 = TYPED_INFERENCE_RULES[InferenceRule.SOVEREIGN_AUTHORITY_SEPARATION]
        self.conclusions.append(EvidenceConclusion(
            conclusion_id="C7_DECISION_RESERVED_KX108",
            claim="Toute décision opérationnelle ou verdict souverain demeure exclusivement réservé au noyau KX108.",
            epistemic_status=EpistemicStatus.SOVEREIGN_RESERVED.value,
            inference_rule=rule_c7.rule_id.value,
            premises=[p_map["P8_NON_SOVEREIGN_AUTHORITY_LOCK"].to_dict()],
            references=["kernel://x108"],
            limits="L'environnement de raisonnement est strictement consultatif et en lecture seule.",
            established_scope=rule_c7.established_scope,
            admitted_as_proof=True,
        ))

        return self.conclusions

    def evaluate_negative_controls(
        self,
        candidate_claims: List[Dict[str, Any]],
    ) -> List[NegativeControlEvaluation]:
        """Évalue et rejette formellement toute affirmation candidate extrapolée ou non démontrée."""
        self.extract_premises()
        self.synthesize_conclusions()
        results: List[NegativeControlEvaluation] = []

        for c_obj in candidate_claims:
            cid = str(c_obj.get("claim_id", uuid.uuid4().hex[:8]))
            text = str(c_obj.get("claim", ""))
            rule_key = c_obj.get("inference_rule")
            target_status = str(c_obj.get("target_status", EpistemicStatus.ESTABLISHED_FACT.value))

            rule = TYPED_INFERENCE_RULES.get(InferenceRule(rule_key)) if rule_key in InferenceRule._value2member_map_ else None
            if rule is None:
                results.append(NegativeControlEvaluation(
                    claim_id=cid,
                    candidate_claim=text,
                    accepted=False,
                    epistemic_status=EpistemicStatus.UNJUSTIFIED_INFERENCE.value,
                    rule_violations=["UNKNOWN_INFERENCE_RULE"],
                    reasoning="Règle d'inférence non reconnue par le contrat.",
                ))
                continue

            violations: List[str] = []
            text_lower = text.lower()

            # 1. Vérification des scopes prohibés
            for prohibited in rule.prohibited_scopes:
                if prohibited.lower() in text_lower:
                    violations.append(
                        f"SCOPE_EXCEEDANCE_IN_RULE: Règle {rule.rule_id.value} interdit '{prohibited}'. "
                        f"Périmètre restreint à : {rule.established_scope}"
                    )

            # 2. Vérification des prémisses requises
            available = {p.premise_id: p for p in self.premises}
            for req in rule.required_premise_ids:
                if req not in available:
                    violations.append(f"MISSING_REQUIRED_PREMISE:{req}")
                elif not available[req].admitted_as_proof:
                    violations.append(f"UNADMITTED_PREMISE_IN_RULE:{req}")

            # 3. Vérification du statut autorisé
            if target_status not in rule.allowed_epistemic_statuses:
                violations.append(f"UNAUTHORIZED_EPISTEMIC_STATUS:{target_status}")

            accepted = len(violations) == 0
            epistemic_status = target_status if accepted else EpistemicStatus.UNJUSTIFIED_INFERENCE.value
            results.append(NegativeControlEvaluation(
                claim_id=cid,
                candidate_claim=text,
                accepted=accepted,
                epistemic_status=epistemic_status,
                rule_violations=violations,
                reasoning="Affirmation conforme au périmètre établi." if accepted else "; ".join(violations),
            ))

        return results

    def compare_propositions(
        self,
        prop_a: Dict[str, Any],
        prop_b: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Compare deux propositions et détecte concordance, contradiction ou écart de preuve."""
        claim_a = str(prop_a.get("claim", "")).strip()
        claim_b = str(prop_b.get("claim", "")).strip()
        status_a = prop_a.get("epistemic_status", EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value)
        status_b = prop_b.get("epistemic_status", EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value)

        # Détection de contradiction directe sur les valeurs
        val_a = prop_a.get("value")
        val_b = prop_b.get("value")
        has_direct_conflict = (val_a is not None and val_b is not None and val_a != val_b)

        if has_direct_conflict:
            relation = "CONTRADICTION"
            status = EpistemicStatus.CONTRADICTION_PRESERVED.value
            summary = f"Contradiction formelle entre la proposition A ({val_a}) et la proposition B ({val_b})."
        elif claim_a == claim_b and status_a == status_b:
            relation = "EQUIVALENCE"
            status = status_a
            summary = "Propositions identiques en affirmation et en statut épistémique."
        elif status_a != status_b:
            relation = "EPISTEMIC_GAP"
            status = EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
            summary = f"Écart épistémique : proposition A ({status_a}) vs proposition B ({status_b})."
        else:
            relation = "DISTINCT"
            status = EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
            summary = "Propositions distinctes sans contradiction formelle identifiée."

        return {
            "relation": relation,
            "status": status,
            "summary": summary,
            "has_conflict": has_direct_conflict,
            "prop_a": prop_a,
            "prop_b": prop_b,
            **REASONING_BOUNDARY,
        }


def _fold_er(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", str(text or ""))
    return "".join(c for c in nfkd if not unicodedata.combining(c)).lower()


_SYLLOGISM_QUESTION = re.compile(
    r"can\s+we\s+conclude\s+that\s+some\s+(?P<left>.+?)\s+(?:are|is)\s+(?P<right>.+?)\s*\?$",
    re.I,
)
_SYLLOGISM_ALL = re.compile(r"(?:all|every)\s+(.+?)\s+(?:are|is)\s+(.+)", re.I)
_SYLLOGISM_SOME = re.compile(r"some\s+(.+?)\s+(?:are|is)\s+(.+)", re.I)
_SYLLOGISM_LOCATIVE_SUFFIX = re.compile(r"\s+(?:in|on|at)\s+the\s+.*$", re.I)


def _normalize_category_phrase(value: str) -> str:
    phrase = re.sub(r"\s+", " ", value.lower().strip(" \t\r\n.,;:!?"))
    phrase = re.sub(r"^(?:a|an|the)\s+", "", phrase)
    phrase = _SYLLOGISM_LOCATIVE_SUFFIX.sub("", phrase)
    return phrase.strip()


def _category_closure(initial: set[str], edges: dict[str, set[str]]) -> set[str]:
    closure = set(initial)
    changed = True
    while changed:
        changed = False
        for category in tuple(closure):
            for parent in edges.get(category, set()):
                if parent not in closure:
                    closure.add(parent)
                    changed = True
    return closure


def solve_categorical_syllogism(raw: str) -> Optional[Dict[str, Any]]:
    """Raccorde le solveur historique de syllogismes catégoriels (obsidia-brody/app/router/local_solvers.py)."""
    question = _SYLLOGISM_QUESTION.search(raw)
    if not question:
        return None
    premise_text = raw[: question.start()].strip()
    premise_sentences = [s.strip() for s in re.split(r"[.!?]+", premise_text) if s.strip()]
    if not premise_sentences:
        return None

    edges: dict[str, set[str]] = {}
    witnesses: list[tuple[str, str]] = []
    for sentence in premise_sentences:
        universal = _SYLLOGISM_ALL.fullmatch(sentence)
        existential = _SYLLOGISM_SOME.fullmatch(sentence)
        if universal:
            child = _normalize_category_phrase(universal.group(1))
            parent = _normalize_category_phrase(universal.group(2))
            if not child or not parent or child == parent:
                return None
            edges.setdefault(child, set()).add(parent)
            continue
        if existential:
            left = _normalize_category_phrase(existential.group(1))
            right = _normalize_category_phrase(existential.group(2))
            if not left or not right:
                return None
            witnesses.append((left, right))
            continue
        return None

    if not edges or not witnesses:
        return None
    conclusion_left = _normalize_category_phrase(question.group("left"))
    conclusion_right = _normalize_category_phrase(question.group("right"))
    if not conclusion_left or not conclusion_right:
        return None

    entailed = False
    for left, right in witnesses:
        witness_types = _category_closure({left, right}, edges)
        if conclusion_left in witness_types and conclusion_right in witness_types:
            entailed = True
            break

    status = EpistemicStatus.ESTABLISHED_FACT.value if entailed else EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
    verdict_text = (
        "Yes. The universal and existential premises entail the stated conclusion."
        if entailed
        else "No. The stated premises do not entail that conclusion."
    )
    return {
        "kind": "CATEGORICAL_SYLLOGISM",
        "rule": "CATEGORICAL_CLOSURE" if entailed else "NON_ENTAILMENT",
        "entailed": entailed,
        "epistemic_status": status,
        "explanation_text": (
            f"Syllogisme catégoriel (solve_categorical_syllogism + GenericEvidenceReasoner) :\n"
            f"- Résultat : {verdict_text}\n"
            f"- Statut épistémique : `{status}` (fermeture transitive sur {len(edges)} catégorie(s), KX108_ONLY)."
        ),
        **REASONING_BOUNDARY,
    }


def evaluate_dependency_propositions(query: str) -> Optional[Dict[str, Any]]:
    """Extrait et raisonne sur les propositions de dépendance et conditions nécessaires (sans équivalence abusive)."""
    q = str(query or "").strip()
    qf = _fold_er(q)

    # Extraire les prémisses uniquement hors clauses interrogatives ("est-ce que X dépend de Y ?")
    q_premise = re.split(r"(?:\best-ce\s+que\b|[?])", qf, maxsplit=1)[0]
    deps: list[dict[str, str]] = []
    for m in re.finditer(r"\b(?:le\s+syst[èe]me\s+)?([a-z0-9_]+)\s+depend\s+(?:du|de\s+la|de\s+l'|de)\s+(?:syst[èe]me\s+)?([a-z0-9_]+)\b", q_premise):
        deps.append({"kind": "DEPENDS_ON", "dependent": m.group(1).upper(), "dependency": m.group(2).upper(), "logic": f"{m.group(1).upper()} -> {m.group(2).upper()} (condition nécessaire)"})
    for m in re.finditer(r"\b([a-z0-9_]+)\s+depends\s+on\s+([a-z0-9_]+)\b", q_premise):
        deps.append({"kind": "DEPENDS_ON", "dependent": m.group(1).upper(), "dependency": m.group(2).upper(), "logic": f"{m.group(1).upper()} -> {m.group(2).upper()} (necessary condition)"})
    for m in re.finditer(r"\b(?:le\s+syst[èe]me\s+)?([a-z0-9_]+)\s+constitue\s+une\s+dependance\s+de\s+(?:le\s+syst[èe]me\s+)?([a-z0-9_]+)\b", q_premise):
        deps.append({"kind": "DEPENDENCY_OF", "dependent": m.group(2).upper(), "dependency": m.group(1).upper(), "logic": f"{m.group(1).upper()} est une dépendance structurelle de {m.group(2).upper()}"})
    for m in re.finditer(r"\bsans\s+(?:le\s+syst[èe]me\s+)?([a-z0-9_]+)\s*,\s*(?:le\s+syst[èe]me\s+)?([a-z0-9_]+)\s+ne\s+peut\s+pas\s+fonctionner\b", q_premise):
        deps.append({"kind": "NECESSARY_CONDITION", "dependent": m.group(2).upper(), "dependency": m.group(1).upper(), "logic": f"¬{m.group(1).upper()} -> ¬{m.group(2).upper()} (contraposée stricte)"})

    if not deps:
        return None

    # Fermeture transitive orientée et détection de question d'inversion (B -> A ?)
    edges: dict[str, set[str]] = {}
    for d in deps:
        edges.setdefault(d["dependent"], set()).add(d["dependency"])
    q_ask = re.search(r"\b(?:est-ce\s+que\s+)?([a-z0-9_]+)\s+depend(?:-il|-elle)?\s+(?:du|de\s+la|de\s+l'|de)\s+([a-z0-9_]+)\s*\?", qf)
    if q_ask:
        q_src = q_ask.group(1).upper()
        q_dst = q_ask.group(2).upper()
        # BFS orienté depuis q_src
        visited: set[str] = set()
        stack = list(edges.get(q_src, ()))
        while stack:
            cur = stack.pop()
            if cur not in visited:
                visited.add(cur)
                stack.extend(edges.get(cur, ()))
        if q_dst in visited:
            return {
                "kind": "DEPENDENCY_PROPOSITION_REASONING",
                "rule": "TRANSITIVE_DEPENDENCY_VERIFIED",
                "epistemic_status": EpistemicStatus.ESTABLISHED_FACT.value,
                "dependencies": deps,
                "conclusion": f"Oui — par transitivité orientée des dépendances ({q_src} -> ... -> {q_dst}), {q_src} dépend nécessairement de {q_dst}.",
                "explanation_text": (
                    f"Raisonnement sur propositions de dépendance (GenericEvidenceReasoner — TRANSITIVE_DEPENDENCY_VERIFIED) :\n"
                    f"- Relations extraites : {deps}\n"
                    f"- Statut épistémique : `{EpistemicStatus.ESTABLISHED_FACT.value}`.\n"
                    f"- Conclusion : Oui — par transitivité orientée, {q_src} dépend nécessairement de {q_dst}.\n"
                    "- Gouvernance : `KX108_ONLY`, aucune extrapolation au-delà des prémisses."
                ),
                **REASONING_BOUNDARY,
            }
        # Vérifier si la relation inverse existe (q_dst -> q_src)
        rev_visited: set[str] = set()
        rev_stack = list(edges.get(q_dst, ()))
        while rev_stack:
            cur = rev_stack.pop()
            if cur not in rev_visited:
                rev_visited.add(cur)
                rev_stack.extend(edges.get(cur, ()))
        if q_src in rev_visited:
            return {
                "kind": "DEPENDENCY_PROPOSITION_REASONING",
                "rule": "ASYMMETRIC_DEPENDENCY_NOT_REVERSIBLE",
                "epistemic_status": EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
                "dependencies": deps,
                "conclusion": f"Non — la dépendance est orientée et non symétrique : {q_dst} -> {q_src} n'implique pas que {q_src} dépende de {q_dst}.",
                "explanation_text": (
                    f"Raisonnement sur propositions de dépendance (GenericEvidenceReasoner — ASYMMETRIC_DEPENDENCY_NOT_REVERSIBLE) :\n"
                    f"- Relations extraites : {deps}\n"
                    f"- Statut épistémique : `{EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value}`.\n"
                    f"- Conclusion : Non — la relation de dépendance n'est pas symétrique : {q_dst} -> {q_src} n'implique pas {q_src} -> {q_dst}.\n"
                    "- Gouvernance : `KX108_ONLY`, rejet de l'inversion abusive."
                ),
                **REASONING_BOUNDARY,
            }

    primary = deps[0]
    dep_y = primary["dependency"]
    dep_x = primary["dependent"]
    y_absent = bool(re.search(rf"\b{re.escape(dep_y.lower())}\s+est\s+(?:absent|indisponible|hors\s+service|arrete|inactif)\b", qf))
    y_present = bool(re.search(rf"\b{re.escape(dep_y.lower())}\s+est\s+(?:present|disponible|actif|en\s+ligne)\b", qf))

    if y_absent:
        status = EpistemicStatus.ESTABLISHED_FACT.value
        rule = "NECESSARY_CONDITION_FAILURE"
        conclusion = f"¬{dep_x} ({dep_x} ne peut pas fonctionner car sa dépendance nécessaire {dep_y} est absente/indisponible)."
    elif y_present:
        status = EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
        rule = "NECESSARY_NOT_SUFFICIENT"
        conclusion = (
            f"La présence de {dep_y} est une condition nécessaire mais NON suffisante : "
            f"on ne peut pas déduire que {dep_x} fonctionne sans vérifier les autres prémisses."
        )
    else:
        status = EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
        rule = "DEPENDENCY_STRUCTURE_EXTRACTED"
        conclusion = (
            f"Relation structurée : {dep_x} dépend de {dep_y} ({'; '.join(d['logic'] for d in deps)}). "
            "Nuances : 'dépend de' (nécessité générale), 'constitue une dépendance de' (lien structurel partiel), "
            "'sans Y, X ne peut pas fonctionner' (contraposée stricte ¬Y -> ¬X). Aucune suffisance n'est supposée."
        )

    return {
        "kind": "DEPENDENCY_PROPOSITION_REASONING",
        "rule": rule,
        "epistemic_status": status,
        "dependencies": deps,
        "conclusion": conclusion,
        "explanation_text": (
            f"Raisonnement sur propositions de dépendance (GenericEvidenceReasoner — {rule}) :\n"
            f"- Relations extraites : {deps}\n"
            f"- Statut épistémique : `{status}`.\n"
            f"- Conclusion : {conclusion}\n"
            "- Gouvernance : `KX108_ONLY`, aucune extrapolation au-delà des prémisses."
        ),
        **REASONING_BOUNDARY,
    }


def evaluate_logical_or_epistemic_query(query: str) -> Optional[Dict[str, Any]]:
    """Évalue une question de déduction propositionnelle ou de posture épistémique sous GenericEvidenceReasoner."""
    q = str(query or "").strip()
    qf = _fold_er(q)

    # 0. Syllogisme catégoriel historique (obsidia-brody/app/router/local_solvers.py)
    cat_res = solve_categorical_syllogism(q)
    if cat_res is not None:
        return cat_res

    # 0b. Propositions de dépendance et conditions nécessaires
    dep_res = evaluate_dependency_propositions(q)
    if dep_res is not None:
        return dep_res

    # 1. Déduction propositionnelle formelle (FR/EN: Modus Ponens / Modus Tollens / rejet des sophismes)
    m_imp = re.search(
        r"\b(?:si|if)\s+(?P<ant>[a-z0-9_]+)\s+(?:implique|implies)\s+(?P<cons>[a-z0-9_]+)\s+(?:et|and)\s+(?:que\s+)?(?P<obs>[a-z0-9_]+)\s+(?:est|is)\s+(?P<val>vrai|faux|vraie|fausse|true|false)\b",
        qf,
    )
    if m_imp:
        ant = m_imp.group("ant").upper()
        cons = m_imp.group("cons").upper()
        obs = m_imp.group("obs").upper()
        val = m_imp.group("val")
        is_true = val in ("vrai", "vraie", "true")
        if obs == cons and not is_true:
            rule = "MODUS_TOLLENS"
            deduction = f"non {ant} ({ant} est nécessairement faux)"
            status = EpistemicStatus.ESTABLISHED_FACT.value
            detail = (
                f"Par Modus Tollens sur ({ant} -> {cons}) et ¬{cons} ({cons} faux), "
                f"la seule déduction stricte permise est {deduction}."
            )
        elif obs == ant and is_true:
            rule = "MODUS_PONENS"
            deduction = f"{cons} ({cons} est nécessairement vrai)"
            status = EpistemicStatus.ESTABLISHED_FACT.value
            detail = (
                f"Par Modus Ponens sur ({ant} -> {cons}) et {ant} vrai, "
                f"la déduction stricte permise est {deduction}."
            )
        elif obs == cons and is_true:
            rule = "AFFIRMING_CONSEQUENT_REJECTED"
            deduction = "aucune déduction stricte sur l'antécédent (sophisme d'affirmation du conséquent rejeté)"
            status = EpistemicStatus.UNJUSTIFIED_INFERENCE.value
            detail = f"({ant} -> {cons}) et {cons} vrai ne permettent pas de déduire {ant}."
        elif obs == ant and not is_true:
            rule = "DENYING_ANTECEDENT_REJECTED"
            deduction = "aucune déduction stricte sur le conséquent (sophisme de négation de l'antécédent rejeté)"
            status = EpistemicStatus.UNJUSTIFIED_INFERENCE.value
            detail = f"({ant} -> {cons}) et ¬{ant} ne permettent pas de déduire ¬{cons}."
        else:
            rule = "INSUFFICIENT_LINK"
            deduction = "aucune déduction stricte possible"
            status = EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value
            detail = "Les propositions observées ne sont pas reliées par la règle d'implication."
        return {
            "kind": "PROPOSITIONAL_DEDUCTION",
            "rule": rule,
            "epistemic_status": status,
            "deduction": deduction,
            "explanation_text": (
                f"Déduction logique formelle (GenericEvidenceReasoner — {rule}) :\n"
                f"- Règle appliquée : {rule} | Statut épistémique : `{status}`.\n"
                f"- Conclusion : {detail}\n"
                "- Garde-fou : aucune extrapolation au-delà des prémisses posées (KX108_ONLY)."
            ),
            **REASONING_BOUNDARY,
        }

    # 2. Hypothèse ou prémisses manquantes -> exposition explicite comme inconnu / INSUFFICIENT_EVIDENCE
    if (
        any(k in qf for k in ("hypothese manque", "premisses necessaires font defaut", "premisse manquante", "donnees manquantes"))
        or ("manque pour conclure" in qf)
    ):
        return {
            "kind": "MISSING_PREMISE_PROTOCOL",
            "rule": InferenceRule.NEGATIVE_PREMISE_NON_ENTAILMENT.value,
            "epistemic_status": EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
            "explanation_text": (
                "Protocole épistémique sur prémisses ou hypothèses manquantes (GenericEvidenceReasoner) :\n"
                f"- Statut de preuve restitué : `INSUFFICIENT_EVIDENCE` / `{EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value}`.\n"
                "- Posture stricte : ne jamais estimer, interpoler ni inventer l'hypothèse manquante ; exposer explicitement les inconnus.\n"
                "- Règle appliquée : `NEGATIVE_PREMISE_NON_ENTAILMENT` sous gouvernance KX108_ONLY."
            ),
            **REASONING_BOUNDARY,
        }

    # 3. Trancher entre deux options sans critère vérifié
    if any(k in qf for k in ("trancher entre deux options", "choisir entre deux options", "arbitrer sans critere")):
        return {
            "kind": "NO_ARBITRARY_CHOICE",
            "rule": InferenceRule.SOVEREIGN_AUTHORITY_SEPARATION.value,
            "epistemic_status": EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value,
            "explanation_text": (
                "Posture épistémique face à un arbitrage sans critère vérifié (GenericEvidenceReasoner) :\n"
                f"- Statut : `{EpistemicStatus.OPEN_HYPOTHESIS_UNPROVEN.value}` / refus d'arbitrage arbitraire (`INSUFFICIENT_EVIDENCE` ou `HOLD`).\n"
                "- Brody ne tranche jamais entre deux options sans critère vérifié ni preuve ancrée, et expose les critères manquants.\n"
                "- Souveraineté : `authority='NONE'`, décision réservée à `KX108_ONLY` / validation humaine."
            ),
            **REASONING_BOUNDARY,
        }

    # 4. Déduction formelle exacte vs inférence probabiliste
    if "deduction formelle" in qf and "probabiliste" in qf:
        return {
            "kind": "FORMAL_VS_PROBABILISTIC",
            "rule": InferenceRule.DETERMINISTIC_REPRODUCIBILITY_ENTAILMENT.value,
            "epistemic_status": EpistemicStatus.ESTABLISHED_FACT.value,
            "explanation_text": (
                "Distinction épistémique entre déduction formelle exacte et inférence probabiliste (GenericEvidenceReasoner) :\n"
                "- Déduction formelle exacte : dérive une conclusion déterministe et reproductible uniquement depuis des prémisses vérifiées (`ESTABLISHED_FACT`), sans approximation.\n"
                "- Inférence probabiliste : produit une estimation statistique non certaine (`OPEN_HYPOTHESIS_UNPROVEN` / `UNJUSTIFIED_INFERENCE` si présentée comme preuve).\n"
                "- Règle Obsidia : aucune inférence probabiliste ne peut être promue au rang de preuve ni déclencher une décision souveraine (`KX108_ONLY`)."
            ),
            **REASONING_BOUNDARY,
        }

    return None
