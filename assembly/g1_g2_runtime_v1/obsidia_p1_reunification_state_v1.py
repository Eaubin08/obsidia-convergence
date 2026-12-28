"""État de la réunification fonctionnelle (P1-METADATA-02) : lots, symboles, collections, couverture 15/27/105, contradictions.

Calcul en lecture seule à partir du catalogue METADATA-01, des objets Git conservés et du rejeu des registres.
Une présence de commande, un fichier récupéré et une qualification sont des états différents ; aucun n'est une autorisation.
"""
from __future__ import annotations

import ast
import collections
import gzip
import json
import re
import subprocess
from pathlib import Path

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
CATALOGUE = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_01" / "CATALOGUE"
DOSSIER = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_02"
REFERENCE = RUNTIME / "apps" / "p1_governance_console" / "reference"
CODEX1 = "refs/conservation/metadata-01/codex1"
ETATS = ("RETROUVEE", "RECUPEREE", "COMPOSEE", "INTEGREE", "EXECUTEE_EN_LABORATOIRE", "FONCTIONNELLEMENT_QUALIFIEE", "AUTORISEE")
B2H = {"B2H1_Q_LAB/test_b2h1_q.py", "B2H2A_LAB/test_b2h1_q_late_flush.py", "B2H2A_LAB/test_b2h2.py"}
B2H_DOUBLONS = ("__test_b2h1_q.py", "__test_b2h1_q_late_flush.py", "__test_b2h2.py")
CONSOMMATEUR = "_consume_p1_ir_operation_graph"


def _lire(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def _jsonl(nom: str) -> list[dict]:
    with gzip.open(CATALOGUE / nom, "rt", encoding="utf-8") as f:
        return [json.loads(x) for x in f]


def _blobs(chemins: list[str]) -> dict[str, bytes]:
    p = subprocess.run(["git", "-C", str(REPO), "cat-file", "--batch"], input="".join(f"{CODEX1}:{c}\n" for c in chemins).encode(), capture_output=True, check=True)
    out, buf = {}, p.stdout
    for c in chemins:
        i = buf.index(b"\n")
        tete, buf = buf[:i].split(), buf[i + 1:]
        if tete[-1] == b"missing":
            raise RuntimeError("SOURCE_CONSERVEE_ABSENTE:" + c)
        n = int(tete[-1])
        out[c], buf = buf[:n], buf[n + 1:]
    return out


def _noms(source: bytes) -> set[str]:
    t = ast.parse(source.decode("utf-8-sig"))                              # niveau module et méthodes ; les fonctions internes relèvent de l'implémentation
    genres = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    return {n.name for n in t.body if isinstance(n, genres)} | {f"{c.name}.{n.name}" for c in t.body if isinstance(c, ast.ClassDef) for n in c.body if isinstance(n, genres)}


def _successeur(module: str) -> Path | None:
    nom = module.rsplit("/", 1)[-1].split("__", 1)[-1] if "DEDUPLICATED_QUALIFICATION_TESTS" in module else module.rsplit("/", 1)[-1]
    if nom == "c2_world.py":
        return next(iter(sorted((REPO / "P1_CONSOLIDATION").rglob("S35_CONSOLIDATED/c2_world.py"))), None)
    for d in (RUNTIME, RUNTIME / "periphery" / "agents", RUNTIME / "tests" / "integration", RUNTIME / "tests", RUNTIME / "scripts"):
        if (d / nom).is_file():
            return d / nom
    return None


def _groupes(modules: set[str], aretes: list[tuple]) -> list[list[str]]:
    """Composantes connexes du graphe de dépendances restreint aux lots."""
    voisins = collections.defaultdict(set)
    for a, b in aretes:
        voisins[a].add(b)
        voisins[b].add(a)
    vus, out = set(), []
    for m in sorted(modules):
        if m in vus:
            continue
        pile, comp = [m], []
        while pile:
            x = pile.pop()
            if x not in vus:
                vus.add(x)
                comp.append(x)
                pile += voisins[x] - vus
        out.append(sorted(comp))
    return out


def lots(rejeu: dict) -> dict:
    src = _lire(CATALOGUE / "LOTS_REUNIFICATION.json")["lots"]
    regles = {"P1_CONSOLIDATION/07_VALIDATION/" + x["registre"].removeprefix("P1_CONSOLIDATION/07_VALIDATION/"): collections.Counter(y["verdict"].split(":")[0] for y in x["regles"]) for x in rejeu["registres"]}
    code = _blobs([x["module"] for x in src if x["module"].endswith(".py")])
    modules = {x["module"] for x in src}
    aretes = sorted({(d["de"], d["vers"]) for d in _jsonl("DEPENDANCES.jsonl.gz") if d["de"] in modules and d["vers"] in modules and d["de"] != d["vers"]})
    groupe = {m: i for i, g in enumerate(_groupes(modules, aretes), 1) for m in g}
    out = []
    for x in src:
        m, cat = x["module"], x["categorie"]
        r = {"lot": x["lot"], "module": m, "categorie": cat, "groupe": groupe[m], "zone_protegee": x["zone_protegee"], "objets": sum((x.get("objets_absents") or {}).values()), "symboles": x["symboles_absents"]}
        if cat == "REGISTRE_DE_METADONNEES":
            c = regles[m]
            if set(c) == {"CONFORME"}:
                r.update(etat="FONCTIONNELLEMENT_QUALIFIEE", disposition="RECUPERE_ET_REJOUE", motif=f"{c['CONFORME']} règle(s) rejouée(s), toutes conformes dans le modèle ou sur les cas bornés")
            elif c["CONFORME"]:
                r.update(etat="EXECUTEE_EN_LABORATOIRE", disposition="RECUPERE_ET_REJOUE_PARTIELLEMENT", motif="rejeu : " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
            else:
                r.update(etat="RECUPEREE", disposition="RECUPERE_LECTURE_SEULE", motif="registre documentaire : aucune règle exécutable" if set(c) == {"DOCUMENTAIRE"} else "rejeu : " + ", ".join(f"{k} {v}" for k, v in sorted(c.items())))
        elif cat == "MODULE_LIVRE_AVEC_SYMBOLES_PROPRES":
            propre = CONSOMMATEUR in _noms(code[m])
            r.update(etat="FONCTIONNELLEMENT_QUALIFIEE" if propre else "RETROUVEE", disposition="SEGMENT_RECUPERE_ET_INTEGRE" if propre else "A_EXAMINER",
                     motif="seul symbole absent de P1 : le consommateur de graphe d'opérations, repris à l'identique et appelé par les trois chaînes ; le reste du module est une copie ancienne")
        elif cat == "TEST_DE_LABORATOIRE":
            court = m.split("P1_REUNIFICATION_20261213/")[-1]
            if court in B2H:
                r.update(etat="FONCTIONNELLEMENT_QUALIFIEE", disposition="RECUPERE_ET_REJOUE", motif="fichier récupéré, rejoué contre le runtime courant")
            elif m.endswith(B2H_DOUBLONS):
                r.update(etat="FONCTIONNELLEMENT_QUALIFIEE", disposition="DOUBLON_D_UN_FICHIER_RECUPERE", motif="même suite que le fichier récupéré ; aucune seconde copie créée")
            elif m.endswith("test_b2h1_q_original.py"):
                r.update(etat="RETROUVEE", disposition="REMPLACE_PAR_SON_SUCCESSEUR", motif="2 échecs sur 22 contre le runtime courant ; remplacé dans la campagne d'origine par test_b2h1_q_late_flush.py (injection de faute déplacée)")
            elif m.endswith("test_s35b1_harness.py"):
                r.update(etat="EXECUTEE_EN_LABORATOIRE", disposition="REVISION_CIBLE_ABSENTE", motif="exécuté contre le run_s35b1.py conservé : 4 à 8 échecs, le harnais vise une révision qui n'a pas été retrouvée")
            else:
                r.update(etat="RETROUVEE", disposition="PROGRAMME_CIBLE_ABSENT", motif="le programme testé (run_s35b2*) n'existe ni dans P1 ni dans Codex 1")
        elif cat == "SCRIPT_OU_SOURCE_DE_CAMPAGNE":
            r.update(etat="RETROUVEE", disposition="OUTIL_DE_CAMPAGNE_SANS_FONCTION_PRODUIT", motif="emballage, rapport ou lancement d'une campagne close ; conservé dans la référence Git, non recopié")
        elif cat == "BAC_A_SABLE_EPHEMERE":
            r.update(etat="RETROUVEE", disposition="SONDE_EPHEMERE", motif="sonde jetable ou candidat Obsidure ; jamais exécuté ici")
        else:
            s = _successeur(m)
            manque = sorted(_noms(code[m]) - _noms(s.read_bytes())) if s else ["SUCCESSEUR_INTROUVABLE"]
            r["successeur"] = s.relative_to(REPO).as_posix() if s else None
            if manque:
                r.update(etat="RETROUVEE", disposition="ECART_A_EXAMINER", motif="absents du module P1 de même nom : " + ", ".join(manque[:6]))
            else:
                r.update(etat="RETROUVEE", disposition="VERSION_P1_PLUS_COMPLETE", motif="tous les noms de fonctions et classes existent dans le module P1 actuel ; comparaison de noms, pas de comportement")
            if m.endswith("obsidia_gobject_introspection_probe_v1.py"):
                r["difference_a_noter"] = "l'ancienne version limitait la lecture à quatre espaces de noms (GLib, GObject, Gio, GModule) ; P1 accepte tout typelib installé. Élargissement de lecture volontaire du code P1, signalé et non modifié."
            if m.endswith("obsidia_translation_composition_v1.py") and "LLVM_MLIR_WASM" in m:
                r["difference_a_noter"] = "l'ancienne version lisait LLVM comme du texte ; P1 exige le vérificateur natif LLVM. P1 refuse donc un texte invalide, mais la traduction LLVM est indisponible si ce vérificateur ne répond pas."
        out.append(r)
    return {"schema": "P1_METADATA_02_LOTS_V1", "etats_possibles": list(ETATS), "bilan": dict(collections.Counter(x["etat"] for x in out)), "dispositions": dict(collections.Counter(x["disposition"] for x in out)),
            "graphe": {"aretes_entre_lots": len(aretes), "groupes": len(set(groupe.values())), "groupes_de_plusieurs_lots": sum(1 for v in collections.Counter(groupe.values()).values() if v > 1)},
            "aretes": [list(a) for a in aretes], "autorisees": 0, "lots": out}


def symboles(etat_lots: dict) -> dict:
    """Devenir des 194 symboles manquants, avec la définition de METADATA-01 : module logique, nom, arbre syntaxique."""
    def logique(ch: str) -> str:                                            # même règle que le catalogue
        return re.sub(r"^[0-9a-f]{64}__", "", ch.rsplit("/", 1)[-1])
    disp = {x["module"]: x["disposition"] for x in etat_lots["lots"]}
    par: dict[tuple, set] = collections.defaultdict(set)
    for c in _jsonl("CORRESPONDANCES.jsonl.gz"):
        if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "SYMBOLE":
            chemin, nom = c["de"]["symbole"].split("::")[:2]
            par[(logique(chemin), nom, c["preuve"]["ast"])].add(disp.get(chemin, "TEST_DE_CONSOLE_REMPLACE_PAR_UNE_VERSION_P1"))
    revenus = {a for (_, _, a), v in par.items() if v & {"RECUPERE_ET_REJOUE", "SEGMENT_RECUPERE_ET_INTEGRE"}}
    bilan = collections.Counter("REVENU_DANS_P1" if a in revenus else sorted(v)[0] for (_, _, a), v in par.items())
    return {"definition": "module logique, nom, arbre syntaxique", "nombre": len(par), "arbres_distincts": len({k[2] for k in par}), "bilan": dict(bilan)}


# ───────────── collections JSON non classées ─────────────
_NATURES = (
    ("TRACE_OU_PREUVE", "corpus git_blobs_and_target_sha256 generated_lab_outputs numeric_boundary_probes rejected_compositions after_restart concurrent_commits metrics firings cases trials boundary_cases invalid_headers overflows native_dbus_array_probes formation_constructor_cases signature_length_probes other_run_receipts negative_cases historical_isolated regressions residuals negative_controls new_native_callback_probes unexpectedly_accepted observed key_source_hashes_identical_before_after shared_dependencies_before_after family_metrics family_form_summaries suites workflow_runs screenshots mesures_de_valeur observed_instruction_transitions verified_archives active_codex1_rules_validated native_pack_comparison cycles comparisons property_comparison article16_bounded_boundary_inventory archives snapshots prior_invariant_snapshots training datasets invalid_intermediate rejected path_findings candidate_indices"),
    ("REGLE_OU_CONTRAINTE", "learned_precondition_candidates learned_preconditions induced_constraints formation_constraints_considered contextual-rule new_active_obligations properties conditions sequence_patterns refined_native_rewrites qualified_formation_subset article articles"),
    ("DEPENDANCE", "source_modules canonical_modules_copied_exactly imports dependencies shared_dependencies runtime_dependencies host_toolchains tools_discovered source_modules_inspected_but_not_executed interfaces available_interfaces_examined native_validators"),
    ("DEFINITION_DE_DONNEES", "$defs json_schema types variables entities signals dimensions actor_natures levels legacy_key_map catalogues mappings families all_available_declarations_normalized winrt_metadata_inventory projections new_projections_20261215 resolved_groups remaining_intermediate_categories absent_concepts rejected_crosswalks"),
    ("ORGANISATION_DECLAREE", "agents build03_base_relations build03_base_units services sessions collaborators workflows founder authorities historical_schema_authorities machine_identities registrars trust verifier writer sigma transitions"),
    ("PARCOURS_PRODUIT", "etapes stages parcours journeys situations applications models subdemonstrators surfaces commands selections automatic_selection selected_members saved_links c132"),
    ("SUIVI_DE_CAMPAGNE", "sealed_deliverables campagnes builds patches changes promoted candidates milestones blockers divergences evolution installation_plan direct_impacts potential_impacts technical_changes review_dossiers index_des_documents rejeux_conditionnels historical_provenance historical_BUILD07_to_BUILD09 historical_extracts qualifications_fondateur machines completed corrections deliverables paths reverse_order unresolved_details matrices"),
)
_PAR_CLE = {k: n for n, ks in _NATURES for k in ks.split()}


def collections_json() -> dict:
    d = [{**x, "nature": _PAR_CLE.get(x["cle"], "NON_DETERMINEE")} for x in _lire(CATALOGUE / "AMBIGUITES.json")["collections_non_classees"]]
    return {"schema": "P1_METADATA_02_COLLECTIONS_V1", "methode": "classement par le nom de la clé, table relue à la main ; la nature décrit la collection, elle ne crée ni équivalence ni acquisition", "nombre": len(d),
            "bilan": dict(collections.Counter(x["nature"] for x in d)), "collections": d}


# ───────────── contradictions : exposées, jamais tranchées ─────────────
def contradictions(rejeu: dict) -> dict:
    lean = {y["verdict"] for x in rejeu["registres"] if x["registre"].endswith("IR_APPLICATION_GRAMMAR_CANDIDATE_V1.lean") for y in x["regles"]}
    return {"schema": "P1_METADATA_02_CONTRADICTIONS_V1", "arbitrage": "AUCUN : décision du Fondateur", "elements": [
        {"id": "F-06", "statuts": [
            {"source": "P1_IR_BINARY_MATH_LEARNING_20261215 (Codex 1)", "texte": "Declaration, availability, invocation, observation and execution remain explicit phases; tests preserved."},
            {"source": "P1_IR_GRAMMAR_CONVERGENCE_20261215 (Codex 1)", "texte": "CANDIDATE_ENUM_AND_COUNTERTESTS; Lean declaration/invocation distinction proved"},
            {"source": "P1_IR_SUFFICIENCY_20261215 (P1)", "texte": "candidate implementation tested; proof open"}],
         "controle_effectue": "source Lean IR_APPLICATION_GRAMMAR_CANDIDATE_V1 : " + ", ".join(sorted(lean)),
         "lecture": "Les portées diffèrent : le théorème sépare déclaration et invocation dans le modèle ; l'obligation P1 vise aussi la conformité du programme, qui reste ouverte.", "question": "Faut-il scinder F-06 en deux obligations (modèle prouvé, programme ouvert) ?"},
        {"id": "Resources", "statuts": [
            {"source": "BUILD04_PHASE2_STATUS (Codex 1)", "texte": "partial ; capacity/budget/scheduling not implemented"},
            {"source": "BUILD05_PHASE2_STATUS (Codex 1)", "texte": "BUILD04 regression PASS; BUILD05 resource command observed"}],
         "controle_effectue": "la vue native des ressources est lue par la chaîne GOUVERNER ; aucune planification de capacité ni budget n'a été trouvée",
         "lecture": "Deux jalons successifs : BUILD05 ajoute une commande de lecture, la limite de BUILD04 demeure.", "question": "Retenir « lecture disponible, planification absente » comme statut courant ?"},
        {"id": "REL-CONTROL-PATH-CANDIDATE", "statuts": [
            {"source": "P1_IR_BINARY_MATH_LEARNING_20261215/IR_RELATION_COMPOSITION_CANDIDATE.json", "texte": "la composition donne CONTROL_SUCCESSOR"},
            {"source": "moteur P1 et registre de dérivation ultérieur", "texte": "la composition donne CONTROL_REACHABILITY_CANDIDATE"}],
         "controle_effectue": "rejeu : DIVERGENCE", "lecture": "Le moteur est plus prudent : atteindre un point par un chemin n'est pas en être le successeur immédiat.", "question": "Confirmer la règle du moteur et marquer l'ancien registre comme remplacé ?"}]}


# ───────────── couverture 15 / 27 / 105 ─────────────
G, O, C = "GOUVERNER", "OPTIMISER", "CONSTRUIRE"
# Organes réellement appelés par chaque chaîne (voir obsidia_p1_reunification_v1) ; une fonction absente de cette table n'est pas exercée conjointement.
CHAINES_F = {1: (G, O, C), 2: (C,), 3: (C,), 4: (G,), 5: (G,), 6: (G,), 9: (C,), 10: (C,), 14: (G,), 15: (G,)}
CHAINES_C = {"C08": (G,), "C09": (G,), "C11": (G,), "C12": (G,), "C14": (C,), "C19": (G, O), "C20": (C,), "C24": (G, O, C), "C25": (G, O, C)}
DORMANT = {3: "adaptateurs HTTP/OpenAPI, traces Linux et interface Windows/DOM : non appelés par les chaînes", 8: "avis Sigma : consultable, non appelé par les chaînes", 7: "workflows : non appelés par les chaînes", 11: "seule la porte KX108 est interrogée ; le binder n'est pas appelé", 13: "suspension et reprise : non appelées par les chaînes",
           "C06": "avis Sigma non appelé par les chaînes", "C16": "mémoire fractale non reliée aux chaînes", "C25": "adaptateurs HTTP/OpenAPI, traces Linux et interface Windows/DOM : non appelés par les chaînes"}
MANQUE = {6: "consommateur produit authentifié", 7: "orchestration produit réelle", 12: "API client authentifiée, quotas et isolation", 13: "reprise client de bout en bout", 15: "témoin externe",
          "C04": "attestation indépendante", "C07": "vérificateurs externes reconnus", "C10": "registre d'émetteurs reconnu", "C11": "service multi-client", "C13": "parcours client complet", "C17": "OS3 de production relié à P1",
          "C18": "API authentifiée et reprise client", "C22": "contenu des offres", "C24": "preuve de conformité du programme", "C26": "témoin hors de ce poste", "C27": "actes humains et externes"}
DECISION = {5: "H5", 9: "H9", "C01": "H4", "C03": "H10", "C20": "H9", "C22": "H2", "C26": "H3", "C27": "H4"}


def couverture(chaines_f=None, chaines_c=None, dormant=None, manque=None) -> dict:
    chaines_f, chaines_c, dormant, manque = chaines_f or CHAINES_F, chaines_c or CHAINES_C, DORMANT if dormant is None else dormant, manque or MANQUE
    dos = _lire(REPO / "P1_CONSOLIDATION" / "00_DIRECTION" / "P1_INTERFACE_CONNECTION_DOSSIER_V1.json")

    def fiche(cle, nom, existe, raccorde, executable, chaines, souverain) -> dict:
        rep = {"existe": existe, "raccorde": raccorde, "executable": executable, "fonctionne_conjointement": list(chaines) or "NON",
               "dormant": dormant.get(cle, "NON"), "manque_reellement": manque.get(cle, "rien d'identifié au-delà de ses limites déclarées"), "decision_humaine": DECISION.get(cle, "NON"), "autorisation_souveraine": souverain}
        return {"id": cle, "nom": nom, "reponses": rep, "synthese": ("exercée dans " + ", ".join(chaines) if chaines else "non établie, structure ou tests seulement" if not existe else "exécutable séparément" if executable else "non exécutable") + (f" ; manque : {manque[cle]}" if cle in manque else "")}

    f15 = [fiche(x["n"], x["nom"], x["categories_finales"]["construite"], x["etats"]["appelable_en_cli"], x["etats"]["appelable_en_cli"], chaines_f.get(x["n"], ()), "OUI (KX108)" if x["categories_finales"]["necessite_autorisation"] else "seulement pour un effet réel")
           for x in dos["A_fonctionnalites_commerciales"]["elements"]]
    f27 = []
    for x in dos["B_fonctions_techniques"]["elements"]:
        cli = "CLI" in x["acces_client"]
        f27.append({**fiche(x["id"], x["capacite"], x["statut_P1"] != "Non établie", cli, cli or bool(x["tests_relies"]), chaines_c.get(x["id"], ()), "HOLD (KX108)"), "statut_matrice_inchange": x["statut_P1"]})
    c105 = dos["C_dispositions_constitutionnelles"]["etat_courant_S31_12_12"]
    return {"schema": "P1_METADATA_02_COUVERTURE_V1", "lecture": "Trois dimensions distinctes. « Exercée dans une chaîne » signifie appelée en laboratoire avec les autres organes, pas qualifiée pour un client. Les statuts de la matrice ne sont pas relevés par cette campagne.",
            "fonctions_commerciales": f15, "capacites_techniques": f27,
            "dispositions_constitutionnelles": {"nombre": 105, "demontrees_en_laboratoire": c105["fonctionnellement_demontrees_en_laboratoire"], "preuve_formelle": c105["preuve_formelle"], "ratifiee": c105["constitution_ratifiee"], "modifiees_par_cette_campagne": 0},
            "exercees_conjointement": {"sur_15": sum(1 for x in f15 if x["reponses"]["fonctionne_conjointement"] != "NON"), "sur_27": sum(1 for x in f27 if x["reponses"]["fonctionne_conjointement"] != "NON")}}


def construire(rejeu: dict) -> dict:
    etat = lots(rejeu)
    etat["symboles"] = symboles(etat)
    return {"ETAT_LOTS.json": etat, "COLLECTIONS_CLASSEES.json": collections_json(), "CONTRADICTIONS.json": contradictions(rejeu), "COUVERTURE_15_27_105.json": couverture()}


def ecrire(dossier: Path = DOSSIER) -> dict:
    d = construire(_lire(DOSSIER / "REJEU_REGISTRES.json")["candidate"])
    for nom, x in d.items():
        (dossier / nom).write_text(json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return d


if __name__ == "__main__":
    r = ecrire()
    print(json.dumps({k: v.get("bilan") or v.get("exercees_conjointement") for k, v in r.items()}, ensure_ascii=False))
