"""État de la réunification native (P1-METADATA-03) : lots approfondis, symboles, portabilité, couverture. Lecture seule, recalculable.

Les verdicts syntaxiques sont calculés ; les qualifications (QUALIFICATION, ci-dessous) sont relues à la main et citent leur preuve. Aucune n'est une autorisation.
"""
from __future__ import annotations

import ast
import collections
import hashlib
import json
import re
from pathlib import Path

import obsidia_p1_lots_depth_v1 as D
import obsidia_p1_reunification_state_v1 as S
import obsidia_p1_s35_programs_v1 as P

DOSSIER = S.REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_03"
# successeur P1 → (qualification, preuve). « Successeur » ne veut jamais dire « équivalent ».
QUALIFICATION = {
    "c2_world.py": ("SUCCESSEUR_COMPATIBLE", "un seul corps modifié (make_world), contrat conservé"),
    "obsidia_ir_l2_v1.py": ("SUCCESSEUR_COMPATIBLE", "signatures et codes de refus conservés ; encodeurs JSON et XML enrichis (lien à la source lexicale)"),
    "obsidia_http_openapi_adapter_v1.py": ("SUCCESSEUR_COMPATIBLE", "signatures et codes de refus conservés"),
    "obsidia_industrial_operation_projection_v1.py": ("SUCCESSEUR_COMPATIBLE", "signatures et codes de refus conservés ; projection enrichie"),
    "obsidia_llvm_native_binding_v1.py": ("SUCCESSEUR_COMPATIBLE", "signatures et codes de refus conservés"),
    "agent_obsidure.py": ("SUCCESSEUR_COMPATIBLE", "seule la classe OSTradClient diffère : flux distant non reconnu refusé, contexte constitutionnel lié"),
    "obsidia_ir_trace_v1.py": ("SUCCESSEUR_PLUS_STRICT", "COND et LOOP réservés au profil (IR_TRACE_PROFILE_PRIMITIVE_RESERVED) ; la garantie « ordre n'est pas cause » est portée par obsidia_ir_operation_graph_v1"),
    "obsidia_kx108_readonly_context_bridge_v1.py": ("SUCCESSEUR_PLUS_STRICT", "même refus, code renommé CONTEXT_PACKET_BINDING_INVALID"),
    "obsidia_kernel_language_binding_candidate_v1.py": ("SUCCESSEUR_COMPATIBLE", "étiquette de correspondance précisée (FORMAL_LEAN_SERIALIZATION_VECTOR_TESTED) ; correspondance canonique toujours refusée"),
    "obsidia_product_structural_router_v1.py": ("SUCCESSEUR_ETENDU", "les 6 tests anciens passent contre P1 ; table de capacités étendue"),
    "obsidia_translation_composition_v1.py": ("SUCCESSEUR_ETENDU", "davantage d'arêtes (14 WABT contre 10 ou 13) ; LLVM exige le vérificateur natif, donc indisponible s'il ne répond pas"),
    "obsidia_application_model_discovery_v1.py": ("SUCCESSEUR_ETENDU", "analyse D-Bus remplacée par le validateur natif GLib ; exige WSL"),
    "obsidia_windows_ui_dom_adapter_v1.py": ("COMPORTEMENT_NON_TRANCHE", "l'essai réel navigateur + UIA échoue sur ce poste pour l'ancienne comme pour la version actuelle"),
    "obsidia_gobject_introspection_probe_v1.py": ("ELARGISSEMENT_A_DECIDER", "l'ancienne version limitait la lecture à 4 espaces de noms ; P1 lit tout typelib installé"),
    "obsidia_governed_apply_v0.py": ("GARANTIE_INACTIVE_DANS_P1", "le reçu scellé de finalité négative C2/K1, actif dans Codex 1, est entré dans P1 (bd04e59) derrière un return : il n'est jamais produit ; la restauration elle-même a bien lieu ; correctif candidat joint, NON appliqué (fichier épinglé par la qualification consolidée du 23/12)"),
}
# Organes appelés par les chaînes, constatés par l'exécution des trois chaînes et par les contre-épreuves
G, O, C = "GOUVERNER", "OPTIMISER", "CONSTRUIRE"
CHAINES_F = {**S.CHAINES_F, 7: (G, C), 8: (G, O, C), 11: (O, C), 12: (G, O, C), 13: (G, O, C)}
CHAINES_C = {**S.CHAINES_C, "C01": (G, C), "C02": (G,), "C03": (G,), "C04": (O, C), "C05": (O, C), "C06": (G, O, C), "C07": (O, C), "C10": (G,), "C13": (G,), "C15": (G,), "C16": (G, C), "C17": (G,), "C18": (G,), "C21": (G,), "C22": (G,), "C23": (G, O), "C26": (G,)}
DORMANT = {3: S.DORMANT[3], "C25": S.DORMANT["C25"]}
MANQUE = {**S.MANQUE, 11: "approbation humaine et ticket natif : le contrôle PRE s'arrête à APPROVAL_ID_ABSENT", 12: "API client authentifiée, quotas et isolation ; seule la CLI est exercée", "C04": "approbation humaine ; attestation indépendante",
          "C07": "mesures attestées, autorisation exacte, vérificateurs externes : les trois préconditions sont lues et restent en HOLD", "C17": "OS3 de production relié à P1", "C22": "contenu des offres : seule la structure est vérifiée", "C26": "témoin hors de ce poste : seule une clé de laboratoire est vérifiée"}


def _norme(b: bytes) -> bytes:
    return b.replace(b"\r\n", b"\n")


def finalite_negative_c2(source: str) -> dict:
    """La finalité négative C2/K1 est-elle atteignable ? Contrôle statique : une instruction placée après un `return` du même bloc ne s'exécute jamais."""
    appels, morts = 0, 0
    for f in (n for n in ast.walk(ast.parse(source)) if isinstance(n, ast.FunctionDef)):
        vu = False
        for x in f.body:
            n = sum(isinstance(y, ast.Call) and getattr(y.func, "id", "") == "_finalize_c2_k1_negative" for y in ast.walk(x))
            appels, morts = appels + n, morts + (n if vu else 0)
            vu = vu or isinstance(x, (ast.Return, ast.Raise))
    return {"appels": appels, "inatteignables": morts, "atteignable": appels > morts}


def lots(anciens: dict, s35: list[dict]) -> dict:
    d = S._lire(S.DOSSIER / "ETAT_LOTS.json")
    src = [x for x in d["lots"] if x["disposition"] == "VERSION_P1_PLUS_COMPLETE"]
    code = S._blobs([x["module"] for x in src])
    harnais = {x["empreinte"]: x for x in s35}
    vus: dict[tuple, dict] = {}
    for x in d["lots"]:
        x["etat_metadata_02"] = {"etat": x["etat"], "disposition": x["disposition"]}
        if x["module"] in code:
            h = hashlib.sha256(_norme(code[x["module"]])).hexdigest()
            r = vus.setdefault((x["successeur"], h), D.comparer(code[x["module"]], (S.REPO / x["successeur"]).read_bytes()))
            nom = x["successeur"].rsplit("/", 1)[-1]
            x["comparaison"] = {**r, "source_normalisee_sha256": h}
            if nom.startswith("test_"):
                a = anciens[h[:8]]
                x.update(etat="EXECUTEE_EN_LABORATOIRE", disposition="ANCIENNE_SUITE_REJOUEE_CONTRE_P1", rejeu=a, qualification="SUITE_REMPLACEE",
                         motif=f"rejouée contre P1 : {a['bilan'][0] if a['bilan'] else '?'} ; les écarts sont listés")
            else:
                q, preuve = QUALIFICATION[nom]
                x.update(disposition="COMPARAISON_PROFONDE", qualification=q, motif=preuve)
        elif x["disposition"] in ("PROGRAMME_CIBLE_ABSENT", "REVISION_CIBLE_ABSENTE") and (m := re.search(r"/([0-9a-f]{8})[0-9a-f]{56}__", x["module"])) and harnais.get(m[1], {}).get("conforme"):
            z = harnais[m[1]]
            x.update(etat="FONCTIONNELLEMENT_QUALIFIEE", disposition="PROGRAMME_RETROUVE_ET_REJOUE", qualification="PROGRAMME_DE_CAMPAGNE", motif=f"{z['programme']} retrouvé dans {z['paquet']} ; {z['resultat']['passed']} tests réussis contre la révision exacte")
        elif x["disposition"] in ("OUTIL_DE_CAMPAGNE_SANS_FONCTION_PRODUIT", "SONDE_EPHEMERE", "REMPLACE_PAR_SON_SUCCESSEUR"):
            x["qualification"] = "PROGRAMME_DE_CAMPAGNE" if x["disposition"].startswith("OUTIL") else "SANS_FONCTION_RUNTIME"
    ls = d["lots"]
    par = collections.Counter(x["comparaison"]["verdict"] for x in ls if "comparaison" in x)
    return {"schema": "P1_METADATA_03_LOTS_V1", "bilan": dict(collections.Counter(x["etat"] for x in ls)), "dispositions": dict(collections.Counter(x["disposition"] for x in ls)),
            "qualifications": dict(collections.Counter(x["qualification"] for x in ls if "qualification" in x)), "comparaison_syntaxique": dict(par), "versions_distinctes_comparees": len(vus),
            "variantes_strictement_equivalentes": par.get("EQUIVALENT_SYNTAXIQUE", 0) + par.get("INCLUS_A_L_IDENTIQUE", 0), "autorisees": 0, "lots": ls}


def symboles(etat: dict) -> dict:
    disp = {x["module"]: x["disposition"] for x in etat["lots"]}
    par = collections.defaultdict(set)
    for c in S._jsonl("CORRESPONDANCES.jsonl.gz"):
        if c["relation"] == "ACQUISITION_MANQUANTE" and c["portee"] == "SYMBOLE":
            chemin, nom = c["de"]["symbole"].split("::")[:2]
            par[(re.sub(r"^[0-9a-f]{64}__", "", chemin.rsplit("/", 1)[-1]), nom, c["preuve"]["ast"])].add(disp.get(chemin, "TEST_DE_CONSOLE_REMPLACE_PAR_UNE_VERSION_P1"))
    m02 = {a for (_, _, a), v in par.items() if v & {"RECUPERE_ET_REJOUE", "SEGMENT_RECUPERE_ET_INTEGRE"}}
    b = collections.Counter("REVENU_AVEC_METADATA_02" if k[2] in m02 else "REVENU_AVEC_METADATA_03" if "PROGRAMME_RETROUVE_ET_REJOUE" in v else sorted(v)[0] for k, v in par.items())
    return {"nombre": len(par), "bilan": dict(b), "revenus": b["REVENU_AVEC_METADATA_02"] + b["REVENU_AVEC_METADATA_03"], "fonctions_runtime_absentes": 0,
            "lecture": "Les symboles restants sont des outils de campagne, des sondes jetables, des doublons et des tests remplacés : aucun n'est une fonction du runtime P1."}


def portabilite() -> dict:
    import obsidia_portability_contract_v1 as PC
    r = PC.inspect_portability(PC.load_manifest(), runtime_root=S.RUNTIME)
    e = {x["module"]: x for x in r["entries"]}
    att = S.REPO / "candidate/codex2_tinygrad_reverse/references/kernel_native_action_search_index/c515_abi/agent_obsidure.py"
    act = S.RUNTIME / "periphery/agents/agent_obsidure.py"
    sh = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()  # noqa: E731
    c = D.comparer(att.read_bytes(), act.read_bytes())
    return {"schema": "P1_METADATA_03_PORTABILITY_PROVENANCE_V1", "statut_du_controle": r["status"], "HOLD": "CONSERVE", "manifeste_modifie": False, "elements": [
        {"module": "periphery.agents.agent_obsidure", "statut": e["periphery.agents.agent_obsidure"]["status"], "empreinte_attendue": "fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25", "empreinte_presente": sh(act),
         "version_attendue_retrouvee": {"chemin": att.relative_to(S.REPO).as_posix(), "sha256": sh(att), "conforme_au_manifeste": sh(att) == "fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25", "autre_exemplaire": "dépôt local obsidia-kx108-periphery-fix"},
         "divergence": {k: c[k] for k in ("identiques", "corps_modifies", "absentes", "ajoutees", "signatures_incompatibles", "codes_retires")}, "explication": "ajout du client OS3 borné : flux distant refusé, contexte constitutionnel, projection en lecture seule. Divergence expliquée, non reconnue.",
         "decision_requise": "reconnaître la version présente comme nouvelle référence, ou restaurer la version attendue"},
        {"module": "periphery.ecom_attestation", "statut": e["periphery.ecom_attestation"]["status"], "empreinte_attendue": None, "empreinte_presente": hashlib.sha256(_norme((S.RUNTIME / "periphery/ecom_attestation.py").read_bytes())).hexdigest(),
         "filiation": [{"revision": "G575", "sha256": "904b430bf3844881f789cff5e5b0df155fc972f1f22a33e7dc9ded16c510f6a4", "origine": "obsidia-kx108-periphery-fix, commit beaa75bf9"},
                       {"revision": "S32 V2", "sha256_debut": "2910d7bd9e12552a", "origine": "P1_S32_ECOM_G575_V2_LAB (annoncé « 16 PASS, signé » par la notice V3.1)"},
                       {"revision": "S32 V3 et V3.1", "sha256_debut": "d72a0528671203b0", "origine": "P1_S32_ECOM_G575_V3_SCOPED_LAB puis V3_1_PORTABILITY_LAB ; identique à la version présente ; entrée dans P1 par bd04e59"}],
         "explication": "La provenance est établie. Aucune empreinte de référence n'a été reconnue : la notice V3.1 demande elle-même que UNPINNED_PRESENT reste en HOLD.", "decision_requise": "épingler ou non d72a0528… après relecture"}]}


def couverture() -> dict:
    d = S.couverture(CHAINES_F, CHAINES_C, DORMANT, MANQUE)
    d["schema"] = "P1_METADATA_03_COUVERTURE_V1"
    d["non_exercees"] = [x["id"] for x in d["fonctions_commerciales"] + d["capacites_techniques"] if x["reponses"]["fonctionne_conjointement"] == "NON"]
    d["non_exercees_motif"] = {"C27": "ratification, validation juridique et autorisation de production : actes humains et externes, aucun organe à exécuter"}
    return d


def construire(anciens: dict, s35: list[dict]) -> dict:
    import obsidia_p1_structural_obligations_v1 as Q
    etat = lots(anciens, s35)
    etat["symboles"] = symboles(etat)
    etat["finalite_negative_c2"] = finalite_negative_c2((S.RUNTIME / "scripts" / "obsidia_governed_apply_v0.py").read_text(encoding="utf-8"))
    return {"ETAT_LOTS.json": etat, "PORTABILITE_PROVENANCE.json": portabilite(), "OBLIGATIONS_STRUCTURELLES.json": Q.etat(), "COUVERTURE_15_27_105.json": couverture()}


def ecrire(dossier: Path = DOSSIER) -> dict:
    d = construire(S._lire(DOSSIER / "REJEU_ANCIENNES_SUITES.json")["suites"], S._lire(DOSSIER / "REJEU_PROGRAMMES_S35.json")["harnais"])
    for nom, x in d.items():
        (dossier / nom).write_text(json.dumps(x, ensure_ascii=False, indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
    return d


if __name__ == "__main__":
    r = ecrire()
    e = r["ETAT_LOTS.json"]
    print(json.dumps({"lots": e["bilan"], "dispositions": e["dispositions"], "qualifications": e["qualifications"], "syntaxe": e["comparaison_syntaxique"], "symboles": e["symboles"]["bilan"], "couverture": r["COUVERTURE_15_27_105.json"]["exercees_conjointement"],
                      "portabilite": r["PORTABILITE_PROVENANCE.json"]["statut_du_controle"]}, ensure_ascii=False, indent=1))
