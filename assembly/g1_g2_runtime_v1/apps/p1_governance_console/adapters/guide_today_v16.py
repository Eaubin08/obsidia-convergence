"""« Conseils du jour » du Fondateur : P1 appliqué à lui-même (livre blanc : gouverner l'existant, comprendre et optimiser, construire et maintenir).

Règles fixes calculées sur l'état RÉEL (pile mesurée, chantiers, capacités, approbations, espace de travail). Pas d'IA : conseil seulement, rien n'est lancé.
Une recommandation porte soit une phrase `prompt` (envoyée au chat), soit un lien `href`, soit rien (information).
"""
from __future__ import annotations

from collections import Counter
from typing import Any

DONE = ("MERGED_IN_LAB", "FUNCTIONAL_FOR_P1", "X138_SCOPE")
ORDER = {"Gouverner l'existant": 0, "Comprendre et optimiser": 1, "Construire et maintenir": 2}


def recommendations(items: list[dict[str, Any]], components: list[dict[str, Any]], caps: list[dict[str, Any]], approvals_pending: int, ws: dict[str, Any] | None) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []

    def add(level: str, title: str, why: str, prompt: str | None = None, href: str | None = None, label: str = "Faire") -> None:
        out.append({"level": level, "title": title, "why": why, "prompt": prompt, "href": href, "label": label})

    G, O, C = "Gouverner l'existant", "Comprendre et optimiser", "Construire et maintenir"
    if approvals_pending:
        add(G, f"{approvals_pending} demande(s) d'approbation attendent votre décision", "Rien ne se fait sans votre accord : une demande en attente bloque le travail correspondant.", href="/approvals", label="Les voir")
    for c in components:
        if c.get("state") != "ok":
            add(G, f"{c['name']} : à regarder", str(c.get("detail")), href="/hub?t=piloter", label="Ouvrir la Gouvernance")
    kernel = next((c for c in components if c["name"] == "Noyau KX108"), None)
    if kernel and "exécution libérée : non" in str(kernel.get("detail")):
        add(G, "L'exécution réelle est en HOLD", "Le noyau n'autorise aucun effet réel tant que vous ne l'avez pas signé avec votre code. Tout le travail se fait donc en laboratoire, avec vos confirmations.", href="/hub?t=piloter", label="Voir l'état du noyau")
    for c in caps:
        if (c.get("failed") or 0) > 0:
            add(G, f"{c['id']} : {c['failed']} test(s) en échec", "Une capacité qui échoue ne doit pas servir de base.", prompt=f"Rejoue les tests de {c['id']}", label="Rejouer ses tests")

    review = [i for i in items if i["status"] == "REVIEW"]
    if review:
        add(O, f"{len(review)} chantier(s) à contrôler", "Un chantier « à contrôler » attend votre lecture avant d'être terminé : " + review[0]["title"], prompt=f"Que dois-je faire sur le chantier {review[0]['title']} ?", label="Voir quoi faire")
    unlinked = [i for i in items if not i.get("capabilities")]
    if unlinked:
        add(O, f"{len(unlinked)} chantier(s) sans capacité reliée", "Sans capacité reconnue, Obsidia ne peut rien leur préparer (ex. " + unlinked[0]["title"] + ").", prompt="Où en sont mes chantiers ?", label="Voir mes chantiers")
    blockers: Counter[str] = Counter()
    first_site: dict[str, str] = {}
    names: dict[str, str] = {}
    for i in items:
        for c in i.get("capabilities", []):
            if c.get("status") not in DONE:
                blockers[c["id"]] += 1
                first_site.setdefault(c["id"], i["title"])
                names[c["id"]] = c["name"]
    for cap_id, n in blockers.most_common(2):
        if n >= 2:
            add(O, f"Reprendre {cap_id} débloquerait {n} chantiers", names[cap_id][:120], prompt=f"Que dois-je faire sur le chantier {first_site[cap_id]} ?", label="Voir quoi faire")
    aside = sum(int(c.get("aside") or 0) for c in caps)
    if aside:
        add(O, f"{aside} test(s) d'origine sont mis à part", "Chacun est expliqué dans la fiche de sa capacité ; ce sont des écarts à résoudre pour fiabiliser la pile.", href="/hub?t=piloter", label="Voir les capacités")

    if ws and ws.get("has_changes"):
        add(C, "Des changements ne sont pas gardés dans l'espace de travail", "Gardez-les ou annulez-les pour repartir d'un état propre.", href="/hub?t=construire", label="Ouvrir Obsidure")
    add(C, "Construire quelque chose avec Obsidure", "Décrivez une classe, un champ ou une fonction : vous voyez le code, vous appliquez, vous gardez ou vous annulez.", prompt="Crée une classe Client avec nom, age:int dans src/client.py", label="Essayer")
    out.sort(key=lambda r: ORDER[r["level"]])
    return out[:10]
