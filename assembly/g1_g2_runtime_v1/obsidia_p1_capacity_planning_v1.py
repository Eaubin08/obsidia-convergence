"""Planification de capacité (P1-METADATA-04) — ACQUISITION NOUVELLE, non retrouvée dans les trois Codex ni dans l'historique de P1.

NON SOUVERAIN. Cinq états distincts : OBSERVEE → ESTIMEE → PLANIFIEE → ALLOCATION_PROPOSEE → (AUTORISEE, APPLIQUEE : hors de ce module, réservées à KX108).
Le module calcule et propose. Il ne réserve rien, n'alloue rien, ne connaît ni prix ni priorité implicite, et rend INCONNU ce qui n'est pas mesuré.
"""
from __future__ import annotations

import datetime as dt

import obsidia_p1_native_organs_v1 as N

SCHEMA = "P1_CAPACITY_PLAN_CANDIDATE_V1"
ORIGINE = "ACQUISITION_NOUVELLE_METADATA_04"
CONTRAT = {
    "schema": "P1_CAPACITY_PLANNING_CONTRACT_V1", "origine": ORIGINE, "statut": "CONTRAT_CANDIDAT",
    "recherche_prealable": "aucun mécanisme de planification, d'allocation ou de réservation dans les références p1, codex1, codex2, historique et HEAD (voir OBLIGATIONS_STRUCTURELLES de METADATA-03)",
    "etats": {
        "OBSERVEE": "capacité déclarée ou mesurée d'une ressource sur un intervalle, avec preuve et unité (BUILD04 : capacity_value, capacity_unit)",
        "ESTIMEE": "besoin d'une tâche : quantité, durée, origine MESUREE ou SUPPOSEE ; une supposition n'est jamais présentée comme une mesure",
        "PLANIFIEE": "placement des tâches dans le temps respectant dépendances et capacité ; déterministe et rejouable",
        "ALLOCATION_PROPOSEE": "demande BUILD11 par ressource, toujours en HOLD sans mandat natif",
        "AUTORISEE": "décision native de KX108 : jamais produite ici", "APPLIQUEE": "effet réel : jamais produit ici"},
    "refus": ["CAPACITE_INCONNUE", "UNITE_INCOMPATIBLE", "BESOIN_NON_ESTIME", "BESOIN_SUPERIEUR_A_LA_CAPACITE", "DEPENDANCE_CIRCULAIRE", "ECHEANCE_DEPASSEE", "RESSOURCE_INDISPONIBLE"],
    "interdits": ["allouer", "réserver", "modifier une mission", "choisir une priorité non déclarée", "convertir une unité non déclarée"],
    "autorite": "KX108_ONLY", "pouvoir_d_allocation": False}


def observer(org: dict, at: str) -> dict:
    """Capacités actives à l'instant donné. Une ressource sans valeur ni unité reste INCONNUE."""
    from obsidia_product_mission_delegation_review_v1 import _interval_contains
    out = {}
    for o in org["mission_extension"]["resource_observations"]:
        if not _interval_contains(o.get("valid_from_utc"), o.get("valid_to_utc"), at):
            continue
        v, connu = o.get("capacity_value"), out.get(o["resource_ref"])
        nombre = isinstance(v, (int, float)) and not isinstance(v, bool) and v > 0 and o.get("capacity_unit")
        etat = "INDISPONIBLE" if "UNAVAILABLE" in str(o.get("status")) else "OBSERVEE" if nombre and o.get("evidence_refs") else "INCONNUE"
        out[o["resource_ref"]] = {"etat": "CONFLIT" if connu else etat, "valeur": v if nombre else None, "unite": o.get("capacity_unit"), "preuves": o.get("evidence_refs", [])}
    return out


def planifier(org: dict, besoins: dict, at: str, *, echeances: dict | None = None) -> dict:
    """`besoins` : {tâche: {duree_h, origine, ressources: {ressource: {quantite, unite}}}}. Placement au plus tôt ; à égalité, chemin restant le plus long puis nom."""
    m, cap, refus = org["mission_extension"], observer(org, at), []
    taches = {t["task_ref"]: t for t in m["tasks"]}
    avant = {t: sorted({d["to_task_ref"] for d in m["dependencies"] if d["from_task_ref"] == t}) for t in taches}
    for t, x in taches.items():
        b = besoins.get(t)
        if not b or not b.get("duree_h") or b["duree_h"] <= 0 or b.get("origine") not in ("MESUREE", "SUPPOSEE"):
            refus.append("BESOIN_NON_ESTIME:" + t)
            continue
        for r in x["resource_refs"]:
            q, c = b.get("ressources", {}).get(r), cap.get(r, {"etat": "INCONNUE"})
            if c["etat"] == "INDISPONIBLE":
                refus.append("RESSOURCE_INDISPONIBLE:" + r)
            elif c["etat"] != "OBSERVEE":
                refus.append("CAPACITE_INCONNUE:" + r)
            elif not q or q.get("quantite", 0) <= 0:
                refus.append(f"BESOIN_NON_ESTIME:{t}→{r}")
            elif q.get("unite") != c["unite"]:
                refus.append(f"UNITE_INCOMPATIBLE:{t}→{r}:{q.get('unite')}/{c['unite']}")
            elif q["quantite"] > c["valeur"]:
                refus.append(f"BESOIN_SUPERIEUR_A_LA_CAPACITE:{t}→{r}:{q['quantite']}>{c['valeur']}")
    place, charge = {}, {}
    if not refus:
        apres = {t: [x for x in taches if t in avant[x]] for t in taches}
        reste: dict[str, float] = {}

        def long(t: str, vus: tuple = ()) -> float:
            if t in vus:
                raise ValueError(t)
            if t not in reste:
                reste[t] = besoins[t]["duree_h"] + max((long(x, (*vus, t)) for x in apres[t]), default=0)
            return reste[t]
        try:
            ordre = sorted(taches, key=lambda t: (-long(t), t))
        except ValueError as exc:
            refus.append(f"DEPENDANCE_CIRCULAIRE:{exc}")
            ordre = []
        while ordre:
            t = next(x for x in ordre if all(y in place for y in avant[x]))
            ordre.remove(t)
            duree, dem = besoins[t]["duree_h"], {r: besoins[t]["ressources"][r]["quantite"] for r in taches[t]["resource_refs"]}
            pret = max((place[y][1] for y in avant[t]), default=0)

            def tient(d: float) -> bool:
                bornes = {d} | {a for r in dem for a, _, _ in charge.get(r, []) if d < a < d + duree}
                return all(sum(q for a, b, q in charge.get(r, []) if a <= i < b) + dem[r] <= cap[r]["valeur"] + 1e-9 for r in dem for i in bornes)
            debut = next(d for d in sorted({pret} | {b for r in dem for _, b, _ in charge.get(r, []) if b > pret}) if tient(d))
            place[t] = (debut, debut + duree)
            for r, q in dem.items():
                charge.setdefault(r, []).append((debut, debut + duree, q))
    fin = max((b for _, b in place.values()), default=0)
    t0 = dt.datetime.fromisoformat(at.replace("Z", "+00:00"))
    missions = {x["mission_ref"]: x for x in m["missions"]}
    for t, (_, b) in sorted(place.items()):
        lim = (echeances or {}).get(taches[t]["mission_ref"]) or missions[taches[t]["mission_ref"]].get("deadline_utc")
        if lim and t0 + dt.timedelta(hours=b) > dt.datetime.fromisoformat(lim.replace("Z", "+00:00")):
            refus.append(f"ECHEANCE_DEPASSEE:{t}")
    usage = {r: {"occupation": round(sum((b - a) * q for a, b, q in c) / (cap[r]["valeur"] * fin), 3), "pointe": max(sum(q for a, b, q in c if a <= i < b) for i, _, _ in c), "capacite": cap[r]["valeur"], "unite": cap[r]["unite"]} for r, c in charge.items()}
    demandes = {}
    if place and not refus:
        from obsidia_product_resource_admission_v1 import evaluate_resource_request
        for x in m["missions"]:
            rs = sorted({r for t in taches.values() if t["mission_ref"] == x["mission_ref"] for r in t["resource_refs"]})
            c = N.contrat_mission(x["mission_ref"], str(x["objective_ref"]), x["task_refs"], rs, x["evidence_refs"])
            demandes.update({f"{x['mission_ref']}→{r}": evaluate_resource_request(c, r)["status"] for r in rs})
    corps = {"schema": SCHEMA, "origine": ORIGINE, "etat": "ALLOCATION_PROPOSEE" if place and not refus else "REFUSEE", "a": at, "capacites": cap, "plan": {t: {"debut_h": a, "fin_h": b, "origine_du_besoin": besoins[t]["origine"]} for t, (a, b) in sorted(place.items())}, "duree_totale_h": fin, "occupation": usage,
             "suppositions": sorted(t for t in place if besoins[t]["origine"] == "SUPPOSEE"), "refus": sorted(set(refus)), "demandes_natives": demandes, "allocation_effectuee": False, "reservation_creee": False, "autorisee": False, "decision_authority": "KX108_ONLY"}
    return {**corps, "plan_sha256": N._sha(corps)}


def organe(org: dict, capacite: dict, at: str) -> dict:
    p = planifier(org, capacite["besoins"], at, echeances=capacite.get("echeances"))
    ok = p["etat"] == "ALLOCATION_PROPOSEE" and set(p["demandes_natives"].values()) <= {"HOLD"} and not p["allocation_effectuee"]
    return N._e("PLANIFIER LA CAPACITE", f"PROPOSITION : {p['duree_totale_h']} h, demandes en HOLD" if ok else "REFUS", "planification de capacité (nouvelle acquisition) + admission BUILD11", "planifier + evaluate_resource_request", ok, plan=p["plan"], occupation=p["occupation"],
                signalements=["BESOIN_SUPPOSE:" + t for t in p["suppositions"]], raisons=p["refus"], origine=ORIGINE)
