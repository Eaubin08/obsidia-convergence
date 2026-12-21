"""« Faire travailler Obsidia » sur un chantier : Obsidia d'abord (capacités reprises, sans IA), Qwen local seulement en second, sur demande.

Rien n'est modifié ailleurs, rien n'est décidé : le résultat est un dossier de lecture, non attesté. Le noyau reste en HOLD.
"""
from __future__ import annotations

from typing import Any, Callable

from .convergence_runner_v16 import ask_chain, run_capability

STATUS_TEXT = {"MERGED_IN_LAB": "reprise et testée", "SOURCES_IMPORTED": "sources importées, pas encore reprise", "NOT_IMPORTED": "pas encore rapatriée",
               "X138_SCOPE": "relève de X138 (fixe)", "TO_DECIDE": "à décider", "FUNCTIONAL_FOR_P1": "fonctionnelle"}
ACTION_INTENTS = {"ACTION_REQUEST", "AUTHORIZATION_REQUEST"}


def work_on(site: dict[str, Any], qwen: Callable[[str], dict[str, Any]] | None = None) -> dict[str, Any]:
    title = str(site.get("title") or "")
    lines: list[str] = []
    steps: list[dict[str, Any]] = []

    guard = run_capability("CAP-ORCH-01", message=title)
    intent = (guard or {}).get("intent_category")
    steps.append({"step": "Garde d'intention", "capability": "CAP-ORCH-01", "ran": guard is not None, "result": intent or "indisponible"})

    route = run_capability("CAP-BRD-06", message=title)
    if route and route.get("ok"):
        steps.append({"step": "Routage sémantique Brody", "capability": "CAP-BRD-06", "ran": True, "result": f"sujet {route.get('topic')}, requête « {route.get('semantic_query')} »"})
        lines.append(f"Brody comprend ce chantier comme : {route.get('topic')} (requête de mémoire : {route.get('semantic_query')}).")
    else:
        steps.append({"step": "Routage sémantique Brody", "capability": "CAP-BRD-06", "ran": False, "result": "indisponible"})

    chain = ask_chain(title)
    results = chain.get("results") or []
    steps.append({"step": "Mémoire, contexte, sources", "capability": "CAP-MEM-01 + CAP-CTX-01 + CAP-COMP-01", "ran": bool(chain.get("available")),
                  "result": f"{len(results)} fiche(s) trouvée(s)" if chain.get("available") else "mémoire indisponible"})
    for r in results:
        lines.append(f"Mémoire : {r.get('title') or r.get('source_ref')} — {r.get('source_ref')}")
    lines += [t for t in (str(x).lstrip("# ").strip() for x in (chain.get("qualification_lines") or [])) if t and not t.startswith("---")][:3]

    caps = site.get("capabilities") or []
    usable = [c for c in caps if c.get("status") in ("MERGED_IN_LAB", "FUNCTIONAL_FOR_P1")]
    todo = [c for c in caps if c.get("status") not in ("MERGED_IN_LAB", "FUNCTIONAL_FOR_P1")]
    steps.append({"step": "Capacités du chantier", "capability": "registre", "ran": True, "result": f"{len(usable)} utilisable(s), {len(todo)} à reprendre"})
    for c in usable:
        lines.append(f"Utilisable maintenant : {c['id']} {c['name']}")
    for c in todo[:8]:
        lines.append(f"À reprendre : {c['id']} {c['name']} ({STATUS_TEXT.get(c.get('status'), c.get('status'))})")

    if "preuve" in title.lower() or "socle" in title.lower():
        proofs = run_capability("CAP-LEAN-01")
        if proofs and proofs.get("ok"):
            lines.append(f"Preuves du noyau : {proofs['modules']} fichiers, {proofs['theorems']} théorèmes, {'aucun trou' if proofs['clean'] else 'trous repérés'}.")
            steps.append({"step": "Preuves du noyau", "capability": "CAP-LEAN-01", "ran": True, "result": "lecture du texte, pas une compilation"})

    if intent in ACTION_INTENTS:
        lines.append("Le titre demande une action : Obsidia ne l'exécute pas, il prépare seulement le dossier.")
    if todo:
        lines.append(f"Prochaine étape conseillée : reprendre {todo[0]['id']} ({todo[0]['name']}) pour que ce chantier devienne utilisable.")
    elif usable:
        lines.append("Les capacités reliées sont toutes utilisables : vous pouvez contrôler le chantier, puis le passer à « À contrôler ».")
    else:
        lines.append("Aucune capacité reconnue pour ce chantier : à relier à la main ou à confier à une IA externe, en dernier recours.")

    seal = run_capability("CAP-PROV-01", items=lines[:200]) if lines else None
    summary = (f"Dossier du chantier « {title} » : {len(usable)} capacité(s) utilisable(s), {len(todo)} à reprendre, {len(results)} fiche(s) de mémoire.")
    out: dict[str, Any] = {"site_id": site.get("id"), "title": title, "by": "OBSIDIA", "summary": summary, "lines": lines, "steps": steps,
                           "seal": (seal or {}).get("merkle_root"), "qwen": None,
                           "suggested_action": ({"text": f"Reprendre {todo[0]['id']} ({todo[0]['name']}) dans OBSIDIA_UNIFIED pour le chantier « {title} »", "effect": "CREATE_TARGET_FROM_SOURCE"} if todo else None), "read_only": True, "attested": False, "authority": "NONE", "real_effect": False}
    if qwen is not None:
        instruction = ("Voici le dossier préparé par Obsidia sur un chantier. Rédige en français simple un court résumé (6 lignes maximum) et la prochaine étape. "
                       "N'ajoute aucun fait absent du dossier.\n\n" + summary + "\n" + "\n".join(lines))
        r = qwen(instruction)
        out["qwen"] = {"ok": bool(r.get("ok")), "answer": r.get("answer"), "reason": r.get("reason"), "role": "SECONDAIRE : met en forme le dossier, n'ajoute rien", "attested": False}
    return out
