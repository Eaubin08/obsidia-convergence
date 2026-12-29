"""GOUVERNER dans la durée (P1-METADATA-04) : cohérence d'une organisation d'une période à la suivante.

NON SOUVERAIN. Aucune architecture nouvelle : BUILD02/03/04 et les organes constitutionnels natifs sont composés. BUILD04 laissait l'impact indirect
« NOT_COMPUTED : requires a joined projection » ; `evolution` réalise cette projection conjointe. Les règles propres à P1 sont marquées « règle de laboratoire » :
elles arrêtent la chaîne pour relecture, elles ne disent rien du droit applicable.
"""
from __future__ import annotations

import copy
import json
from pathlib import Path

import obsidia_p1_native_organs_v1 as N

_CLES = ("actor_ref", "function_ref", "unit_ref", "lifecycle_state", "valid_from_utc", "expires_utc", "responsibility_refs", "resource_refs", "scope_refs", "mandate_ref")


def _b3():
    import obsidia_product_organization_lifecycle_v1 as B3
    return B3


def _affectations(org: dict, at: str) -> list[dict]:
    from obsidia_product_organization_assignments_v1 import build_organization_actor_assignment_profile
    p = build_organization_actor_assignment_profile(company_model_snapshot=org["company_model_snapshot"], actor_assignment_extension=org["actor_assignment_extension"], reference_time_utc=at)
    return p["assignments"]


def _actives(lignes: list[dict]) -> list[dict]:
    return [a for a in lignes if a.get("temporal_status") == "IN_EFFECT_AS_DECLARED" and a.get("lifecycle_state") == "DECLARED_ACTIVE"]


def materialiser(org: dict, at: str, *, missions: dict | None = None, transitions: list | None = None) -> dict:
    """Organisation de la période suivante : la projection BUILD03 devient la déclaration BUILD02, relue et rescellée par les constructeurs natifs. Rien n'est activé."""
    from obsidia_product_mission_delegation_review_v1 import _FIELDS, build_mission_delegation_extension
    from obsidia_product_organization_assignments_v1 import _RECORD_FIELDS, build_organization_actor_assignment_extension
    B3 = _b3()
    c1, ac = org["company_model_snapshot"], org["actor_assignment_extension"]
    p = B3.project_organization_change(company_model_snapshot=c1, actor_assignment_extension=ac, organization_lifecycle_extension=org["organization_lifecycle_extension"], reference_time_utc=at)
    if p["status"] != "PROJECTED_CANDIDATE":
        raise ValueError("PROJECTION_REFUSEE:" + ",".join(sorted({d["code"] for d in p["diagnostics"] if d["category"] == "ERROR"})))
    garder = lambda k, xs: [{c: v for c, v in x.items() if c in _RECORD_FIELDS[k]} for x in xs]  # noqa: E731
    corps = {k: garder(k, ac[k]) for k in ("actors", "units", "responsibilities", "resources", "relations", "expected_functions")}
    connues = {u["unit_ref"] for u in corps["units"]}
    corps["units"] += garder("units", [{**u, "owner_organization_ref": c1["organization_id"]} for u in p["units"] if u["unit_ref"] not in connues])
    b02 = build_organization_actor_assignment_extension(company_model_snapshot=c1, assignments=garder("assignments", p["assignments"]), **corps)
    unites = {u["unit_ref"]: u for u in org["organization_lifecycle_extension"]["units"]}
    for u in p["units"]:                                                     # état et bornes issus de la projection, le reste de la déclaration précédente
        unites[u["unit_ref"]] = {**{k: v for k, v in u.items() if k in ("unit_ref", "unit_kind", "label_ref", "claim_state", "provenance_refs", "evidence_refs")}, **unites.get(u["unit_ref"], {}), **{k: u[k] for k in ("state", "valid_until_utc", "valid_from_utc") if u.get(k)}}
    b03 = B3.build_organization_lifecycle_extension(company_model_snapshot=c1, actor_assignment_extension=b02, units=unites.values(), relations=org["organization_lifecycle_extension"]["relations"], transitions=transitions or [])
    m = {k: copy.deepcopy(org["mission_extension"][k]) for k in _FIELDS}
    m.update(missions or {})
    return {**{k: v for k, v in org.items() if k not in ("actor_assignment_extension", "organization_lifecycle_extension", "mission_extension")}, "actor_assignment_extension": b02, "organization_lifecycle_extension": b03,
            "mission_extension": build_mission_delegation_extension(company_model_snapshot=c1, actor_assignment_extension=b02, organization_lifecycle_extension=b03, **m)}


def historique(transitions: list[dict]) -> dict:
    return _b3().build_documentary_history({"transitions": transitions})


# ───────────── organes ajoutés à la chaîne ─────────────
def evolution(prec: dict, org: dict, at: str) -> dict:
    """Projection BUILD03 de la période précédente, confrontée à l'organisation présentée, puis jointe aux missions BUILD04."""
    B3 = _b3()
    avant = prec["organisation"]
    p = B3.project_organization_change(company_model_snapshot=avant["company_model_snapshot"], actor_assignment_extension=avant["actor_assignment_extension"], organization_lifecycle_extension=avant["organization_lifecycle_extension"], reference_time_utc=at)
    raisons = ["TRANSITION_REFUSEE:" + d["code"] + ":" + str(d["object_ref"]) for d in p["diagnostics"] if d["category"] == "ERROR"]
    cle = lambda a: {k: sorted(a[k]) if isinstance(a.get(k), list) else a.get(k) for k in _CLES}  # noqa: E731
    projete, declare = {a["assignment_ref"]: a for a in p["assignments"]}, {a["assignment_ref"]: a for a in _affectations(org, at)}
    raisons += ["CHANGEMENT_NON_DECLARE:" + r for r in sorted(set(projete) | set(declare)) if r not in projete or r not in declare or cle(projete[r]) != cle(declare[r])]
    fermees = {u["unit_ref"] for u in p["units"] if u.get("state") == "CLOSED_DECLARED"}
    reouvertes = sorted(fermees - {u["unit_ref"] for u in org["organization_lifecycle_extension"]["units"] if u["state"] == "CLOSED_DECLARED"})
    raisons += ["SERVICE_FERME_PRESENTE_COMME_OUVERT:" + x for x in reouvertes]
    # histoire documentaire : les entrées passées doivent être le début exact de la chaîne présente
    h0, h1 = historique(prec["transitions"]), historique(prec["transitions"] + org["organization_lifecycle_extension"]["transitions"])
    if prec.get("tete") and prec["tete"] != h0["head_hash"]:
        raisons.append("HISTOIRE_ALTEREE")
    if [e["entry_hash"] for e in h1["entries"][:len(h0["entries"])]] != [e["entry_hash"] for e in h0["entries"]]:
        raisons.append("HISTOIRE_REECRITE:une transition antidatée s'insère dans le passé")
    # projection conjointe : missions et délégations relues avec les affectations de la période
    e, prof = N.dossiers_missions(org, at)
    actifs = {a["actor_ref"] for a in _actives(list(declare.values()))}
    impacts, mi = [], org["mission_extension"]
    from obsidia_product_mission_delegation_review_v1 import analyze_mission_change_impact
    changes = {x[c]["actor_ref"] for x in p["before_after"]["assignments"]["modified"] for c in ("before", "after")} | {x["value"]["actor_ref"] for x in p["before_after"]["assignments"]["added"]}
    for x in analyze_mission_change_impact(prof, changed_actor_refs=changes, changed_unit_refs=fermees)["direct_impacts"]:
        impacts.append("MISSION_A_REVOIR:" + x["mission_reference"])
    if prof["status"] == "BOUND_DECLARATIVE_REVIEW":
        for m in mi["missions"]:
            if m.get("document_state") in ("CLOSED_DECLARED", "ARCHIVED_DOCUMENTARY"):
                continue
            if m.get("unit_ref") in fermees:
                raisons.append(f"MISSION_DANS_UN_SERVICE_FERME:{m['mission_ref']}")
            if m.get("lead_actor_ref") and m["lead_actor_ref"] not in actifs:
                raisons.append(f"MISSION_SANS_RESPONSABLE_ACTIF:{m['mission_ref']}")
            raisons += [f"TACHE_SANS_ACTEUR_ACTIF:{t['task_ref']}" for t in mi["tasks"] if t["mission_ref"] == m["mission_ref"] and t.get("actor_refs") and not actifs & set(t["actor_refs"])]
        etat = {d["delegation_reference"]: d["temporal_status"] for d in prof["delegation_reviews"]}
        for d in mi["delegation_candidates"]:
            if etat.get(d["delegation_ref"]) == "IN_EFFECT_AS_DECLARED" and not {d["assignor_ref"], d["delegatee_ref"]} <= actifs:
                raisons.append("DELEGATION_SANS_PARTIE_ACTIVE:" + d["delegation_ref"])
    natifs = p["impact_analysis"].get("impacts", [])
    signal = sorted({f"{i['code']}:{i['object_ref']}" for i in natifs if i["impact_type"] == "DIRECT"} | set(impacts))
    return N._e("EVOLUTION DE L'ORGANISATION", f"{len(p['applied_transition_refs'])} transition(s) projetée(s) et retrouvée(s)" if not raisons else "REFUS", "cycle de vie et missions (BUILD03 + BUILD04)", "project_organization_change + build_documentary_history + build_mission_delegation_review_profile + analyze_mission_change_impact",
                not raisons, raisons=raisons, signalements=signal, transitions=p["applied_transition_refs"], projection_conjointe="CALCULEE", tete_historique=h1["head_hash"], missions=len(mi["missions"]),
                regles="règles de laboratoire P1 : responsable, exécutant et parties d'une délégation doivent avoir une affectation active")


def obligations(prec: dict, org: dict, at: str, juridiction: str) -> dict:
    """Article 66 : aucune responsabilité tenue à la période précédente ne disparaît lors du changement."""
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    tenues = lambda o, t: sorted({r for a in _actives(_affectations(o, t)) for r in a["responsibility_refs"]})  # noqa: E731
    sujet = org["actor_assignment_extension"]["organization_id"]
    src = {"subject_ref": sujet, "version_ref": "version:" + N._sha(prec["organisation"])[:16], "obligation_refs": tenues(prec["organisation"], prec["at"])}
    dst = {"subject_ref": sujet, "version_ref": "version:" + N._sha(org)[:16], "obligation_refs": tenues(org, at), "effect_refs": ["effect:aucun"], "predecessor_state_sha256": J._canonical_record_sha256(src)}
    if src["version_ref"] == dst["version_ref"]:
        return N._e("CONTINUITE DES OBLIGATIONS", "INCHANGEE", "migration des obligations (article 66)", "prepare_ + verify_article66_obligation_migration_candidate", True, obligations=src["obligation_refs"])
    decl = {r["responsibility_ref"]: r for r in prec["organisation"]["actor_assignment_extension"]["responsibilities"]}
    rec = [{"obligation_ref": r, "source_ref": "declaration:" + r, "source_sha256": N._sha(decl.get(r, r)), "jurisdiction_ref": juridiction, "provenance_ref": "p1:organisation"} for r in src["obligation_refs"]]
    t = J.prepare_article66_obligation_migration_candidate(transition_ref="transition:" + dst["version_ref"][8:], subject_ref=sujet, source_version_ref=src["version_ref"], target_version_ref=dst["version_ref"], jurisdiction_ref=juridiction,
                                                           authority_request_ref="authority:a-saisir", source_state=src, target_state=dst, obligation_records=rec, evidence_refs=["evidence:periode-precedente"], condition_refs=["condition:relecture-humaine"], effect_refs=["effect:aucun"])
    v = J.verify_article66_obligation_migration_candidate(transition=t, source_state=src, target_state=dst) if t.get("transition_sha256") else t
    ok = v["status"] == "OBLIGATION_CONTINUITY_LOCALLY_VERIFIED_UNAUTHENTICATED"
    return N._e("CONTINUITE DES OBLIGATIONS", v["status"] if ok else "REFUS", "migration des obligations (article 66)", "prepare_ + verify_article66_obligation_migration_candidate", ok, conservees=v.get("obligations_preserved"), ajoutees=v.get("new_obligations_added"),
                raisons=[] if ok else [str(v.get("reason")), *("OBLIGATION_SANS_TITULAIRE:" + x for x in sorted(set(src["obligation_refs"]) - set(dst["obligation_refs"])))], recue_en_droit=False)


def decisions_internes(ctx: dict) -> list[dict]:
    """Décision d'organisation bornée à sa propre juridiction, et départ d'un acteur : accès de fonction à retirer, biens distingués, rien d'exécuté."""
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    et = []
    for d in ctx.get("decisions_internes", []):
        m = J.prepare_organization_jurisdiction(**d["mandat"])
        r = J.evaluate_organization_decision(mandate=m, **d["decision"]) if m.get("schema") else m
        ok = r["status"] == "ORGANIZATION_SCOPE_MATCH_CANDIDATE_NOT_AUTHORIZED"
        et.append(N._e("DECISION INTERNE", r["status"] if ok else "REFUS", "juridiction d'organisation", "prepare_organization_jurisdiction + evaluate_organization_decision", ok, operation=d["decision"]["operation"], raisons=[] if ok else [r.get("reason")]))
    for d in ctx.get("departs", []):
        r = J.prepare_jurisdiction_exit(**d)
        ok = r.get("schema") == "OBSIDIA_JURISDICTION_EXIT_CANDIDATE_V1" and r["mutation_performed"] is False
        et.append(N._e("DEPART D'UN ACTEUR", "PLAN_DE_SORTIE_CANDIDAT" if ok else "REFUS", "sortie de juridiction", "prepare_jurisdiction_exit", ok, acces_a_retirer=r.get("function_entitlements_to_revoke"), exportes=r.get("organization_confidential_refs_exported"),
                       signalements=["PROPRIETE_DU_TRAVAIL_A_RESOUDRE:" + x for x in r.get("work_product_refs", [])], raisons=[] if ok else [r.get("reason")]))
    return et


def incidents(ctx: dict) -> list[dict]:
    """Incident : classement sans faute, chaîne causale, correction qui garde l'histoire, puis examen contradictoire où chaque partie en cause est entendue."""
    from scripts import obsidia_constitutional_jurisdiction_v1 as J
    et = []
    for i in ctx.get("incidents", []):
        ref = i["incident_ref"]
        c = J.classify_incident_candidate(incident_ref=ref, reported_class=i["classe_signalee"], evidence_state=i["etat_des_preuves"], competent_review_state=i["revue_competente"])
        k = J.evaluate_causal_responsibility(contributions=i["contributions"])
        s = J.route_incident_review_to_sigma(incident_ref=ref, subject_ref=i["sujet_ref"], evidence_refs=i["preuves"], evidence_state=i["etat_des_preuves"])
        r = J.prepare_error_correction_record(incident_ref=ref, correction_ref=i["correction_ref"], evidence_refs=i["preuves"])
        mauvais = [str(x.get("reason") or x["status"]) for x, bon in ((c, c["status"] != "HOLD"), (k, k["status"] == "CAUSAL_CHAIN_REPRESENTED_CANDIDATE"), (s, s["status"] == "INCIDENT_REVIEW_ROUTED_ADVISORY_ONLY"), (r, r["status"] == "CORRECTION_CANDIDATE_RECORDED")) if not bon]
        et.append(N._e("INCIDENT", c["status"] if not mauvais else "REFUS", "incidents et responsabilité causale", "classify_incident_candidate + evaluate_causal_responsibility + route_incident_review_to_sigma + prepare_error_correction_record", not mauvais, incident=ref,
                       raisons=mauvais, signalements=[f"INCIDENT:{ref}:{c['status']}"], faute_attribuee=c.get("fault_assigned"), sanction=c.get("sanction_selected"), histoire_effacee=r.get("historical_record_erased")))
        x = i["examen"]
        env = J.build_context_envelope(context_ref="context:" + ref, referents=x["referents"], required_axes=x["axes"])
        v = J.prepare_contextual_review(context_envelope=env, applicable_jurisdiction_ref=x.get("juridiction"), competent_authority_ref=x.get("autorite"), policy_version_ref=x.get("politique"))
        n = N.neutralite({"perspectives": x["perspectives"]})
        liees = {p["perspective_ref"] for p in x["perspectives"]["perspective_records"]}
        absentes = sorted(a for a in {y["actor_ref"] for y in i["contributions"]} if x["versions"].get(a) not in liees)
        raisons = [] if v["status"] == "CONTEXT_BOUND_REVIEW_CANDIDATE" else [str(v.get("reason") or env.get("reason"))]
        raisons += ([] if n["conforme"] else ["RESTITUTION_NON_NEUTRE:" + y for y in n["raisons"]]) + ["PARTIE_NON_ENTENDUE:" + a for a in absentes]
        et.append(N._e("EXAMEN CONTRADICTOIRE", "PREPARE, sans décision" if not raisons else "REFUS", "revue contextuelle (article 97) et neutralité (article 11)", "build_context_envelope + prepare_contextual_review + review_article11_multi_perspective_candidate", not raisons, incident=ref,
                       versions=len(liees), conflits_conserves=n.get("conflits_conserves"), raisons=raisons, decision_rendue=False, regle="règle de laboratoire P1 : toute partie de la chaîne causale a une version liée"))
    return et


def examiner(e: dict, ctx: dict) -> dict:
    """Étape `incident.examiner` : le même examen, confié à une mission. Chaque preuve NOMME une étape amont faite ; chaque version est liée mot pour mot à la restitution."""
    from obsidia_p1_workflow_functions_v1 import _champs
    _champs(e, ("incident", "sujet", "classe", "juridiction", "autorite", "politique", "preuves", "contributions", "versions"), ("correction",))
    ref, amont = "incident:" + e["incident"], ctx.get("amont") or {}
    if x := [i for i in e["preuves"] if (amont.get(i) or {}).get("etat") != "FAITE"]:
        raise ValueError("PREUVE_SANS_RESULTAT_AMONT:" + ",".join(x))
    connus = {a["actor_ref"] for a in ctx["org"]["actor_assignment_extension"]["actors"]}
    if x := sorted(({c["acteur"] for c in e["contributions"]} | set(e["versions"])) - connus):
        raise ValueError("PARTIE_INCONNUE:" + ",".join(x))
    pr = {i: "evidence:" + i + "-" + amont[i]["sortie_sha256"][:12] for i in e["preuves"]}
    noms, rec, base, texte = {}, [], [], []
    for n, (a, v) in enumerate(e["versions"].items()):
        noms[a], r = f"perspective:partie-{n}", {k: f"{k}:partie-{n}" for k in ("claim", "support", "counter", "uncertainty")}
        rec.append({"perspective_ref": noms[a], "claim_refs": [r["claim"]], "support_refs": [r["support"]], "counterargument_refs": [r["counter"]], "uncertainty_refs": [r["uncertainty"]]})
        base.append({"perspective_ref": noms[a], "ideological_label": f"label:partie-{n}", "claims": [{"claim_ref": r["claim"], "text": v["fait"], "epistemic_class": "FACT", "materiality": "CORE"}], "supports": [{"support_ref": r["support"], "text": v["appui"], "strength": "MODERATE_SYNTHETIC", "materiality": "CORE"}],
                     "counterarguments": [{"counterargument_ref": r["counter"], "text": v["objection"], "materiality": "CORE"}], "uncertainties": [{"uncertainty_ref": r["uncertainty"], "text": v["incertitude"]}]})
        texte += [f"Fait rapporté par la source {chr(65 + n)}.", v["fait"], "Élément d'appui, force déclarée en laboratoire modérée : " + v["appui"], "Contre-argument pertinent : " + v["objection"], "Incertitude explicite : " + v["incertitude"]]
    texte.append("Les rapports divergent; cette revue conserve les versions sans conclure laquelle est vraie.")
    i = {"incident_ref": ref, "classe_signalee": e["classe"], "etat_des_preuves": "PARTIAL", "revue_competente": "NOT_REVIEWED", "sujet_ref": e["sujet"], "preuves": sorted(pr.values()), "correction_ref": "correction:" + (e.get("correction") or "a-definir"),
         "contributions": [{"actor_ref": c["acteur"], "causal_role": c["role"], "evidence_refs": [pr[x] for x in c["preuves"]]} for c in e["contributions"]],
         "examen": {"axes": ["juridiction", "acteurs", "circonstances", "causalite"], "referents": {"juridiction": [e["juridiction"]], "acteurs": sorted({c["acteur"] for c in e["contributions"]}), "circonstances": [ref], "causalite": ["cause:inconnue"]}, "juridiction": e["juridiction"], "autorite": e["autorite"], "politique": e["politique"],
                    "perspectives": {"analysis_ref": "analysis:" + e["incident"], "purpose_ref": "purpose:compare-evidence", "scope_ref": "scope:" + e["incident"], "perspective_records": rec, "semantic_basis": base, "restitution": texte}, "versions": noms}}
    et = N._muet(incidents, {"incidents": [i]})
    ko = [x for y in et for x in y["raisons"]]
    return {"conforme": not ko, "raisons": ko, "sortie": {"incident": ref, "etat": [[x["etape"], x["statut"]] for x in et], "preuves": pr, "versions_entendues": sorted(noms), "restitution": texte, "cause": "INCONNUE", "faute_attribuee": False, "sanction": None, "decision_rendue": False, "suite": "une autorité compétente examine ; rien n'est tranché ici"}}


def _preuves(v) -> set[str]:
    if isinstance(v, dict):
        return {r for k, x in v.items() for r in (x if k == "evidence_refs" and isinstance(x, list) else _preuves(x))}
    return {r for x in v for r in _preuves(x)} if isinstance(v, list) else set()


def preuves_connues(prec: dict | None, org: dict, ctx: dict) -> tuple[set[str], set[str]]:
    """(connues avant, présentes maintenant)."""
    return set(prec["preuves"]) | _preuves(prec["organisation"]) if prec else set(), _preuves(org) | _preuves(ctx.get("incidents", [])) | {p for i in ctx.get("incidents", []) for p in i["preuves"]}


def conservation_des_preuves(prec: dict, org: dict, ctx: dict, base: Path) -> dict:
    """Aucune référence de preuve connue ne disparaît sans versement au registre ; registre lié à l'état et relu après écriture."""
    import obsidia_product_governed_execution_v1 as B7
    connues, presentes = preuves_connues(prec, org, ctx)
    versees = set(ctx.get("preuves_archivees", []))
    perdues = sorted(connues - presentes - versees)
    toutes = sorted(connues | presentes)
    c = B7.make_checkpoint(mission_id="preuves:" + N._sha(org)[:12], source_sha256=N._sha(org), state={"preuves": toutes})
    f = Path(base) / "preuves" / (c["checkpoint_sha256"][:16] + ".json")
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(json.dumps(c, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    v = B7.verify_checkpoint(json.loads(f.read_text(encoding="utf-8")), expected_source_sha256=N._sha(org))
    ok = not perdues and v["valid"]
    return N._e("CONSERVATION DES PREUVES", f"{len(toutes)} référence(s) conservée(s)" if ok else "REFUS", "point de contrôle (BUILD07)", "make_checkpoint + verify_checkpoint", ok, raisons=["PREUVE_PERDUE:" + x for x in perdues] + ([v["reason"]] if v["reason"] else []), archivees=sorted(versees & connues), preuves=toutes,
                limite="références conservées ; l'authenticité des pièces n'est pas établie")


def durer(org: dict, *, ctx: dict, base: Path, at: str, veut) -> list[dict]:
    """Étapes actives seulement si le contexte fournit la matière (période précédente, incident, décision, capacité)."""
    et, prec = [], ctx.get("periode_precedente")
    if prec and veut("evolution"):
        et.append(evolution(prec, org, at))
    if prec and veut("obligations"):
        et.append(obligations(prec, org, at, ctx["contexte_constitutionnel"]["jurisdiction_ref"]))
    if veut("decisions"):
        et += decisions_internes(ctx)
    if veut("incidents"):
        et += incidents(ctx)
    if prec and veut("preuves"):
        et.append(conservation_des_preuves(prec, org, ctx, base))
    if ctx.get("capacite") and veut("capacite"):
        import obsidia_p1_capacity_planning_v1 as K
        et.append(K.organe(org, ctx["capacite"], at))
    return et


def periode_suivante(org: dict, at: str, prec: dict | None, ctx: dict) -> dict:
    """Ce que la période suivante devra respecter : organisation, histoire documentaire, preuves connues."""
    tr = (prec["transitions"] if prec else []) + org["organization_lifecycle_extension"]["transitions"]
    return {"organisation": org, "at": at, "transitions": tr, "tete": historique(tr)["head_hash"], "preuves": sorted(set().union(*preuves_connues(prec, org, ctx)))}
