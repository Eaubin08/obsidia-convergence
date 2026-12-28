"""Contre-épreuves des organes raccordés (P1-METADATA-03) : la même chaîne, avec le même organe natif, sur une entrée saine puis sur la même entrée réellement altérée.

Un organe est dit INFLUENT seulement si l'issue de la chaîne change : arrêt pour un organe bloquant, dossier de relecture modifié pour un organe consultatif.
Les vues d'administration et la réponse de la porte KX108 sont lues une fois puis réutilisées : elles ne font pas l'objet de l'épreuve. Laboratoire uniquement.
"""
from __future__ import annotations

import base64
import copy
import json
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import obsidia_p1_chain_organs_v1 as B
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_reunification_v1 as U

EXEMPLES = N.CONTEXTE.parent
AT = "2026-12-15T10:00:00Z"
LENT = "def total(n):\n    s = 0\n    for i in range(n):\n        s = s + i\n    return s\n"
VITE = "def total(n):\n    return n * (n - 1) // 2 if n > 0 else 0\n"
CAS = [{"nom": "a", "expression": "total(200)", "attendu": 19900}, {"nom": "zero", "expression": "total(0)", "attendu": 0}]


def temoin_laboratoire(tete: str, compteur: int, compteur_local: int) -> dict:
    """Clé éphémère créée sur ce poste : sert à éprouver la vérification, ne prouve AUCUNE indépendance."""
    import scripts.obsidia_p1_functions_cli_v1 as F
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
    from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
    k = Ed25519PrivateKey.generate()
    d = {"schema": F.WITNESS_SCHEMA, "witness_id": "temoin:laboratoire", "counter": compteur, "state_head_sha256": tete, "issued_at_utc": AT}
    d["signature_b64"] = base64.b64encode(k.sign(F._canon(d))).decode()
    return {"declaration": d, "cle_publique": base64.b64encode(k.public_key().public_bytes(Encoding.Raw, PublicFormat.Raw)).decode(), "compteur_local": compteur_local}


def _interfaces_alterees(base: Path) -> Path:
    from scripts.obsidia_p1_governed_interface_evidence_v1 import collect_governed_interface_evidence
    d = base / "interfaces"
    for f in (Path(x["path"]).relative_to(N.RUNTIME) for x in collect_governed_interface_evidence(N.RUNTIME)["source_files"].values()):
        (d / f).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(N.RUNTIME / f, d / f)
    f = sorted(x for x in d.rglob("*.py"))[0]
    f.unlink()
    return d


def _ecrire(chemin: Path, texte: str) -> None:
    Path(chemin).write_text(texte, encoding="utf-8", newline="\n")


# (chaîne, organe, étape observée, altération) ; « o » organisation, « c » contexte, « b » besoin
def _g_workflow(o, c, d): o["mission_extension"]["dependencies"].append({**o["mission_extension"]["dependencies"][0], "dependency_ref": "dependency:boucle", "from_task_ref": "task:intake", "to_task_ref": "task:verify"})
def _g_missions(o, c, d): o["mission_extension"]["missions"][0]["lead_actor_ref"] = "actor:inconnu"
def _g_ressource(o, c, d): o["mission_extension"]["resource_observations"][0]["status"] = "UNAVAILABLE_DECLARED"
def _g_contrat(o, c, d): o["mission_extension"]["missions"][0]["effect_policy"] = "CLIENT_REAL_EFFECT"
def _g_casquette(o, c, d): c["casquettes"] = c["casquettes"][1:]
def _g_roles(o, c, d): c["demandes_acteurs"][1]["requested_action"] = "EXECUTE_WRITE"
def _g_familles(o, c, d): c["familles"] = {}
def _g_constitution(o, c, d): c["dispositions"].append("ART-999")
def _g_os(o, c, d): c["observation_os4"]["unit"] = "kelvin"
def _g_remontee(o, c, d): c["remontee_externe"]["source_kind"] = "AUTORITE_AUTOPROCLAMEE"
def _g_neutralite(o, c, d): c["perspectives"]["restitution"] = [x for x in c["perspectives"]["restitution"] if "12 bars" not in x]
def _g_responsabilite(o, c, d): o["actor_assignment_extension"]["assignments"][0]["evidence_refs"] = []
def _g_interfaces(o, c, d): c["racine_interfaces"] = str(_interfaces_alterees(d))
def _g_offre(o, c, d): c["offre"].update(statut="VALIDEE", validee=True)
def _g_conservation(o, c, d): c["sources_protegees"][sorted(c["sources_protegees"])[0]] = "0" * 64
def _g_ancrage(o, c, d): c["temoin"] = temoin_laboratoire(N._sha(o), 8, 7)
def _g_sigma(o, c, d): o["actor_assignment_extension"]["responsibilities"][0].update(evidence_refs=["evidence:review"], provenance_refs=["fixture:review"])
def _g_attente(o, c, d): c["apres_travail"] = lambda t: _ecrire(t["worktree"] / "organization_etrangere.json", "{}")
def _g_reprise(o, c, d): o["mission_extension"]["missions"][0]["deadline_utc"] = "2027-01-20T00:00:00Z"
def _g_memoire(o, c, d): c["apres_persistance"] = lambda r: [_ecrire(f, f.read_text(encoding="utf-8").replace("task:intake", "task:autre")) for f in (r / "data").rglob("*.json*")]


def _c_traduction(o, c, d): o["traduction_domaine"]["demande"]["operation_payload"]["reported_unit"] = "degF"
def _c_composition(o, c, d): o["representation_cible"] = "WASM_BINAIRE_SIGNE"
def _c_workflow(o, c, d): o["workflow"] = [["traduire", ["relire"]], ["construire", ["traduire"]], ["relire", ["construire"]]]
def _c_ressource(o, c, d): o["ressources_indisponibles"] = ["bac-a-sable:wsl"]
def _c_constitution(o, c, d): o["dispositions"] = ["ART-33", "ART-999"]
def _c_enveloppe(o, c, d): c["apres_travail"] = lambda t: _ecrire(t["worktree"] / t["cible"], "x = 1\n")
def _c_pre(o, c, d): c["apres_preparation"] = lambda m, env: [_ecrire(f, f.read_text(encoding="utf-8").replace(env["execution_authority_hash"], "0" * 64)) for f in m["executions"].rglob("*.json")]
def _c_binder(o, c, d): o["couche"] = "OS3"
def _c_journal(o, c, d): c["apres_preparation"] = lambda m, env: _ecrire(m["executions"].parent / "worktree" / o["cible"], "effet = 'hors autorisation'\n")


EPREUVES = {
    "G.workflow": ("GOUVERNER", "workflow", "WORKFLOW", _g_workflow, "dépendance circulaire entre deux tâches"),
    "G.missions": ("GOUVERNER", "missions", "DOSSIERS DE MISSION", _g_missions, "responsable de mission inconnu"),
    "G.contrat": ("GOUVERNER", "contrats", "CONTRATS DE MISSION", _g_contrat, "mission réclamant un effet réel chez le client"),
    "G.ressource": ("GOUVERNER", "contrats", "RESSOURCES", _g_ressource, "ressource demandée déclarée indisponible"),
    "G.juridiction": ("GOUVERNER", "pouvoirs", "JURIDICTION", _g_casquette, "casquette compétente retirée"),
    "G.separation": ("GOUVERNER", "pouvoirs", "SEPARATION DES POUVOIRS", _g_roles, "un agent demande EXECUTE_WRITE"),
    "G.familles": ("GOUVERNER", "pouvoirs", "FAMILLES D'AUTORITE", _g_familles, "familles d'acteurs non déclarées"),
    "G.constitution": ("GOUVERNER", "constitution", "CONSTITUTION", _g_constitution, "référence à une disposition inexistante"),
    "G.os": ("GOUVERNER", "os", "COUCHES OS0-OS4", _g_os, "unité non prévue par le registre OS4"),
    "G.remontee": ("GOUVERNER", "remontee", "REMONTEE EXTERNE", _g_remontee, "source externe d'un genre inconnu"),
    "G.neutralite": ("GOUVERNER", "neutralite", "NEUTRALITE DE LA RESTITUTION", _g_neutralite, "la seconde mesure disparaît de la restitution"),
    "G.responsabilites": ("GOUVERNER", "responsabilites", "RESPONSABILITES CAUSALES", _g_responsabilite, "affectation sans preuve"),
    "G.interfaces": ("GOUVERNER", "interfaces", "INTERFACES D'ECRITURE", _g_interfaces, "une source d'interface gouvernée manque (copie de laboratoire)"),
    "G.offre": ("GOUVERNER", "offre", "OFFRE", _g_offre, "offre déclarée validée sans décision"),
    "G.conservation": ("GOUVERNER", "conservation", "CONSERVER LES PROJETS", _g_conservation, "une source protégée ne correspond plus à son empreinte"),
    "G.ancrage": ("GOUVERNER", "ancrage", "ANCRAGE ANTI-RETOUR", _g_ancrage, "le témoin a vu un compteur plus récent"),
    "G.sigma": ("GOUVERNER", "sigma", "AVIS SIGMA", _g_sigma, "la provenance manquante est fournie"),
    "G.attente": ("GOUVERNER", "attente", "ATTENTE ET REPRISE", _g_attente, "fichier étranger dans l'unité de travail"),
    "G.reprise": ("GOUVERNER", "reprise", "CONTINUITE (point de reprise)", _g_reprise, "l'organisation a changé depuis le point de reprise"),
    "G.memoire": ("GOUVERNER", "memoire", "MEMOIRE FRACTALE", _g_memoire, "relation persistée falsifiée avant relecture"),
    "O.mesure": ("OPTIMISER", "mesure", "MESURER L'EXECUTION", None, "la version proposée est la plus lente"),
    "C.traduction": ("CONSTRUIRE", "traduction", "TRADUIRE LE DOMAINE", _c_traduction, "unités contradictoires dans la demande"),
    "C.composition": ("CONSTRUIRE", "composition", "COMPOSER LA TRADUCTION", _c_composition, "représentation cible sans chemin connu"),
    "C.workflow": ("CONSTRUIRE", "workflow", "WORKFLOW", _c_workflow, "plan de construction circulaire"),
    "C.ressource": ("CONSTRUIRE", "contrats", "RESSOURCES", _c_ressource, "bac à sable déclaré indisponible"),
    "C.constitution": ("CONSTRUIRE", "constitution", "CONSTITUTION", _c_constitution, "référence à une disposition inexistante"),
    "C.enveloppe": ("CONSTRUIRE", "gouvernee", "PREPARER L'EXECUTION GOUVERNEE", _c_enveloppe, "la cible a changé avant la préparation"),
    "C.pre": ("CONSTRUIRE", "gouvernee", "CONTROLE PRE", _c_pre, "empreinte d'autorité falsifiée après préparation"),
    "C.binder": ("CONSTRUIRE", "gouvernee", "BINDER ET RECU", _c_binder, "artefact lié à OS3, dont le producteur n'est pas reconnu"),
    "C.journal": ("CONSTRUIRE", "gouvernee", "SEPARATION PRE / ACT / POST", _c_journal, "cible modifiée hors autorisation"),
}


def _executer(nom: str, partage: dict, altere: bool) -> dict:
    chaine, organe, etape, alterer, _ = EPREUVES[nom]
    base, ctx = Path(tempfile.mkdtemp(prefix="p1epr_")), B.contexte()
    try:
        if chaine == "GOUVERNER":
            org, precedent = copy.deepcopy(partage["org"]), None
            if organe == "ancrage":
                ctx["temoin"] = temoin_laboratoire(N._sha(org), 7, 7)
            if organe == "reprise":
                precedent = json.loads(json.dumps(N.point_de_reprise(N.contrat_mission("mission:admin-review", "o", ["s"], [], ["x"]), {}, org, base)["checkpoint"]))
            if altere:
                alterer(org, ctx, base)
            r = U.chaine_gouverner(org, admin=partage["vues"].get, porte=partage["porte"], contexte=ctx, base=base, at=AT, organes=(organe,), precedent=precedent)
        elif chaine == "OPTIMISER":
            import obsidia_p1_engineering_projects_v1 as EP
            x, y = (VITE, LENT) if altere else (LENT, VITE)
            r = U.chaine_optimiser(x, y, ["total"], objectif="réduire la durée", cas=CAS, tester=EP.run_sandbox_tests, porte=partage["porte"], contexte=ctx, base=base, organes=(organe,), exiger="duree")
        else:
            besoin = copy.deepcopy(partage["besoin"])
            if altere:
                alterer(besoin, ctx, base)
            r = U.chaine_construire(besoin, mandat=partage["mandat"], base=base, porte=partage["porte"], contexte=ctx, organes=(organe,), apres_preparation=ctx.get("apres_preparation"))
    except Exception as exc:  # noqa: BLE001 — une exception n'est PAS une influence démontrée : elle est rapportée telle quelle
        return {"status": "EXCEPTION", "etape": f"{type(exc).__name__}:{str(exc)[:200]}", "refus": [], "raisons": [], "signalements": [], "execution_authorized": False, "ticket": False, "arrivee_a_l_etape": False}
    else:
        vues = [e for e in r["etapes"] if e["etape"] == etape]
        d = r.get("dossier_de_relecture", {})
        return {"status": r["status"], "etape": vues[-1]["statut"] if vues else "NON_ATTEINTE", "refus": sorted(d.get("refus", {})), "raisons": d.get("refus", {}).get(etape) or [], "signalements": d.get("signalements", {}).get(etape) or [],
                "execution_authorized": r["execution_authorized"], "ticket": r["action_ticket_issued"], "arrivee_a_l_etape": bool(vues),
                "derniere_etape": None if r["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" else {k: r["etapes"][-1].get(k) for k in ("etape", "statut", "raison", "raisons", "problemes")}}
    finally:
        N._muet(shutil.rmtree, base, True)


def _epreuve(a: tuple) -> dict:
    nom, partage = a
    sain, altere = _executer(nom, partage, False), _executer(nom, partage, True)
    chaine, organe, etape, _, quoi = EPREUVES[nom]
    arret = sain["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" and altere["status"] == "CHAINE_ARRETEE" and etape in altere["refus"]
    avis = sain["status"] == altere["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" and sain["signalements"] != altere["signalements"]
    return {"epreuve": nom, "chaine": chaine, "organe": organe, "etape": etape, "alteration": quoi, "influence": "ARRET_DE_LA_CHAINE" if arret else "DOSSIER_DE_RELECTURE_MODIFIE" if avis else "AUCUNE", "influent": arret or avis, "sain": sain, "altere": altere}


def preparer() -> dict:
    import scripts.obsidia_p1_functions_cli_v1 as F
    lire = lambda p: json.loads(Path(p).read_text(encoding="utf-8"))  # noqa: E731
    return {"org": lire(F.DEFAULT_INPUT), "vues": {op: F._admin(op, Path(F.DEFAULT_INPUT), AT) for op in U.OPERATIONS_ADMIN}, "porte": U.porte_noyau(), "besoin": lire(EXEMPLES / "BESOIN.json"), "mandat": lire(EXEMPLES / "MANDAT.json")}


def eprouver(noms=None, processus: int = 4) -> dict:
    partage = preparer()
    with ProcessPoolExecutor(processus) as ex:
        r = list(ex.map(_epreuve, [(n, partage) for n in (noms or EPREUVES)]))
    return {"schema": "P1_METADATA_03_ORGAN_TRIALS_V1", "porte": partage["porte"], "epreuves": r, "nombre": len(r), "influents": sum(x["influent"] for x in r), "sans_influence": [x["epreuve"] for x in r if not x["influent"]],
            "autorisations": sum(x[k]["execution_authorized"] or x[k]["ticket"] for x in r for k in ("sain", "altere")), **U.AUTORITE}
