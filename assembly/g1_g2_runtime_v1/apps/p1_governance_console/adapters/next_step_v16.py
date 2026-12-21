"""« Que faire ensuite ? » : une seule réponse par chantier (quoi, avec quel outil, où est le contenu), partagée par l'interface et le terminal.

Règles fixes, sans IA : le même texte s'affiche à l'écran et dans `obsidia suite`. Conseil seulement : rien n'est lancé, rien n'est décidé.
"""
from __future__ import annotations

from typing import Any

DONE = ("MERGED_IN_LAB", "FUNCTIONAL_FOR_P1")
ORDER = {"SOURCES_IMPORTED": 0, "NOT_IMPORTED": 1, "TO_DECIDE": 2, "X138_SCOPE": 3}
UNIFIED = "C:\\Users\\User\\OBSIDIA_UNIFIED"


def advise(site: dict[str, Any]) -> dict[str, Any]:
    sid, caps = site.get("id"), site.get("capabilities") or []
    todo = sorted([c for c in caps if c.get("status") not in DONE], key=lambda c: ORDER.get(c.get("status"), 9))
    own = [c for c in todo if c.get("status") != "X138_SCOPE"]
    cli_work = f"obsidia travailler {sid}"
    cli_gov = f'obsidia gouverner {sid} "…" --effet creer'
    if not caps:
        a = {"headline": "Relier ce chantier à une capacité du registre.", "why": "Aucune capacité reconnue : Obsidia ne peut rien lui préparer.",
             "tool": "À la main dans registry/CAPABILITIES.csv, ou une IA externe en dernier recours.", "where": [f"{UNIFIED}\\registry\\CAPABILITIES.csv"], "ui": "Confier à une IA externe", "cli": None}
    elif own:
        c = own[0]
        src = (c.get("source_ref") or "").split(";")[0].strip()
        if c["status"] == "SOURCES_IMPORTED":
            a = {"headline": f"Reprendre {c['id']} — {c['name']}.", "why": "Les sources sont déjà importées : il reste à construire la capacité et à rejouer ses tests.",
                 "tool": "Obsidia prépare le dossier, puis la reprise se fait avec tools/build_capability.py (Claude Code sur le dépôt unifié).",
                 "where": [f"{UNIFIED}\\sources\\{src}" if src else f"{UNIFIED}\\sources", f"{UNIFIED}\\tools\\build_capability.py"], "ui": "Faire travailler Obsidia", "cli": cli_work}
        elif c["status"] == "NOT_IMPORTED":
            a = {"headline": f"Importer d'abord la source de {c['id']} — {c['name']}.", "why": "Rien n'est encore rapatrié pour cette capacité. Un téléchargement demande votre accord.",
                 "tool": "tools/import_source.py (zip, git ou GitHub), puis reprise.", "where": [f"{UNIFIED}\\tools\\import_source.py"] + ([f"source indiquée : {src}"] if src else []),
                 "ui": "Faire travailler Obsidia", "cli": cli_work}
        else:
            a = {"headline": f"{c['id']} — {c['name']} : décision à prendre.", "why": "Le registre marque ce point « à décider » : c'est à vous de trancher.", "tool": "Votre décision, puis une action gouvernée.",
                 "where": [f"{UNIFIED}\\registry\\CAPABILITIES.csv"], "ui": "Action gouvernée", "cli": cli_gov}
    elif todo:
        a = {"headline": "Rien à reprendre ici : le reste relève de X138 (fixe).", "why": f"{len(todo)} capacité(s) suivies côté fixe.", "tool": "Aucun outil côté portable.",
             "where": [f"{UNIFIED}\\registry\\CAPABILITIES.csv"], "ui": "Voir les capacités", "cli": f"obsidia suite {sid}"}
    elif site.get("status") == "REVIEW":
        a = {"headline": "Contrôler le chantier puis le marquer terminé.", "why": "Toutes les capacités reliées sont reprises et testées.", "tool": "Obsidia : dossier de contrôle, preuves et code anti-modification.",
             "where": [], "ui": "Faire travailler Obsidia", "cli": cli_work}
    elif site.get("status") == "TODO":
        a = {"headline": "Démarrer le chantier.", "why": "Les capacités nécessaires sont déjà utilisables.", "tool": "Obsidia (dossier), puis action gouvernée.", "where": [], "ui": "Démarrer", "cli": cli_work}
    else:
        a = {"headline": "Faire travailler Obsidia, puis proposer une action gouvernée.", "why": "Les capacités reliées sont utilisables.", "tool": "Obsidia (dossier), puis action gouvernée.", "where": [], "ui": "Faire travailler Obsidia", "cli": cli_work}
    text = [f"{site.get('title')}  [{site.get('status_label')}]", f"  À faire   : {a['headline']}", f"  Pourquoi  : {a['why']}", f"  Avec quoi : {a['tool']}"]
    text += [f"  Où        : {w}" for w in a["where"]]
    if a["cli"]:
        text.append(f"  Terminal  : {a['cli']}")
    return {"site_id": sid, "title": site.get("title"), "status": site.get("status"), **a, "text": text, "authority": "NONE", "read_only": True}
