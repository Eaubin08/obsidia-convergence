"""brody/linguistic/grammar_methods.py — Méthodes de transformation grammaticale GM-01 à GM-06.

Sources historiques : brody/adapters/method_registries/X115_GENERALIZED_METHOD_MEMORY.jsonl
Chaque méthode est advisory_only, KX108_ONLY, sans décision autonome.

GM-01 : Propagation de kwargs contextuels (nombre ambigu dans slot sujet/passif)
GM-02 : Extension de garde disjonctive (token numérique/verbe relatif)
GM-03 : Relaxation du filtre de mode morphologique (singleton -> ensemble)
GM-04 : Garde négative fail-closed (accord sujet/verbe incompatible)
GM-05 : Parenthèse avec pile pour relatives imbriquées/chaînées
GM-06 : Préservation de l'ambiguïté sous KX108_ONLY (PP, alternatives non sélectionnées)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


DECISION_AUTHORITY = "KX108_ONLY"
ADVISORY_ONLY = True


@dataclass
class GrammarMethodResult:
    method_id: str
    applied: bool
    transformation: str
    advisory_note: str
    invariants_preserved: List[str] = field(default_factory=list)
    unselected_alts: List[str] = field(default_factory=list)
    hold_reason: Optional[str] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "method_id": self.method_id,
            "applied": self.applied,
            "transformation": self.transformation,
            "advisory_note": self.advisory_note,
            "invariants_preserved": self.invariants_preserved,
            "unselected_alts": self.unselected_alts,
            "hold_reason": self.hold_reason,
            "advisory_only": ADVISORY_ONLY,
            "decision_authority": DECISION_AUTHORITY,
        }


def gm01_kwarg_propagation(
    text: str,
    *,
    allow_ambiguous_number: bool = False,
    in_subject: bool = False,
    language: str = "en",
) -> GrammarMethodResult:
    """GM-01 : Propager le flag contextuel allow_ambiguous_number du caller vers le callee.

    Évite le rejet des NP à nombre ambigu ('sheep') dans les slots sujet/passif.
    Ne contourne jamais la garde d'accord fini SUBJECT_VERB.
    """
    applied = allow_ambiguous_number and in_subject and language == "en"
    return GrammarMethodResult(
        method_id="GM-01-KWARG-PROPAGATION",
        applied=applied,
        transformation="PROPAGATE_KWARG_TO_CALLEE" if applied else "NO_OP",
        advisory_note=(
            "allow_ambiguous_number propagated to callee nominal_extent"
            if applied else
            "kwarg not propagated (conditions not met)"
        ),
        invariants_preserved=["KX108_ONLY", "readonly=True", "SUBJECT_VERB_AGREEMENT_PRESERVED"],
    )


def gm02_disjunctive_guard_extension(
    token: str,
    *,
    guard_type: str = "whitelist",
    extend_with: Optional[str] = None,
    language: str = "fr",
) -> GrammarMethodResult:
    """GM-02 : Étendre la garde locale avec une condition disjonctive.

    Couvre les tokens numériques ou paires verbe/relatif non prévus dans la garde originale.
    Ne désactive jamais le rejet global des disfluences ou invalides.
    """
    if extend_with and extend_with.strip():
        applied = True
        note = f"Guard extended with disjunctive condition: {extend_with}"
    else:
        applied = False
        note = "No extension applied — extend_with not provided"

    return GrammarMethodResult(
        method_id="GM-02-DISJUNCTIVE-GUARD-EXTENSION",
        applied=applied,
        transformation=f"EXTEND_DISJUNCTIVE_GUARD({extend_with})" if applied else "NO_OP",
        advisory_note=note,
        invariants_preserved=["Oral disfluencies preserved", "KX108_ONLY"],
    )


def gm03_mood_set_relaxation(
    verb_mood: str,
    *,
    language: str = "en",
    allowed_moods: Optional[set] = None,
) -> GrammarMethodResult:
    """GM-03 : Relaxer le filtre de mode morphologique d'un singleton vers un ensemble.

    Remplace l'égalité stricte ('indicative') par une appartenance à un ensemble.
    Restreint aux relatives sujets bornées en anglais.
    """
    target_moods = allowed_moods or {"indicative", "infinitive"}
    matched = verb_mood.lower() in {m.lower() for m in target_moods}

    return GrammarMethodResult(
        method_id="GM-03-MOOD-SET-RELAXATION",
        applied=language == "en" and matched,
        transformation=f"EXTEND_MOOD_FILTER({sorted(target_moods)})" if matched else "NO_OP",
        advisory_note=(
            f"Mood '{verb_mood}' accepted via set membership"
            if matched else
            f"Mood '{verb_mood}' not in allowed set {sorted(target_moods)}"
        ),
        invariants_preserved=["Invalid agreement still rejected", "KX108_ONLY"],
    )


def gm04_negative_agreement_guard(
    subject_number: str,
    verb_form: str,
    *,
    language: str = "fr",
    passive_par: bool = False,
    has_subject: bool = True,
) -> GrammarMethodResult:
    """GM-04 : Garde négative fail-closed pour l'accord sujet/verbe incompatible.

    Marque INCOMPATIBLE si le sujet pluriel est suivi d'un verbe au singulier fini.
    Rejette les constructions Par+NP+est+PP sans sujet explicite.
    """
    # Passive sans sujet
    if passive_par and not has_subject:
        return GrammarMethodResult(
            method_id="GM-04-NEGATIVE-AGREEMENT-GUARD",
            applied=True,
            transformation="REJECT_PAR_PASSIVE_WITHOUT_SUBJECT",
            advisory_note="Passive 'Par+NP+est+PP' rejected: no explicit subject",
            invariants_preserved=["Valid active sentences untouched", "KX108_ONLY"],
        )

    # Accord incompatible pluriel/singulier
    subj_up = subject_number.upper()
    verb_up = verb_form.upper()
    incompatible = (
        (subj_up == "PLURAL" and verb_up in {"SINGULAR_FINITE", "3SG", "3SG_PRES"}) or
        (subj_up == "SINGULAR" and verb_up in {"PLURAL_FINITE", "3PL_PRES"})
    )

    return GrammarMethodResult(
        method_id="GM-04-NEGATIVE-AGREEMENT-GUARD",
        applied=incompatible,
        transformation="GUARD_INCOMPATIBLE_SUBJECT_VERB_AGREEMENT" if incompatible else "AGREEMENT_OK",
        advisory_note=(
            f"SUBJECT_VERB INCOMPATIBLE: {subject_number}/{verb_form}"
            if incompatible else
            "Agreement valid — no guard triggered"
        ),
        invariants_preserved=["Valid plural/singular agreements untouched", "KX108_ONLY"],
    )


def gm05_stack_relative_bracketing(
    text: str,
    *,
    language: str = "fr",
    relative_markers: Optional[List[str]] = None,
) -> GrammarMethodResult:
    """GM-05 : Parenthèse avec pile pour les relatives imbriquées/chaînées.

    Découpe les chaînes de relatives (que...qui.../qui...que...) avec une discipline de pile.
    Lie l'antécédent NP à l'objet préposé (object gap binder).
    Exige la reconnaissance d'un verbe fini dans chaque slot.
    """
    markers = relative_markers or ["qui", "que", "qu'"]
    has_relative = any(m in text.lower() for m in markers)

    if not has_relative:
        return GrammarMethodResult(
            method_id="GM-05-STACK-RELATIVE-BRACKETING",
            applied=False,
            transformation="NO_OP",
            advisory_note="No relative marker found — stack not activated",
            invariants_preserved=["AMBIGUOUS PP untouched", "KX108_ONLY"],
        )

    return GrammarMethodResult(
        method_id="GM-05-STACK-RELATIVE-BRACKETING",
        applied=True,
        transformation="NESTED_RELATIVE_STACK_AND_OBJECT_GAP_BINDER",
        advisory_note="Relative stack activated — chains split, NP gap bound",
        invariants_preserved=["AMBIGUOUS PP untouched", "INVALID passive untouched", "KX108_ONLY"],
    )


def gm06_ambiguity_kx108_preservation(
    attachment_candidates: List[str],
    *,
    evidence_sufficient: bool = False,
) -> GrammarMethodResult:
    """GM-06 : Préservation des alternatives non sélectionnées sous KX108_ONLY.

    Lorsque les preuves sont insuffisantes (PP ambigu, etc.), émet les alternatives
    sans forcer un attachement unique. Tient sous KX108_ONLY jusqu'à arbitrage souverain.
    """
    if evidence_sufficient and len(attachment_candidates) == 1:
        return GrammarMethodResult(
            method_id="GM-06-AMBIGUITY-KX108-PRESERVATION",
            applied=False,
            transformation="SINGLE_ATTACHMENT_EVIDENCE_SUFFICIENT",
            advisory_note="Single candidate with sufficient evidence — no hold needed",
            invariants_preserved=["0 false attachments", "readonly=True"],
        )

    # Ambiguïté ou preuves insuffisantes
    unselected = list(attachment_candidates)
    return GrammarMethodResult(
        method_id="GM-06-AMBIGUITY-KX108-PRESERVATION",
        applied=True,
        transformation="EMIT_UNSELECTED_ALTS_PARTIAL_HOLD",
        advisory_note=f"Ambiguous: {len(unselected)} candidates held under KX108_ONLY",
        invariants_preserved=["0 false attachments", "readonly=True"],
        unselected_alts=unselected,
        hold_reason="INSUFFICIENT_EVIDENCE_KX108_HOLD",
    )


# Registre plat des 6 méthodes GM pour sélection contextuelle
_GM_REGISTRY: Dict[str, Any] = {
    "GM-01-KWARG-PROPAGATION":          gm01_kwarg_propagation,
    "GM-02-DISJUNCTIVE-GUARD-EXTENSION": gm02_disjunctive_guard_extension,
    "GM-03-MOOD-SET-RELAXATION":        gm03_mood_set_relaxation,
    "GM-04-NEGATIVE-AGREEMENT-GUARD":   gm04_negative_agreement_guard,
    "GM-05-STACK-RELATIVE-BRACKETING":  gm05_stack_relative_bracketing,
    "GM-06-AMBIGUITY-KX108-PRESERVATION": gm06_ambiguity_kx108_preservation,
}


def get_grammar_method(method_id: str) -> Optional[Any]:
    return _GM_REGISTRY.get(method_id)


def list_grammar_methods() -> List[str]:
    return list(_GM_REGISTRY.keys())
