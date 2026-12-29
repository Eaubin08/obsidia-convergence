"""P1-OPERATIONAL-01 : accueillir une organisation, établir son état initial, l'exploiter par paliers (lots O02, O03, O04).

Rien de parallèle : la déclaration d'accueil est compilée par les constructeurs natifs d'organisation, les personnes sont inscrites dans le service commun,
le diagnostic est une étape de mission, et un palier ne se franchit que sur une mission native terminée et approuvée par une personne.
Une identité DÉCLARÉE, une identité AUTHENTIFIÉE et une autorité RECONNUE dans le service restent trois choses. KX108 seule autorité ; aucun effet réel.
"""
from __future__ import annotations

import copy
from datetime import timedelta

import obsidia_p1_native_organs_v1 as N
from obsidia_p1_service_store_v1 import Refus

SCHEMA = "P1_ACCUEIL_ORGANISATION_V1"
SECTIONS = {"unites": "au moins une unité", "acteurs": "au moins une personne", "responsabilites": "ce dont quelqu'un répond", "affectations": "qui exerce quelle fonction, où, jusqu'à quand", "delegations": "peut être vide", "objectifs": "au moins un objectif mesurable",
            "outils": "outils et infrastructures, avec leur capacité", "donnees_confiees": "peut être vide", "contraintes": "peut être vide", "autorisations": "fonctions admises ; vide = celles du palier", "interdictions": "peut être vide", "retrait": "conditions de sortie, obligatoires"}
PALIERS = ("OBSERVER", "DIAGNOSTIQUER", "PROPOSER", "PREPARER", "QUALIFIER_EN_LABORATOIRE", "PRESENTER_A_L_AUTORITE", "ATTENDRE_LA_DECISION")
NIVEAU = {**dict.fromkeys(("organisation.examiner", "logiciel.lire", "connecteur.appeler", "evenements.comparer", "identite.rapprocher", "besoin.traduire", "metier.controler", "pilote.etape"), 0),
          **dict.fromkeys(("diagnostic.initial", "organisation.gouverner", "incident.examiner", "capacite.rechercher", "metier.contraindre"), 1),
          **dict.fromkeys(("optimisation.etape", "capacite.planifier", "construction.choisir", "processus.optimiser", "besoin.composer", "composition.qualifier", "sigma.aviser", "reunification.etape"), 2),
          **dict.fromkeys(("metier.operer", "outil.construire", "outil.optimiser"), 3), **dict.fromkeys(("outil.executer", "outil.comparer"), 4), "proposition.presenter": 5, "effet.demander": 6}
AUTORITE = {"decision_authority": "KX108_ONLY", "execution_authorized": False, "exploitation_reelle": "NON_AUTORISEE"}


# ───────────── O02 : la déclaration d'accueil ─────────────
def verifier(d: dict) -> dict:
    """Toutes les erreurs à la fois, dans la langue de la déclaration. Un signalement n'empêche pas l'accueil ; une erreur, si."""
    if not isinstance(d, dict) or d.get("schema") != SCHEMA:
        return {"recevable": False, "erreurs": ["SCHEMA_INCONNU"], "signalements": []}
    ko, si = [], []
    ko += ["CHAMP_INCONNU:" + k for k in sorted(set(d) - {*SECTIONS, "schema", "organisation", "a", "nom"})]
    ko += [f"SECTION_ABSENTE:{k} ({v})" for k, v in SECTIONS.items() if k not in d]
    if ko or not str(d.get("organisation", "")).startswith("org:") or not d.get("a"):
        return {"recevable": False, "erreurs": ko or ["ORGANISATION_OU_DATE_ABSENTE"], "signalements": []}
    ens = {k: [x.get("ref") for x in d[k]] for k in ("unites", "acteurs", "responsabilites", "outils", "objectifs", "donnees_confiees", "contraintes", "interdictions")}
    ko += [f"REFERENCE_EN_DOUBLE_OU_ABSENTE:{k}" for k, v in ens.items() if None in v or len(set(v)) != len(v)]
    ko += [f"SECTION_VIDE:{k}" for k in ("unites", "acteurs", "responsabilites", "affectations", "objectifs", "outils") if not d[k]]
    connu = lambda k, v, ou: ko.extend(f"REFERENCE_INCONNUE:{ou}:{x}" for x in v if x not in ens[k])  # noqa: E731
    personnes = {a["ref"] for a in d["acteurs"] if a.get("genre") == "NATURAL_PERSON"}
    for a in d["affectations"]:
        ou = f"affectation de {a.get('acteur')}"
        connu("acteurs", [a.get("acteur")], ou), connu("unites", [a.get("unite")], ou), connu("responsabilites", a.get("responsabilites", []), ou), connu("outils", a.get("outils", []), ou)
        if not a.get("fonction") or not a.get("jusqu_a"):
            ko.append("AFFECTATION_SANS_FONCTION_OU_SANS_FIN:" + str(a.get("acteur")))
        ko += [f"MANDAT_SANS_FIN:{m.get('mandat')}" for m in a.get("mandats", []) if not m.get("mandat") or not m.get("expire")]
    for g in d["delegations"]:
        connu("acteurs", [g.get("de"), g.get("a")], "délégation"), connu("objectifs", [g.get("objectif")], "délégation")
        if not g.get("expire") or g.get("de") == g.get("a"):
            ko.append("DELEGATION_SANS_FIN_OU_A_SOI_MEME:" + str(g.get("ref")))
    for o in d["objectifs"]:
        ou = "objectif " + str(o.get("ref"))
        connu("unites", [o.get("unite")], ou), connu("acteurs", [o.get("responsable"), o.get("verificateur"), *o.get("participants", [])], ou), connu("responsabilites", o.get("responsabilites", []), ou)
        for t in o.get("taches", []):
            connu("acteurs", t.get("acteurs", []), ou), connu("outils", t.get("outils", []), ou)
        if not o.get("taches"):
            ko.append("OBJECTIF_SANS_TACHE:" + str(o.get("ref")))
        if o.get("responsable") == o.get("verificateur"):
            ko.append("RESPONSABLE_VERIFICATEUR_DE_SON_PROPRE_OBJECTIF:" + str(o.get("ref")))
        if not (o.get("critere") or {}).get("mesure"):
            si.append(f"objectif sans critère mesurable : {o.get('ref')}")
    for x in d["donnees_confiees"]:
        if x.get("personnelles") is not False:                                 # l'historique du service est immuable : une donnée personnelle n'y serait pas effaçable
            ko.append(f"DONNEES_PERSONNELLES_NON_ADMISES_EN_LABORATOIRE:{x.get('ref')}")
        if not x.get("finalite") or not x.get("retrait"):
            ko.append(f"DONNEE_SANS_FINALITE_OU_SANS_RETRAIT:{x.get('ref')}")
    r = d["retrait"]
    if not isinstance(r, dict) or not r.get("conditions") or not r.get("restitution"):
        ko.append("CONDITIONS_DE_RETRAIT_INCOMPLETES")
    import obsidia_p1_workflow_functions_v1 as WF
    ko += [f"FONCTION_INCONNUE:{f}" for f in [*d["autorisations"], *(x["fonction"] for x in d["interdictions"] if x.get("fonction"))] if f not in WF.FONCTIONS]
    si += [f"interdiction déclarée mais non appliquée automatiquement (ni fonction ni opération) : {x['ref']}" for x in d["interdictions"] if not x.get("fonction") and not x.get("operation")]
    si += [f"contrainte portée par les contrats métiers, non appliquée automatiquement : {x['ref']}" for x in d["contraintes"] if not x.get("outil")]
    tenues = {x for a in d["affectations"] for x in a.get("responsabilites", [])}
    si += [f"responsabilité sans titulaire : {x}" for x in ens["responsabilites"] if x not in tenues]
    droits = {a["ref"]: set(a.get("droits", [])) for a in d["acteurs"]}
    for n in ("ORGANISER", "PILOTER", "APPROUVER"):
        if not any(n in droits[p] for p in personnes):
            ko.append("AUCUNE_PERSONNE_NE_PEUT:" + n)
    if len({p for p in personnes if droits[p] & {"PILOTER", "APPROUVER"}}) < 2:
        ko.append("SEPARATION_IMPOSSIBLE:une seule personne piloterait et approuverait")
    return {"recevable": not ko, "erreurs": ko, "signalements": si}


def compiler(d: dict) -> dict:
    """Déclaration → organisation native, par les constructeurs natifs seulement. Tout y reste DÉCLARÉ."""
    from obsidia_product_mission_delegation_review_v1 import build_mission_delegation_extension
    from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_extension
    from obsidia_product_organization_lifecycle_v1 import build_organization_lifecycle_extension
    from periphery.company_model_v0 import company_model_snapshot_v0, company_node_v0, company_relation_v0
    org, at = d["organisation"], d["a"]
    q = lambda r: {"provenance_refs": ["declaration:accueil"], "evidence_refs": ["evidence:" + r.replace(":", "-")]}  # noqa: E731
    roles = sorted({"role:" + a["fonction"].split(":")[-1] for a in d["affectations"]})
    nd = lambda r, k: company_node_v0(organization_id=org, record_id=r, kind=k, claim_state="DECLARED", valid_at=at, provenance_refs=["declaration:accueil"], evidence_refs=[])  # noqa: E731
    rl = lambda r, k: company_relation_v0(organization_id=org, relation_id="edge:" + r.replace(":", "-"), from_record_id=org, to_record_id=r, relation_kind=k, claim_state="DECLARED", valid_at=at, provenance_refs=["declaration:accueil"], evidence_refs=[])  # noqa: E731
    outils = [o["ref"] for o in d["outils"]]
    c1 = company_model_snapshot_v0(org, [nd(org, "ORGANIZATION"), *(nd(r, "TEAM_ROLE") for r in roles), *(nd(r, "TOOL_INSTANCE") for r in outils)], [*(rl(r, "HAS_ROLE") for r in roles), *(rl(r, "USES_TOOL") for r in outils)])
    aff = []
    for i, a in enumerate(d["affectations"]):
        n = f"assignment:{a['acteur'].split(':')[-1]}-{i}"
        base = {"organization_ref": org, "actor_ref": a["acteur"], "function_ref": a["fonction"], "role_record_id": "role:" + a["fonction"].split(":")[-1], "unit_ref": a["unite"], "responsibility_refs": a.get("responsabilites", []), "resource_refs": a.get("outils", []), "mission_ref": None, "contract_ref": None,
                "organization_relationship_kind": a.get("lien", "EMPLOYMENT"), "scope_refs": ["scope:org"], "claim_state": "DECLARED", "lifecycle_state": "DECLARED_ACTIVE", "valid_from_utc": a.get("depuis", at), "validity_kind": "FIXED_TERM", "temporal_basis_refs": ["time:declaration"]}
        for r, m, fin in [(n, None, a["jusqu_a"]), *((f"{n}-{m['mandat'].split(':', 1)[1].replace(':', '-')}", m["mandat"], m["expire"]) for m in a.get("mandats", []))]:
            aff.append({**base, "assignment_ref": r, "mandate_ref": m, "expires_utc": fin, "declaration_sha256": N._sha([d["organisation"], r, m]), **q(r)})
    b2 = build_organization_actor_assignment_extension(
        company_model_snapshot=c1, actors=[{"actor_ref": a["ref"], "actor_kind": a["genre"], "identity_ref": a.get("identite") or "identity:" + a["ref"].split(":")[-1], "identity_status": "DECLARED", "organization_relationships": [a.get("lien", "EMPLOYMENT" if a["genre"] == "NATURAL_PERSON" else "ORGANIZATIONAL_ROLE")], "claim_state": "DECLARED", **q(a["ref"])} for a in d["acteurs"]],
        units=[{"unit_ref": u["ref"], "unit_kind": u.get("nature", "SERVICE"), "label_ref": None, "owner_organization_ref": org, "claim_state": "DECLARED", **q(u["ref"])} for u in d["unites"]],
        responsibilities=[{"responsibility_ref": r["ref"], "responsibility_kind": r.get("nature", "OPERATIONAL"), "description_ref": None, "scope_refs": [], "claim_state": "DECLARED", **q(r["ref"])} for r in d["responsabilites"]],
        resources=[{"resource_ref": o["ref"], "resource_kind": o.get("nature", "TOOL"), "owner_organization_ref": org, "source_ref": None, "claim_state": "DECLARED", **q(o["ref"])} for o in d["outils"]], assignments=aff)
    b3 = build_organization_lifecycle_extension(company_model_snapshot=c1, actor_assignment_extension=b2, units=[{"unit_ref": u["ref"], "unit_kind": u.get("nature", "SERVICE"), "provenance_refs": ["declaration:accueil"]} for u in d["unites"]], relations=[], transitions=[])
    ms, ts, ds, sp, dl = [], [], [], [], []
    for o in d["objectifs"]:
        m, tr = "mission:" + o["ref"].split(":")[-1], lambda t, o=o: f"task:{o['ref'].split(':')[-1]}-{t}"  # noqa: E731
        ms.append({"mission_ref": m, "organization_ref": org, "objective_ref": o["ref"], "unit_ref": o["unite"], "lead_actor_ref": o["responsable"], "candidate_actor_refs": sorted({o["responsable"], o["verificateur"], *o.get("participants", [])}), "task_refs": [tr(t["ref"]) for t in o["taches"]], "resource_refs": sorted({x for t in o["taches"] for x in t.get("outils", [])}),
                   "responsibility_refs": o.get("responsabilites", []), "requester_role_ref": o["responsable"], "verifier_role_ref": o["verificateur"], "deadline_utc": o.get("echeance"), "document_state": "PROPOSED", "required_capability_refs": [], **q(o["ref"])})
        ts += [{"task_ref": tr(t["ref"]), "mission_ref": m, "task_kind": t.get("nature", "WORK"), "actor_refs": t["acteurs"], "resource_refs": t.get("outils", []), "outcome_refs": ["outcome:" + tr(t["ref"])[5:]]} for t in o["taches"]]
        ds += [{"dependency_ref": f"dependency:{tr(t['ref'])[5:]}-{x}", "mission_ref": m, "from_task_ref": tr(t["ref"]), "to_task_ref": tr(x), "kind": "SEQUENTIAL"} for t in o["taches"] for x in t.get("apres", [])]
        sp.append({"policy_ref": "policy:" + m[8:], "organization_ref": org, "mission_ref": m, "role_a_ref": "REQUESTER", "role_b_ref": "VERIFIER", "rule": "MUST_DIFFER", "evidence_refs": ["evidence:declaration-accueil"]})
    for g in d["delegations"]:
        rec = next(a for a in aff if a["actor_ref"] == g["a"])
        dl.append({"delegation_ref": g["ref"], "organization_ref": org, "mission_ref": "mission:" + g["objectif"].split(":")[-1], "assignor_ref": g["de"], "delegatee_ref": g["a"], "assignment_ref": rec["assignment_ref"], "function_ref": rec["function_ref"], "scope_refs": ["scope:org"], "resource_refs": rec["resource_refs"], "operation_refs": g.get("operations", ["operation:lecture"]), "limits": g.get("limites", ["limit:read-only"]),
                   "conditions": [], "parent_mandate_ref": g.get("mandat"), "subdelegation_requested": False, "valid_from_utc": g.get("depuis", at), "expires_utc": g["expire"], "verification_state": "DECLARED", "evidence_refs": ["evidence:declaration-accueil"]})
    b4 = build_mission_delegation_extension(company_model_snapshot=c1, actor_assignment_extension=b2, organization_lifecycle_extension=b3, missions=ms, tasks=ts, dependencies=ds, capability_claims=[], delegation_candidates=dl, separation_policies=sp,
                                            resource_observations=[{"observation_ref": "observation:" + o["ref"].replace(":", "-"), "resource_ref": o["ref"], "status": "SHARED_DECLARED", "capacity_value": o["capacite"], "capacity_unit": o["unite"], "valid_from_utc": at, "valid_to_utc": o.get("jusqu_a", "2030-01-01T00:00:00Z"), "evidence_refs": ["evidence:" + o["ref"].replace(":", "-")]} for o in d["outils"]])
    return {"schema": "P1_PRODUCT_ADMIN_DATA_V1", "company_model_snapshot": c1, "actor_assignment_extension": b2, "organization_lifecycle_extension": b3, "mission_extension": b4}


def principal(org: str, acteur: str) -> str:
    return f"principal:{org.split(':')[1]}:{acteur.split(':')[1]}"


CONSERVEES = ("donnees_confiees", "contraintes", "autorisations", "interdictions", "retrait")


def accueillir(s, d: dict) -> dict:
    """Geste de l'exploitant du poste. Rejouable après une interruption : ce qui est déjà fait à l'identique n'est pas refait, ce qui diffère est refusé."""
    v = verifier(d)
    if not v["recevable"]:
        raise Refus("ACCUEIL_REFUSE", 400, v["erreurs"])
    org, e = d["organisation"], s.espace(d["organisation"], "operateur:local")
    corps = {"declaration_sha256": N._sha(d), "etat": "ACCUEILLIE", **{k: copy.deepcopy(d[k]) for k in CONSERVEES}, "objectifs": {("mission:" + o["ref"].split(":")[-1]): {"texte": o.get("texte"), "critere": o.get("critere")} for o in d["objectifs"]}}
    a = e.trouver("accueil", "accueil")
    if a and a["version"] == 1 and a["corps"]["declaration_sha256"] != corps["declaration_sha256"]:
        raise Refus("ORGANISATION_DEJA_ACCUEILLIE", 409, "modifier par organisation.evoluer ou accueil.reviser")
    if a and a["corps"]["etat"] == "RETIREE":
        raise Refus("ORGANISATION_RETIREE", 409)
    native = compiler(d)
    for x in d["acteurs"]:
        p = principal(org, x["ref"])
        if e.trouver("client", p) is None:
            s.inscrire(org, p, x["ref"], x.get("droits", ["LIRE"]))
    chef = next(x["ref"] for x in d["acteurs"] if "ORGANISER" in x.get("droits", []) and x["genre"] == "NATURAL_PERSON")
    if e.trouver("organisation", "organisation") is None:
        s.appeler(s.operateur(org, chef), "organisation.deposer", {"organisation": native})
    if a is None:
        e.ecrire("accueil", "accueil", corps, attendu=0)
    if e.trouver("progression", "progression") is None:
        e.ecrire("progression", "progression", {"palier": 0, "etat": "OUVERT", "depuis": s._at(), "preuves": [], "histoire": [{"a": s._at(), "geste": "ACCUEIL", "palier": PALIERS[0], "par": "operateur:local"}]}, attendu=0)
        e.journaliser({"authentification": "OPERATEUR_LOCAL", "action": "accueil.accueillir", "objet": org, "resultat": "OK", "detail": corps["declaration_sha256"]})
    return {"organisation": org, "etat": "ACCUEILLIE", "palier": PALIERS[0], "signalements": v["signalements"], "missions_declarees": len(d["objectifs"]), **AUTORITE}


def identites(s, q, e) -> dict:
    """Trois colonnes qui ne se déduisent pas l'une de l'autre."""
    org, at = s._org(e)["corps"]["organisation"], s._at()
    from obsidia_p1_business_domains_v1 import _affectations
    aff, clients = _affectations(org, at), {c["corps"]["acteur"]: c for c in e.lister("client")}
    vus = {x["acteur"] for x in e.journal() if x["action"] == "session.ouvrir" and x["resultat"] == "OK"} | {x["objet"] for x in e.journal() if x["action"] == "session.ouvrir" and x["resultat"] == "OK"}
    out = {}
    for a in org["actor_assignment_extension"]["actors"]:
        c = clients.get(a["actor_ref"])
        out[a["actor_ref"]] = {"genre": a["actor_kind"], "identite_declaree": a["identity_ref"], "authentifiee": "CLE_DE_LABORATOIRE" if c and c["ref"] in vus else "NON", "identite_civile": "NON_ETABLIE",
                               "autorite_reconnue_dans_le_service": {"droits": c["corps"]["droits"] if c and c["corps"]["etat"] == "ACTIF" else [], "mandats": sorted({x["mandate_ref"] for x in aff if x["actor_ref"] == a["actor_ref"] and x.get("mandate_ref")})}, "autorite_souveraine": "AUCUNE"}
    return {"identites": out, "regle": "déclarée ≠ authentifiée ≠ autorité reconnue ; aucune ne vaut identité civile ni autorité souveraine"}


def lire_accueil(s, q, e) -> dict:
    a = e.lire("accueil", "accueil")
    return {"version": a["version"], **a["corps"]}


def reviser(s, q, e, motif, contraintes=None, autorisations=None, interdictions=None, donnees_confiees=None):
    """Un besoin ou une contrainte change : nouvelle version, l'ancienne reste lisible. Les preuves de palier antérieures ne valent plus pour franchir la suite."""
    a = e.lire("accueil", "accueil")
    if a["corps"]["etat"] != "ACCUEILLIE":
        raise Refus("ORGANISATION_RETIREE", 409)
    neuf = {k: v for k, v in (("contraintes", contraintes), ("autorisations", autorisations), ("interdictions", interdictions), ("donnees_confiees", donnees_confiees)) if v is not None}
    if not neuf:
        raise Refus("RIEN_A_REVISER", 400)
    if any(x.get("personnelles") is not False for x in neuf.get("donnees_confiees", [])):
        raise Refus("DONNEES_PERSONNELLES_NON_ADMISES_EN_LABORATOIRE", 400)
    r = e.ecrire("accueil", "accueil", {**a["corps"], **neuf, "motif": str(motif)[:300]}, attendu=a["version"])
    return {"version": r["version"], "missions_a_revoir": s._missions_a_revoir(e, s._org(e)["corps"]["organisation"])}


def retirer(s, q, e, motif):
    """Sortie de l'organisation : plus aucune étape ne s'exécute, les accès se ferment, ce qui doit être restitué est nommé. L'historique reste, et cela se dit."""
    s._humain(q)
    a = e.lire("accueil", "accueil")
    if a["corps"]["etat"] == "RETIREE":
        raise Refus("ORGANISATION_RETIREE", 409)
    e.ecrire("accueil", "accueil", {**a["corps"], "etat": "RETIREE", "motif": str(motif)[:300], "retiree_a": s._at()}, attendu=a["version"])
    for c in e.lister("client"):
        if c["corps"]["etat"] == "ACTIF":
            e.ecrire("client", c["ref"], {**c["corps"], "etat": "RETIRE"}, attendu=c["version"])
    return {"etat": "RETIREE", "a_restituer": {"conditions": a["corps"]["retrait"], "donnees_confiees": [{k: x.get(k) for k in ("ref", "retrait")} for x in a["corps"]["donnees_confiees"]], "missions": [m["ref"] for m in e.lister("mission")]},
            "limite": "l'historique du service est immuable : l'effacement demande de supprimer la base de cette organisation, geste de l'exploitant ; c'est pourquoi aucune donnée personnelle n'est admise"}


# ───────────── O04 : paliers ─────────────
def droits(e, t: dict) -> list[str]:
    """Appelé pour chaque étape, à la création, à la reprise et avant l'exécution. Une organisation qui n'est pas entrée par l'accueil n'est pas concernée."""
    a = e.trouver("accueil", "accueil")
    if a is None:
        return []
    c, f, out = a["corps"], t["fonction"], []
    x = t.get("entree") or {}
    op = f"{x.get('domaine')}:{x.get('operation')}" if f == "metier.operer" else None
    if c["etat"] != "ACCUEILLIE":
        return ["ORGANISATION_RETIREE"]
    if any(i.get("fonction") == f or (op and i.get("operation") == op) for i in c["interdictions"]):
        out.append("INTERDIT_PAR_L_ORGANISATION:" + (op or f))
    if c["autorisations"] and f not in c["autorisations"]:
        out.append("NON_AUTORISE_PAR_L_ORGANISATION:" + f)
    for k in c["contraintes"]:
        if k.get("outil") in (t.get("ressources") or {}) and t["ressources"][k["outil"]]["quantite"] > k.get("au_plus", float("inf")):
            out.append("CONTRAINTE_DEPASSEE:" + k["ref"])
    if p := e.trouver("progression", "progression"):
        if p["corps"]["etat"] == "SUSPENDU":
            out.append("EXPLOITATION_SUSPENDUE")
        if NIVEAU.get(f, len(PALIERS)) > p["corps"]["palier"]:                 # une fonction inconnue de cette table exige plus que le dernier palier
            out.append(f"PALIER_INSUFFISANT:{f}:{PALIERS[min(NIVEAU.get(f, 6), 6)]}")
    return out


def _preuve(s, e, p: dict, ref: str) -> list[str]:
    """Ce qui manque à cette mission pour franchir le palier courant."""
    m, ko, n = e.lire("mission", ref)["corps"], [], p["palier"]
    if m["etat"] not in ("TERMINEE", "CLOTUREE"):
        ko.append("MISSION_NON_TERMINEE:" + m["etat"])
    faites = [t for t in m["workflow"]["etapes"] if (m["resultats"].get(t["id"]) or {}).get("etat") == "FAITE"]
    if not any(NIVEAU.get(t["fonction"], 99) == n for t in faites):
        ko.append("AUCUNE_ETAPE_DU_PALIER:" + PALIERS[n])
    if any((r or {}).get("etat") not in ("FAITE", "IGNOREE") for r in m["resultats"].values()):
        ko.append("ETAPE_EN_ECHEC")
    seuil = max(p["depuis"], e.lire("accueil", "accueil")["a"])
    oks = [d["corps"] for d in e.lister("demande") if d["corps"]["mission_ref"] == ref and (d["corps"].get("decision") or {}).get("choix") == "APPROUVER" and d["corps"]["etat"] in ("APPROUVEE", "APPLIQUEE")]
    if not oks:
        ko.append("AUCUNE_APPROBATION_HUMAINE")
    elif max(d["decision"]["a"] for d in oks) < seuil:
        ko.append("PREUVE_ANTERIEURE_AU_PALIER_OU_A_LA_DERNIERE_REVISION")
    if ref in {x["mission"] for x in p["preuves"] if x["palier"] == PALIERS[n]}:
        ko.append("PREUVE_DEJA_UTILISEE")
    return ko


def _prog(e):
    p = e.lire("progression", "progression")
    return p, copy.deepcopy(p["corps"])


def _noter(s, e, q, p, c, geste, **x):
    c["histoire"].append({"a": s._at(), "geste": geste, "palier": PALIERS[c["palier"]], "par": q.acteur, **x})
    r = e.ecrire("progression", "progression", c, attendu=p["version"])
    return {"palier": PALIERS[c["palier"]], "etat": c["etat"], "version": r["version"], **AUTORITE}


def progression(s, q, e) -> dict:
    c = _prog(e)[1]
    n = c["palier"]
    return {"palier": PALIERS[n], "etat": c["etat"], "depuis": c["depuis"], "fonctions_ouvertes": sorted(f for f, v in NIVEAU.items() if v <= n), "suivant": PALIERS[n + 1] if n < 6 else None, "histoire": c["histoire"], "preuves": c["preuves"],
            "pour_passer": ["une mission terminée comprenant une étape de ce palier", "approuvée par une personne qui ne l'a pas demandée", "après l'entrée dans le palier et après la dernière révision des contraintes"] if n < 6 else ["décision du Fondateur et qualifications indépendantes : hors de ce service"], **AUTORITE}


def passer(s, q, e, mission_ref):
    p, c = _prog(e)
    if c["etat"] != "OUVERT":
        raise Refus("EXPLOITATION_SUSPENDUE", 409)
    if c["palier"] >= len(PALIERS) - 1:
        raise Refus("DECISION_DU_FONDATEUR_REQUISE", 403, "aucun palier de ce service n'autorise une exploitation réelle")
    if ko := _preuve(s, e, c, mission_ref):
        raise Refus("PALIER_NON_FRANCHI", 409, ko)
    c["preuves"].append({"palier": PALIERS[c["palier"]], "mission": mission_ref, "a": s._at(), "organisation_version": s._org(e)["version"], "accueil_version": e.lire("accueil", "accueil")["version"]})
    c.update(palier=c["palier"] + 1, depuis=s._at())
    return _noter(s, e, q, p, c, "PASSAGE", mission=mission_ref)


def revenir(s, q, e, palier, motif):
    p, c = _prog(e)
    if palier not in PALIERS or PALIERS.index(palier) >= c["palier"]:
        raise Refus("RETOUR_INVALIDE", 400)
    c.update(palier=PALIERS.index(palier), depuis=s._at())
    return _noter(s, e, q, p, c, "RETOUR", motif=str(motif)[:300])


def suspendre(s, q, e, motif):
    p, c = _prog(e)
    if c["etat"] == "SUSPENDU":
        raise Refus("DEJA_SUSPENDU", 409)
    c["etat"] = "SUSPENDU"
    return _noter(s, e, q, p, c, "SUSPENSION", motif=str(motif)[:300])


def rouvrir(s, q, e, motif):
    """La personne qui rouvre n'est pas celle qui a suspendu."""
    s._humain(q)
    p, c = _prog(e)
    if c["etat"] != "SUSPENDU":
        raise Refus("NON_SUSPENDU", 409)
    if next(h for h in reversed(c["histoire"]) if h["geste"] == "SUSPENSION")["par"] == q.acteur:
        raise Refus("SEPARATION_DES_ROLES", 403)
    c["etat"] = "OUVERT"
    return _noter(s, e, q, p, c, "REPRISE", motif=str(motif)[:300])


OPERATIONS = {
    "accueil.lire": (lire_accueil, "LIRE", (), ()), "accueil.identites": (identites, "LIRE", (), ()),
    "accueil.reviser": (reviser, "ORGANISER", ("motif",), ("contraintes", "autorisations", "interdictions", "donnees_confiees")), "accueil.retirer": (retirer, "ORGANISER", ("motif",), ()),
    "progression.lire": (progression, "LIRE", (), ()), "progression.passer": (passer, "PILOTER", ("mission_ref",), ()), "progression.revenir": (revenir, "PILOTER", ("palier", "motif"), ()),
    "progression.suspendre": (suspendre, "AVISER", ("motif",), ()), "progression.rouvrir": (rouvrir, "APPROUVER", ("motif",), ())}


# ───────────── O03 : diagnostic initial ─────────────
def diagnostiquer(e: dict, ctx: dict) -> dict:
    """`diagnostic.initial` : état initial déclaré → structure, charges, insuffisances, risques, quatorze domaines, propositions comparables. Ce qui n'a pas été fourni est nommé, jamais deviné."""
    import obsidia_p1_business_apps_v1 as A
    import obsidia_p1_domain_optimization_v1 as OP
    import obsidia_product_structural_optimization_v1 as O
    from obsidia_p1_business_domains_v1 import _affectations
    if set(e) - {"processus", "incidents", "optimisations", "besoins_outils", "outils_disponibles", "origine"} or e.get("origine") not in ("DECLAREE", "OBSERVEE", "FICTIVE") or not e.get("processus"):
        raise ValueError("ETAT_INITIAL_ILLISIBLE")
    org, at, ps = ctx["org"], ctx["at"], e["processus"]
    ac, aff = org["actor_assignment_extension"], _affectations(org, at)
    actifs, src = {a["actor_ref"] for a in aff}, ["declaration:etat-initial"]
    cap = {o["resource_ref"]: (o["capacity_value"], o["capacity_unit"]) for o in org["mission_extension"]["resource_observations"]}
    if x := sorted({p["domaine"] for p in ps} - set(OP.DOMAINES)):
        raise ValueError("DOMAINE_INCONNU:" + ",".join(x))
    tid = lambda p, t: f"{p['ref']}/{t}"  # noqa: E731
    if x := [tid(p, a) for p in ps for t in p["etapes"] for a in t.get("apres", []) if a not in {y["ref"] for y in p["etapes"]}]:
        raise ValueError("DEPENDANCE_INCONNUE:" + ",".join(x))
    tenants = {r["responsibility_ref"]: sorted({a["actor_ref"] for a in aff if r["responsibility_ref"] in a["responsibility_refs"]}) for r in ac["responsibilities"]}
    ent = [{"id": "ressource:" + r, "kind": "resource", "availability": "AVAILABLE" if v[0] > 0 else "UNAVAILABLE", "source_refs": src} for r, v in cap.items()] + [{"id": r, "kind": "responsibility", "assignee": (t or [None])[0], "source_refs": src} for r, t in tenants.items()]
    rel, porteurs, charge = [], {}, {}
    for p in ps:
        for t in p["etapes"]:
            ent.append({"id": tid(p, t["ref"]), "kind": "task", "status": "READY" if t["acteur"] in actifs and t.get("outil") in {None, *cap} else "BLOCKED", "source_refs": src})
            rel += [{"source": tid(p, t["ref"]), "target": tid(p, a), "kind": "DEPENDS_ON", "source_ref": src[0]} for a in t.get("apres", [])]
            porteurs.setdefault(p["ref"], set()).add(t["acteur"])
            if t.get("outil") in cap:
                rel.append({"source": tid(p, t["ref"]), "target": "ressource:" + t["outil"], "kind": "DEPENDS_ON", "source_ref": src[0]})
            for k in ("acteur:" + t["acteur"], "outil:" + str(t.get("outil"))):
                charge[k] = round(charge.get(k, 0) + t["duree_h"] * p.get("fois_par_semaine", 1), 2)
    a = O.analyze_structure({"scope": "diagnostic-initial", "entities": ent, "relations": rel, "similarity_groups": [], "facts": []})
    if a["status"] != "ANALYZED":
        raise ValueError("MODELE_REFUSE:" + str(a)[:160])
    ris, props = [], []
    risque = lambda code, sujets, preuve, nature="DECLARE": ris.append({"id": f"risque-{len(ris) + 1}", "code": code, "sujets": sujets, "preuve": preuve, "nature": nature})  # noqa: E731

    def prop(fin, objectif, mesure, depart, cible, sens, preuves, nature, limites, sujets):
        props.append({"id": f"{fin.lower()}-{sum(p['finalite'] == fin for p in props) + 1}", "finalite": fin, "objectif": objectif, "critere": {"mesure": mesure, "depart": depart, "cible": cible, "sens": sens}, "preuves": preuves, "nature_du_gain": nature, "limites": limites, "sujets": sujets, "autorise": False})
    for f in a["findings"]:
        if f["kind"] in ("DEPENDENCY_CYCLE", "TASK_BLOCKED", "RESOURCE_UNAVAILABLE", "RESPONSIBILITY_UNASSIGNED"):
            risque(f["kind"], f.get("entities") or [f["entity"]], "analyse structurelle " + a["model_sha256"][:12], "DEDUIT")
    for p in ps:
        if len(porteurs[p["ref"]]) == 1:
            risque("PROCESSUS_PORTE_PAR_UNE_SEULE_PERSONNE", [p["ref"], *porteurs[p["ref"]]], "étapes déclarées")
    for r, t in tenants.items():
        if len(t) == 1:
            risque("RESPONSABILITE_SANS_SUPPLEANT", [r, *t], "affectations actives", "OBSERVE_DANS_LE_SERVICE")
    for r, (v, u) in cap.items():
        if (h := charge.get("outil:" + r, 0)) > 35 * v:
            risque("OUTIL_SATURE", [r], f"{h} h par semaine demandées pour {35 * v} h disponibles ({v} {u}, 35 h chacun, hypothèse)", "ESTIME")
    for i in e.get("incidents") or []:
        risque("INCIDENTS_DECLARES", [i["processus"]], f"{i['nombre']} sur la période, cause {'déclarée : ' + i['cause'] if i.get('cause') else 'inconnue'}")
    g = {}
    for x in ris:
        g.setdefault(x["code"], []).append(x)
    textes = {"RESPONSIBILITY_UNASSIGNED": "donner un titulaire à chaque responsabilité", "RESPONSABILITE_SANS_SUPPLEANT": "prévoir une suppléance, avec son propre mandat", "PROCESSUS_PORTE_PAR_UNE_SEULE_PERSONNE": "répartir ou documenter les processus d'une seule personne", "DEPENDENCY_CYCLE": "rompre les attentes circulaires",
              "TASK_BLOCKED": "rendre chaque étape exécutable par une personne active, avec un outil déclaré", "RESOURCE_UNAVAILABLE": "rétablir ou remplacer l'outil indisponible", "INCIDENTS_DECLARES": "examiner la cause des incidents avant de changer le processus", "OUTIL_SATURE": "ramener la charge de l'outil sous sa capacité"}
    for code, xs in g.items():
        prop("GOUVERNER", textes[code], code.lower(), len(xs), 0, "min", [x["id"] for x in xs], "A_MESURER", ["la correction appartient à l'organisation", "le nombre de départ vient de la déclaration"], sorted({y for x in xs for y in x["sujets"]}))
    dom = {}
    for d in OP.DOMAINES:
        c, n = (e.get("optimisations") or {}).get(d), sum(p["domaine"] == d for p in ps)
        if not c:
            dom[d] = {"etat": "PROCESSUS_DECLARES_SANS_MESURE" if n else "NON_ETABLI", "processus": n, "manque": ["tables", "indicateurs", "contraintes", "leviers"]}
            continue
        try:
            r = OP.derouler(c)["restitution"]
        except (OP.OptimisationRefusee, OP.MD.MetierRefuse) as exc:
            dom[d] = {"etat": "DONNEES_REFUSEES", "processus": n, "manque": [str(exc)[:160]]}
            continue
        dom[d] = {"etat": "ETUDIE", "processus": n, "initial": r["initial"], "verdict": r["verdict"], "propositions": len(r["a_relire"]), "refusees": len(r["refusees"])}
        for nom, v in r["a_relire"].items():
            k = next((k for k in v["ameliore"]), next(iter(v["effets"])))
            x = v["effets"][k]
            prop("OPTIMISER", c["objectif"], f"{d}:{k}", x["avant"], x["apres"], c["indicateurs"][k]["sens"], [f"calcul {nom} sur les tables fournies ({v['controle']})"], x["nature"], [f"dégrade : {', '.join(v['degrade'])}" if v["degrade"] else "aucun indicateur suivi ne se dégrade", "gain calculé, non observé dans l'organisation"], sorted(v["choix"]))
    for b in e.get("besoins_outils") or []:
        r = A.choisir(b["modele"], e.get("outils_disponibles") or [])
        prop("CONSTRUIRE", b["objectif"], "essais du contrat réussis", 0, len(A.cas(b["modele"])) if r["voie"] != "IMPOSSIBLE" else None, "max", [f"voie {r['voie']} : {str(r.get('motif'))[:160]}"], "A_QUALIFIER", ["outil à construire puis à essayer dans le bac à sable" if r["voie"] != "IMPOSSIBLE" else "hors de ce que P1 sait construire"], [b["ref"]])
        props[-1]["voie"] = r["voie"]
    s = {"schema": "P1_DIAGNOSTIC_INITIAL_V1", "a": at, "origine_des_donnees": e["origine"], "modele_sha256": a["model_sha256"], "processus": {p["ref"]: {"domaine": p["domaine"], "etapes": len(p["etapes"]), "personnes": len(porteurs[p["ref"]]), "heures_par_semaine": round(sum(t["duree_h"] for t in p["etapes"]) * p.get("fois_par_semaine", 1), 2)} for p in ps},
         "capacites": {r: {"valeur": v, "unite": u, "charge_h_par_semaine": charge.get("outil:" + r, 0)} for r, (v, u) in cap.items()}, "charge_des_personnes_h": {k[7:]: v for k, v in charge.items() if k.startswith("acteur:")}, "constats": {k: sum(f["kind"] == k for f in a["findings"]) for k in sorted({f["kind"] for f in a["findings"]})},
         "risques": ris, "domaines": dom, "insuffisances": [f"{d} : {v['etat']}, manque {', '.join(v['manque'])}" for d, v in dom.items() if v.get("manque")], "propositions": props, "classement": None, "classement_motif": "les critères ne sont pas dans la même unité ; l'organisation choisit", **AUTORITE}
    return {"conforme": True, "raisons": [], "sortie": s}


FONCTIONS = {"diagnostic.initial": diagnostiquer}
