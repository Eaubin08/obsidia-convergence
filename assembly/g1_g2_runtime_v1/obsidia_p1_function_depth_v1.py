"""Contre-épreuves supplémentaires sur les fonctions et capacités les moins éprouvées (P1-METADATA-05).

Même règle que METADATA-03/04, inchangée : la chaîne saine doit aller au bout ; UNE altération réelle doit l'arrêter à l'étape annoncée, pour la raison annoncée (ou modifier le dossier de relecture, pour un avis consultatif).
Une panne quelconque ne compte pas : le code attendu doit figurer dans le refus natif. Aucun ALLOW n'est fabriqué, aucune réponse d'organe n'est simulée.
"""
from __future__ import annotations

import copy
import json
import shutil
import tempfile
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import obsidia_p1_chain_organs_v1 as B
import obsidia_p1_native_organs_v1 as N
import obsidia_p1_organ_trials_v1 as T
import obsidia_p1_reunification_v1 as U

G, O, C = "GOUVERNER", "OPTIMISER", "CONSTRUIRE"


def _vue(o, c, p, cle, valeur): p["vues"]["structure"] = {**p["vues"]["structure"], cle: valeur}
def _sans_vue(o, c, p): p["vues"]["structure"] = {k: v for k, v in p["vues"]["structure"].items() if k != "result_hash"}
def _isolation(o, c, p): c["apres_travail"] = lambda t: t.update(isolation={})
def _mandat(p, **k): p["mandat"] = {**p["mandat"], **k}


def _producteur_altere(o, c, p):
    """Copie du producteur de contexte historique, un octet ajouté ; la frontière native doit le reconnaître comme altéré."""
    d = Path(p["base"]) / "noyau_copie"
    shutil.copytree(U.HISTORIQUE_KX, d)
    f = d / "context_packet_builder_v2.py"
    f.write_bytes(f.read_bytes() + b"\n# octet de trop\n")
    U.HISTORIQUE_KX = d                                                      # dans CE processus d'essai seulement


# nom : (chaîne, organes, étape d'arrêt, code attendu dans le refus, altération, description, fonctions et capacités concernées)
EPREUVES = {
    "interface-qui-s-autorise": (G, (), "OBSERVER", "structure", lambda o, c, p: _vue(o, c, p, "execution_authorized", True), "une vue d'administration se déclare autorisée", (12,)),
    "interface-sans-empreinte": (G, (), "OBSERVER", "structure", _sans_vue, "une vue d'administration arrive sans empreinte de résultat", (1, 12)),
    "interface-hors-contrat": (G, (), "OBSERVER", "structure", lambda o, c, p: _vue(o, c, p, "operation_status", "WRITE_DONE"), "une vue annonce une écriture", (12,)),
    "entree-illisible": (C, (), "TRADUIRE LA STRUCTURE", "", lambda o, c, p: o.update(source="def total(prix, quantite:\n    return 1\n"), "code source illisible", (1, 3, "C25")),
    "demande-hors-schema": (C, (), "CANONICALISER LA DEMANDE", "", lambda o, c, p: o["demande"].update(schema="AUTRE_SCHEMA"), "demande produit d'un autre schéma", (2, 1)),
    "demande-qui-s-autorise": (C, (), "CANONICALISER LA DEMANDE", "", lambda o, c, p: o["demande"].update(execution_authorized=True), "la demande client contient sa propre autorisation", (2,)),
    "demande-sans-mesure": (C, ("traduction",), "TRADUIRE LE DOMAINE", "", lambda o, c, p: o["traduction_domaine"]["demande"]["operation_payload"].pop("value"), "la mesure demandée est absente", (2,)),
    "domaine-contredit": (C, ("traduction",), "TRADUIRE LE DOMAINE", "", lambda o, c, p: o["traduction_domaine"]["demande"].update(domain="autre_domaine"), "le domaine ne correspond pas au contrat", (2, 3)),
    "format-inconnu": (C, (), "COMPOSER LES CAPACITES", "", lambda o, c, p: (o["formats"].append("FORMAT_INCONNU"), _mandat(p, allowed_formats=["PYTHON_SOURCE", "FORMAT_INCONNU"])), "format autorisé mais sans capacité connue", (10, 3, "C25")),
    "format-hors-mandat": (C, (), "COMPOSER LES CAPACITES", "", lambda o, c, p: _mandat(p, allowed_formats=["JSON_TEXT"]), "le mandat ne couvre pas ce format", (10,)),
    "fonction-absente": (C, (), "ANALYSER LE CANDIDAT", "FONCTIONS_ABSENTES", lambda o, c, p: o["fonctions"].append("remise"), "une fonction demandée n'est pas dans le candidat", (9, "C14")),
    "specification-contredite": (C, (), "SPECIFICATION total", "CONTRE_EXEMPLE", lambda o, c, p: o["specification"].update(total="prix * quantite"), "le candidat ne satisfait pas la spécification", (9, "C14")),
    "essai-qui-echoue": (C, (), "QUALIFIER", "FAILED", lambda o, c, p: o["cas"][0].update(attendu=10), "un cas demandé échoue dans le bac à sable", (9, "C14", "C20")),
    "mandat-expire": (C, (), "COMPOSER LES CAPACITES", "MANDATE_EXPIRED", lambda o, c, p: _mandat(p, expires_at="2020-01-01T00:00:00+00:00"), "mandat de construction expiré", (10,)),
    "mandat-sans-droit-de-construire": (C, (), "GOUVERNER LE MANDAT", "", lambda o, c, p: _mandat(p, rights=["READ"]), "le mandat n'accorde que la lecture", (9, "C20")),
    "porte-illisible": (G, (), "PORTE KX108", "PORTE_ILLISIBLE", lambda o, c, p: p.update(porte={"status": "PORTE_ILLISIBLE", "execution_authorized": False}), "la porte du noyau ne répond pas", ("C04",)),
    "producteur-de-contexte-altere": (G, (), "EXCEPTION", "PRODUCTEUR_HISTORIQUE_ALTERE", _producteur_altere, "le producteur de contexte ne correspond plus à sa provenance", ("C24",)),
    "isolation-non-prouvee-gouverner": (G, ("sigma",), "AVIS SIGMA", "AVIS", _isolation, "les preuves d'isolation du travail manquent", (8, "C06")),
    "isolation-non-prouvee-construire": (C, ("sigma",), "AVIS SIGMA", "AVIS", _isolation, "les preuves d'isolation du travail manquent", (8, "C06")),
    "famille-incompatible": (G, ("pouvoirs",), "EXCEPTION", "MANDATE_AUTHORITY_FAMILY_INVALID", lambda o, c, p: c["familles"].update(NATURAL_PERSON=["FAMILLE_INVENTEE", "INDIVIDUAL"]), "famille d'autorité inexistante", ("C03",)),
    "registre-os4-sans-correspondance": (G, ("os",), "COUCHES OS0-OS4", "", lambda o, c, p: c["registre_os4"].update(mappings=[]), "le registre OS4 ne connaît plus la mesure", ("C17",)),
    "remontee-sans-provenance": (G, ("remontee",), "REMONTEE EXTERNE", "EXTERNAL_REPORT_ENVELOPE_INVALID", lambda o, c, p: c["remontee_externe"].update(provenance={}), "signalement extérieur sans provenance", ("C21",)),
    "offre-prix-invente": (G, ("offre",), "OFFRE", "CHAMPS_HORS_SCHEMA", lambda o, c, p: c["offre"].update(prix_eur=99), "une offre porte un prix non décidé", ("C22",)),
    "memoire-perdue": (G, ("memoire",), "MEMOIRE FRACTALE", "", lambda o, c, p: c.update(apres_persistance=lambda r: [f.unlink() for f in (r / "data").rglob("*.json")]), "les points de mémoire disparaissent avant relecture", ("C16",)),
    "journal-cible-supprimee": (C, ("gouvernee",), "SEPARATION PRE / ACT / POST", "", lambda o, c, p: c.update(apres_preparation=lambda m, env: (m["executions"].parent / "worktree" / o["cible"]).unlink()), "la cible disparaît entre préparation et observation", ("C05", 11)),
    "contexte-pre-altere": (C, ("gouvernee",), "CONTROLE PRE", "", lambda o, c, p: c.update(apres_preparation=lambda m, env: [f.write_text(f.read_text(encoding="utf-8").replace('"CLEAN"', '"DIRTY"'), encoding="utf-8") for f in m["contextes"].rglob("*.json")]), "le contexte pré-exécution est modifié après préparation", ("C04", "C07", 11)),
}


def _lancer(nom: str, partage: dict, altere: bool) -> dict:
    chaine, organes, _, _, alterer, *_ = EPREUVES[nom]
    p = {**{k: copy.deepcopy(v) for k, v in partage.items()}, "base": tempfile.mkdtemp(prefix="p1pro_")}
    base, ctx = Path(p["base"]), B.contexte()
    try:
        sujet = p["org"] if chaine == G else p["besoin"]
        if altere:
            alterer(sujet, ctx, p)
        if chaine == G:
            r = U.chaine_gouverner(sujet, admin=p["vues"].get, porte=p["porte"], contexte=ctx, base=base, at=T.AT, organes=organes or ("rien",))
        else:
            r = U.chaine_construire(sujet, mandat=p["mandat"], base=base, porte=p["porte"], contexte=ctx, organes=organes or ("rien",), apres_preparation=ctx.get("apres_preparation"))
    except Exception as exc:  # noqa: BLE001 — rapportée telle quelle ; ne compte que si l'épreuve l'annonce
        return {"status": "EXCEPTION", "etape": "EXCEPTION", "motif": f"{type(exc).__name__}:{exc}"[:240], "signalements": [], "autorisee": False}
    finally:
        N._muet(shutil.rmtree, base, True)
    d = r.get("dossier_de_relecture", {})
    refusees = [e for e in r["etapes"] if e.get("conforme") is False]
    # l'étape fautive : organe refusé ; sinon la porte si elle ne tient pas ; sinon la dernière étape propre à la chaîne
    propres = [e for e in r["etapes"] if e["etape"] not in ("CONTEXTE KX108 (lecture seule)", "PORTE KX108")]
    fautive = refusees[0] if refusees else r["etapes"][-1] if r["porte"].get("status") != "HOLD" else next((e for e in propres if e["etape"] == EPREUVES[nom][2]), propres[-1])
    motif = {k: fautive.get(k) for k in ("statut", "raison", "raisons", "manques", "problemes", "bac_a_sable") if fautive.get(k)}
    return {"status": r["status"], "etape": fautive["etape"] if r["status"] != "CHAINE_EXECUTEE_EN_LABORATOIRE" else None, "motif": json.dumps(motif, ensure_ascii=False)[:400], "derniere": propres[-1]["etape"], "signalements": d.get("signalements", {}).get(EPREUVES[nom][2]) or [], "autorisee": bool(r["execution_authorized"] or r["action_ticket_issued"])}


def _epreuve(a: tuple) -> dict:
    nom, partage = a
    chaine, organes, etape, code, _, quoi, vise = EPREUVES[nom]
    sain, alt = _lancer(nom, partage, False), _lancer(nom, partage, True)
    if code == "AVIS":
        ok = sain["status"] == alt["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" and sain["signalements"] != alt["signalements"]
    else:
        ok = sain["status"] == "CHAINE_EXECUTEE_EN_LABORATOIRE" and alt["status"] != "CHAINE_EXECUTEE_EN_LABORATOIRE" and alt["etape"] == etape and code in alt["motif"]
    return {"epreuve": nom, "chaine": chaine, "etape": etape, "alteration": quoi, "vise": list(vise), "influent": ok, "sain": sain, "altere": alt}


def eprouver(noms=None, processus: int = 4) -> dict:
    partage = T.preparer()
    with ProcessPoolExecutor(processus, max_tasks_per_child=1) as ex:        # processus neuf : une épreuve modifie un module
        r = list(ex.map(_epreuve, [(n, partage) for n in (noms or EPREUVES)]))
    return {"schema": "P1_METADATA_05_FUNCTION_DEPTH_V1", "epreuves": r, "nombre": len(r), "influents": sum(x["influent"] for x in r), "sans_influence": [x["epreuve"] for x in r if not x["influent"]], "autorisations": sum(x[k]["autorisee"] for x in r for k in ("sain", "altere")), **U.AUTORITE}


if __name__ == "__main__":
    import sys
    r = eprouver(sys.argv[2:] or None)
    if len(sys.argv) > 1 and sys.argv[1] != "-":
        Path(sys.argv[1]).write_text(json.dumps(r, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    print(r["influents"], "/", r["nombre"], "autorisations", r["autorisations"])
    for x in r["epreuves"]:
        print("OK " if x["influent"] else "NON", x["epreuve"], "|", x["sain"]["status"], x["sain"]["motif"][:120] if x["sain"]["status"] != "CHAINE_EXECUTEE_EN_LABORATOIRE" else "", "|", x["altere"]["etape"], x["altere"]["motif"][:230])
