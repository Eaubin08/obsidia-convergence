"""Skills et commandes d'Obsidia reconnues dans le chat : on reconnaît la phrase, on ne lance rien d'irréversible ici."""
from __future__ import annotations

import json
import re
from typing import Any

RESPONSE_FORMAT = (
    "\n\n---\nFORMAT DE RÉPONSE ATTENDU\nTerminez votre réponse par un bloc JSON unique, exactement de cette forme :\n"
    '{"summary":"ce que vous avez fait, en quelques phrases","delivered_outputs":["structured_result","proof_sha256"],"proof_sha256":"empreinte SHA-256 de vos livrables (64 caractères hexadécimaux)","claimed_success":false,"touched_scope":[]}\n'
    "Règles : ne renseignez proof_sha256 que si vous l'avez réellement calculée ; n'inventez aucune valeur ; si un livrable manque, retirez-le de delivered_outputs.")
INVARIANTS = [
    ("Le noyau KX108 est la seule autorité de décision", "KX108_ONLY"),
    ("L'interface n'a aucune autorité", "FRONTEND_AUTHORITY = NONE"),
    ("Sigma conseille seulement", "SIGMA_AUTHORITY = CONSULTATIVE_ONLY"),
    ("La constitution ne se modifie pas en cours de route", "CONSTITUTION_MUTATION = FALSE"),
    ("Aucun effet réel chez un client sans libération du noyau", "NO_CLIENT_REAL_EFFECT = TRUE"),
    ("Libération, gel et Voie B restent en HOLD tant que vous ne signez pas", "FREEZE / RELEASE / VOIE_B = HOLD"),
    ("Aucune clé, aucun jeton, aucun mot de passe n'est affiché", "pas de secret"),
]
OP_WORDS = [(r"cr[ée]er|cr[ée]e|fabriquer|g[ée]n[ée]rer", "CREATE_TARGET_FROM_SOURCE"), (r"modifier|modifie|mettre [àa] jour|changer", "UPDATE_TARGET_FROM_SOURCE"),
            (r"envoyer|envoie|publier|publie|supprimer|supprime|d[ée]ployer|d[ée]ploie|payer|virement|monde|ext[ée]rieur|client", "WORLD_ACTION")]


def extract_return_payload(text: str) -> dict[str, Any]:
    """Dernier objet JSON de la réponse ; à défaut, le texte tel quel (rien n'est inventé)."""
    start = text.rfind("{")
    while start >= 0:
        depth = 0
        for i in range(start, len(text)):
            if text[i] == "{":
                depth += 1
            elif text[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        parsed = json.loads(text[start:i + 1])
                        if isinstance(parsed, dict):
                            return {**parsed, "raw_text": text[:20000]}
                    except ValueError:
                        pass
                    break
        start = text.rfind("{", 0, start)
    return {"summary": text[:2000], "delivered_outputs": [], "raw_text": text[:20000]}


def detect(text: str) -> tuple[str, dict[str, Any]] | None:
    low = text.strip()
    m = re.search(r"\b(?:confie|confier|donne|envoie|d[ée]l[èe]gue|d[ée]l[ée]guer)\b[^:\n]*?\b[àa]\s+(qwen|codex|claude|agy|une ia|l'ia)\b[^:\n]*:\s*(.+)", low, re.IGNORECASE | re.DOTALL)
    if m:
        return "mission", {"target": m.group(1).lower(), "objective": m.group(2).strip()[:2000]}
    m = re.search(r"\b(?:voici\s+)?(?:le\s+)?retour\s+(?:de\s+)?(?:l'ia|codex|claude|agy|qwen)\s*:\s*(.+)", low, re.IGNORECASE | re.DOTALL)
    if m:
        return "retour", {"text": m.group(1).strip()}
    if re.search(r"\binvariants?\b|r[èe]gles intangibles|r[èe]gles qui valent", low, re.IGNORECASE):
        return "invariants", {}
    m = re.search(r"\b(?:demande|demander)\b[^.\n]*\bnoyau\b", low, re.IGNORECASE)
    if m:
        for pattern, op in OP_WORDS:
            if re.search(pattern, low, re.IGNORECASE):
                return "noyau", {"operation": op}
        return "noyau", {"operation": "WORLD_ACTION"}
    if re.search(r"derni[èe]res? (traces?|op[ée]rations?)|historique|journal des|qu'est-ce qui s'est pass", low, re.IGNORECASE):
        return "traces", {}
    if re.search(r"[ée]tat des capacit[ée]s|quelles? capacit[ée]s|capacit[ée]s (utilisables|reprises)|ce que (tu|vous) sais faire", low, re.IGNORECASE):
        return "capacites", {}
    return None
