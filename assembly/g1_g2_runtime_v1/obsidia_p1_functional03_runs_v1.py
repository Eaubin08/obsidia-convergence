"""P1-FUNCTIONAL-03 : déroulement des campagnes de laboratoire. Rejouable : `python obsidia_p1_functional03_runs_v1.py atelier|longitudinal|epreuves|parite --dossier D [--releve R] --sortie S`.

L'arrêt est réel : les travailleurs sont des processus séparés, tués pendant une étape ; d'autres processus reprennent depuis la base. Les périodes 1 et 2 sont à l'heure du poste, les suivantes à une heure
de laboratoire décalée (dit dans chaque relevé). Seuls les processus lancés ici sont arrêtés.
"""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
if str(RUNTIME) not in sys.path:
    sys.path[:0] = [str(RUNTIME), str(RUNTIME / "scripts")]
import obsidia_p1_client_service_v1 as S  # noqa: E402
import obsidia_p1_functional03_campaign_v1 as K  # noqa: E402
import obsidia_p1_functional03_data_v1 as F  # noqa: E402
import obsidia_p1_integrated_journeys_v1 as J  # noqa: E402
import obsidia_p1_internal_pilot_v1 as IP  # noqa: E402
import obsidia_p1_organization_campaign_v1 as C  # noqa: E402
import obsidia_p1_scheduler_v1 as O  # noqa: E402

BAIL = 20.0
QUOTAS = {"requetes_par_minute": 5000, "executions_par_heure": 5000}            # geste d'exploitation déclaré : les quotas par défaut (120 par minute, 200 par heure, 10 missions) ont refusé la première tentative


class Serveur:
    """Le logiciel de laboratoire, dans son propre processus, port choisi par le système, boucle locale."""

    def __enter__(self):
        self.p = subprocess.Popen([sys.executable, str(RUNTIME / "apps/p1_governance_console/tests/lab_business_server_v1.py")], stdout=subprocess.PIPE, text=True)
        self.adresse = json.loads(self.p.stdout.readline())["adresse"]
        return self

    def __exit__(self, *a):
        self.p.kill()
        self.p.wait()


def _op(s, org, op, par="actor:ada", **x):
    return s.appeler(s.operateur(org, par), op, x)["resultat"]


def _refus(f) -> str | None:
    try:
        f()
    except S.Refus as x:
        return x.code
    return None


def _situations(s, orgs) -> dict:
    return {(o, m["mission_ref"]): m for o in orgs for m in _op(s, o, "ordonnanceur.etat", IP.OPERATEUR if o == IP.ORG else "actor:ada")["missions"]}


def _attendre(s, orgs, cond, limite=600.0) -> dict:
    t = time.time()
    while time.time() - t < limite:
        x = _situations(s, orgs)
        if cond(x):
            return x
        time.sleep(.6)
    raise TimeoutError(str({k: (v["situation"], v["motif"]) for k, v in x.items()})[:800])


REPOS = ("ATTENTE_APPROBATION", "TERMINEE", "EN_ERREUR", "REFUSEE", "ATTENTE_DROIT", "ATTENTE_RESSOURCE", "SUSPENDUE", "RECUE", "QUARANTAINE")
calme = lambda x: all(v["situation"] in REPOS for v in x.values())  # noqa: E731


def _jusqu_au_bout(s, orgs, limite=900.0) -> dict:
    """Les travailleurs avancent ailleurs ; ici, la personne fictive décide ce qui l'attend."""
    dec: dict = {}
    while True:
        x = _attendre(s, orgs, calme, limite)
        n = {o: J.decider(s, o, laboratoires=K.LABOS) for o in orgs if o != IP.ORG}
        for o, d in n.items():
            dec.setdefault(o, []).extend(d)
        if not any(n.values()):
            return {"decisions": dec, "situations": x}


def _arreter(ps) -> None:
    for p in ps:
        if p["processus"].poll() is None:
            p["processus"].kill()
        p["processus"].wait()


# ───────────── atelier : 14 domaines, 11 familles ─────────────
def atelier(dossier: Path, *, travailleurs: int = 3) -> dict:
    t0, s = time.time(), S.Service(dossier)
    besoins = {"domaine/" + d: K.optimisation(d) for d in F.CONTRATS} | {f"famille/{f}/{n}": b for f in [*F.FAMILLES, *F.AUTRES] for n, b in K.famille(f)}
    org = K.etablir(s, "ATELIER", len(besoins))
    s.fixer_quotas(org, **{**QUOTAS, "missions_ouvertes": len(besoins)})
    refs = {}
    for i, (n, b) in enumerate(besoins.items()):
        refs[n] = f"mission:lot-{i}"
        K.ouvrir(s, "ATELIER", b, refs[n])
    ps = O.demarrer(dossier, nombre=travailleurs, duree_max_s=1500)
    try:
        dec = _jusqu_au_bout(s, [org], 1200)["decisions"]
    finally:
        _arreter(ps)
    out = {}
    for n, b in besoins.items():
        m = K.lire(s, org, refs[n])
        r = {i: x.get("sortie") for i, x in m["resultats"].items()}
        out[n] = {**K.bilan(b, m), "sorties": _resume(n, r), "conservation": K.T.traduire(b)["conservation"]}
    return {"schema": "P1_FUNCTIONAL_03_WORKSHOP_RUN_V1", "le": S.iso(datetime.now(timezone.utc)), "nature": "données fictives, exécution réelle en laboratoire", "missions": out, "decisions_fictives": len(dec.get(org, [])), "travailleurs": travailleurs, "duree_s": round(time.time() - t0, 1), "preuves": _op(s, org, "preuves.verifier"), "taille_base_o": _taille(dossier)}


def _taille(d: Path) -> int:
    return sum(f.stat().st_size for f in Path(d).rglob("*") if f.is_file())


def _resume(nom: str, r: dict) -> dict:
    if nom.startswith("domaine/"):
        p, c, m = r["propositions"], r["comparaison"], r["mesure"]
        return {"insuffisances": r["diagnostic"]["insuffisances"], "leviers_sans_effet": r["diagnostic"]["leviers_sans_effet"], "origine": r["observation"]["origine"], "nature_du_calcul": r["observation"]["nature_du_calcul"], "initial": r["observation"]["initial"], **{k: p[k] for k in ("combinaisons", "explorees", "exploration", "admissibles", "refus_par_contrainte")},
                "propositions": {n: {k: x[k] for k in ("choix", "effets", "refus", "ameliore", "degrade", "dominee_par")} for n, x in c["propositions"].items()}, "utiles": c["utiles"], "arbitrages": c["arbitrages"][:6], "arbitrages_total": c["arbitrages_total"], "verdict": c["verdict"], "qualification": r["qualification"], "controle": m["controle"], "executions_reelles": m["executions_reelles"], "nature_des_gains": m["nature_des_gains"]}
    x = r.get("choisir") or {}
    c = r.get("construire") or {}
    k = r.get("contrat") or {}
    return {"voie": x.get("voie"), "outils": x.get("outils"), "ecartees": x.get("ecartees"), "motif": x.get("motif"), "classe": k.get("classe"), "cas_tires_du_contrat": len((k.get("besoin") or {}).get("cas") or []), "difference": (k.get("voie") or {}).get("difference"), "reparation": k.get("reparation"), "candidat_sha256": c.get("candidat_sha256"),
            "chaine": [e[0] for e in c.get("etapes") or []], "essais_d_usage": (r.get("essayer") or r.get("reprendre") or {}).get("verifies"), "isolation": (r.get("essayer") or r.get("reprendre") or {}).get("isolation")}


# ───────────── longitudinal : cinq périodes, un arrêt réel ─────────────
def longitudinal(dossier: Path, obs: dict, *, dire=lambda *a: None) -> dict:
    t0, per, trois = time.time(), [], ["ENTREPRISE", "ADMINISTRATION", "INDUSTRIE"]
    orgs = {p: K.ORGANISATIONS[p]["org"] for p in trois}
    toutes = [*orgs.values(), IP.ORG]

    def note(titre, heure, **x):
        per.append({"periode": titre, "heure": S.iso(heure), "horloge": "poste" if abs((heure - datetime.now(timezone.utc)).total_seconds()) < 60 else "laboratoire, décalée", **json.loads(json.dumps(x, ensure_ascii=False, default=str))})
        dire(titre, round(time.time() - t0, 1))
    with Serveur() as v:
        s = S.Service(dossier)
        # ── 1 : ouverture, travail réel, arrêt brutal pendant une construction, reprise ──
        b = {"ENTREPRISE": K.entreprise(v.adresse), "ADMINISTRATION": K.administration(v.adresse), "INDUSTRIE": K.industrie(v.adresse)}
        trad = {p: K.ouvrir(s, p, b[p])["traduction"] for p in trois}
        K.ouvrir_pilote(s, obs)
        [s.fixer_quotas(o, **QUOTAS) for o in toutes]
        ps = O.demarrer(dossier, nombre=2, duree_max_s=900, bail_s=BAIL)
        try:
            _attendre(s, toutes, lambda x: any(m["situation"] == "EN_COURS" and any("construire" in e for e in m["motif"]["etapes"]) for m in x.values()))
        finally:
            _arreter(ps)
        coupe = {f"{o}": m["motif"] for (o, _), m in _situations(s, toutes).items() if m["situation"] in ("EN_COURS", "INTERROMPUE")}
        avant = {o: K.lire(s, o, IP.MISSION if o == IP.ORG else J.MISSION)["resultats"] for o in toutes}
        t1 = time.time()
        ps = O.demarrer(dossier, nombre=3, duree_max_s=1500, bail_s=BAIL)
        try:
            _attendre(s, toutes, calme)
            refait = [f"{o}:{i}" for o in toutes for i, r in avant[o].items() if K.lire(s, o, IP.MISSION if o == IP.ORG else J.MISSION)["resultats"].get(i) != r]
            note("1 — ouverture, arrêt réel, reprise", datetime.now(timezone.utc), processus_tues=2, etapes_coupees=coupe, resultats_avant_arret={o: len(r) for o, r in avant.items()}, resultats_refaits_a_tort=refait, delai_de_reprise_s=round(time.time() - t1, 1),
                 interruptions={o: m["interruptions"] for (o, _), m in _situations(s, toutes).items()}, situations={o: m["situation"] for (o, _), m in _situations(s, toutes).items()})
            # ── 2 : décisions ; l'administration laisse sa demande en attente ──
            d = _jusqu_au_bout(s, [orgs["ENTREPRISE"], orgs["INDUSTRIE"]])["decisions"]
        finally:
            _arreter(ps)
        note("2 — décisions, une demande laissée en attente", datetime.now(timezone.utc), decisions=d, etats={p: K.lire(s, o)["etat"] for p, o in orgs.items()}, pilote=K.lire(s, IP.ORG, IP.MISSION)["etat"])
    return _suite(dossier, orgs, b, trad, per, note, t0)


def _suite(dossier, orgs, b, trad, per, note, t0) -> dict:
    """Périodes 3 à 5 : l'heure du laboratoire avance, la base est la même."""
    toutes = [*orgs.values(), IP.ORG]
    # ── 3 : deux jours plus tard ──
    h = J.L.Horloge(datetime.now(timezone.utc) + timedelta(days=2))
    s, adm, ent, ind = S.Service(dossier, horloge=h), orgs["ADMINISTRATION"], orgs["ENTREPRISE"], orgs["INDUSTRIE"]
    faits = K.lire(s, adm)["resultats"]
    tard = _refus(lambda: J.decider(s, adm, laboratoires=K.LABOS))
    _op(s, adm, "mission.reprendre", mission_ref=J.MISSION), _op(s, adm, "ordonnanceur.confier", mission_ref=J.MISSION, duree_h=168)
    K.finir(s, [adm])
    fin = K.lire(s, adm)
    K.ouvrir(s, "ENTREPRISE", J.commerciale(), "mission:lot-1")
    J.avancer(s, [ent])
    m1 = K.lire(s, ent, "mission:lot-1")
    r1 = _op(s, ent, "mission.modifier", mission_ref="mission:lot-1", workflow=K.T.traduire(J.commerciale(quantite=7))["workflow"])
    J.avancer(s, [ent])
    m2 = K.lire(s, ent, "mission:lot-1")
    _op(s, ent, "mission.modifier", mission_ref="mission:lot-1", workflow=K.T.traduire(J.commerciale(quantite=7, plafond=4))["workflow"])
    J.avancer(s, [ent])
    m3 = K.lire(s, ent, "mission:lot-1")
    note("3 — demande expirée, besoin modifié, contrainte contradictoire", h(), decision_tardive=tard, administration=fin["etat"], resultats_conserves_apres_attente=sum(fin["resultats"].get(i) == r for i, r in faits.items()), resultats_avant_attente=len(faits), besoin_modifie={"faites_avant": len(m1["resultats"]), "gardees": sorted(r1["faites"]), "refaites": sorted(r1["resultats_abandonnes"]), "identiques": all(m2["resultats"][i] == m1["resultats"][i] for i in r1["faites"])},
         contrainte_contradictoire={"proposition": m3["resultats"]["proposition"]["etat"], "constat": m3["resultats"]["constat"]["etat"], "ecarts": m3["resultats"]["contraintes"]["sortie"]["ecarts"]})
    # ── 4 : un mois plus tard : mandat retiré, disponibilité perdue puis rendue, transmission ──
    h.avancer(days=30)
    def avec(porteur):
        _op(s, ind, "ressource.declarer", porteur_ref=porteur, genre="OUTIL", ressources={"presse": {"valeur": 1, "unite": "machine"}}), _op(s, ind, "ressource.reconnaitre", "actor:lin", porteur_ref=porteur)
        bi = J.industrielle()
        next(t for t in bi["contrat"]["etapes"] if t["id"] == "planifier")["ressources"] = {porteur + ":presse": {"quantite": 1, "unite": "machine"}}
        return bi
    K.ouvrir(s, "INDUSTRIE", avec("porteur:atelier"), "mission:lot-1")
    _op(s, ind, "ressource.retirer", porteur_ref="porteur:atelier", motif="entretien")
    J.avancer(s, [ind])
    sans = _situations(s, [ind])[(ind, "mission:lot-1")]
    rendu = _op(s, ind, "mission.modifier", mission_ref="mission:lot-1", workflow=K.T.traduire(avec("porteur:atelier-2"))["workflow"])   # un porteur retiré ne revient pas : un autre est reconnu, la mission le nomme
    K.ouvrir(s, "INDUSTRIE", J.industrielle(), "mission:lot-2")
    w = O.Travailleur(s, "travailleur:un-pas", organisations=[ind])
    while "mesurer" not in K.lire(s, ind, "mission:lot-2")["resultats"]:
        assert w.tour()
    h.avancer(hours=1)
    aff = next(a for a in _op(s, ind, "organisation.lire")["organisation"]["actor_assignment_extension"]["assignments"] if a["assignment_ref"] == "assignment:noe-e04-reservation_equipement")
    ev = _op(s, ind, "organisation.evoluer", transitions=[J.L._remplacer(C._transition("retirer-equipement", "SUSPEND_ASSIGNMENT", S.iso(h()), source_assignment_ref=aff["assignment_ref"]), ind)])
    J.avancer(s, [ind])
    bloque = _situations(s, [ind])[(ind, "mission:lot-2")]
    garde = K.lire(s, ind, "mission:lot-2")["resultats"]
    h.avancer(hours=1)
    neuf = {k: x for k, x in aff.items() if k in C._affectation("assignment:x", "actor:lin", "", "", [], [])} | {"assignment_ref": "assignment:lin-e04-reservation", "actor_ref": "actor:lin", "valid_from_utc": S.iso(h()), "lifecycle_state": "DECLARED_ACTIVE"}
    tr = _refus_ou(lambda: _op(s, ind, "organisation.evoluer", transitions=[J.L._remplacer(C._transition("transmettre-equipement", "PERMANENT_REPLACEMENT", S.iso(h()), source_assignment_ref=aff["assignment_ref"], proposed_assignment=neuf), ind)]))
    for x in ("mission:lot-1", "mission:lot-2"):
        etape = "planifier"
        if etape not in K.lire(s, ind, x)["resultats"]:
            _op(s, ind, "mission.reaffecter", mission_ref=x, etape=etape, acteur="actor:lin"), _op(s, ind, "ordonnanceur.confier", mission_ref=x, duree_h=168)
    caduques = _redemander(s, ind)
    K.finir(s, [ind])
    apres = K.lire(s, ind, "mission:lot-2")
    note("4 — mandat retiré, disponibilité perdue, transmission", h(), sans_disponibilite={"situation": sans["situation"], "motif": sans["motif"]}, disponibilite_rendue={"par": "porteur:atelier-2", "gardees": rendu["faites"], "refaites": rendu["resultats_abandonnes"]}, missions_a_revoir=ev["missions_a_revoir"], apres_retrait={"situation": bloque["situation"], "motif": bloque["motif"]}, demandes_d_accord_caduques=caduques, heritage_du_mandat=tr, transmission="étape réaffectée à la suppléance, qui tient son propre mandat", nouvel_executant=apres["resultats"].get("planifier", {}).get("etat"),
         gardes=sum(apres["resultats"].get(i) == r for i, r in garde.items()), faites_avant=len(garde), etats={x: K.lire(s, ind, x)["etat"] for x in ("mission:lot-1", "mission:lot-2")})
    # ── 5 : deux mois et demi plus tard : candidat refusé puis révisé, dépendance entre missions, suspension, clôture, second relevé ──
    h.avancer(days=45)
    crm = K.famille("gestion")[0][1]
    K.ouvrir(s, "ENTREPRISE", crm, "mission:lot-2")
    K.ouvrir(s, "ENTREPRISE", J.commerciale(), "mission:lot-3", apres=[{"mission_ref": "mission:lot-2", "etape": "retenir"}])
    J.avancer(s, [ent])
    attend = _situations(s, [ent])[(ent, "mission:lot-3")]["situation"]
    v1 = K.lire(s, ent, "mission:lot-2")["resultats"]
    J.decider(s, ent, "REFUSER", laboratoires=K.LABOS, mission="mission:lot-2")
    rep = _refus(lambda: _op(s, ent, "mission.reprendre", mission_ref="mission:lot-2"))
    revu = K.copie(F.CRM)
    revu["entites"]["client"]["champs"]["secteur"] = {"type": "texte", "requis": False}
    rv = _op(s, ent, "mission.modifier", mission_ref="mission:lot-2", workflow=K.T.traduire(K.construction("crm", revu, [K.disponible("crm-refuse", F.CRM, v1["construire"]["sortie"]["candidat"])], F.FAMILLES["gestion"][0][4], "EVOLUER"))["workflow"])
    _op(s, ent, "ordonnanceur.confier", mission_ref="mission:lot-2", duree_h=168)
    J.avancer(s, [ent])
    _op(s, ent, "mission.suspendre", mission_ref="mission:lot-2", raison="relecture juridique") if K.lire(s, ent, "mission:lot-2")["etat"] == "EN_COURS" else None
    K.finir(s, [ent])
    v2 = K.lire(s, ent, "mission:lot-2")
    K.ouvrir(s, "ADMINISTRATION", K.optimisation("humain"), "mission:lot-1")
    O.Travailleur(s, "travailleur:un-pas", organisations=[adm]).tour()
    a0 = K.lire(s, adm, "mission:lot-1")["resultats"]
    _op(s, adm, "mission.suspendre", mission_ref="mission:lot-1", raison="changement de responsable")
    arrete = J.avancer(s, [adm])
    _op(s, adm, "mission.reprendre", mission_ref="mission:lot-1"), _op(s, adm, "mission.reaffecter", mission_ref="mission:lot-1", etape="qualification", acteur="actor:noe")
    K.finir(s, [adm])
    a1 = K.lire(s, adm, "mission:lot-1")
    clos = {f"{o}/{m['mission_ref']}": _op(s, o, "mission.cloturer", mission_ref=m["mission_ref"])["etat"] for o in orgs.values() for m in _op(s, o, "mission.lister") if m["etat"] == "TERMINEE"}
    note("5 — candidat refusé puis révisé, dépendance, suspension, clôture", h(), attente_de_l_amont=attend, candidat_refuse=v1["construire"]["sortie"]["candidat_sha256"], reprise_directe_refusee=rep, abandonnes=rv["resultats_abandonnes"], voie_revisee=v2["resultats"]["choisir"]["sortie"]["voie"], candidat_revise=v2["resultats"]["construire"]["sortie"]["candidat_sha256"], mission_revisee=v2["etat"],
         mission_dependante=K.lire(s, ent, "mission:lot-3")["etat"], suspension={"etapes_pendant_l_arret": arrete, "gardees": sum(a1["resultats"].get(i) == r for i, r in a0.items()), "faites_avant": len(a0), "etat_final": a1["etat"], "qualifie_par": next(t["acteur"] for t in a1["workflow"]["etapes"] if t["id"] == "qualification")}, cloturees=clos)
    pil = K.lire(s, IP.ORG, IP.MISSION)
    dem = _op(s, IP.ORG, "approbation.lister", IP.OPERATEUR)
    fini = {p: {**K.bilan(b[p], K.lire(s, o)), "sorties": {i: r["sortie"] for i, r in K.lire(s, o)["resultats"].items() if r.get("etat") == "FAITE" and _utile(i)}} for p, o in orgs.items()}
    return {"schema": "P1_FUNCTIONAL_03_LONGITUDINAL_RUN_V1", "le": S.iso(datetime.now(timezone.utc)), "periodes": per, "traductions": trad, "missions": fini, "pilote": {"etat": pil["etat"], "arret": pil["arret"], "sorties": {i: r["sortie"] for i, r in pil["resultats"].items() if i.split("-")[-1] in ("propositions", "comparaison", "restitution", "qualification", "choisir", "essayer", "observation") and i != "observation"}, "demandes": [{k: x[k] for k in ("etat", "etape")} for x in dem], "decision_prise": any(x["etat"] in ("APPROUVEE", "REFUSEE") for x in dem)},
            "preuves": {o: _op(s, o, "preuves.verifier", IP.OPERATEUR if o == IP.ORG else "actor:ada") for o in toutes}, "recus": {p: _op(s, o, "ordonnanceur.recu", mission_ref=J.MISSION)["recu_sha256"] for p, o in orgs.items()}, "duree_s": round(time.time() - t0, 1), "taille_base_o": _taille(dossier)}


def _redemander(s, org) -> dict:
    """Une demande d'accord émise avant un changement d'organisation ne vaut plus : le refus est relevé, puis la demande est renouvelée par le responsable."""
    out = {}
    for m in [m["mission_ref"] for m in _op(s, org, "mission.lister") if m["etat"] == "EN_ATTENTE"]:
        if c := _refus(lambda: J.decider(s, org, laboratoires=K.LABOS, mission=m)):
            out[m] = {"decision": c, "suite": "demande renouvelée"}
            _op(s, org, "mission.reprendre", mission_ref=m), _op(s, org, "ordonnanceur.confier", mission_ref=m, duree_h=168)
    return out


def _refus_ou(f):
    try:
        r = f()
        return {"version": r["version"], "signalements": r["signalements"]}
    except S.Refus as x:
        return {"refus": x.code, "detail": x.detail}


def _utile(i: str) -> bool:
    return i.split("-", 1)[-1] in ("evenements", "droits", "incident", "restitution", "mesure", "qualification", "choisir", "essayer", "contraintes", "composition", "proposition", "constat")


# ───────────── contre-épreuves : mêmes cas, un organe retiré ; besoins fautifs ; retours ─────────────
def epreuves(dossier: Path) -> dict:
    """Chaque ligne exécute le MÊME cas deux fois : avec l'organe, puis sans lui. Influence = le résultat change. L'organe n'est retiré que dans ce processus d'essai."""
    from unittest import mock

    import obsidia_p1_business_apps_v1 as A
    import obsidia_p1_business_domains_v1 as MD
    import obsidia_p1_domain_optimization_v1 as OP
    import obsidia_p1_interoperability_v1 as IO
    import obsidia_p1_need_translation_v1 as T
    import obsidia_p1_workflow_functions_v1 as WF
    t0, lignes, fautes = time.time(), [], []
    org = J.L.organisation("org:f3-epreuves", mandats={"actor:ada": ["mandat:connecteur:labo-http", "mandat:connecteur:labo-mcp"]}, equipe=("actor:ada", "actor:lin", "actor:noe"))
    ctx = {"org": org, "at": "2026-12-29T10:00:00Z", "mission_ref": "mission:lot-0", "acteur": "actor:ada", "delegation": None, "porte": lambda: {"status": "HOLD"}, "amont": {}, "graphe": {}}

    def voir(organe, cas, avec, sans):
        a, b = avec(), sans()
        lignes.append({"organe": organe, "cas": cas, "avec": a, "sans": b, "influence": a != b})

    def code(f):
        try:
            f()
        except Exception as x:  # noqa: BLE001 — le motif du refus est le résultat mesuré
            return f"{type(x).__name__}:{str(x)[:160]}"
        return "ACCEPTE"
    c = F.contrat("operationnel")
    o = OP.observer(c)
    p = OP.proposer(o, OP.contraindre(o))
    faux = K.copie(p)
    x = faux["propositions"][next(iter(faux["propositions"]))]["indicateurs"]
    k = next(iter(x))
    x[k] = -1 if c["indicateurs"][k]["sens"] == "min" else 10 ** 6
    voir("second calcul (qualification)", "un chiffre falsifié entre deux étapes", lambda: OP.qualifier(o, faux, OP.comparer(o, faux))["verdict"], lambda: {"chiffre_faux_transmis_a_la_restitution": OP.comparer(o, faux)["propositions"][next(iter(faux["propositions"]))]["effets"][k]["apres"]})
    voir("contraintes", "même tableau opérationnel", lambda: len(OP.derouler(c)["restitution"]["insuffisances"]), lambda: len(OP.derouler({**c, "contraintes": []})["restitution"]["insuffisances"]))
    ctl = next(d for d in OP.DOMAINES if F.contrat(d).get("controle"))
    voir("données de contrôle", "même domaine " + ctl, lambda: OP.derouler(F.contrat(ctl))["mesure"]["nature_des_gains"]["propositions"], lambda: OP.derouler({a: b for a, b in F.contrat(ctl).items() if a != "controle"})["mesure"]["nature_des_gains"]["propositions"])
    voir("registre des outils existants", "besoin CRM", lambda: A.choisir(F.CRM, [K.disponible("crm", F.CRM)])["voie"], lambda: A.choisir(F.CRM, [])["voie"])
    for nom, _, m, _, u in [x for l in F.FAMILLES.values() for x in l if not x[2].get("effets_reels")]:
        voir("cas tirés du contrat de l'outil", f"tous les défauts simples du modèle {nom} ; sans l'organe, il reste les essais d'usage écrits à la main", lambda m=m, u=u: _vus(A, m, [*A.registre(m)[1], *u]), lambda m=m, u=u: _vus(A, m, u))
    with Serveur() as v:
        e = {"connecteur": "labo-http", "adresse": v.adresse, "operation": "commandes.annuler"}
        appel = lambda: WF.executer("connecteur.appeler", e, ctx)["raisons"]  # noqa: E731

        def sans_garde():
            with mock.patch.object(IO, "_choisir", lambda ops, nom: next(y for y in ops if nom in json.dumps(y))):
                return appel()
        voir("garde des opérations qui modifient", "annuler une commande du logiciel fictif", appel, sans_garde)
        t = {"fonction": "connecteur.appeler", "acteur": "actor:lin", "entree": e}

        def sans_mandat():
            with mock.patch.object(IO, "droits", lambda *a: []):
                return MD.droits(org, ctx["at"], t)
        voir("mandat natif", "actor:lin lit un logiciel sans mandat", lambda: MD.droits(org, ctx["at"], t), sans_mandat)
        lu = WF.executer("connecteur.appeler", {**e, "operation": "commandes.lister"}, ctx)["sortie"]["valeur"]
        deux = WF.executer("connecteur.appeler", {"connecteur": "labo-mcp", "operation": "commandes.lister", "etat": 2}, ctx)["sortie"]["valeur"]
        ev = lambda b: WF.executer("evenements.comparer", {"cle": "ref", "avant": lu, "apres": b}, ctx)["sortie"]["changement"]  # noqa: E731
        voir("second logiciel (MCP)", "événements entre deux états", lambda: ev(deux), lambda: ev(lu))
        besoin = K.entreprise(v.adresse)
    b2 = K.copie(besoin)
    b2["contrat"] |= {"liens": [], "contraintes": []}                          # la contrainte d'ordre refuserait déjà cette composition
    lie = lambda b: next(y["entree"] for y in T.traduire(b)["workflow"]["etapes"] if y["id"] == "plan-observation").get("tables")  # noqa: E731
    voir("liens entre besoins", "planifier sur les commandes lues", lambda: "COMMANDES_LUES" if lie(besoin) else "SANS_DONNEES", lambda: "COMMANDES_LUES" if lie(b2) else "SANS_DONNEES")
    voir("bornes communes", "60 à 160 minutes, puis 500 au moins", lambda: code(lambda: T.traduire(_borne(besoin, 500))), lambda: code(lambda: T.traduire({**besoin, "contrat": {y: z for y, z in besoin["contrat"].items() if y != "bornes"}})))
    # besoins fautifs : chacun doit être refusé, avec un motif qui nomme la faute
    env = K.copie(F.CRM) | {"effets_reels": ["envoyer"]}
    perte = K.copie(F.CRM)
    del perte["entites"]["opportunite"]["champs"]["relances"], perte["exemples"]["opportunite"]["relances"]
    lien = K.copie(besoin)
    lien["contrat"]["liens"][0]["entree"] = "contrat.tables.commandes"
    contre = K.copie(F.CRM)
    contre["indicateurs"]["gagne"]["mesure"] = "nombre"
    contre["indicateurs"]["gagne"].pop("champ")
    for nom, f, motif in (
        ("domaine inconnu", lambda: OP.derouler({**c, "domaine": "astrologique"}), "DOMAINE_NON_COUVERT"), ("levier sur une donnée protégée", lambda: OP.derouler({**c, "proteges": [f"{c['leviers'][0]['table']}.{c['leviers'][0]['colonne']}"]}), "LEVIER_SUR_UNE_DONNEE_PROTEGEE"),
        ("requête qui écrit", lambda: OP.derouler({**c, "indicateurs": {n: {**y, "requete": "DELETE FROM x"} for n, y in c["indicateurs"].items()}}), "REFUSE"), ("outil à effet réel", lambda: A.verifier(env), "IMPOSSIBLE_EN_LABORATOIRE"),
        ("évolution qui perd une donnée", lambda: A.evoluer({"avant": F.CRM, "apres": perte}), "PERTE_NON_ACCEPTEE"), ("classe non couverte", lambda: T.traduire({"classe": "PREVOIR", "objectif": "x", "contrat": {}}), "CLASSE_NON_COUVERTE"),
        ("bornes incompatibles", lambda: T.traduire(_borne(besoin, 500)), "BESOINS_INCOMPATIBLES"), ("lien effacé par un renvoi", lambda: T.traduire(lien), "LIEN_DANS_UN_RENVOI"), ("outils aux indicateurs contraires", lambda: A.composer({"a": F.CRM, "b": contre}), "CONTRAIRES|INCOMPATIBLES"),
        ("workflow illisible à l'envers", lambda: T.inverser({"source": "a = 1"}), "NON_INVERSIBLE"), ("destination extérieure", lambda: IO._http(IO.CONNECTEURS["labo-http"], {"operation": "commandes.lister", "adresse": "http://exemple.invalid"}), "HORS_BOUCLE_LOCALE")):
        r = code(f)
        fautes.append({"besoin": nom, "motif_attendu": motif, "obtenu": r, "identifie": any(y in r for y in motif.split("|"))})
    retours = {}
    for n in "BCDE":
        w = T.traduire(J.BESOINS[n]())["workflow"]
        i = T.inverser({"workflow": w})
        net = lambda y: [{q: z[q] for q in ("id", "fonction", "acteur", "entree", "depend_de")} for z in y["etapes"]]  # noqa: E731
        retours["parcours-" + n] = {"identique_apres_retour": net(w) == net(T.traduire({q: i[q] for q in ("classe", "objectif", "contrat")})["workflow"]), "pertes_nommees": i["pertes"]}
    i = T.inverser({"source": A.registre(F.CRM)[0]})
    retours["outil-crm"] = {"identique_apres_retour": A.registre({**i["contrat"]["modele"], "exemples": F.CRM["exemples"]})[0] == A.registre(F.CRM)[0], "pertes_nommees": i["pertes"]}
    return {"schema": "P1_FUNCTIONAL_03_COUNTER_TRIALS_V1", "le": S.iso(datetime.now(timezone.utc)), "ablations": lignes, "besoins_fautifs": fautes, "traductions_inverses": retours, "duree_s": round(time.time() - t0, 1)}


def _borne(b, v):
    b = K.copie(b)
    b["contrat"]["bornes"][1]["au_moins"] = v
    return b


def _defauts(modele: dict) -> list[tuple[str, dict]]:
    """Tous les défauts simples d'un modèle : une règle de champ oubliée, un passage ouvert, un effet perdu. Aucun n'est choisi d'avance."""
    out = []

    def ajoute(nom, f):
        m = K.copie(modele)
        f(m["entites"])
        out.append((nom, m))
    for n, e in modele["entites"].items():
        for c, x in e["champs"].items():
            for r in ("min", "max", "valeurs", "vers"):
                if r in x:
                    ajoute(f"{n}.{c} sans {r}", lambda t, n=n, c=c, r=r: t[n]["champs"][c].pop(r))
            if x.get("requis", True):
                ajoute(f"{n}.{c} facultatif", lambda t, n=n, c=c: t[n]["champs"][c].update(requis=False))
        ps = {(q["de"], q["vers"]) for q in e.get("passages") or []}
        for a in e.get("etats") or []:
            for b in e["etats"]:
                if a != b and (a, b) not in ps:
                    ajoute(f"{n} : {a}->{b} ouvert", lambda t, n=n, a=a, b=b: t[n]["passages"].append({"de": a, "vers": b, "effets": []}))
        for k, q in enumerate(e.get("passages") or []):
            if q.get("effets"):
                ajoute(f"{n} : effet perdu {q['de']}->{q['vers']}", lambda t, n=n, k=k: t[n]["passages"][k].update(effets=[]))
    return out


def _vus(A, modele: dict, cs: list[dict]) -> str:
    vus = 0
    ds = _defauts(modele)
    for _, m in ds:
        e: dict = {}
        exec(A._programme(m), e)                                               # programme produit ici, sans import ni accès extérieur
        vus += any(_vaut(y["expression"], e) != y["attendu"] for y in cs)
    return f"{vus}/{len(ds)} défauts vus"


def _vaut(expression: str, e: dict):
    try:
        return eval(expression, e)
    except Exception as x:  # noqa: BLE001 — une panne du programme défectueux est un défaut vu
        return "PANNE:" + type(x).__name__


# ───────────── parité : une même mission par l'API, par la commande et en direct ─────────────
def parite(dossier: Path) -> dict:
    """Trois bases jumelles. L'API passe par des sessions prouvées ; la commande est un processus par appel. Mêmes résultats, mêmes empreintes, mêmes refus."""
    for d in (RUNTIME / "apps",):
        sys.path.insert(0, str(d)) if str(d) not in sys.path else None
    from fastapi.testclient import TestClient

    from p1_governance_console.backend.api import create_app
    t0, org, m = time.time(), K.ORGANISATIONS["ATELIER"]["org"], ("mission:lot-0", "mission:lot-1")
    ws = {"optimisation opérationnelle": K.T.traduire(K.optimisation("operationnel"))["workflow"], "examen puis outil réutilisé": K.T.traduire(K.famille("maintenance")[2][1])["workflow"]}

    def mener(op) -> dict:
        out = {}
        for ref, (nom, w) in zip(m, ws.items()):
            op("mission.creer", "actor:ada", mission_ref=ref, workflow=w)
            d = op("mission.avancer", "actor:ada", mission_ref=ref)["demande_ref"]
            lie = op("approbation.lire", "actor:mia", demande_ref=d)["liaison_sha256"]
            refus = op("approbation.decider", "actor:mia", demande_ref=d, liaison_sha256="0" * 64, choix="APPROUVER", motif="liaison fausse"), op("mission.lire", "actor:ada", mission_ref="mission:inconnue"), op("approbation.decider", "actor:ada", demande_ref=d, liaison_sha256=lie, choix="APPROUVER", motif="se décider soi-même")
            op("approbation.decider", "actor:mia", demande_ref=d, liaison_sha256=lie, choix="APPROUVER", motif="essai fictif")
            fin = op("mission.avancer", "actor:ada", mission_ref=ref)["etat"]
            r = op("mission.lire", "actor:ada", mission_ref=ref)["resultats"]
            out[nom] = {"etat": fin, "refus": [x["refus"] for x in refus], "sorties_sha256": {i: v.get("sortie_sha256") for i, v in sorted(r.items())}}
        return out

    def direct(op, a, **k):
        try:
            return s.appeler(s.operateur(org, a), op, k)["resultat"]
        except S.Refus as x:
            return {"refus": x.code}
    s = S.Service(dossier / "direct")
    K.etablir(s, "ATELIER")
    s2 = S.Service(dossier / "api")
    K.etablir(s2, "ATELIER")
    lab, web, ses = J.L.Laboratoire(s2), TestClient(create_app(dossier / "console.db", client_service=s2, clients_only=True)), {}

    def api(op, a, **k):
        if a not in ses:
            ses[a] = web.post("/api/p1/client/session", json=lab.preuve(org, a, web.post("/api/p1/client/defi").json()["defi"])).json()["session"]
        r = web.post("/api/p1/client/op/" + op, json=k, headers={"X-Obsidia-Session": ses[a]}).json()
        return r["resultat"] if r.get("statut") == "OK" else {"refus": r["raison"]}
    K.etablir(S.Service(dossier / "cli" / "service"), "ATELIER")

    def cli(op, a, **k):
        (dossier / "e.json").write_text(json.dumps(k), encoding="utf-8")
        p = subprocess.run([sys.executable, "-B", str(RUNTIME / "obsidia_p1_cli_v1.py"), "fonctions", "--base", str(dossier / "cli"), "service", "appeler", op, "--organisation", org, "--acteur", a, "--entree", str(dossier / "e.json")], capture_output=True, text=True, encoding="utf-8")
        if p.returncode:
            return {"refus": next((w.strip(" .:,") for w in (p.stdout + p.stderr).split() if w.strip(" .:,").isupper() and "_" in w), (p.stdout + p.stderr)[-200:])}
        return json.JSONDecoder().raw_decode(p.stdout)[0]                      # la commande ajoute une phrase après le résultat
    from concurrent.futures import ThreadPoolExecutor
    with ThreadPoolExecutor(3) as x:                                           # trois bases séparées : aucune ne voit les autres
        f = {n: x.submit(mener, g) for n, g in (("direct", direct), ("api", api), ("cli", cli))}
    vus = {n: y.result() for n, y in f.items()}
    return {"schema": "P1_FUNCTIONAL_03_PARITY_V1", "le": S.iso(datetime.now(timezone.utc)), "entrees": vus, "identiques": vus["direct"] == vus["api"] == vus["cli"], "duree_s": round(time.time() - t0, 1)}


def main() -> int:
    a = argparse.ArgumentParser()
    a.add_argument("campagne", choices=("atelier", "longitudinal", "epreuves", "parite")), a.add_argument("--dossier", required=True), a.add_argument("--releve"), a.add_argument("--sortie", required=True)
    x = a.parse_args()
    d = Path(x.dossier)
    d.mkdir(parents=True, exist_ok=False)                                      # base neuve, jamais une base existante
    r = {"atelier": atelier, "epreuves": epreuves, "parite": parite}[x.campagne](d) if x.campagne != "longitudinal" else longitudinal(d, json.loads(Path(x.releve).read_text(encoding="utf-8")), dire=lambda *t: print(*t, flush=True))
    Path(x.sortie).write_text(json.dumps(r, ensure_ascii=False, indent=1), encoding="utf-8")
    print(x.campagne, r["duree_s"], "s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
