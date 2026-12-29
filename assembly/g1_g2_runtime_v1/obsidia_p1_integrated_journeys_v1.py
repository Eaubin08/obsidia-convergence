"""P1-RUNTIME-UNIFICATION-01 : cinq organisations FICTIVES, un seul runtime.

Chaque parcours est un BESOIN de classe WORKFLOW : le traducteur le compile, le service le persiste, l'ordonnanceur l'avance, une personne décide.
Aucun parcours n'a de code d'exécution propre. Les données sont des paramètres : les changer change le résultat, et parfois le chemin suivi.
"""
from __future__ import annotations

import base64
import io

import obsidia_p1_client_service_v1 as S
import obsidia_p1_need_translation_v1 as T
import obsidia_p1_scheduler_v1 as O
import obsidia_p1_service_lab_v1 as L

D = lambda i, c="": {"$de": i, "champ": c}  # noqa: E731
DEUX = {"pilote": "actor:ada", "verificateur": "actor:lin"}
MISSION = "mission:lot-0"


def _fin(ops: list[str], objet: str, contraintes: list[dict], *, avis: bool = True, **x) -> list[dict]:
    """La fin commune : contraintes évaluées, composition qualifiée, avis consultatif, proposition soumise à une personne ; sinon, un constat."""
    return [{"id": "contraintes", "role": "verificateur", "action": "metier.contraindre", "entree": {"contraintes": contraintes}, "exception": {"alors": "constat"}},
            {"id": "composition", "role": "verificateur", "action": "composition.qualifier", "entree": {"operations": {i: D(i) for i in ops}, "contraintes": D("contraintes")}},
            {"id": "avis", "role": "verificateur", "action": "sigma.aviser", "entree": {"composition": D("composition")}},
            {"id": "proposition", "role": "pilote", "action": "proposition.presenter", "entree": {"objet": objet, "composition": D("composition"), "avis": D("avis"), **x}, "si": {"de": "contraintes", "champ": "valide", "egal": True}, "approbation": True},
            {"id": "constat", "role": "pilote", "action": "besoin.traduire", "entree": {"valeur": {"refus": D("contraintes", "ecarts")}}}]


def _besoin(objectif, acteurs, etapes, contraintes=(), livrables=("proposition",), **x) -> dict:
    return {"classe": "WORKFLOW", "objectif": objectif, "contrat": {"objectif": objectif, "acteurs": acteurs, "etapes": etapes, "livrables": list(livrables), "reussite": [{"etape": "composition", "champ": "valide", "egal": True}, {"etape": "proposition", "champ": "nature", "egal": "PROPOSITION"}],
                                                                    "contraintes": [{"type": "APPROBATION_AVANT", "a": "proposition"}, {"type": "SEPARATION", "a": "composition", "b": "proposition"}, *contraintes], **x}}


# ───────────── A — Obsidia ─────────────
def obsidia(releve: dict, sources: list[dict] | None = None) -> dict:
    p = lambda i, e: {"id": i.lower(), "role": "pilote", "action": "pilote.etape", "entree": {"etape": i, **e}}  # noqa: E731
    r = D("observation", "releve")
    sources = sources or [{"ref": "un", "version": "1", "fichiers": {"a.py": "def total(x, y):\n    return x + y\n"}}, {"ref": "deux", "version": "1", "fichiers": {"a.py": "def total(a, b):\n    return a + b\n"}}]
    reu = {"sources": sources, "conditions_de_qualification": ["garanties conservées"], "conditions_d_arret": ["contradiction non tranchée"]}
    f = lambda i, e: {"id": i.lower(), "role": "verificateur", "action": "reunification.etape", "entree": {"etape": i, **e}}  # noqa: E731
    return _besoin("observer les chantiers, diagnostiquer, proposer sans rien modifier", DEUX, [
        p("OBSERVATION", {"releve": {"$entree": "releve"}}), p("COMPREHENSION", {"releve": r}), p("DIAGNOSTIC", {"releve": r, "comprehension": D("comprehension")}), p("PLANIFICATION", {"releve": r, "comprehension": D("comprehension"), "diagnostic": D("diagnostic")}),
        p("COMPARAISON", {"releve": r, "diagnostic": D("diagnostic"), "plan": D("planification")}),
        f("INVENTORIER", {"contrat": {"$entree": "reunification"}}), f("CLASSER", {"inventaire": D("inventorier")}),
        {"id": "observer", "role": "pilote", "operation": {"domaine": "E01", "nom": "OBSERVER_CHANTIERS"}, "entree": {"depot_cible": "obsidia-convergence", "branche": D("observation", "releve.reference.nom")}, "constats": {"git_readonly": "observation"}, "preuves": {"sha256_observation": "observation"}},
        {"id": "raccorder", "role": "pilote", "operation": {"domaine": "E01", "nom": "PROPOSER_RACCORD"}, "entree": {"chaine_dormante": D("comparaison", "propositions"), "module_cible": "aucun"}, "constats": {"bac_a_sable": "classer"}, "preuves": {"hash_contrat_build09": "comparaison"}},
        *_fin(["observer", "raccorder"], "suites à donner aux chantiers relevés", [{"id": "releve-stable", "domaine": "E01", "valeur": D("observation", "releve.empreinte.0"), "regle": "egal", "attendu": D("observation", "releve.empreinte.1")}, {"id": "disque-libre", "domaine": "E01", "valeur": D("observation", "releve.machine.disque_libre_pourcent"), "regle": "au_moins", "attendu": 2, "unite": "%"}], alternatives=D("comparaison", "propositions"))],
        entrees={"releve": releve, "reunification": reu})


# ───────────── B — entreprise commerciale ─────────────
def commerciale(quantite: int = 5, stock: list[dict] | None = None, sku: str = "SKU-42", plafond: int = 20) -> dict:
    stock = stock or [{"sku": "SKU-42", "quantite": 12, "unite": "boites"}, {"sku": "SKU-7", "quantite": 3, "unite": "boites"}]
    crm = "client,dernier_contact_j\nAlba,12\nBrio,95\nBrio,95\nCima,140\n"
    lec = lambda i, dep: {"id": i, "fonction": "logiciel.lire", "acteur": "actor:ada", "depend_de": dep, "entree": {"format": "SQL_SELECT", "contenu": {"tables": {"stocks": stock}}, "requete": f"SELECT sku, quantite FROM stocks WHERE sku = '{x}'"}} if (x := {"lire-a": "SKU-42", "lire-b": "SKU-7"}[i]) else None  # noqa: E731
    return _besoin("préparer une commande et la relance des prospects", {**DEUX, "commercial": "actor:lin"}, [
        {"id": "lire-stock", "role": "pilote", "action": "logiciel.lire", "entree": {"format": "SQL_SELECT", "contenu": {"tables": {"stocks": {"$entree": "stock"}}}, "requete": f"SELECT sku, quantite, unite FROM stocks WHERE sku = '{sku}'"}},
        {"id": "lire-prospects", "role": "pilote", "action": "logiciel.lire", "entree": {"format": "CSV_BYTES", "contenu": {"$entree": "crm"}}},
        {"id": "prospects", "role": "pilote", "operation": {"domaine": "E02", "nom": "ANALYSER_PROSPECTS"}, "entree": {"export_crm_id": D("lire-prospects", "source_sha256"), "fenetre_jours": 90}, "constats": {"connecteur_crm_labo": "lire-prospects"}, "preuves": {"hash_export_crm": "lire-prospects"}},
        {"id": "reserver", "role": "commercial", "operation": {"domaine": "E02", "nom": "RESERVER_RESSOURCE"}, "entree": {"sku": D("lire-stock", "valeur.0.sku"), "quantite": quantite, "unite": D("lire-stock", "valeur.0.unite"), "commande_ref": "CMD-100"}, "constats": {"registre_stock_labo": "lire-stock"}, "preuves": {"etat_stock_initial": "lire-stock", "mandat_commercial": "$mandat"}, "ressources": {"tool:desk": {"quantite": 1, "unite": "poste"}}},
        {"id": "organiser", "role": "pilote", "action": "processus.optimiser", "entree": {"avant": {"etapes": [lec("lire-a", []), lec("lire-b", ["lire-a"])]}, "propositions": {"en-parallele": {"etapes": [lec("lire-a", []), lec("lire-b", [])]}}, "tours": 3}},
        *_fin(["prospects", "reserver"], "réserver le stock et relancer les prospects sans suivi", [
            {"id": "stock-suffisant", "domaine": "E02", "grandeur": "quantite", "valeur": quantite, "regle": "au_plus", "attendu": D("lire-stock", "valeur.0.quantite"), "unite": "boites", "unite_valeur": D("reserver", "donnees.unite")}, {"id": "plafond-de-commande", "domaine": "E05", "grandeur": "quantite", "valeur": quantite, "regle": "au_plus", "attendu": plafond, "unite": "boites"},
            {"id": "prospects-lus", "domaine": "E02", "valeur": D("lire-prospects", "valeur.row_count"), "regle": "au_moins", "attendu": 1}], alternatives=D("organiser", "admissibles"))],
        entrees={"stock": stock, "crm": crm})


# ───────────── C — entreprise industrielle ─────────────
def industrielle(temperature: float = 72.5, creneau_h: float = 2, arret_max_min: float = 180, pieces: int = 4) -> dict:
    releve = f"capteur,mesure,valeur,unite\nT-01,temperature,{temperature},celsius\n"
    return _besoin("planifier une maintenance sur mesure relevée et pièce disponible", {**DEUX, "technicien": "actor:noe"}, [
        {"id": "lire-capteurs", "role": "technicien", "action": "logiciel.lire", "entree": {"format": "CSV_BYTES", "contenu": {"$entree": "releve"}}},
        {"id": "lire-pieces", "role": "pilote", "action": "logiciel.lire", "entree": {"format": "SQL_SELECT", "contenu": {"tables": {"pieces": [{"piece": "ROUL-8", "quantite": pieces, "unite": "pieces"}]}}, "requete": "SELECT piece, quantite, unite FROM pieces"}},
        {"id": "mesurer", "role": "technicien", "operation": {"domaine": "E04", "nom": "INGERER_MESURE_CAPTEUR"}, "entree": {"capteur_id": D("lire-capteurs", "valeur.rows.0.capteur"), "metric": D("lire-capteurs", "valeur.rows.0.mesure"), "value": D("lire-capteurs", "valeur.rows.0.valeur"), "unit": D("lire-capteurs", "valeur.rows.0.unite"), "evidence_ref": D("lire-capteurs", "source_sha256")}, "constats": {"source_telemetrie_labo": "lire-capteurs"}, "preuves": {"evidence_ref_capteur": "lire-capteurs"}},
        {"id": "approvisionner", "role": "pilote", "operation": {"domaine": "E02", "nom": "RESERVER_RESSOURCE"}, "entree": {"sku": D("lire-pieces", "valeur.0.piece"), "quantite": 2, "unite": D("lire-pieces", "valeur.0.unite"), "commande_ref": "MAINT-1"}, "constats": {"registre_stock_labo": "lire-pieces"}, "preuves": {"etat_stock_initial": "lire-pieces", "mandat_commercial": "$mandat"}},
        {"id": "planifier", "role": "technicien", "operation": {"domaine": "E04", "nom": "RESERVER_RESSOURCE"}, "entree": {"equipement_id": "PRESSE-03", "creneau_h": creneau_h, "habilitation_hse": "HSE-2026"}, "constats": {"planificateur_resources": "approvisionner"}, "preuves": {"etat_equipement": "mesurer"}, "ressources": {"machine:presse-03": {"quantite": 1, "unite": "machine"}}},
        *_fin(["mesurer", "approvisionner", "planifier"], "intervenir sur la presse", [
            {"id": "temperature-d-intervention", "domaine": "E04", "valeur": D("mesurer", "donnees.value"), "regle": "au_plus", "attendu": 80, "unite": "celsius", "unite_valeur": D("mesurer", "donnees.unit")},
            {"id": "duree-necessaire", "domaine": "E04", "grandeur": "arret", "valeur": creneau_h, "regle": "au_moins", "attendu": 1.5, "unite": "h"}, {"id": "arret-tolere", "domaine": "E02", "grandeur": "arret", "valeur": creneau_h, "unite_valeur": "h", "regle": "au_plus", "attendu": arret_max_min, "unite": "min"},
            {"id": "pieces-disponibles", "domaine": "E02", "valeur": D("lire-pieces", "valeur.0.quantite"), "regle": "au_moins", "attendu": D("approvisionner", "donnees.quantite"), "unite": "pieces"}])],
        contraintes=[{"type": "AVANT", "a": "mesurer", "b": "planifier"}], entrees={"releve": releve})


# ───────────── D — organisation administrative ─────────────
def _docx(lignes: list[str]) -> dict:
    import docx
    d, b = docx.Document(), io.BytesIO()
    for x in lignes:
        d.add_paragraph(x)
    d.save(b)
    return {"base64": base64.b64encode(b.getvalue()).decode()}


def administrative(pieces: list[str] | None = None, delai_j: int = 20) -> dict:
    return _besoin("instruire un dossier et proposer un passage en commission", {**DEUX, "instructeur": "actor:lin"}, [
        {"id": "lire-dossier", "role": "pilote", "action": "logiciel.lire", "entree": {"format": "DOCX_BYTES", "contenu": {"$entree": "dossier"}}},
        {"id": "completude", "role": "pilote", "operation": {"domaine": "E05", "nom": "CONTROLER_COMPLETUDE"}, "entree": {"dossier_id": "DOS-77", "pieces_fournies": D("lire-dossier", "valeur")}, "constats": {"parseur_documentaire": "lire-dossier"}, "preuves": {"hash_pieces_dossier": "lire-dossier"}},
        {"id": "commission", "role": "instructeur", "delegation": "delegation:commission", "operation": {"domaine": "E05", "nom": "RESERVER_RESSOURCE"}, "entree": {"commission_id": "COMM-1", "duree_h": 1, "dossier_id": D("completude", "donnees.dossier_id")}, "constats": {"planificateur_resources": "completude"}, "preuves": {"completude_verifiee": "completude", "mandat_instruction": "$mandat"}},
        *_fin(["completude", "commission"], "inscrire le dossier en commission", [{"id": "delai-legal", "domaine": "E05", "valeur": delai_j, "regle": "au_plus", "attendu": 60, "unite": "j"}, *({"id": "piece-" + p, "domaine": "E05", "valeur": p in (pieces if pieces is not None else ["identite", "justificatif"]), "regle": "egal", "attendu": True} for p in ("identite", "justificatif"))])],
        contraintes=[{"type": "SEPARATION", "a": "completude", "b": "commission"}], entrees={"dossier": _docx(["Dossier DOS-77", *("Pièce : " + p for p in (pieces if pieces is not None else ["identite", "justificatif"]))])})


# ───────────── E — organisation technique : ce qui existe d'abord, construire ensuite ─────────────
EXPORT = "ref,montant\nA1,10\nA2,1200\n"


def technique(attendu: dict | list | None = None, outils: list[dict] | None = None) -> dict:
    champs = [{"source": "ref", "cible": "reference", "type": "texte"}, {"source": "montant", "cible": "centimes", "type": "entier", "min": 0, "max": 1000}]
    attendu = attendu or {"acceptees": [{"reference": "A1", "centimes": 10}], "rejets": [{"ligne": 1, "erreurs": ["montant:BORNES"]}]}
    lac = {"de": "rechercher", "champ": "lacune", "egal": True}
    chercher = {"format": "CSV_BYTES", "exemple": EXPORT, "attendu": {"$entree": "attendu"}}
    return _besoin("reprendre un export de factures dans un format vérifié", DEUX, [
        {"id": "rechercher", "role": "pilote", "action": "capacite.rechercher", "entree": {**chercher, **({"outils": outils} if outils else {})}},
        {"id": "reutiliser", "role": "pilote", "action": "besoin.traduire", "entree": {"valeur": D("rechercher", "couvert_par")}, "si": {**lac, "egal": False}},
        {"id": "contrat", "role": "pilote", "action": "besoin.composer", "entree": {"besoin": {"classe": "ADAPTER_DONNEES", "objectif": "reprendre des factures", "contrat": {"champs": champs, "exemple": {"ref": "A1", "montant": 10}}}}, "si": lac},
        {"id": "construire", "role": "pilote", "action": "outil.construire", "entree": {"besoin": D("contrat", "besoin")}},
        {"id": "requalifier", "role": "verificateur", "action": "capacite.rechercher", "entree": {**chercher, "outils": [{"nom": "candidat", "fonction": "adapter", "source": D("construire", "candidat")}]}},
        {"id": "structurer", "role": "pilote", "action": "besoin.traduire", "entree": {"valeur": D("construire", "candidat"), "format": "PYTHON_SOURCE"}},
        {"id": "analyser", "role": "pilote", "operation": {"domaine": "E03", "nom": "ANALYSER_CODE"}, "entree": {"fichier_source": D("construire", "candidat_sha256"), "langage": "python"}, "constats": {"parseur_ast_local": "structurer"}, "preuves": {"sha256_source": "construire"}},
        {"id": "assembler", "role": "pilote", "operation": {"domaine": "E06", "nom": "PREPARER_SOLUTION"}, "entree": {"besoin_titre": "reprise de factures", "formats_requis": [D("rechercher", "reutilisable"), "PYTHON_SOURCE"]}, "constats": {"capability_resolver": "rechercher"}, "preuves": {"sante_capacites": "requalifier", "mandat_construction": "$mandat"}},
        *_fin(["analyser", "assembler"], "mettre l'outil candidat à la relecture", [{"id": "besoin-couvert", "domaine": "E06", "valeur": D("requalifier", "couvert_par"), "regle": "egal", "attendu": "outil:candidat"}, {"id": "structure-lue", "domaine": "E03", "valeur": D("structurer", "statut"), "regle": "egal", "attendu": "STRUCTURAL_TRANSLATION_CANDIDATE"}])],
        entrees={"attendu": attendu})


# ───────────── organisations, une par parcours, dans la même base ─────────────
_DUREE = {"valid_from_utc": "2026-01-01T00:00:00Z", "expires_utc": "2028-01-01T00:00:00Z"}
ORGANISATIONS = {
    "A": {"org": "org:obsidia-labo", "nom": "Obsidia (laboratoire)", "mandats": {"actor:ada": ["mandat:e01:lecture_seule", "mandat:e01:proposition"]}},
    "B": {"org": "org:commerce-labo", "nom": "entreprise commerciale", "mandats": {"actor:ada": ["mandat:e02:crm_lecture"], "actor:lin": ["mandat:e02:reservation_stock"]}},
    "C": {"org": "org:usine-labo", "nom": "entreprise industrielle", "mandats": {"actor:noe": ["mandat:e04:telemetrie_lecture", "mandat:e04:reservation_equipement"], "actor:ada": ["mandat:e02:reservation_stock"]}, "ressources": {"machine:presse-03": {"valeur": 1, "unite": "machine"}}},
    "D": {"org": "org:mairie-labo", "nom": "organisation administrative", "mandats": {"actor:ada": ["mandat:e05:instruction_dossier", "mandat:e05:reservation_creneau"]},
          "delegations": [{"delegation_ref": "delegation:commission", "mission_ref": MISSION, "assignor_ref": "actor:ada", "delegatee_ref": "actor:lin", "parent_mandate_ref": "mandat:e05:reservation_creneau", **_DUREE}]},
    "E": {"org": "org:tech-labo", "nom": "organisation technique", "mandats": {"actor:ada": ["mandat:e03:analyse_code", "mandat:e06:assembler_solution"]}}}
BESOINS = {"A": obsidia, "B": commerciale, "C": industrielle, "D": administrative, "E": technique}


def etablir(s: S.Service, p: str, *, missions: int = 1) -> str:
    o = ORGANISATIONS[p]
    if not s.espace(o["org"], "x").trouver("organisation", "organisation"):
        L.etablir(s, o["org"], missions_en_plus=missions, equipe=("actor:ada", "actor:lin", "actor:noe"), **{k: o[k] for k in ("mandats", "ressources", "delegations") if o.get(k)})
    return o["org"]


def ouvrir(s: S.Service, p: str, besoin: dict, *, mission: str = MISSION) -> dict:
    """Besoin → traducteur commun → mission persistante → ordonnanceur commun."""
    org = etablir(s, p)
    q = s.operateur(org, "actor:ada")
    t = T.traduire(besoin, org=s.appeler(q, "organisation.lire")["resultat"]["organisation"])
    s.appeler(q, "mission.creer", {"mission_ref": mission, "workflow": t["workflow"]})
    s.appeler(q, "ordonnanceur.confier", {"mission_ref": mission})
    return {"organisation": org, "mission_ref": mission, "ir_sha256": t["ir_sha256"], "analyse": t["analyse"], "trace": t["trace"]}


def avancer(s: S.Service, orgs: list[str], *, limite: int = 200, ident: str = "travailleur:parcours") -> int:
    w, n = O.Travailleur(s, ident, organisations=orgs), 0
    while n < limite and w.tour():
        n += 1
    return n


def decider(s: S.Service, org: str, choix: str = "APPROUVER", acteur: str = "actor:mia", *, laboratoires: tuple = (), mission: str | None = None) -> list[str]:
    """Personne FICTIVE du laboratoire, distincte du pilote et des exécutants. Jamais employé pour l'organisation du Fondateur."""
    if org == "org:obsidia" or org not in {*(o["org"] for o in ORGANISATIONS.values()), *laboratoires}:
        raise PermissionError("DECISION_HORS_LABORATOIRE")
    q, out = s.operateur(org, acteur), []
    for d in s.appeler(q, "approbation.lister")["resultat"]:
        if d["etat"] == "EN_ATTENTE" and mission in (None, d["mission_ref"]):
            s.appeler(q, "approbation.decider", {"demande_ref": d["demande_ref"], "liaison_sha256": d["liaison_sha256"], "choix": choix, "motif": "relecture de laboratoire"})
            out.append(d["etape"])
    return out


def bilan(s: S.Service, org: str, besoin: dict, mission: str = MISSION) -> dict:
    import obsidia_p1_business_workflow_v1 as BW
    m = s.appeler(s.operateur(org, "actor:ada"), "mission.lire", {"mission_ref": mission})["resultat"]
    r = m["resultats"]
    return {"organisation": org, "etat": m["etat"], "arret": m["arret"], "contrat": BW.bilan(besoin["contrat"], r), "etapes": {i: x["etat"] for i, x in r.items()}, "proposition": (r.get("proposition") or {}).get("sortie"), "composition": (r.get("composition") or {}).get("sortie"), "durees_s": {i: x["duree_s"] for i, x in r.items() if "duree_s" in x}}


def derouler(s: S.Service, p: str, besoin: dict | None = None, *, releve: dict | None = None) -> dict:
    besoin = besoin or (obsidia(releve) if p == "A" else BESOINS[p]())
    o = ouvrir(s, p, besoin)
    avancer(s, [o["organisation"]])
    decisions = decider(s, o["organisation"])
    avancer(s, [o["organisation"]])
    return {**bilan(s, o["organisation"], besoin), "decisions": decisions, "traduction": {k: o[k] for k in ("ir_sha256", "analyse")}}
