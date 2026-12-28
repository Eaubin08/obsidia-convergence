"""P1-FUNCTIONAL-01 : missions de démonstration FICTIVES menées par le service — transversale (dix étapes) et longitudinale (cinq périodes)."""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import obsidia_p1_client_service_v1 as S
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_organization_campaign_v1 as C
import obsidia_p1_service_lab_v1 as L

A, M = "org:alpha", "mission:relecture"
POSTE = {"tool:desk": {"quantite": 1, "unite": "poste"}}
ADAPTER = {"classe": "ADAPTER_DONNEES", "objectif": "Importer des relevés d'heures en écartant les lignes fausses", "contrat": {
    "champs": [{"source": "nom", "cible": "agent", "type": "texte"}, {"source": "heures", "cible": "duree", "type": "nombre", "min": 0, "max": 24}, {"source": "code", "cible": "code", "type": "texte", "valeurs": ["A", "B"], "requis": False}],
    "exemple": {"nom": "agent-1", "heures": 7.5, "code": "A"}}}
PLANIFIER = {"classe": "PLANIFIER", "objectif": "Planifier une relecture à deux postes", "contrat": {
    "taches": {"lire": {"duree": 2, "ressources": {"poste": 1}}, "noter": {"duree": 3, "ressources": {"poste": 1}}, "signer": {"duree": 1, "ressources": {"poste": 2}}}, "dependances": [["signer", "lire"], ["signer", "noter"]], "capacites": {"poste": 2}}}
REPARER = {"classe": "REPARER", "objectif": "Réparer le calcul de palier", "contrat": {"fonction": "palier", "source": "def palier(n):\n    if n > 10:\n        return 2\n    return 1\n", "cas": [
    {"nom": "sous", "expression": "palier(9)", "attendu": 1}, {"nom": "juste-sous", "expression": "palier(9.5)", "attendu": 1}, {"nom": "au-seuil", "expression": "palier(10)", "attendu": 2}, {"nom": "au-dessus", "expression": "palier(11)", "attendu": 2}]}}
LIGNES = [{"nom": "agent-1", "heures": 7}, {"nom": "agent-2", "heures": 30}, {"heures": 3}, {"nom": "agent-3", "heures": 5.5, "code": "B"}, {"nom": "agent-4", "heures": 1, "code": "Z"}]


def processus() -> dict:
    """Processus séquentiel par habitude : deux analyses indépendantes s'attendent sans raison déclarée."""
    e = lambda i, n, d: {"id": i, "fonction": "besoin.traduire", "entree": {"valeur": {"rang": list(range(n))}}, "acteur": "actor:ada", "depend_de": d}  # noqa: E731
    return {"etapes": [e("collecter", 5, []), e("analyser-a", 900, ["collecter"]), e("analyser-b", 900, ["analyser-a"]), e("restituer", 5, ["analyser-a", "analyser-b"])]}


def propositions() -> dict:
    p = {"en-parallele": processus(), "sans-analyse-b": processus()}
    p["en-parallele"]["etapes"][2]["depend_de"] = ["collecter"]
    p["sans-analyse-b"]["etapes"].pop(2)
    p["sans-analyse-b"]["etapes"][2]["depend_de"] = ["analyser-a"]
    return p


def transversale() -> dict:
    de = lambda e, c="": {"$de": e, "champ": c}  # noqa: E731
    return {"etapes": [
        {"id": "examiner", "fonction": "organisation.examiner", "ressources": POSTE},
        {"id": "gouverner", "fonction": "organisation.gouverner", "depend_de": ["examiner"], "si": {"de": "examiner", "champ": "missions", "egal": 3}},
        {"id": "traduire-besoin", "fonction": "besoin.composer", "entree": {"besoin": copy.deepcopy(ADAPTER)}, "depend_de": ["gouverner"]},
        {"id": "traduire-reparation", "fonction": "besoin.composer", "entree": {"besoin": copy.deepcopy(REPARER)}, "depend_de": ["gouverner"]},
        {"id": "construire", "fonction": "outil.construire", "entree": {"besoin": de("traduire-besoin", "besoin")}, "depend_de": ["traduire-besoin"]},
        {"id": "reparer", "fonction": "outil.construire", "entree": {"besoin": de("traduire-reparation", "besoin")}, "depend_de": ["traduire-reparation"]},
        {"id": "importer", "fonction": "outil.executer", "approbation": True, "depend_de": ["construire"], "ressources": POSTE,
         "entree": {"source": de("construire", "candidat"), "appels": [{"nom": "releves", "expression": f"adapter({LIGNES!r})"}, {"nom": "compte", "expression": f"len(adapter({LIGNES!r})['rejets'])", "attendu": 3}]}},
        {"id": "planifier", "fonction": "capacite.planifier", "entree": {"besoins": copy.deepcopy(C.BESOINS)}, "depend_de": ["gouverner"], "ressources": POSTE},
        {"id": "optimiser", "fonction": "processus.optimiser", "entree": {"avant": processus(), "propositions": propositions(), "tours": 3}, "depend_de": ["planifier", "construire", "reparer"]},
        {"id": "restituer", "fonction": "besoin.traduire", "depend_de": ["importer", "optimiser", "planifier", "reparer"],
         "entree": {"valeur": {"releves": de("importer", "valeurs.releves"), "plan": de("planifier", "plan"), "retenues": de("optimiser", "admissibles"), "reparation": de("reparer", "candidat_sha256")}}}]}


def _alterer(w: dict, nom: str) -> None:
    t = {x["id"]: x for x in w["etapes"]}
    if nom == "besoin-non-couvert":
        t["traduire-besoin"]["entree"]["besoin"]["classe"] = "TOUT_FAIRE"
    elif nom == "contrat-invalide":
        t["traduire-besoin"]["entree"]["besoin"]["contrat"]["champs"][1]["type"] = "devine"
    elif nom == "reparation-ambigue":
        t["traduire-reparation"]["entree"]["besoin"]["contrat"]["cas"].pop(1)
    elif nom == "resultat-inattendu":
        t["importer"]["entree"]["appels"][1]["attendu"] = 2
    elif nom == "capacite-depassee":
        t["planifier"]["entree"]["besoins"]["task:reparer"]["ressources"]["tool:desk"]["quantite"] = 9
    elif nom == "aucune-proposition-recevable":
        t["optimiser"]["entree"]["propositions"].pop("en-parallele")


ALTERATIONS = {"besoin-non-couvert": "traduire-besoin", "contrat-invalide": "traduire-besoin", "reparation-ambigue": "traduire-reparation", "capacite-depassee": "planifier", "resultat-inattendu": "importer", "aucune-proposition-recevable": "optimiser", "refus-humain": "importer", "organisation-changee": "importer", "stockage-altere": "importer"}


def mener(alteration: str | None = None) -> dict:
    """Une mission complète, service redémarré à chaque arrêt. S'arrête là où elle doit s'arrêter ; rien n'est forcé."""
    d, h = Path(tempfile.mkdtemp(prefix="p1trans_")), L.Horloge()
    faits: dict = {"alteration": alteration, "attendu": ALTERATIONS.get(alteration), "redemarrages": 0, "arrets": []}
    try:
        s = S.Service(d, horloge=h)
        L.etablir(s, A)
        ap = lambda qui, op, **k: s.appeler(s.operateur(A, "actor:" + qui), op, k)["resultat"]  # noqa: E731
        w = transversale()
        _alterer(w, alteration or "")
        ap("ada", "mission.creer", mission_ref=M, workflow=w)
        for _ in range(4):
            r = ap("ada", "mission.avancer", mission_ref=M)
            s = S.Service(d, horloge=h)                                       # redémarrage : tout est relu depuis le disque
            faits["redemarrages"] += 1
            if r["etat"] != "EN_ATTENTE":
                break
            faits["arrets"].append(r["arret"])
            x = ap("lin", "approbation.lire", demande_ref=r["demande_ref"])
            if alteration == "organisation-changee":
                m = L._remplacer(C.missions("T0"), A)
                h.avancer(hours=1)
                ap("ada", "organisation.evoluer", transitions=[], missions={"tasks": m["tasks"], "resource_observations": [{**y, "capacity_value": 4} for y in m["resource_observations"]]})
            if alteration == "stockage-altere":
                import sqlite3
                con = sqlite3.connect(d / "service.db")
                con.execute("DROP TRIGGER p1c_objets_UPDATE")
                con.execute("UPDATE p1c_objets SET corps=replace(corps,'LIGNE_INVALIDE','LIGNE_VALIDE') WHERE genre='mission'")
                con.commit()
                con.close()
            try:
                ap("lin", "approbation.decider", demande_ref=r["demande_ref"], liaison_sha256=x["liaison_sha256"], choix="REFUSER" if alteration == "refus-humain" else "APPROUVER", motif="démonstration")
            except S.Refus as exc:
                return {**faits, "etat": "ARRETEE", "arret": "importer:" + exc.code, "conforme": alteration in ("organisation-changee", "stockage-altere")}
            if alteration == "refus-humain":
                r = ap("ada", "mission.lire", mission_ref=M)
                try:
                    ap("ada", "mission.avancer", mission_ref=M)
                except S.Refus as exc:
                    return {**faits, "etat": r["etat"], "arret": "importer:" + exc.code, "conforme": r["etat"] == "REFUSEE" and "importer" in r["restantes"]}
        m = ap("ada", "mission.lire", mission_ref=M)
        faits |= {"etat": r["etat"], "faites": r["faites"], "arret": r["arret"], "durees_s": {k: v["duree_s"] for k, v in m["resultats"].items() if "duree_s" in v}}
        if alteration:
            return {**faits, "conforme": r["etat"] == "BLOQUEE" and set(r["arret"]["etapes"]) == {faits["attendu"]} and "restituer" in r["restantes"]}
        if r["etat"] != "TERMINEE":
            return {**faits, "conforme": False}
        v = {k: x["sortie"] for k, x in m["resultats"].items()}
        rel = v["importer"]["valeurs"]["releves"]
        faits["liaisons"] = {"source_executee_est_celle_construite": N._sha(v["construire"]["candidat"].encode()) == v["construire"]["candidat_sha256"], "deux_lignes_acceptees": rel["acceptees"] == [{"agent": "agent-1", "duree": 7}, {"agent": "agent-3", "duree": 5.5, "code": "B"}],
                             "rejets_motives": [x["erreurs"] for x in rel["rejets"]] == [["heures:BORNES"], ["nom:ABSENT"], ["code:VALEUR"]], "seule_la_version_fidele_est_recevable": v["optimiser"]["admissibles"] == ["en-parallele"], "approbation_liee": m["resultats"]["importer"]["approbation"] is not None}
        faits["optimisation"] = {k: {y: z for y, z in x.items() if y in ("duree_s", "gain_mesure", "recevable", "conservation")} for k, x in v["optimiser"]["propositions"].items()}
        faits["traces"] = {k: v[k]["trace"] for k in ("traduire-besoin", "traduire-reparation")}
        ap("ada", "mission.cloturer", mission_ref=M)
        faits["preuves"] = ap("ada", "preuves.verifier")
        return {**faits, "conforme": r["etat"] == "TERMINEE" and all(faits["liaisons"].values()) and faits["redemarrages"] >= 2}
    finally:
        N._muet(shutil.rmtree, d, True)


def longitudinale() -> dict:
    """GOUVERNER dans la durée, par le service : cinq périodes ; à chacune, droits, plan et propositions sont recalculés sur l'organisation du moment."""
    d, h, per = Path(tempfile.mkdtemp(prefix="p1long_")), L.Horloge(), []
    try:
        s = S.Service(d, horloge=h)
        L.etablir(s, A)
        for a in L.EQUIPE:
            s.inscrire(A, L.principal_de(A, a), a, list(S.DROITS))
        for i, t in enumerate(C.T):
            h.t = S.I._time(C.T[t])
            s = S.Service(d, horloge=h)
            ap = lambda qui, op, **k: s.appeler(s.operateur(A, qui), op, k)["resultat"]  # noqa: E731, B023
            x: dict = {"periode": t, "titre": C.TITRES[t]}
            chef = L._remplacer(C.missions(t), A)["missions"][0]["lead_actor_ref"]
            if i:
                tr = L._remplacer(C.TRANSITIONS[list(C.T)[i - 1]](), A)
                e = ap("actor:ada" if i < 2 else "actor:lin", "organisation.evoluer", transitions=tr, missions=L._remplacer(C.missions(t), A))
                x |= {"transitions": len(tr), "a_revoir": e["missions_a_revoir"], "signalements": len(e["signalements"] or [])}
            x["acteurs_actifs"] = ap(chef, "organisation.lire")["acteurs_actifs"]
            w = {"etapes": [{"id": "examiner", "fonction": "organisation.examiner", "acteur": chef}, {"id": "planifier", "fonction": "capacite.planifier", "acteur": chef, "depend_de": ["examiner"], "entree": {"besoins": copy.deepcopy(C.BESOINS)}}, {"id": "attendre", "fonction": "besoin.traduire", "acteur": chef, "depend_de": ["planifier"], "approbation": True, "entree": {"valeur": {"periode": t}}}]}
            if i == 0:
                ap(chef, "mission.creer", mission_ref=M, workflow=w)
            else:
                ancien = [t2["acteur"] for t2 in ap(chef, "mission.lire", mission_ref=M)["workflow"]["etapes"]]
                x["ancien_executant_encore_valide"] = set(ancien) <= set(x["acteurs_actifs"])
                w["etapes"][1]["entree"]["besoins"]["task:relire"]["duree_h"] = 5 + i
                ap(chef, "mission.modifier", mission_ref=M, workflow=w)
            r = ap(chef, "mission.avancer", mission_ref=M)
            v = ap(chef, "mission.lire", mission_ref=M)["resultats"]
            x |= {"etat": r["etat"], "arret": r["arret"], "plan_h": v["planifier"]["sortie"]["duree_totale_h"] if "planifier" in v else None, "constats": v["examiner"]["sortie"]["constats"] if "examiner" in v else None, "chef": chef}
            per.append(x)
        o = ap(chef, "organisation.lire")
        c = {"cinq_versions_de_l_organisation": [y["version"] for y in ap(chef, "organisation.historique")] == [1, 2, 3, 4, 5], "historique_complet": len(o["transitions"]) == sum(y.get("transitions", 0) for y in per), "responsables_successifs": len({y["chef"] for y in per}) > 1,
             "acteurs_differents": len({tuple(y["acteurs_actifs"]) for y in per}) > 1, "propositions_differentes": len({y["plan_h"] for y in per}) > 1, "chaque_periode_attend_une_personne": all(y["etat"] == "EN_ATTENTE" for y in per), "preuves": bool(ap(chef, "preuves.verifier")["tete"])}
        return {"schema": "P1_FUNCTIONAL_01_LONGITUDINAL_V1", "donnees": "FICTIVES", "periodes": per, "controles": c, "conforme": all(c.values())}
    finally:
        N._muet(shutil.rmtree, d, True)


def _lancer(a):
    return longitudinale() if a == "LONGITUDINALE" else mener(a)


def tout(processus_: int = 4) -> dict:
    with ProcessPoolExecutor(processus_) as ex:
        r = list(ex.map(_lancer, ["LONGITUDINALE", None, *ALTERATIONS]))
    return {"schema": "P1_FUNCTIONAL_01_MISSIONS_V1", "donnees": "FICTIVES", "longitudinale": r[0], "transversale": r[1], "alterations": r[2:], "alterations_arretees": sum(x["conforme"] for x in r[2:]), "conforme": all(x["conforme"] for x in r), "effets_reels": 0, **S.AUTORITE}


if __name__ == "__main__":
    import sys
    x = tout()
    if len(sys.argv) > 1:
        Path(sys.argv[1]).write_text(json.dumps(x, ensure_ascii=False, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({"conforme": x["conforme"], "transversale": x["transversale"].get("liaisons") or x["transversale"], "longitudinale": x["longitudinale"]["controles"], "alterations": [[y["alteration"], y["etat"], y["conforme"], y["arret"]] for y in x["alterations"]]}, ensure_ascii=False, indent=1))
