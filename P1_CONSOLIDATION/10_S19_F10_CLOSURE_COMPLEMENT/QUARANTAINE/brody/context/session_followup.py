"""brody/context/session_followup.py — Résolution des références conversationnelles et anaphores.

Portage et adaptation autonome de Foundation B (apps/obsidia_api/brody_session_memory_runtime.py).
Permet de relier les pronoms et questions de suivi (« leurs résultats », « comment le sais-tu ? »)
aux éléments établis lors des tours précédents sans inférence générative opaque.

Gouvernance : 100% CPU, non-décisionnel, authority='NONE', decision_authority='KX108_ONLY'.
"""
from __future__ import annotations

import re
import unicodedata
from typing import Any, Mapping, Optional, Sequence


def _fold_accents(text: str) -> str:
    nfkd = unicodedata.normalize("NFKD", text)
    return "".join(c for c in nfkd if not unicodedata.combining(c))

# Mots-clés de reprise conversationnelle explicite (Foundation B canonique)
_FOLLOWUP_KEYWORDS: tuple[str, ...] = (
    "reprends", "reprend", "developpe", "développe",
    "plus de structure", "point precedent", "point précédent",
    "ce point", "celui-la", "celui-là", "celui-ci",
    "continue sur ca", "continue sur ça",
    "au tour precedent", "au tour précédent",
    "a la question precedente", "à la question précédente",
    "precedemment", "précédemment",
    "et ensuite", "apres ca", "après ça",
    "dans le cas dont nous venons de parler", "dont nous venons de parler",
    "dans ce cas", "cas precedent", "cas précédent",
)

# Pronoms anaphoriques et possessifs de reprise de sujet
_ANAPHORA_TRIGGERS: tuple[str, ...] = (
    "leurs", "leur", "ses", "son", "sa",
    "ces", "ce", "cet", "cette",
    "ceux-ci", "celles-ci", "ceux-la", "celles-la",
    "ils", "elles",
    "their", "theirs", "its", "these", "those", "they", "them",
)

# Déclencheurs de demande épistémique (justification / source de la déduction)
_EPISTEMIC_TRIGGERS: tuple[str, ...] = (
    "comment le sais-tu", "comment le sais tu", "comment sais-tu", "comment sais tu",
    "comment tu le sais", "how do you know", "quelle est ta source",
    "d'ou le sais-tu", "d'où le sais-tu", "dou le sais tu",
    "pourquoi", "peux-tu le prouver", "peux tu le prouver", "justifie",
)

# Déclencheurs d'audit introspectif sur les résultats des moteurs
_AUDIT_FOLLOWUP_TRIGGERS: tuple[str, ...] = (
    "leurs resultats sont-ils", "leurs résultats sont-ils",
    "les resultats sont-ils", "les résultats sont-ils",
    "sont-ils correctement reunis", "sont-ils correctement réunis",
    "correctement reunis et expliques", "correctement réunis et expliqués",
    "ont-ils tourne", "ont-ils tourné", "ont-ils fonctionne", "ont-ils fonctionné",
    "ont-ils produit", "les moteurs ont-ils",
)

# Déclencheurs d'introspection sur la réponse / les moteurs du tour précédent
_PRIOR_INTROSPECTION_TRIGGERS: tuple[str, ...] = (
    "reponse precedente", "réponse précédente", "derniere reponse", "dernière réponse",
    "previous answer", "previous response", "last answer", "last response",
    "au tour precedent", "au tour précédent", "in the previous turn",
    "reponse que tu viens de donner", "réponse que tu viens de donner",
    "reponse que tu viens d'utiliser", "réponse que tu viens d'utiliser",
    "que tu viens d'utiliser", "que tu viens de donner",
    "ta reponse precedente", "ta réponse précédente",
)

# Déclencheurs de vérification de contradictions entre moteurs du tour précédent
_CONTRADICTION_FOLLOWUP_TRIGGERS: tuple[str, ...] = (
    "leurs resultats presentent-ils des contradictions", "leurs résultats présentent-ils des contradictions",
    "leurs resultats contiennent-ils des contradictions", "leurs résultats contiennent-ils des contradictions",
    "y a-t-il des contradictions entre leurs resultats", "y a-t-il des contradictions entre leurs résultats",
    "y a t il des contradictions entre leurs resultats", "y a-t-il une contradiction entre leurs resultats",
    "y a-t-il une contradiction entre leurs résultats", "y a t il des contradictions",
    "sont-ils en contradiction", "sont-ils en conflit", "ces moteurs se contredisent-ils",
    "ces modules se contredisent-ils", "do their results contradict",
    "is there any contradiction between their results", "any contradiction between their results",
    "contradictions entre leurs resultats", "contradictions entre leurs résultats",
    "conflit entre leurs resultats", "conflit entre leurs résultats",
)


def resolve_session_followup(
    current_message: str,
    prior_turns: Sequence[Any],
) -> dict[str, Any]:
    """Résout les références anaphoriques et de suivi par rapport à l'historique de session.

    Paramètres :
        current_message : Message de l'utilisateur pour le tour courant.
        prior_turns : Séquence des TurnRecord précédents enregistrés dans la session.

    Retourne :
        Dictionnaire décrivant l'ancrage conversationnel, le sujet résolu et les preuves antérieures.
    """
    msg = str(current_message or "").strip()
    msg_lower = _fold_accents(msg.lower())

    if not prior_turns:
        return {
            "is_followup": False,
            "followup_type": "NONE",
            "prior_turn_index": None,
            "prior_query": None,
            "prior_answer": None,
            "prior_modules": [],
            "prior_topic": None,
            "prior_payload": {},
            "anaphoric_reference": None,
            "resolved_subject": None,
            "resolved_context_summary": "",
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    last_turn = prior_turns[-1]
    prior_idx = getattr(last_turn, "turn_index", len(prior_turns))
    prior_query = getattr(last_turn, "query", "")
    prior_answer = getattr(last_turn, "answer_text", "")
    prior_modules = list(getattr(last_turn, "native_modules_invoked", []))
    prior_payload = dict(getattr(last_turn, "structured_payload", {})) if isinstance(getattr(last_turn, "structured_payload", None), dict) else {}

    prior_decision = getattr(last_turn, "route_decision", None)
    prior_topic = getattr(prior_decision, "canonical_topic", None) if prior_decision else None

    # 0.1 Détection de vérification de contradiction croisée (P88) sur les moteurs du tour précédent
    is_contra_followup = any(t in msg_lower for t in _CONTRADICTION_FOLLOWUP_TRIGGERS) or (
        any(c in msg_lower for c in ("contradiction", "conflit", "oppose", "contradict"))
        and (
            re.search(r"\bleurs?\b", msg_lower) is not None
            or any(p in msg_lower for p in ("ces moteurs", "ces modules", "ces resultats", "entre eux", "between them", "each other"))
        )
    )
    if is_contra_followup:
        subject = "verification_contradictions_moteurs_tour_precedent"
        summary = (
            f"Vérification d'absence de contradiction entre les sorties des modules du "
            f"Tour {prior_idx} ({', '.join(prior_modules) or 'aucun'}) sous la règle P88."
        )
        return {
            "is_followup": True,
            "followup_type": "CROSS_ENGINE_CONTRADICTION",
            "prior_turn_index": prior_idx,
            "prior_query": prior_query,
            "prior_answer": prior_answer,
            "prior_modules": prior_modules,
            "prior_topic": prior_topic,
            "prior_payload": prior_payload,
            "anaphoric_reference": "leurs_resultats_contradictions",
            "resolved_subject": subject,
            "resolved_context_summary": summary,
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    # 0.2 Détection d'introspection sur les moteurs ayant produit la réponse précédente
    is_prior_intro = any(t in msg_lower for t in (
        "moteurs ont contribue a ta reponse precedente", "moteurs ont contribué à ta réponse précédente",
        "comment as-tu construit ta derniere reponse", "comment as-tu construit ta dernière réponse",
        "quels modules as-tu invoques pour repondre", "quels modules as-tu invoqués pour répondre",
        "which engines contributed to your previous", "which modules were used for your previous",
        "comment as-tu construit cette reponse", "comment as-tu construit cette réponse",
        "quels moteurs ont reellement contribue", "quels moteurs ont réellement contribué",
        "quels moteurs ont contribue", "quels moteurs ont contribué",
        "quels modules ont ete executes", "quels modules ont été exécutés",
        "quels moteurs ont tourne", "quels moteurs ont tourné",
        "quels composants sont intervenus", "qui a contribue", "qui a contribué",
        "which engines actually contributed", "which engines contributed", "what modules were executed",
    )) or (
        any(m in msg_lower for m in ("moteur", "module", "composant", "comment as-tu", "comment as tu", "qui a contribue", "qui a contribué", "qu'as-tu", "how did you", "which engines", "what modules"))
        and (
            any(p in msg_lower for p in _PRIOR_INTROSPECTION_TRIGGERS)
            or any(w in msg_lower for w in ("reellement", "contribue", "tourne", "intervenu", "intervenus", "participe", "execute", "executes", "appele", "appeles", "utilise", "utilises", "utiliser"))
        )
    ) or (
        any(p in msg_lower for p in ("lesquels", "lesquelles", "ceux qui", "parmi eux"))
        and any(w in msg_lower for w in ("contribue", "tourne", "execute", "intervenu", "utilise", "reellement"))
        and any(k in _fold_accents(f"{prior_query} {prior_answer}").lower() for k in ("moteur", "module", "composant"))
    )
    if is_prior_intro:
        subject = "introspection_moteurs_reponse_precedente"
        summary = (
            f"Introspection sur les moteurs ayant produit la réponse du "
            f"Tour {prior_idx} ({', '.join(prior_modules) or 'aucun'})."
        )
        return {
            "is_followup": True,
            "followup_type": "PRIOR_TURN_INTROSPECTION",
            "prior_turn_index": prior_idx,
            "prior_query": prior_query,
            "prior_answer": prior_answer,
            "prior_modules": prior_modules,
            "prior_topic": prior_topic,
            "prior_payload": prior_payload,
            "anaphoric_reference": "moteurs_reponse_precedente",
            "resolved_subject": subject,
            "resolved_context_summary": summary,
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    # 1. Détection d'audit introspectif de suivi (ex: « Leurs résultats sont-ils réunis ? »)
    is_audit_followup = any(t in msg_lower for t in _AUDIT_FOLLOWUP_TRIGGERS)
    if is_audit_followup or ("resultat" in msg_lower and any(p in msg_lower for p in ("leur", "leurs", "ces"))):
        subject = "moteurs_et_resultats_du_tour_precedent"
        summary = (
            f"Anaphore résolue : la question porte sur les résultats et l'exécution "
            f"des modules natifs du Tour {prior_idx} ({', '.join(prior_modules) or 'aucun'})."
        )
        return {
            "is_followup": True,
            "followup_type": "AUDIT_INTROSPECTION_FOLLOWUP",
            "prior_turn_index": prior_idx,
            "prior_query": prior_query,
            "prior_answer": prior_answer,
            "prior_modules": prior_modules,
            "prior_topic": prior_topic,
            "prior_payload": prior_payload,
            "anaphoric_reference": "leurs_resultats",
            "resolved_subject": subject,
            "resolved_context_summary": summary,
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    # 2. Détection de demande de justification épistémique
    is_epistemic = any(t in msg_lower for t in _EPISTEMIC_TRIGGERS)
    if is_epistemic and len(msg.split()) <= 8:
        subject = "justification_epistemique_reponse_precedente"
        summary = f"Demande de justification sur la conclusion établie au Tour {prior_idx} (« {prior_query} »)."
        return {
            "is_followup": True,
            "followup_type": "EPISTEMIC_JUSTIFICATION",
            "prior_turn_index": prior_idx,
            "prior_query": prior_query,
            "prior_answer": prior_answer,
            "prior_modules": prior_modules,
            "prior_topic": prior_topic,
            "prior_payload": prior_payload,
            "anaphoric_reference": "pourquoi_ou_comment",
            "resolved_subject": subject,
            "resolved_context_summary": summary,
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    # 3. Détection de mot-clé de reprise explicite
    is_explicit = any(k in msg_lower for k in _FOLLOWUP_KEYWORDS)
    if is_explicit:
        subject = prior_topic or "sujet_tour_precedent"
        summary = f"Reprise de continuité explicite sur le Tour {prior_idx} (« {prior_query} »)."
        return {
            "is_followup": True,
            "followup_type": "EXPLICIT_KEYWORD",
            "prior_turn_index": prior_idx,
            "prior_query": prior_query,
            "prior_answer": prior_answer,
            "prior_modules": prior_modules,
            "prior_topic": prior_topic,
            "prior_payload": prior_payload,
            "anaphoric_reference": "continuation_explicite",
            "resolved_subject": subject,
            "resolved_context_summary": summary,
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    # 4. Détection générale de pronom anaphorique ou possessif en début/courte question
    words = [re.sub(r"^[^\w]+|[^\w]+$", "", w) for w in msg_lower.split()]
    first_words = [w for w in words[:5] if w]
    matched_ana = next((w for w in first_words if w in _ANAPHORA_TRIGGERS), None)
    if matched_ana and len(words) <= 14:
        subject = prior_topic or "entite_tour_precedent"
        summary = f"Pronom anaphorique '{matched_ana}' relié au sujet du Tour {prior_idx}."
        propagated_terms = " ".join(
            t for t in (prior_topic.replace("_", " ").lower() if prior_topic else "", prior_query) if t
        ).strip()
        return {
            "is_followup": True,
            "followup_type": "ANAPHORA_RESOLVED",
            "prior_turn_index": prior_idx,
            "prior_query": prior_query,
            "prior_answer": prior_answer,
            "prior_modules": prior_modules,
            "prior_topic": prior_topic,
            "prior_payload": prior_payload,
            "anaphoric_reference": matched_ana,
            "resolved_subject": subject,
            "resolved_context_summary": summary,
            "propagated_query_terms": propagated_terms,
            "authority": "NONE",
            "decision_authority": "KX108_ONLY",
        }

    return {
        "is_followup": False,
        "followup_type": "NONE",
        "prior_turn_index": prior_idx,
        "prior_query": prior_query,
        "prior_answer": prior_answer,
        "prior_modules": prior_modules,
        "prior_topic": prior_topic,
        "prior_payload": prior_payload,
        "anaphoric_reference": None,
        "resolved_subject": None,
        "resolved_context_summary": "",
        "authority": "NONE",
        "decision_authority": "KX108_ONLY",
    }
