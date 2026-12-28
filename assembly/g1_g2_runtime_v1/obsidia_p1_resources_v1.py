"""RESOURCES en laboratoire (P1-METADATA-05) — ACQUISITION NOUVELLE, prolonge la planification de capacité de METADATA-04 ; absente du patrimoine historique.

NON SOUVERAIN. Observer, estimer, placer dans le temps, comparer des allocations, détecter des conflits, réviser. Rien n'est réservé, alloué ni autorisé :
toute allocation passe par une demande BUILD11, qui reste en HOLD sans mandat natif. Aucune pondération entre critères n'est choisie ici.
"""
from __future__ import annotations

import datetime as dt
from statistics import median

import obsidia_p1_capacity_planning_v1 as K
import obsidia_p1_native_organs_v1 as N

ORIGINE = "ACQUISITION_NOUVELLE_METADATA_05"
ADOPTION = {"etat": "ADOPTEE_DANS_P1", "decision": "Fondateur, consigne P1-FUNCTIONAL-02, 28/12/2026", "autorite_d_allocation": "NONE", "portee": "propositions de planification ; aucune allocation réelle"}
_FIN = 24 * 366 * 5.0                                                        # horizon : cinq ans, en heures
AUTORITE = {"allocation_effectuee": False, "reservation_creee": False, "autorisee": False, "decision_authority": "KX108_ONLY"}


def _h(at: str, t: str) -> float:
    lire = lambda x: dt.datetime.fromisoformat(x.replace("Z", "+00:00"))  # noqa: E731
    return (lire(t) - lire(at)).total_seconds() / 3600


# ───────────── observer : capacité dans le TEMPS ─────────────
def fenetres(org: dict, at: str) -> tuple[dict, list[str]]:
    """{ressource: [(début_h, fin_h, valeur, unité)]} à partir des observations natives. Sans valeur, sans unité ou sans preuve : INCONNUE. Deux observations qui se chevauchent : CONFLIT, jamais arbitré."""
    out, refus = {}, []
    for o in org["mission_extension"]["resource_observations"]:
        r, v = o["resource_ref"], o.get("capacity_value")
        a, b = max(0.0, _h(at, o["valid_from_utc"])) if o.get("valid_from_utc") else 0.0, min(_FIN, _h(at, o["valid_to_utc"])) if o.get("valid_to_utc") else _FIN
        if b <= a:
            continue
        if "UNAVAILABLE" in str(o.get("status")):
            v = 0
        elif isinstance(v, bool) or not isinstance(v, (int, float)) or v <= 0 or not o.get("capacity_unit") or not o.get("evidence_refs"):
            refus.append("CAPACITE_INCONNUE:" + r)
            continue
        out.setdefault(r, []).append((a, b, v, o.get("capacity_unit")))
    for r, f in out.items():
        f.sort()
        if any(y[0] < x[1] for x, y in zip(f, f[1:])):
            refus.append("OBSERVATIONS_CONTRADICTOIRES:" + r)
        if len({x[3] for x in f if x[2]}) > 1:
            refus.append("UNITES_MELANGEES:" + r)
    return out, sorted(set(refus))


def _capacite(f: list, i: float) -> float:
    return next((v for a, b, v, _ in f if a <= i < b), 0)                      # hors de toute observation : rien n'est supposé disponible


# ───────────── estimer ─────────────
def estimer(mesures: list[dict], *, minimum: int = 3) -> dict:
    """Durées observées {duree_h, evidence_ref} → estimation bornée. Moins de `minimum` mesures prouvées : c'est une supposition, et cela reste écrit."""
    ok = [m for m in mesures if m.get("evidence_ref") and isinstance(m.get("duree_h"), (int, float)) and m["duree_h"] > 0]
    if not ok:
        return {"etat": "INCONNUE", "mesures": 0, "ecartees": len(mesures)}
    d = sorted(m["duree_h"] for m in ok)
    return {"etat": "ESTIMEE", "origine": "MESUREE" if len(d) >= minimum else "SUPPOSEE", "duree_h": median(d), "basse": d[0], "haute": d[-1], "mesures": len(d), "ecartees": len(mesures) - len(d), "preuves": sorted(m["evidence_ref"] for m in ok),
            "limite": "étendue observée, pas un intervalle de confiance"}


# ───────────── placer ─────────────
def placer(org: dict, besoins: dict, at: str, *, fixes: dict | None = None, depuis: float = 0.0, exclure: tuple = ()) -> dict:
    """Placement au plus tôt sous capacité variable. `fixes` : tâches déjà commencées {tâche: (début, fin)}, jamais déplacées. Déterministe."""
    m, refus = org["mission_extension"], []
    cap, r0 = fenetres(org, at)
    taches = {t["task_ref"]: t for t in m["tasks"] if t["task_ref"] not in exclure}
    avant = {t: sorted({d["to_task_ref"] for d in m["dependencies"] if d["from_task_ref"] == t and d["to_task_ref"] in taches}) for t in taches}
    fixes = fixes or {}
    for t, x in taches.items():
        b = besoins.get(t) or {}
        if not b.get("duree_h") or b["duree_h"] <= 0 or b.get("origine") not in ("MESUREE", "SUPPOSEE"):
            refus.append("BESOIN_NON_ESTIME:" + t)
            continue
        for r in x["resource_refs"]:
            q, f = b.get("ressources", {}).get(r), cap.get(r, [])
            unites = {y[3] for y in f if y[2]}
            if not f or "CAPACITE_INCONNUE:" + r in r0:
                refus.append("CAPACITE_INCONNUE:" + r)
            elif not q or q.get("quantite", 0) <= 0:
                refus.append(f"BESOIN_NON_ESTIME:{t}→{r}")
            elif unites and unites != {q.get("unite")}:
                refus.append(f"UNITE_INCOMPATIBLE:{t}→{r}")
            elif t not in fixes and q["quantite"] > max(y[2] for y in f):
                refus.append(f"BESOIN_SUPERIEUR_A_LA_CAPACITE:{t}→{r}:{q['quantite']}>{max(y[2] for y in f)}")
    refus += [x for r in {r for t in taches.values() for r in t["resource_refs"]} for x in r0 if x.endswith(":" + r)]
    place: dict[str, tuple] = {}
    if not refus:
        apres, reste = {t: [x for x in taches if t in avant[x]] for t in taches}, {}

        def long(t, vus=()):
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
        dem = {t: {r: besoins[t]["ressources"][r]["quantite"] for r in taches[t]["resource_refs"]} for t in taches}
        place = {t: tuple(fixes[t]) for t in taches if t in fixes}
        ordre = [t for t in ordre if t not in place]

        def libre(r, i):
            return _capacite(cap[r], i) - sum(dem[t][r] for t, (a, b) in place.items() if r in dem[t] and a <= i < b)
        while ordre and not refus:
            t = next(x for x in ordre if all(y in place for y in avant[x]))
            ordre.remove(t)
            d, pret = besoins[t]["duree_h"], max([depuis, *(place[y][1] for y in avant[t])])
            jalons = sorted({x for r in dem[t] for x in [*(b for a, b, *_ in cap[r]), *(a for a, *_ in cap[r]), *(b for s, (a, b) in place.items() if r in dem[s]), *(a for s, (a, b) in place.items() if r in dem[s])]})
            debut = next((s for s in [pret, *(j for j in jalons if j > pret)] if s + d <= _FIN and all(libre(r, i) >= dem[t][r] - 1e-9 for r in dem[t] for i in [s, *(j for j in jalons if s < j < s + d)])), None)
            if debut is None:
                refus.append("AUCUNE_FENETRE:" + t)
            else:
                place[t] = (debut, debut + d)
    lims = {x["mission_ref"]: x.get("deadline_utc") for x in m["missions"]}
    for t, (_, b) in sorted(place.items()):
        if lims.get(taches[t]["mission_ref"]) and b > _h(at, lims[taches[t]["mission_ref"]]):
            refus.append("ECHEANCE_DEPASSEE:" + t)
    corps = {"schema": "P1_RESOURCE_PLAN_CANDIDATE_V1", "origine": ORIGINE, "etat": "PROPOSE" if place and not refus else "REFUSE", "a": at, "plan": {t: list(x) for t, x in sorted(place.items())}, "duree_totale_h": max((b for _, b in place.values()), default=0), "refus": sorted(set(refus)),
             "suppositions": sorted(t for t in place if besoins[t]["origine"] == "SUPPOSEE"), "borne_inferieure_h": _borne(taches, avant, besoins, cap) if place and not fixes else None, **AUTORITE}
    return {**corps, "plan_sha256": N._sha(corps)}


def _borne(taches, avant, besoins, cap) -> float:
    """Aucun plan ne peut finir plus tôt : chemin critique, ou travail divisé par la plus forte capacité."""
    c: dict[str, float] = {}

    def fin(t):
        if t not in c:
            c[t] = besoins[t]["duree_h"] + max((fin(y) for y in avant[t]), default=0)
        return c[t]
    travail: dict[str, float] = {}
    for t, x in taches.items():
        for r in x["resource_refs"]:
            travail[r] = travail.get(r, 0) + besoins[t]["duree_h"] * besoins[t]["ressources"][r]["quantite"]
    return round(max([fin(t) for t in taches] + [w / max(v for _, _, v, _ in cap[r]) for r, w in travail.items()]), 6)


# ───────────── détecter les conflits : contrôleur INDÉPENDANT du placement ─────────────
def conflits(org: dict, besoins: dict, plans: dict[str, dict], at: str) -> list[dict]:
    """Un ou plusieurs plans partageant les mêmes ressources. Relit tout : dépendances, simultanéité, échéances. Ne corrige rien."""
    m, out = org["mission_extension"], []
    cap, r0 = fenetres(org, at)
    out += [{"type": x.split(":")[0], "ressource": x.split(":", 1)[1]} for x in r0]
    taches, usage = {t["task_ref"]: t for t in m["tasks"]}, {}
    lims = {x["mission_ref"]: x.get("deadline_utc") for x in m["missions"]}
    for n, plan in plans.items():
        for d in m["dependencies"]:
            a, b = plan.get(d["from_task_ref"]), plan.get(d["to_task_ref"])
            if a and b and a[0] < b[1] - 1e-9:
                out.append({"type": "DEPENDANCE_VIOLEE", "plan": n, "tache": d["from_task_ref"], "avant": d["to_task_ref"]})
        for t, (a, b) in plan.items():
            if t not in taches:
                out.append({"type": "TACHE_INCONNUE", "plan": n, "tache": t})
                continue
            if abs((b - a) - besoins[t]["duree_h"]) > 1e-9:
                out.append({"type": "DUREE_MODIFIEE", "plan": n, "tache": t})
            lim = lims.get(taches[t]["mission_ref"])
            if lim and b > _h(at, lim):
                out.append({"type": "ECHEANCE_DEPASSEE", "plan": n, "tache": t})
            for r in taches[t]["resource_refs"]:
                usage.setdefault(r, []).append((a, b, besoins[t]["ressources"][r]["quantite"], f"{n}:{t}"))
    for r, us in usage.items():
        bornes = sorted({x for a, b, *_ in us for x in (a, b)} | {x for a, b, *_ in cap.get(r, []) for x in (a, b)})
        for i, j in zip(bornes, bornes[1:]):
            actifs = [u for u in us if u[0] <= i < u[1]]
            q, c = sum(u[2] for u in actifs), _capacite(cap.get(r, []), i)
            if q > c + 1e-9:
                out.append({"type": "SURCHARGE", "ressource": r, "de_h": i, "a_h": j, "demande": q, "capacite": c, "taches": sorted(u[3] for u in actifs)})
    return out


# ───────────── comparer des allocations candidates ─────────────
def appliquer_hypotheses(org: dict, besoins: dict, h: dict) -> tuple[dict, dict]:
    """Hypothèse → organisation et besoins SUPPOSÉS. Une capacité ajoutée est une supposition nommée, sans preuve de disponibilité."""
    import copy
    o, b = copy.deepcopy(org), copy.deepcopy(besoins)
    for x in o["mission_extension"]["resource_observations"]:
        if x["resource_ref"] in h.get("capacites", {}):
            x["capacity_value"] = h["capacites"][x["resource_ref"]]
    for t, d in h.get("durees", {}).items():
        b[t].update(duree_h=d, origine="SUPPOSEE")
    return o, b


def comparer(org: dict, besoins: dict, at: str, candidats: dict[str, dict]) -> dict:
    """`candidats` : {nom: {capacites: {ressource: valeur}, durees: {tâche: h}}}. Durée, capacité supposée en plus, inactivité. Comparaison native BUILD08, sans classement."""
    import obsidia_product_structural_optimization_v1 as O
    reel, lignes, cs = {o["resource_ref"]: o.get("capacity_value") or 0 for o in org["mission_extension"]["resource_observations"]}, {}, []
    for n, h in candidats.items():
        o, b = appliquer_hypotheses(org, besoins, h)
        p = placer(o, b, at)
        cs_ = conflits(o, b, {n: p["plan"]}, at) if p["plan"] else [{"type": "AUCUN_PLAN"}]
        fin, capa = p["duree_totale_h"], fenetres(o, at)[0]
        travail = {r: sum(b[t["task_ref"]]["duree_h"] * b[t["task_ref"]]["ressources"][r]["quantite"] for t in o["mission_extension"]["tasks"] if r in t["resource_refs"]) for r in capa} if p["plan"] else {}
        m = {"duree_totale_h": fin, "capacite_supposee_en_plus": sum(max(0, v - reel.get(r, 0)) for r, v in h.get("capacites", {}).items()), "inactivite_h": round(sum(max(v for _, _, v, _ in f) * fin - travail[r] for r, f in capa.items()), 6) if p["plan"] else None}
        admis = p["etat"] == "PROPOSE" and not cs_
        c = O.make_candidate(candidate_id="allocation-" + n, objective="réduire la durée sans surcharge", baseline={"metrics": {}}, transformation={"plan_sha256": p["plan_sha256"]}, resources=sorted(capa), dependencies=[], constraints=[{"id": "plan_sans_conflit", "non_negotiable": True, "satisfied": admis}],
                             preserve=sorted(besoins), expected_effects={k: v for k, v in m.items() if v is not None}, adverse_effects=[], validation_method="placement déterministe relu par un contrôleur indépendant", rollback={"plan": "aucun effet à annuler"}, provenance={"sources": ["p1:organisation"]})
        cs.append(c)
        lignes[n] = {"mesures": m, "refus": p["refus"], "conflits": cs_, "hypotheses": h, "plan": p["plan"], "candidat_sha256": c["candidate_sha256"]}
    tri = {c["candidate_id"][11:]: c["admissible_for_review"] for c in O.compare_candidates(cs, criteria=[{"id": k} for k in ("duree_totale_h", "capacite_supposee_en_plus", "inactivite_h")])["candidates"]}
    admis = [n for n in candidats if tri[n]]
    sous = lambda a, b: all(lignes[a]["mesures"][k] <= lignes[b]["mesures"][k] for k in lignes[a]["mesures"]) and lignes[a]["mesures"] != lignes[b]["mesures"]  # noqa: E731
    return {"schema": "P1_RESOURCE_COMPARISON_V1", "origine": ORIGINE, "candidats": lignes, "admissibles": admis, "non_dominees": [n for n in admis if not any(sous(a, n) for a in admis)], "classement": None, "classement_motif": "le choix entre durée, moyens et inactivité appartient au relecteur", **AUTORITE}


# ───────────── réviser ─────────────
def reviser(org_avant: dict, plan: dict, org_apres: dict, besoins: dict, at: str, maintenant_h: float) -> dict:
    """Les ressources ont changé à `maintenant_h`. Fini : conservé. En cours : conservé s'il tient, sinon signalé. Le reste est replacé. L'ancien plan n'est jamais réécrit."""
    p = {t: tuple(x) for t, x in plan["plan"].items()}
    if plan.get("plan_sha256") != N._sha({k: v for k, v in plan.items() if k != "plan_sha256"}):
        return {"etat": "REFUSE", "refus": ["PLAN_D_ORIGINE_ALTERE"], **AUTORITE}
    casse = conflits(org_apres, besoins, {"origine": {t: list(x) for t, x in p.items()}}, at)
    if not casse:
        return {"schema": "P1_RESOURCE_REVISION_V1", "etat": "INCHANGE", "plan": plan["plan"], "deplacees": [], "conflits_avant": [], "refus": [], "plan_d_origine_sha256": plan["plan_sha256"], **AUTORITE}
    engagees = {t: x for t, x in p.items() if x[0] < maintenant_h}
    en_cours = {t for t, x in engagees.items() if x[1] > maintenant_h}
    seules = conflits(org_apres, besoins, {"engagees": {t: list(x) for t, x in engagees.items()}}, at)      # une tâche en cours n'est atteinte que si les tâches engagées, SEULES, dépassent la capacité
    touchees = {u.split(":", 1)[1] for c in seules if c["type"] == "SURCHARGE" and c["a_h"] > maintenant_h for u in c["taches"]} & en_cours
    if touchees:
        return {"schema": "P1_RESOURCE_REVISION_V1", "etat": "DECISION_HUMAINE_REQUISE", "refus": ["TACHE_EN_COURS_SANS_RESSOURCE:" + t for t in sorted(touchees)], "conflits_avant": casse, "plan_d_origine_sha256": plan["plan_sha256"], **AUTORITE}
    n = placer(org_apres, besoins, at, fixes=engagees, depuis=maintenant_h)
    reste = [c for c in conflits(org_apres, besoins, {"revise": n["plan"]}, at) if not (c["type"] == "SURCHARGE" and c["a_h"] <= maintenant_h)] if n["plan"] else []
    return {"schema": "P1_RESOURCE_REVISION_V1", "etat": "REVISION_PROPOSEE" if n["etat"] == "PROPOSE" and not reste else "REFUSE", "plan": n["plan"], "conservees": sorted(engagees), "deplacees": sorted(t for t in n["plan"] if tuple(n["plan"][t]) != p.get(t)), "conflits_avant": casse, "conflits_apres": reste, "refus": n["refus"],
            "duree_h": [plan["duree_totale_h"], n["duree_totale_h"]], "plan_d_origine_sha256": plan["plan_sha256"], "plan_revise_sha256": n["plan_sha256"], **AUTORITE}


# ───────────── étude de laboratoire ─────────────
def etude() -> dict:
    """Organisation FICTIVE de la campagne, période T3."""
    import copy

    import obsidia_p1_organization_campaign_v1 as C
    org, at, b = C.organisations()["T3"], C.T["T3"], copy.deepcopy(C.BESOINS)
    p = placer(org, b, at)
    ancien = K.planifier(org, b, at)
    obs = lambda o, r: next(x for x in o["mission_extension"]["resource_observations"] if x["resource_ref"] == r)  # noqa: E731
    pause = copy.deepcopy(org)                                                # le poste de travail passe de 2 à 1 pendant une fenêtre, puis revient
    x, t = obs(pause, "tool:desk"), lambda h: (dt.datetime.fromisoformat(at.replace("Z", "+00:00")) + dt.timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M:%SZ")
    pause["mission_extension"]["resource_observations"] += [{**x, "observation_ref": "observation:desk-2", "capacity_value": 1, "valid_from_utc": t(3), "valid_to_utc": t(12)}, {**x, "observation_ref": "observation:desk-3", "valid_from_utc": t(12)}]
    x["valid_to_utc"] = t(3)
    arret = copy.deepcopy(pause)
    obs(arret, "software:triage")["status"] = "UNAVAILABLE_DECLARED"
    comparaison = comparer(org, b, at, {"actuelle": {}, "poste-en-plus": {"capacites": {"tool:desk": 3}}, "poste-en-moins": {"capacites": {"tool:desk": 1}}, "licence-en-plus": {"capacites": {"software:triage": 2}}, "les-deux": {"capacites": {"tool:desk": 3, "software:triage": 2}}, "reparation-plus-courte": {"durees": {"task:reparer": 3}}})
    double = conflits(org, b, {"service-a": p["plan"], "service-b": p["plan"]}, at)
    revisions = {"fenetre-reduite": reviser(org, p, pause, b, at, 2.0), "rien-ne-change": reviser(org, p, org, b, at, 2.0), "ressource-perdue": reviser(org, p, arret, b, at, 2.0), "plan-altere": reviser(org, {**p, "duree_totale_h": 1}, pause, b, at, 2.0)}
    mesures = [{"duree_h": d, "evidence_ref": f"evidence:mesure-{i}"} for i, d in enumerate((5, 4, 7))]
    controles = {"meme_plan_que_metadata_04": {k: [v["debut_h"], v["fin_h"]] for k, v in ancien["plan"].items()} == p["plan"], "plan_relu_sans_conflit": conflits(org, b, {"x": p["plan"]}, at) == [], "pas_mieux_que_la_borne": p["duree_totale_h"] >= p["borne_inferieure_h"] > 0,
                 "deux_plans_identiques_se_heurtent": any(c["type"] == "SURCHARGE" for c in double), "fenetre_reduite_revisee": revisions["fenetre-reduite"]["etat"] == "REVISION_PROPOSEE" and bool(revisions["fenetre-reduite"]["deplacees"]), "sans_changement_rien_ne_bouge": revisions["rien-ne-change"]["etat"] == "INCHANGE",
                 "perte_en_cours_rendue_a_l_humain": revisions["ressource-perdue"]["etat"] == "DECISION_HUMAINE_REQUISE", "plan_altere_refuse": revisions["plan-altere"]["etat"] == "REFUSE", "estimation_mesuree": estimer(mesures)["origine"] == "MESUREE", "estimation_faible_reste_supposee": estimer(mesures[:2])["origine"] == "SUPPOSEE",
                 "sans_preuve_ecartee": estimer([{"duree_h": 3}])["etat"] == "INCONNUE", "comparaison_sans_classement": comparaison["classement"] is None and len(comparaison["admissibles"]) >= 2, "aucune_allocation": not any(v for z in (p, comparaison, *revisions.values()) for v in (z["allocation_effectuee"], z["reservation_creee"], z["autorisee"]))}
    return {"schema": "P1_METADATA_05_RESOURCES_V1", "origine": ORIGINE, "patrimoine_historique": "aucun mécanisme retrouvé dans les trois Codex ni dans l'historique (recherche METADATA-03)", "donnees": "FICTIVES", "plan": p, "comparaison": comparaison, "conflits_de_deux_plans": double, "revisions": revisions, "estimation": estimer(mesures),
            "controles": controles, "conforme": all(controles.values()), "limites": ["placement glouton : bon, pas optimal ; l'écart à la borne inférieure est affiché", "capacités déclarées, pas relevées sur une machine", "aucune préemption : une tâche en cours ne se coupe pas"], **AUTORITE}
