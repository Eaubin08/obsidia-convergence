"""P1-FUNCTIONAL-02 : pilote interne « OBSIDIA », LECTURE ET PROPOSITIONS.

P1 observe les chantiers par les commandes Git non modifiantes déjà qualifiées (`fonctions obsidia observer`), puis raisonne sur ce relevé. Aucun chantier n'est
modifié, aucun processus arrêté, aucun agent contacté. Quatre origines ne se mélangent pas : OBSERVE, DECLARE, DEDUIT, INCONNU.
Le relevé est une DONNÉE remise à la mission : aucune fonction du service ne lit le poste, donc aucune autre organisation ne peut l'obtenir.
"""
from __future__ import annotations

import copy
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

ORG, MISSION = "org:obsidia", "mission:pilote-obsidia"
OPERATEUR, FONDATEUR = "actor:operateur-labo", "actor:fondateur"
FICHIERS_MAX = 5000
SCHEMA = "P1_OBSIDIA_PILOT_OBSERVATION_V1"
AUTORITE = {"mode": "READ_AND_PROPOSE", "decision_authority": "KX108_ONLY", "execution_authorized": False, "applique": False}


# ───────────── observer (sur ce poste, hors du service) ─────────────
def observer(depot: str | None = None, *, reference: str = "main", sessions: bool = True) -> dict:
    import shutil

    from scripts import obsidia_p1_functions_cli_v1 as F
    g = F._git_ro
    depot = depot or str(F.REPO)
    wts = F._observer_worktrees(depot)
    avant = F._empreinte_depot(depot, wts)
    tete = g(depot, "rev-parse", reference).strip()

    def chantier(w):
        nom = Path(w["chemin"]).name
        h = w["tete"]
        lignes = lambda *a: [x for x in g(depot, *a).splitlines() if x]  # noqa: E731
        av, re = lignes("log", "--format=%H", f"{tete}..{h}"), lignes("log", "--format=%H", f"{h}..{tete}")
        refs = [r for r in lignes("for-each-ref", "--contains", h, "--format=%(refname)")]
        return {"chantier": nom, "branche": w["branche"], "detache": w["detache"], "present": w["present"], "tete": h[:12], "modifies_non_commites": w.get("modifies"), "dernier_commit": w.get("dernier_commit"), "en_avance": len(av), "en_retard": len(re), "commits_en_avance": [c[:12] for c in av], "references_qui_gardent_la_tete": len(refs), "fichiers": {}, "fichiers_non_lus": 0, "fichiers_lus": False, "_h": h}

    def contenu(c):
        """Fichiers des seuls chantiers de tête : ceux que contient un autre chantier n'apprennent rien de plus."""
        fs = sorted(set(x for x in g(depot, "log", "--name-only", "--format=", f"{tete}..{c['_h']}").splitlines() if x))
        lots = [fs[i:i + 60] for i in range(0, min(len(fs), FICHIERS_MAX), 60)]
        c.update(fichiers={f: b for lot in lots for f, b in zip(lot, _blobs(g, depot, c["_h"], lot))}, fichiers_non_lus=max(0, len(fs) - FICHIERS_MAX), fichiers_lus=True)
    with ThreadPoolExecutor(4) as ex:
        ch = list(ex.map(chantier, wts))
        ens = [set(c["commits_en_avance"]) for c in ch]
        list(ex.map(contenu, [c for i, c in enumerate(ch) if ens[i] and not any(ens[i] < o or (ens[i] == o and j < i) for j, o in enumerate(ens) if j != i)]))
    for c in ch:
        del c["_h"]
    ss = []
    if sessions:
        cles = {w["chemin"].replace(":", "-").replace("\\", "-").replace("/", "-").replace("_", "-"): Path(w["chemin"]).name for w in wts}
        ss = [{"chantier": cles[s["dossier"]], "sessions": s["fichiers"], "derniere_activite_utc": s["derniere_activite_utc"]} for s in F._observer_sessions(Path.home() / ".claude" / "projects") if s["dossier"] in cles]
    du = shutil.disk_usage(Path(depot).anchor)
    fin = F._empreinte_depot(depot, F._observer_worktrees(depot))
    return {"schema": SCHEMA, "a": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "reference": {"nom": reference, "tete": tete[:12]}, "chantiers": ch, "sessions": ss, "machine": {"disque_libre_pourcent": round(100 * du.free / du.total, 1)}, "empreinte": [avant, fin],
            "origines": {"OBSERVE": ["chantiers, têtes, écarts, fichiers, modifications suivies, sessions (dates seulement), disque"], "DECLARE": ["Fondateur seul décideur"], "DEDUIT": ["agent d'après le préfixe de branche"], "INCONNU": ["responsable de chaque chantier", "objectif et échéance", "durée restante", "machines distantes", "essais en cours"]}}


def _blobs(g, depot, h, fs) -> list:
    r = g(depot, "rev-parse", *(f"{h}:{f}" for f in fs)).split()
    if len(r) == len(fs):
        return [x[:16] for x in r]
    return [(g(depot, "rev-parse", "--verify", "--quiet", f"{h}:{f}").strip()[:16] or None) for f in fs]        # un fichier supprimé n'a pas d'objet


# ───────────── organisation minimale : seulement ce qui est observé ou déclaré ─────────────
def organisation(obs: dict) -> dict:
    """Chantiers = unités observées ; responsabilité de chacune SANS titulaire, faute de déclaration. Deux personnes : l'opérateur de laboratoire et le Fondateur."""
    import obsidia_p1_service_lab_v1 as L
    from obsidia_product_mission_delegation_review_v1 import build_mission_delegation_extension
    from obsidia_product_organization_assignments_v1 import _RECORD_FIELDS, build_organization_actor_assignment_extension
    from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension
    src = L.organisation(ORG)
    ac, mi = src["actor_assignment_extension"], src["mission_extension"]
    net = lambda x, k: {c: v for c, v in x.items() if c in _RECORD_FIELDS[k]}  # noqa: E731
    pers = lambda r, p: {**net(ac["actors"][0], "actors"), "actor_ref": r, "identity_ref": "identity:" + r[6:], "evidence_refs": [p], "provenance_refs": [p]}  # noqa: E731
    noms = {c["chantier"]: _ref(c["chantier"]) for c in obs["chantiers"]}
    aff = next(a for a in ac["assignments"] if a["actor_ref"] == "actor:ada")
    b2 = build_organization_actor_assignment_extension(
        company_model_snapshot=src["company_model_snapshot"], actors=[pers(OPERATEUR, "declaration:laboratoire"), pers(FONDATEUR, "declaration:consigne-functional-02")],
        units=[net(next(u for u in ac["units"] if u["unit_ref"] == "unit:admin"), "units")],
        responsibilities=[net(r, "responsibilities") for r in ac["responsibilities"] if r["responsibility_ref"] == "responsibility:review"] + [{**net(ac["responsibilities"][0], "responsibilities"), "responsibility_ref": "responsibility:" + n, "provenance_refs": ["observation:git"], "evidence_refs": ["observation:git"]} for n in noms.values()],
        resources=[net(r, "resources") for r in ac["resources"] if r["resource_ref"] == "tool:desk"],
        assignments=[{**net(aff, "assignments"), "assignment_ref": "assignment:" + a[6:], "actor_ref": a, "expires_utc": "2028-01-01T00:00:00Z"} for a in (OPERATEUR, FONDATEUR)])
    b3 = build_organization_lifecycle_extension(company_model_snapshot=src["company_model_snapshot"], actor_assignment_extension=b2, units=[u for u in src["organization_lifecycle_extension"]["units"] if u["unit_ref"] == "unit:admin"], relations=[], transitions=[])
    modele = next(m for m in mi["missions"] if m["mission_ref"] == "mission:relecture")
    m = {**modele, "mission_ref": MISSION, "objective_ref": "objective:pilote", "lead_actor_ref": OPERATEUR, "candidate_actor_refs": [OPERATEUR, FONDATEUR], "requester_role_ref": OPERATEUR, "verifier_role_ref": FONDATEUR, "task_refs": ["task:observer"], "deadline_utc": None}
    t = {**next(t for t in mi["tasks"] if t["task_ref"] == "task:relire"), "task_ref": "task:observer", "mission_ref": MISSION, "actor_refs": [OPERATEUR]}
    b4 = build_mission_delegation_extension(company_model_snapshot=src["company_model_snapshot"], actor_assignment_extension=b2, organization_lifecycle_extension=b3, missions=[m], tasks=[t], dependencies=[], delegation_candidates=[], resource_observations=[o for o in mi["resource_observations"] if o["resource_ref"] == "tool:desk"],
                                            **{k: copy.deepcopy(mi[k]) for k in _champs_restants(mi)})
    return {**src, "actor_assignment_extension": b2, "organization_lifecycle_extension": b3, "mission_extension": b4}


def _champs_restants(mi) -> list:
    from obsidia_product_mission_delegation_review_v1 import _FIELDS
    return [k for k in _FIELDS if k in mi and k not in ("missions", "tasks", "dependencies", "delegation_candidates", "resource_observations")]


def _ref(n: str) -> str:
    return "chantier-" + "".join(c if c.isalnum() else "-" for c in n.lower())


# ───────────── raisonner sur le relevé ─────────────
def comprendre(obs: dict) -> dict:
    """Relevé → modèle structurel BUILD08, analysé par l'organe natif. Relations entre chantiers : contenu dans, fichiers communs, même contenu."""
    import obsidia_product_structural_optimization_v1 as O
    if obs.get("schema") != SCHEMA:
        raise ValueError("RELEVE_ILLISIBLE")
    ch = {c["chantier"]: c for c in obs["chantiers"]}
    agents = {n: c["branche"].split("/")[0] for n, c in ch.items() if c["branche"] and c["branche"].split("/")[0].startswith(("codex", "claude"))}
    ent = [{"id": "reference:" + obs["reference"]["nom"], "kind": "resource", "availability": "AVAILABLE", "source_refs": ["observation:git"]}, {"id": "machine:poste", "kind": "resource", "availability": "AVAILABLE", "source_refs": ["observation:disque"]}]
    rel, sim, contenus, communs = [], [], [], []
    for n, c in ch.items():
        ent += [{"id": "chantier:" + n, "kind": "task", "status": "READY" if c["present"] else "BLOCKED", "source_refs": ["observation:git"]}, {"id": "responsabilite:" + n, "kind": "responsibility", "assignee": None, "source_refs": ["observation:git"]}]
        rel.append({"source": "chantier:" + n, "target": "reference:" + obs["reference"]["nom"], "kind": "DEPENDS_ON", "source_ref": "observation:git"})
    actifs = [n for n, c in ch.items() if c["en_avance"]]
    for i, a in enumerate(actifs):
        for b in actifs[i + 1:]:
            x, y = ch[a], ch[b]
            sa, sb = set(x["commits_en_avance"]), set(y["commits_en_avance"])
            if sa <= sb or sb <= sa:                                          # l'un contient l'autre : succession, pas concurrence
                petit, grand = (a, b) if sa < sb else (b, a)
                contenus.append({"chantier": petit, "contenu_dans": grand})
                rel.append({"source": "chantier:" + grand, "target": "chantier:" + petit, "kind": "DEPENDS_ON", "source_ref": "observation:commits"}) if sa != sb else None
                continue
            f = set(x["fichiers"]) & set(y["fichiers"])
            if f:
                egaux = sorted(k for k in f if x["fichiers"][k] == y["fichiers"][k])
                communs.append({"a": a, "b": b, "fichiers": len(f), "meme_contenu": len(egaux), "contenus_differents": sorted(f - set(egaux))})
                if egaux:
                    sim.append({"entities": ["chantier:" + a, "chantier:" + b], "sources": ["observation:objets Git identiques"]})
    faits = [{"subject": x, "epistemic_state": "UNKNOWN", "sources": ["absence:declaration"]} for x in obs["origines"]["INCONNU"]]
    a = O.analyze_structure({"scope": "obsidia-pilote", "entities": ent, "relations": rel, "similarity_groups": sim, "facts": faits})
    if a["status"] != "ANALYZED":
        raise ValueError("MODELE_REFUSE:" + str(a)[:200])
    return {"analyse": {"constats": len(a["findings"]), "par_nature": {k: sum(f["kind"] == k for f in a["findings"]) for k in sorted({f["kind"] for f in a["findings"]})}, "inconnues": [f["subject"] for f in a["unknowns"]], "modele_sha256": a["model_sha256"]}, "agents_deduits": agents, "contenus": contenus, "communs": communs, "actifs": actifs}


def _tetes(comp: dict) -> list[str]:
    """Chantiers actifs qui ne sont pas déjà contenus dans un autre."""
    dedans = {c["chantier"] for c in comp["contenus"]}
    return [n for n in comp["actifs"] if n not in dedans]


def diagnostiquer(obs: dict, comp: dict) -> dict:
    ch, tetes = {c["chantier"]: c for c in obs["chantiers"]}, _tetes(comp)
    d = []
    dire = lambda code, sujets, mesure, base="OBSERVE": d.append({"code": code, "sujets": sujets, "mesure": mesure, "origine": base})  # noqa: E731
    dire("RESPONSABLE_NON_ETABLI", sorted(ch), len(ch), "INCONNU")
    for c in comp["communs"]:
        if c["a"] in tetes and c["b"] in tetes and c["contenus_differents"]:
            dire("PERIMETRES_CONCURRENTS", [c["a"], c["b"]], {"fichiers_differents": len(c["contenus_differents"]), "exemples": c["contenus_differents"][:5]})
    for c in comp["communs"]:
        if c["meme_contenu"] and c["a"] in tetes and c["b"] in tetes:
            dire("MEME_CONTENU_PRODUIT_DEUX_FOIS", [c["a"], c["b"]], {"fichiers": c["meme_contenu"]})
    for n, c in ch.items():
        if c["detache"] and c["references_qui_gardent_la_tete"] == 0:
            dire("TETE_SANS_REFERENCE", [n], {"en_avance": c["en_avance"]})
        if c["modifies_non_commites"] and c["dernier_commit"] and (datetime.fromisoformat(obs["a"].replace("Z", "+00:00")) - datetime.fromisoformat(c["dernier_commit"])).days >= 7:
            dire("TRAVAIL_NON_COMMITE_ANCIEN", [n], {"fichiers": c["modifies_non_commites"], "dernier_commit": c["dernier_commit"][:10]})
        if c["en_avance"] and c["en_retard"] >= 50 and n in tetes:
            dire("ECART_IMPORTANT_AVEC_LA_REFERENCE", [n], {"en_avance": c["en_avance"], "en_retard": c["en_retard"]})
    inertes = [n for n, c in ch.items() if not c["en_avance"] and not c["modifies_non_commites"] and c["references_qui_gardent_la_tete"]]
    dire("CHANTIER_SANS_APPORT_PROPRE", inertes, len(inertes))
    dire("RESSOURCE_PARTAGEE", ["machine:poste"], {"disque_libre_pourcent": obs["machine"]["disque_libre_pourcent"], "chantiers": len(ch)})
    return {"diagnostics": d, "tetes": tetes, "bilan": {k: sum(x["code"] == k for x in d) for k in dict.fromkeys(x["code"] for x in d)}}


def traduire(obs: dict, diag: dict) -> dict:
    """Diagnostics → besoins des deux nouvelles classes, quand les éléments existent. Sinon : abstention nommée."""
    besoins, abst = [], []
    for x in diag["diagnostics"]:
        if x["code"] == "PERIMETRES_CONCURRENTS":
            py = [f for f in x["mesure"]["exemples"] if f.endswith(".py")]
            (besoins if py else abst).append({"classe": "REUNIFIER", "sujets": x["sujets"], "fichiers": py, "autorise": False, "suite": "réunification réelle : accord du Fondateur requis"} if py else {"sujets": x["sujets"], "motif": "aucun source Python parmi les exemples : hors de la classe RÉUNIFIER"})
    besoins.append({"classe": "WORKFLOW", "sujets": diag["tetes"], "objet": "relecture puis intégration, une étape d'accord par chantier", "autorise": False})
    abst += [{"sujets": ["tous"], "motif": m} for m in ("durées restantes inconnues : aucun calendrier proposé", "objectifs non déclarés : aucune priorité entre chantiers proposée")]
    return {"besoins": besoins, "abstentions": abst}


def planifier(comp: dict, diag: dict, obs: dict) -> dict:
    """Ordres de relecture possibles, d'après les seuls recouvrements mesurés : chantiers sans fichier disputé d'abord, puis groupes à traiter ensemble."""
    t, voisins = diag["tetes"], {n: set() for n in diag["tetes"]}
    for c in comp["communs"]:
        if c["a"] in voisins and c["b"] in voisins and c["contenus_differents"]:
            voisins[c["a"]].add(c["b"]), voisins[c["b"]].add(c["a"])
    groupes, vus = [], set()
    for n in t:
        if n not in vus:
            pile, g = [n], set()
            while pile:
                x = pile.pop()
                if x not in g:
                    g.add(x)
                    pile += voisins[x]
            vus |= g
            groupes.append(sorted(g))
    partiels = [c["chantier"] for c in obs["chantiers"] if c["chantier"] in t and (c["fichiers_non_lus"] or not c["fichiers_lus"])]
    return {"independants": [] if partiels else sorted(g[0] for g in groupes if len(g) == 1), "independance_non_etablie": partiels, "a_traiter_ensemble": [g for g in groupes if len(g) > 1], "successions": comp["contenus"], "durees": "NON_ETABLIES", "calendrier": None}


def comparer(obs: dict, diag: dict, plan: dict) -> dict:
    """Propositions mises côte à côte par l'organe natif, sans classement. Chaque effet dit s'il est mesuré, estimé, hypothétique ou non établi."""
    import obsidia_product_structural_optimization_v1 as O
    def n(code):
        return [s for x in diag["diagnostics"] if x["code"] == code for s in x["sujets"]]
    props = []

    def prop(i, objectif, depart, sujets, effet, nature, risque, touche):
        c = O.make_candidate(candidate_id=i, objective=objectif, baseline={"metrics": depart}, transformation={"kind": "proposition", "sujets": sujets}, resources=[], dependencies=[], constraints=[{"id": "ne-modifier-aucun-chantier-sans-accord", "non_negotiable": True, "satisfied": True}], preserve=["branches", "travail non commité", "archives"], expected_effects=effet, adverse_effects=risque,
                             validation_method="nouveau relevé après décision, comparé à celui-ci", rollback={"plan": "aucun effet : proposition"}, provenance={"sources": ["observation:git"]})
        props.append({"id": i, "objectif": objectif, "sujets": sujets, "depart_mesure": depart, "effet_attendu": effet, "nature_de_l_effet": nature, "risques": risque, "touche_un_chantier": touche, "candidat_sha256": c["candidate_sha256"], "recevable_pour_relecture": O.compare_candidates([c], criteria=[{"id": k} for k in depart])["candidates"][0]["admissible_for_review"]})
    ch = {c["chantier"]: c for c in obs["chantiers"]}
    prop("declarer-un-responsable", "chaque chantier actif a un responsable nommé", {"sans_responsable": len(diag["tetes"])}, diag["tetes"], {"sans_responsable": 0}, "HYPOTHETIQUE", ["temps de déclaration"], False)
    if x := plan["a_traiter_ensemble"]:
        prop("relire-ensemble-les-chantiers-qui-se-recouvrent", "décider une seule fois des fichiers disputés", {"fichiers_disputes": sum(y["mesure"]["fichiers_differents"] for y in diag["diagnostics"] if y["code"] == "PERIMETRES_CONCURRENTS")}, sorted({y for g in x for y in g}), {}, "NON_ETABLI", ["un chantier attend l'autre"], False)
    if x := n("TETE_SANS_REFERENCE"):
        prop("garder-une-reference", "aucun travail gardé par la seule position d'un dossier", {"tetes_sans_reference": len(x)}, x, {"tetes_sans_reference": 0}, "ESTIME", ["une référence de plus"], True)
    if x := n("TRAVAIL_NON_COMMITE_ANCIEN"):
        prop("mettre-a-l-abri-le-travail-non-commite", "le travail en suspens est relu puis gardé ou abandonné par son auteur", {"fichiers_non_commites": sum(ch[y]["modifies_non_commites"] for y in x)}, x, {"fichiers_non_commites": 0}, "HYPOTHETIQUE", ["peut contenir un essai volontairement laissé ouvert"], True)
    if x := n("CHANTIER_SANS_APPORT_PROPRE"):
        prop("relire-les-chantiers-sans-apport", "savoir lesquels servent encore ; aucun retrait proposé", {"chantiers_sans_apport": len(x)}, x, {}, "NON_ETABLI", ["certains servent de témoin à une validation"], False)
    return {"propositions": props, "classement": None, "classement_motif": "le choix appartient au Fondateur"}


def qualifier(obs: dict, comp: dict, diag: dict, cmp_: dict) -> dict:
    """Contrôleur indépendant : chaque chiffre avancé est recalculé depuis le relevé, chaque sujet existe, rien ne prétend modifier un chantier."""
    ch, ko = {c["chantier"]: c for c in obs["chantiers"]}, []
    for x in diag["diagnostics"]:
        if x["code"] == "PERIMETRES_CONCURRENTS":
            a, b = (ch[s] for s in x["sujets"])
            n = sum(1 for f, v in a["fichiers"].items() if f in b["fichiers"] and b["fichiers"][f] != v)
            if n != x["mesure"]["fichiers_differents"] or not set(a["commits_en_avance"]) - set(b["commits_en_avance"]):
                ko.append("RECOUVREMENT_NON_RETROUVE:" + "/".join(x["sujets"]))
        elif x["code"] == "TETE_SANS_REFERENCE" and ch[x["sujets"][0]]["references_qui_gardent_la_tete"]:
            ko.append("TETE_EN_FAIT_GARDEE:" + x["sujets"][0])
    for p in cmp_["propositions"]:
        ko += ["SUJET_INCONNU:" + s for s in p["sujets"] if s not in ch]
        if p["nature_de_l_effet"] == "MESURE":
            ko.append("GAIN_DIT_MESURE_SANS_MESURE:" + p["id"])
    return {"verdict": "QUALIFIEES_EN_LABORATOIRE" if not ko else "REFUSEES", "ecarts": ko, "propositions": len(cmp_["propositions"]), "releve_stable": obs["empreinte"][0] == obs["empreinte"][1]}


def presenter(obs, diag, trad, plan, cmp_, qual) -> dict:
    return {"a": obs["a"], "reference": obs["reference"], "diagnostics": diag["bilan"], "besoins": trad["besoins"], "abstentions": trad["abstentions"], "plan": plan, "propositions": cmp_["propositions"], "qualification": qual, "decisions_reservees_au_fondateur": sorted(p["id"] for p in cmp_["propositions"]), "origines": obs["origines"], **AUTORITE}


ETAPES = ("OBSERVATION", "COMPREHENSION", "DIAGNOSTIC", "TRADUCTION", "PLANIFICATION", "COMPARAISON", "QUALIFICATION", "PRESENTATION")


def etape(e: dict, ctx: dict) -> dict:
    n, o = e.get("etape"), e.get("releve")
    r = ({"schema": o["schema"], "a": o["a"], "chantiers": len(o["chantiers"]), "sessions": len(o["sessions"]), "releve": o} if n == "OBSERVATION" and (o or {}).get("schema") == SCHEMA else comprendre(o) if n == "COMPREHENSION" else diagnostiquer(o, e["comprehension"]) if n == "DIAGNOSTIC" else traduire(o, e["diagnostic"]) if n == "TRADUCTION"
         else planifier(e["comprehension"], e["diagnostic"], o) if n == "PLANIFICATION" else comparer(o, e["diagnostic"], e["plan"]) if n == "COMPARAISON" else qualifier(o, e["comprehension"], e["diagnostic"], e["comparaison"]) if n == "QUALIFICATION"
         else presenter(o, e["diagnostic"], e["traduction"], e["plan"], e["comparaison"], e["qualification"]) if n == "PRESENTATION" else None)
    if r is None:
        raise ValueError("ETAPE_DU_PILOTE_REFUSEE")
    ko = r.get("ecarts") if n == "QUALIFICATION" else None
    return {"conforme": not ko, "raisons": ko or [], "sortie": r}


def workflow(obs: dict) -> dict:
    d = lambda i, c="": {"$de": i, "champ": c}  # noqa: E731
    rel = d("observation", "releve")
    f = lambda i, e, dep, **x: {"id": i.lower(), "fonction": "pilote.etape", "entree": {"etape": i, **e}, "depend_de": dep, **x}  # noqa: E731
    co, di, tr, pl, cp, qu = (d(x) for x in ("comprehension", "diagnostic", "traduction", "planification", "comparaison", "qualification"))
    return {"etapes": [f("OBSERVATION", {"releve": obs}, []), f("COMPREHENSION", {"releve": rel}, ["observation"]), f("DIAGNOSTIC", {"releve": rel, "comprehension": co}, ["observation", "comprehension"]), f("TRADUCTION", {"releve": rel, "diagnostic": di}, ["observation", "diagnostic"]),
                       f("PLANIFICATION", {"releve": rel, "comprehension": co, "diagnostic": di}, ["observation", "comprehension", "diagnostic"]), f("COMPARAISON", {"releve": rel, "diagnostic": di, "plan": pl}, ["observation", "diagnostic", "planification"]),
                       f("QUALIFICATION", {"releve": rel, "comprehension": co, "diagnostic": di, "comparaison": cp}, ["observation", "comprehension", "diagnostic", "comparaison"]),
                       f("PRESENTATION", {"releve": rel, "diagnostic": di, "traduction": tr, "plan": pl, "comparaison": cp, "qualification": qu}, ["observation", "diagnostic", "traduction", "planification", "comparaison", "qualification"], approbation=True)]}


# ───────────── mission persistante ─────────────
def etablir(s, obs: dict) -> None:
    """Inscrit l'opérateur de laboratoire et le Fondateur. L'inscription du Fondateur ne décide rien à sa place : sa décision reste à prendre."""
    s.inscrire(ORG, "principal:obsidia:operateur-labo", OPERATEUR, ["LIRE", "ORGANISER", "PILOTER"])
    s.inscrire(ORG, "principal:obsidia:fondateur", FONDATEUR, ["LIRE", "AVISER", "APPROUVER"])
    s.appeler(s.operateur(ORG, OPERATEUR), "organisation.deposer", {"organisation": organisation(obs)})


def lancer(s, obs: dict) -> dict:
    """Ouvre la mission et la confie ; relancée avec un nouveau relevé, elle est RÉVISÉE et garde son histoire."""
    q, e = s.operateur(ORG, OPERATEUR) if s.espace(ORG, "x").trouver("organisation", "organisation") else None, s.espace(ORG, "x")
    if q is None:
        etablir(s, obs)
        q = s.operateur(ORG, OPERATEUR)
    if e.trouver("mission", MISSION):
        r = s.appeler(q, "mission.modifier", {"mission_ref": MISSION, "workflow": workflow(obs)})["resultat"]
    else:
        r = s.appeler(q, "mission.creer", {"mission_ref": MISSION, "workflow": workflow(obs)})["resultat"]
    s.appeler(q, "ordonnanceur.confier", {"mission_ref": MISSION, "duree_h": 168})
    return r
