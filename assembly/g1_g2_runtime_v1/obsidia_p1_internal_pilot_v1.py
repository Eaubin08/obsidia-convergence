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


# ───────────── acquis : ce que les campagnes et l'historique Git établissent déjà (lecture seule, hors du service) ─────────────
STATUTS = ("RESTANT", "PARTIELLEMENT_EFFECTUE", "DEJA_EFFECTUE", "NON_ETABLI", "OBSOLETE")


LIEUX = ("BRANCHE_DE_TRAVAIL", "REFERENCE_DE_CONSERVATION", "ARCHIVE")
CORRESPONDANCES = ("CONTENU_IDENTIQUE", "NOM_ET_TAILLE", "NON_ETABLIE")


def arbre(g, depot: str, ref: str, fichiers: list[str] | None = None) -> dict:
    """{chemin: (objet, taille)} d'une référence, sans rien extraire."""
    if fichiers is not None and len(fichiers) > 300:                           # au-delà, une seule lecture de l'arbre entier coûte moins que des centaines d'appels
        tout = _arbre_entier(g, depot, ref)
        return {f: tout[f] for f in fichiers if f in tout}
    lots = [[]] if fichiers is None else [fichiers[i:i + 60] for i in range(0, len(fichiers), 60)]
    return {l.split("\t", 1)[1].strip('"'): (l.split()[2], int(l.split()[3]) if l.split()[3].isdigit() else None) for lot in lots for l in g(depot, "ls-tree", "-r", "-l", "--full-tree", ref, *(["--", *lot] if lot else [])).splitlines() if "\t" in l}


_ARBRES: dict = {}


def _arbre_entier(g, depot: str, ref: str) -> dict:
    """Un commit ne change jamais : son arbre se relit une fois par processus."""
    if (depot, ref) not in _ARBRES:
        _ARBRES[(depot, ref)] = arbre(g, depot, ref)
    return _ARBRES[(depot, ref)]


def references(g, depot: str) -> list[dict]:
    """Une ligne par position distincte : où elle est rangée (travail ou conservation), et si ce dépôt en connaît une copie distante (dernier état connu, sans contacter le réseau)."""
    out = {}
    for l in g(depot, "for-each-ref", "--format=%(refname) %(objectname) %(*objectname)").splitlines():
        n, o, *p = l.split()
        x = out.setdefault(p[0] if p else o, {"tete": (p[0] if p else o)[:12], "travail": [], "conservation": [], "locale": False, "distante": False})
        x["conservation" if "conservation/" in n or n.startswith("refs/tags/") else "travail"].append(n)
        x["distante" if n.startswith("refs/remotes/") else "locale"] = True
    return list(out.values())


def conservation(g, depot: str, fichiers: list[dict], refs: list[dict], *, archives: list[dict] = (), sauf: str | None = None) -> list[dict]:
    """`fichiers` : {fichier, taille, objets} ; `objets` vide = contenu non lu, donc jamais d'identité affirmée. Une archive n'apporte que des noms et des tailles : elle ne prouve aucun contenu."""
    noms, faits = [f["fichier"] for f in fichiers], {f["fichier"]: [] for f in fichiers}
    for r in refs if noms else []:
        if sauf and r["tete"] == sauf[:12]:
            continue
        a = arbre(g, depot, r["tete"], noms)
        for f in fichiers:
            if (x := a.get(f["fichier"])) and (x[0] in f["objets"] or (not f["objets"] and x[1] == f["taille"])):
                for lieu, k in (("BRANCHE_DE_TRAVAIL", "travail"), ("REFERENCE_DE_CONSERVATION", "conservation")):
                    if r[k]:
                        faits[f["fichier"]].append({"lieu": lieu, "reference": r[k][0], "correspondance": "CONTENU_IDENTIQUE" if f["objets"] else "NOM_ET_TAILLE", "locale": any(not n.startswith("refs/remotes/") for n in r[k]), "distante": any(n.startswith("refs/remotes/") for n in r[k])})
    for ar in archives:
        idx = {str(n).replace("\\", "/"): t for n, t in ar["fichiers"]}
        for f in fichiers:
            if f["fichier"] in idx and idx[f["fichier"]] == f["taille"]:
                faits[f["fichier"]].append({"lieu": "ARCHIVE", "reference": ar["nom"], "correspondance": "NOM_ET_TAILLE", "locale": bool(ar.get("locale")), "distante": bool(ar.get("distante"))})
    out = []
    for f in fichiers:
        x = faits[f["fichier"]]
        sur = [y for y in x if y["correspondance"] == "CONTENU_IDENTIQUE"]
        base = sur or x
        out.append({"fichier": f["fichier"], "correspondance": "CONTENU_IDENTIQUE" if sur else "NOM_ET_TAILLE" if x else "NON_ETABLIE", "contenu_lu": bool(f["objets"]), "lieux": [l for l in LIEUX if any(y["lieu"] == l for y in base)], "locale": any(y["locale"] for y in base), "distante": any(y["distante"] for y in base), "references": sorted({y["reference"] for y in base})[:4]})
    return out


def resumer_conservation(l: list[dict]) -> dict:
    return {"fichiers": len(l), **{c.lower(): sum(x["correspondance"] == c for x in l) for c in CORRESPONDANCES}, "par_lieu": {k: sum(k in x["lieux"] for x in l) for k in LIEUX}, "locale": sum(x["locale"] for x in l), "distante": sum(x["distante"] for x in l), "contenu_lu": sum(x["contenu_lu"] for x in l)}


def acquis(obs: dict, depot: str | None = None, *, declarations: list[dict] = (), documents: Path | None = None, courant: str = "HEAD", lire_contenu: bool = True, archives: list[dict] = (), non_suivis: bool = False) -> dict:
    """Confronte le relevé à l'historique et aux dossiers des campagnes. Rend des FAITS par fichier et par chantier ; le statut des propositions s'en déduit plus loin.
    `lire_contenu=False` : aucun fichier de travail n'est ouvert ; seules restent des correspondances par nom et par taille."""
    import hashlib

    from scripts import obsidia_p1_functions_cli_v1 as F
    g, depot = F._git_ro, depot or str(F.REPO)
    ch = {c["chantier"]: c for c in obs["chantiers"]}
    wts = {Path(w["chemin"]).name: w for w in F._observer_worktrees(depot)}
    comp = comprendre(obs)
    tetes = _tetes(comp)
    refs = {"reference": obs["reference"]["tete"], "courant": g(depot, "rev-parse", courant).strip()}

    def dispute(x):
        f, a, b = x
        ba, bb = ch[a]["fichiers"][f], ch[b]["fichiers"][f]
        for n, r in refs.items():
            if (y := g(depot, "rev-parse", "--verify", "--quiet", f"{r}:{f}").strip()[:16]) and y in (ba, bb):
                return {"fichier": f, "etat": "TRANCHE_DANS_" + n.upper(), "garde": a if y == ba else b}
        vu = lambda blob, h: bool(blob) and bool(g(depot, "log", "-1", "--format=%H", "--find-object=" + g(depot, "rev-parse", f"{blob[0]}:{f}").strip(), blob[1], "--", f).strip()) if h else False  # noqa: E731
        dans_b, dans_a = vu((ch[a]["tete"], ch[b]["tete"]), ba), vu((ch[b]["tete"], ch[a]["tete"]), bb)
        return {"fichier": f, "etat": "REMPLACE_PAR_L_AUTRE" if dans_a != dans_b else "NON_TRANCHE", "garde": (b if dans_b else a) if dans_a != dans_b else None}
    paires = [(f, c["a"], c["b"]) for c in comp["communs"] if c["a"] in tetes and c["b"] in tetes for f in c["contenus_differents"]]

    toutes = references(g, depot)

    def suspendus(n):
        w, out, fiches = wts.get(n), [], []
        for l in g(w["chemin"], "status", "--porcelain", "--untracked-files=no").splitlines() if w and w["present"] else []:
            f, p = l[3:].split(" -> ")[-1].strip('"'), None
            chemin = Path(w["chemin"]) / f
            if not lire_contenu and chemin.is_file():
                fiches.append({"fichier": f, "taille": chemin.stat().st_size, "objets": set()})
                out.append({"fichier": f, "deja_garde": None})
                continue
            try:
                p = chemin.read_bytes()
            except OSError:
                pass
            objets = {hashlib.sha1(b"blob %d\0" % len(v) + v).hexdigest() for v in (p, p.replace(b"\r\n", b"\n"))} if p is not None else set()      # identité d'objet Git, avec ou sans fins de ligne converties
            ici = g(depot, "rev-parse", "--verify", "--quiet", f"{w['tete']}:{f}").strip()
            lieu = "SUPPRESSION" if p is None else "MEME_CONTENU_QUE_SA_TETE" if ici in objets else next((m for m, c in {**{k: v["tete"] for k, v in ch.items() if k != n}, **refs}.items() if g(depot, "rev-parse", "--verify", "--quiet", f"{c}:{f}").strip() in objets), None)
            out.append({"fichier": f, "deja_garde": lieu})
            if p is not None:
                fiches.append({"fichier": f, "taille": len(p), "objets": objets})
        cons = {x["fichier"]: x for x in conservation(g, depot, fiches, toutes, archives=archives)}
        for x in out:                                                         # aucune tête connue ne le contient, mais une référence le garde peut-être
            if x["deja_garde"] is None and (c := cons.get(x["fichier"])) and c["correspondance"] == "CONTENU_IDENTIQUE":
                x["deja_garde"] = c["references"][0]
        return out, list(cons.values())

    def libres(n):
        """Fichiers non suivis : jamais ouverts. Nom et taille seulement."""
        w, l, imbriques, illisibles = wts.get(n), [], 0, 0
        for x in g(w["chemin"], "status", "--porcelain", "-z", "--untracked-files=all").split("\0") if w and w["present"] else []:
            if not x.startswith("?? "):
                continue
            p = Path(w["chemin"]) / x[3:]
            if p.is_file():
                l.append({"fichier": x[3:], "taille": p.stat().st_size, "objets": set()})
            elif x.endswith("/"):                                             # Git ne donne que le dossier : ce qu'il contient n'est pas compté, donc pas établi
                imbriques += 1
            else:
                illisibles += 1
        r = conservation(g, depot, l, [y for y in toutes if y["conservation"]], archives=archives)
        return {**resumer_conservation(r), "depots_imbriques_non_examines": imbriques, "illisibles": illisibles, "exemples_non_etablis": [y["fichier"] for y in r if y["correspondance"] == "NON_ETABLIE"][:5]}
    anciens = [n for n, c in ch.items() if c["modifies_non_commites"]]
    noms, docs = [n for n, c in ch.items() if len(n) > 8], {}
    base = documents or Path(depot) / "P1_CONSOLIDATION" / "07_VALIDATION"
    for f in sorted(x for x in base.rglob("*") if x.suffix in (".md", ".json") and x.is_file() and x.stat().st_size < 2_000_000) if base.is_dir() else []:
        t = f.read_text(encoding="utf-8", errors="replace")
        cites = [n for n in noms if n in t]
        for n in cites if len(cites) < 5 else []:                             # un inventaire cite tout le monde (celui du pilote aussi) : il ne documente l'usage de personne
            docs.setdefault(n, []).append(f.relative_to(base).as_posix())
    with ThreadPoolExecutor(4) as ex:
        dis, lus = list(ex.map(dispute, paires)), dict(zip(anciens, ex.map(suspendus, anciens)))
        lib = dict(zip(ch, ex.map(libres, ch))) if non_suivis else None
    sus = {n: x[0] for n, x in lus.items()}
    return {"schema": "P1_OBSIDIA_PILOT_ACQUIRED_V1", "references": {k: v[:12] for k, v in refs.items()}, "disputes": dis, "suspendus": sus, "conservation": {n: x[1] for n, x in lus.items()}, "non_suivis": lib, "documents": {n: {"nombre": len(v), "exemples": v[:3]} for n, v in docs.items()}, "declarations": list(declarations), "origines": {"OBSERVE": ["historique Git", "contenu des fichiers suivis modifiés"], "DOCUMENTE": ["dossiers de P1_CONSOLIDATION"], "DECLARE": ["consignes du Fondateur"]}}


def avancement(p: dict, acq: dict | None, ch: dict) -> dict:
    """Où en est vraiment une proposition ? Le statut se calcule ; sans fait, il reste NON_ETABLI."""
    r = lambda s, fait=(), reste=(), inconnu=(), motif="": {"statut": s, "fait": len(fait), "restant": len(reste), "non_etabli": len(inconnu), "a_traiter": sorted(reste)[:60], "motif": motif}  # noqa: E731
    if acq is None:
        return r("NON_ETABLI", motif="aucun acquis consulté")
    if d := next((x for x in acq["declarations"] if x["proposition"] == p["id"]), None):
        return r("OBSOLETE", motif=f"{d['source']} : « {d['citation']} »")
    bilan = lambda fait, reste, inc, m: r("DEJA_EFFECTUE" if fait and not reste and not inc else "PARTIELLEMENT_EFFECTUE" if fait else "RESTANT" if reste else "NON_ETABLI", fait, reste, inc, m)  # noqa: E731
    if p["id"] == "relire-ensemble-les-chantiers-qui-se-recouvrent":
        d = acq["disputes"]
        suc = [x for x in d if x["etat"] == "REMPLACE_PAR_L_AUTRE"]
        gardes = {n: sum(x["garde"] == n for x in suc) for n in sorted({x["garde"] for x in suc})}
        return {**bilan([x["fichier"] for x in d if x["etat"].startswith("TRANCHE")], [x["fichier"] for x in d if not x["etat"].startswith("TRANCHE")], [], "tranché : une version est déjà dans la référence ou le candidat courant ; une succession lue dans l'historique éclaire la relecture, elle ne décide pas de l'intégration"), "successions_lues": gardes, "sans_succession": sum(x["etat"] == "NON_TRANCHE" for x in d)}
    if p["id"] == "mettre-a-l-abri-le-travail-non-commite":
        l = [(n, x) for n in p["sujets"] for x in acq["suspendus"].get(n, [])]
        cons = {n: v for n, v in (acq.get("conservation") or {}).items() if n in p["sujets"]}
        semble = {f"{n}:{x['fichier']}" for n, v in cons.items() for x in v if x["correspondance"] == "NOM_ET_TAILLE" or not x["contenu_lu"]}      # ni à l'abri, ni perdu : non établi
        nus = [f"{n}:{x['fichier']}" for n, x in l if x["deja_garde"] is None]
        r_ = bilan([f"{n}:{x['fichier']}" for n, x in l if x["deja_garde"] not in (None, "SUPPRESSION")], [x for x in nus if x not in semble], [n for n, x in l if x["deja_garde"] == "SUPPRESSION"] + [x for x in nus if x in semble], "un fichier est à l'abri si son contenu exact existe au même chemin dans une tête ou une référence de conservation connue ; même nom et même taille ne suffisent pas")
        return {**r_, "conservation": resumer_conservation([x for v in cons.values() for x in v])} if cons else r_
    if p["id"] == "relire-les-chantiers-sans-apport":
        doc = [n for n in p["sujets"] if acq["documents"].get(n)]
        return r("PARTIELLEMENT_EFFECTUE", p["sujets"], [], [n for n in p["sujets"] if n not in doc], "conservation établie : chaque commit est déjà gardé par une référence ; `non_etabli` compte ceux dont aucun dossier de campagne ne décrit l'usage. La relecture reste à faire")
    return r("RESTANT", reste=p["sujets"], motif="aucun acquis ne porte sur cette proposition")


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
    for x in props:
        x["avancement"] = avancement(x, obs.get("acquis"), ch)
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
        if p["avancement"] != avancement({k: v for k, v in p.items() if k != "avancement"}, obs.get("acquis"), ch):
            ko.append("AVANCEMENT_NON_RETROUVE:" + p["id"])
    return {"verdict": "QUALIFIEES_EN_LABORATOIRE" if not ko else "REFUSEES", "ecarts": ko, "propositions": len(cmp_["propositions"]), "releve_stable": obs["empreinte"][0] == obs["empreinte"][1]}


def presenter(obs, diag, trad, plan, cmp_, qual) -> dict:
    return {"a": obs["a"], "reference": obs["reference"], "diagnostics": diag["bilan"], "besoins": trad["besoins"], "abstentions": trad["abstentions"], "plan": plan, "propositions": cmp_["propositions"], "avancement": {p["id"]: p["avancement"]["statut"] for p in cmp_["propositions"]}, "qualification": qual, "decisions_reservees_au_fondateur": sorted(p["id"] for p in cmp_["propositions"] if p["avancement"]["statut"] not in ("DEJA_EFFECTUE", "OBSOLETE")), "origines": obs["origines"], **AUTORITE}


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
