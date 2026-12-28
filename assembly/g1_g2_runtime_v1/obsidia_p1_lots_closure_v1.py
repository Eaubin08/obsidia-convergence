"""Fermeture des 109 lots restés ouverts après METADATA-03 (P1-METADATA-04).

Trois contrôles par ancienne version, avec un corpus qui existait déjà (les suites natives) :
  1. ce que l'ancienne offrait et que P1 n'offre plus : fonctions, signatures, codes de refus (calculé) ;
  2. l'ancienne suite contre P1 (METADATA-03) : chaque échec reçoit une cause relue ;
  3. l'ancienne version à la place de l'actuelle, contre la suite ACTUELLE : ce que P1 a gagné (`differentiel`).
Un lot est FERMÉ quand plus rien n'y est à récupérer et que son sort est motivé. Fermé ne veut dire ni qualifié, ni autorisé.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import obsidia_p1_reunification_state_v1 as S

M03 = S.REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_METADATA_03"
I = "tests/integration/test_"
SUITES = {"obsidia_windows_ui_dom_adapter_v1.py": (I + "windows_ui_dom_adapter_v1.py",), "obsidia_ir_l2_v1.py": (I + "ir_l2_structural_v1.py", I + "ir_structural_reverse_v1.py"), "obsidia_ir_trace_v1.py": (I + "ir_trace_and_os3_binding_v1.py", I + "ir_operation_graph_v1.py"), "obsidia_http_openapi_adapter_v1.py": (I + "openapi_lab_ir_transition_v1.py",),
          "obsidia_kernel_language_binding_candidate_v1.py": (I + "kernel_language_binding_candidate_v1.py",), "obsidia_kx108_readonly_context_bridge_v1.py": (I + "kx108_readonly_context_bridge_v1.py",), "obsidia_product_structural_router_v1.py": (I + "product_structural_router_v1.py",), "agent_obsidure.py": (I + "ir_trace_and_os3_binding_v1.py",)}
# code disparu → (où vit la garantie, explication relue)
CODES = {
    "LOCAL_CAPTURE_NOT_EXTERNALLY_ATTESTED": ("obsidia_ir_trace_v1", "le profil de trace déclare lui-même l'absence d'attestation"),
    "NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY": ("obsidia_ir_operation_graph_v1", "même garantie, portée par le graphe d'opérations"),
    "ORDERED_IR_EVENT_PROJECTION": ("obsidia_ir_operation_graph_v1", "la projection ordonnée est devenue un graphe d'opérations vérifié"),
    "KX108_POST_GATE_NOT_NEGATIVE_FOR_ROLLBACK": ("scripts/obsidia_governed_apply_v0", "l'ancien code mettait en quarantaine quand la porte POST n'était pas négative ; P1 annule sur le signal POST_EVIDENCE_UNAVAILABLE : plus sûr, l'état initial est rétabli"),
    "GI_NAMESPACE_NOT_ALLOWLISTED": ("DECISION", "liste de quatre espaces de noms retirée : voir OPTIONS_DE_DECISION"),
    "FIELD_LEVEL_TEST_ONLY": ("obsidia_kernel_language_binding_candidate_v1", "étiquette remplacée par FORMAL_LEAN_SERIALIZATION_VECTOR_TESTED, appuyée par un essai de vecteurs"),
    "CONTEXT_PACKET_BOUNDARY_FIELDS_INVALID:": ("obsidia_kx108_readonly_context_bridge_v1", "refus conservé et renforcé, nommé CONTEXT_PACKET_BINDING_INVALID"),
}
_LLVM = ("obsidia_p1_llvm_text_projection_v1", "projection textuelle LLVM RÉCUPÉRÉE par METADATA-04, corps historique inchangé")
# échec d'une ancienne suite contre P1 → (nature, cause relue)
CAUSES = {
    "test_all_existing_k1_function_bodies_unchanged_except_phase_dispatch": ("ASSERTION_FIGEE", "exige un corps K1 octet pour octet antérieur ; P1 a ajouté l'aiguillage de phase et le lien PRE/C132"),
    "test_local_lab_transition_captures_call_return_probe_and_state_change": ("DURCISSEMENT", "COND et LOOP sont réservés au profil : IR_TRACE_PROFILE_PRIMITIVE_RESERVED"),
    "test_verified_ir_is_projected_through_existing_os3_client_without_forwarding_raw_ir": ("DURCISSEMENT", "la transmission n'est déclarée que si le client la confirme ; champ renommé raw_ir_envelope_forwarded"),
    "test_python_candidate_signal_matches_lean_constructor_field_values": ("ETIQUETTE", "FIELD_LEVEL_TEST_ONLY → FORMAL_LEAN_SERIALIZATION_VECTOR_TESTED"),
    "test_native_boundary_mismatch_holds_before_any_kernel_or_runtime_use": ("ETIQUETTE", "même refus, code renommé CONTEXT_PACKET_BINDING_INVALID"),
    "test_os3_p1_client_calls_authentic_historical_producer_in_loopback_confinement": ("ETIQUETTE", "seul le nom du champ change : raw_ir_forwarded → raw_ir_envelope_forwarded"),
    "test_automated_profile_qualification_is_bounded_and_not_cartesian": ("CATALOGUE_ETENDU", "l'ancien test exige un bilan complet ou 17 profils installés ; P1 en qualifie 31, essaie 142 profils d'outils et déclare les 5 passes LLVM refusées (REPRISE_AU_CALME)"),
    "test_controlled_browser_dom_and_windows_uia_share_structural_ir": ("ENVIRONNEMENT", "l'essai réel navigateur + UIA échoue aussi avec la version actuelle"),
    "test_dbus_native_introspection_contract_roundtrips_and_only_allowlisted_read_method_runs": ("ENRICHISSEMENT", "chaque argument D-Bus porte désormais un champ annotations ; l'ancien test compare l'enregistrement exact"),
    "test_wsl_gobject_typelib_introspection_reads_gio_metadata_without_invocation": ("DECISION", "l'ancien test attend le refus GI_NAMESPACE_NOT_ALLOWLISTED ; P1 lit tout typelib installé"),
    "test_windows_winrt_metadata_reader_projects_metadata_without_activating_classes": ("ENVIRONNEMENT", "délai dépassé de « dotnet run »"),
    "test_llvm_c_api_rejects_invalid_ir_even_if_operation_words_appear": ("ENVIRONNEMENT", "vérificateur LLVM natif, exige WSL"),
    "test_llvm_native_operations_project_to_historical_ir_primitives_without_execution": ("DURCISSEMENT", "le vérificateur LLVM natif refuse désormais un texte dont le bloc d'entrée a un prédécesseur ; la variante textuelle est récupérée à part"),
    "test_platform_catalogue_separates_windows_wsl_and_unavailable_targets": ("ENVIRONNEMENT", "catalogue WSL non disponible"),
    "test_wabt_edge_discovery_is_independent_of_document_adapter_context": ("CATALOGUE_ETENDU", "l'ancien test compte 10 ou 13 arêtes WABT ; P1 en offre 14"),
    "test_pandoc_edge_discovery_preserves_fixed_reader_and_writer_context": ("DURCISSEMENT", "chaque lecteur Pandoc exige désormais que son format soit nommé (pandoc_reader) ; l'ancien contexte ne le demandait pas"),
    "test_installed_wsl_family_qualification_is_explicit_about_availability": ("ENVIRONNEMENT", "disponibilité des familles WSL"),
}
# lots dont le sort dépend d'une décision ou d'un environnement : ils restent OUVERTS
OUVERTS = {"agent_obsidure.py": ("DECISION_DU_FONDATEUR", "reconnaître la version présente ou restaurer l'attendue"), "obsidia_governed_apply_v0.py": ("DECISION_DU_FONDATEUR", "garantie prouvée récupérable (candidat 12/12) ; fichier canonique épinglé, non modifié"),
           "obsidia_gobject_introspection_probe_v1.py": ("DECISION_DU_FONDATEUR", "liste limitée ou lecture de tout typelib"), "obsidia_application_model_discovery_v1.py": ("DECISION_DU_FONDATEUR", "même question GObject, côté appelant")}


def _module(x: dict) -> str:
    return x["successeur"].rsplit("/", 1)[-1]


def differentiel(processus: int = 2, seulement: str | None = None) -> dict:
    """Ancienne version à la place de l'actuelle, contre la suite native ACTUELLE. Copies jetables ; témoin : l'actuelle dans la même copie."""
    lots = [x for x in S._lire(M03 / "ETAT_LOTS.json")["lots"] if x.get("disposition") == "COMPARAISON_PROFONDE" and _module(x) in SUITES and seulement in (None, _module(x))]
    code, versions = S._blobs([x["module"] for x in lots]), {}
    for x in lots:
        versions[(x["successeur"], x["comparaison"]["source_normalisee_sha256"])] = code[x["module"]]
    travaux = [(m, None, None) for m in sorted({m for m, _ in versions})] + [(m, h, b) for (m, h), b in versions.items()]
    base = Path(tempfile.mkdtemp(prefix="p1diff_"))

    def lancer(k: int) -> list:
        rt, out = base / str(k) / "assembly" / "g1_g2_runtime_v1", []
        shutil.copytree(S.RUNTIME, rt, ignore=shutil.ignore_patterns("apps", "__pycache__", "audit", "node_modules", "_*[!_].*"))
        env = {**{a: b for a, b in os.environ.items() if not a.upper().startswith(("OBSIDIA_", "PYTEST_", "GIT_"))}, "PYTHONDONTWRITEBYTECODE": "1", "PYTHONUTF8": "1", "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
        for m, h, b in travaux[k::processus]:
            f = rt / Path(m).relative_to("assembly/g1_g2_runtime_v1")
            actuel = f.read_bytes()
            f.write_bytes(b if b is not None else actuel)
            xml = base / f"{k}.xml"
            xml.unlink(missing_ok=True)
            subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", "--junitxml", str(xml), *SUITES[m.rsplit("/", 1)[-1]]], cwd=rt, env=env, capture_output=True)
            f.write_bytes(actuel)
            out.append((m, h, {c.get("name"): not any(c.find(q) is not None for q in ("failure", "error", "skipped")) for c in ET.parse(xml).getroot().iter("testcase")} if xml.is_file() else {}))
        return out
    try:
        with ThreadPoolExecutor(processus) as ex:
            faits = [r for l in ex.map(lancer, range(processus)) for r in l]
    finally:
        shutil.rmtree(base, ignore_errors=True)
    temoin = {m: c for m, h, c in faits if h is None}
    out = []
    for m, h, c in faits:
        if h:
            verts = [n for n, ok in temoin[m].items() if ok]
            out.append({"module": m, "ancienne_sha256": h, "suites": list(SUITES[m.rsplit("/", 1)[-1]]), "essais_verts_actuels": len(verts), "verts_avec_l_ancienne": sum(bool(c.get(n)) for n in verts), "acquis_propres_a_p1": [n for n in verts if not c.get(n)],
                        "suite_chargeable_avec_l_ancienne": any(c.values()), "verts_seulement_avec_l_ancienne": [n for n, ok in c.items() if ok and not temoin[m].get(n)]})
    return {"schema": "P1_METADATA_04_DIFFERENTIAL_V1", "versions": sorted(out, key=lambda x: (x["module"], x["ancienne_sha256"]))}


def reprendre_au_calme() -> dict:
    """Rejoue SEUL, un par un, chaque essai dépendant des outils du poste : ancienne suite contre P1. La sonde WSL native a un délai de 20 s, que la charge du poste suffit à dépasser."""
    lots = [x for x in S._lire(M03 / "ETAT_LOTS.json")["lots"] if x["disposition"] == "ANCIENNE_SUITE_REJOUEE_CONTRE_P1"]
    code, faits = S._blobs([x["module"] for x in lots]), {}
    for x in lots:
        noms = sorted({e.split("::")[1].split(" ")[0] for e in x["rejeu"]["echecs"] if e.startswith("FAILED")})
        noms = [n for n in noms if CAUSES.get(n, ("",))[0] == "ENVIRONNEMENT" or "automated_profile" in n]
        h = hashlib.sha256(code[x["module"]].replace(b"\r\n", b"\n")).hexdigest()
        if not noms or h in faits:
            continue
        f = (S.REPO / x["successeur"]).with_name(f"test_zz_calme_{h[:8]}.py")
        f.write_bytes(code[x["module"]])
        try:
            faits[h] = {n: subprocess.run([sys.executable, "-B", "-m", "pytest", "-q", "-p", "no:cacheprovider", f"{f.name}::{n}"], cwd=f.parent, capture_output=True).returncode == 0 for n in noms}
        finally:
            f.unlink()
        print(h[:8], faits[h], flush=True)
    return {"schema": "P1_METADATA_04_QUIET_REPLAY_V1", "note": "Chaque essai est lancé seul. Vrai : l'essai de l'ancienne suite passe contre P1.", "versions": faits}


def _sort(x: dict, diff: dict, gagnes: dict, calme: dict) -> tuple[str, str, str, dict]:
    """(fermé | ouvert, sort, motif, preuve)"""
    d, c = x["disposition"], x.get("comparaison")
    if d == "RECUPERE_LECTURE_SEULE":
        return "FERME", "DOCUMENT_CONSERVE", "registre documentaire lu, aucune règle exécutable : rien à raccorder ; consultable par la CLI", {}
    if d == "RECUPERE_ET_REJOUE_PARTIELLEMENT":
        if "RELATION_COMPOSITION" in x["module"]:
            return "OUVERT", "DECISION_DU_FONDATEUR", "l'ancien registre annonce une succession là où le moteur conclut à l'atteignabilité ; les deux contrats sont séparés et exercés, la divergence reste ouverte", {"controle": "obsidia_p1_control_relations_v1"}
        return "FERME", "REGLES_EXECUTABLES_REJOUEES", x["motif"] + " ; le reste est documentaire ou sans moteur de rejeu", {}
    if d == "OUTIL_DE_CAMPAGNE_SANS_FONCTION_PRODUIT":
        return "FERME", "PROGRAMME_DE_CAMPAGNE", "programme de campagne close, pas une fonction du runtime ; source conservée dans Git", {}
    if d == "REMPLACE_PAR_SON_SUCCESSEUR":
        return "FERME", "REMPLACE", x["motif"], {}
    if d == "SONDE_EPHEMERE":
        return "FERME", "SONDE_NON_EXECUTEE", "sonde jetable, volontairement jamais exécutée ; conservée dans Git", {}
    if d == "ANCIENNE_SUITE_REJOUEE_CONTRE_P1":
        noms = [e.split("::")[1].split(" ")[0] for e in x["rejeu"]["echecs"] if e.startswith("FAILED")]
        inconnus = [n for n in noms if n not in CAUSES]
        causes = {n: list(CAUSES[n]) for n in noms if n in CAUSES}
        passes = [n for n, ok in calme.get(x["comparaison"]["source_normalisee_sha256"], {}).items() if ok]
        causes.update({n: ["CHARGE_DU_POSTE", "passe contre P1 quand il est lancé seul (REPRISE_AU_CALME)"] for n in passes if n in causes})
        if any(v[0] == "DECISION" for v in causes.values()):
            return "OUVERT", "DECISION_DU_FONDATEUR", "liste GObject limitée ou lecture de tout typelib", causes
        env = [n for n, v in causes.items() if v[0] == "ENVIRONNEMENT"]
        if inconnus:
            return "OUVERT", "CAUSE_INCONNUE", ",".join(inconnus), causes
        if env:
            return "OUVERT", "ENVIRONNEMENT", f"{len(env)} essai(s) non tranché(s) sur ce poste ; les autres écarts sont expliqués", causes
        return "FERME", "ANCIENNE_SUITE_EXPLIQUEE", f"{len(noms)} écart(s), tous expliqués (durcissement, étiquette, catalogue étendu ou charge du poste)" if noms else "entièrement verte contre P1", causes
    if d == "COMPARAISON_PROFONDE":
        m = _module(x)
        inconnus = [k for k in c["codes_retires"] if k not in CODES and m != "obsidia_translation_composition_v1.py"]
        preuve = {"fonctions_absentes": c["absentes"], "signatures_incompatibles": c["signatures_incompatibles"], "codes": {k: list(CODES.get(k, _LLVM)) for k in c["codes_retires"]}, "acquis_propres_a_p1": gagnes.get((x["successeur"], c["source_normalisee_sha256"]))}
        if c["absentes"] or c["signatures_incompatibles"] or inconnus:
            return "OUVERT", "CAUSE_INCONNUE", "écart sans explication relue", preuve
        if m in OUVERTS:
            return ("OUVERT", *OUVERTS[m], preuve)
        g = diff.get((x["successeur"], c["source_normalisee_sha256"]))
        if g and g["verts_seulement_avec_l_ancienne"]:
            return "OUVERT", "CAUSE_INCONNUE", "un essai actuel ne passe qu'avec l'ancienne version", preuve
        if any(k not in CODES for k in c["codes_retires"]):
            return "FERME", "ACQUISITION_RECUPEREE", _LLVM[1], preuve
        return "FERME", "VARIANTE_COUVERTE", x["motif"], preuve
    return "OUVERT", "NON_CLASSE", d, {}


def fermer(differences: dict, calme: dict | None = None) -> dict:
    etat = S._lire(M03 / "ETAT_LOTS.json")
    diff = {(v["module"], v["ancienne_sha256"]): v for v in differences["versions"]}
    gagnes = {k: len(v["acquis_propres_a_p1"]) for k, v in diff.items()}
    out = []
    for x in etat["lots"]:
        if x["etat"] != "FONCTIONNELLEMENT_QUALIFIEE":
            etat_lot, sort, motif, preuve = _sort(x, diff, gagnes, (calme or {}).get("versions", {}))
            out.append({"lot": x["lot"], "module": x["module"], "successeur": x.get("successeur"), "etat_metadata_03": x["etat"], "fermeture": etat_lot, "sort": sort, "motif": motif, "preuve": preuve, "autorise": False})
    n = collections.Counter(x["fermeture"] for x in out)
    sym = etat["symboles"]
    return {"schema": "P1_METADATA_04_LOTS_CLOSURE_V1", "examines": len(out), "fermes": n["FERME"], "ouverts": n["OUVERT"], "sorts": {f"{a}:{b}": k for (a, b), k in sorted(collections.Counter((x["fermeture"], x["sort"]) for x in out).items())},
            "qualifies_avant": sum(x["etat"] == "FONCTIONNELLEMENT_QUALIFIEE" for x in etat["lots"]), "total": len(etat["lots"]), "acquisitions_supplementaires": [{"id": "projection textuelle LLVM", "module": _LLVM[0], "lot": "LOT-a9f4df4cd7", "nature": "RECUPEREE, corps historique inchangé, complémentaire de la version native"}],
            "symboles": {"nombre": sym["nombre"], "revenus": sym["revenus"], "restants": sym["nombre"] - sym["revenus"], "bilan": sym["bilan"], "lecture": "les restants sont des outils de campagne, sondes, doublons ou tests remplacés : aucune fonction du runtime à reconstruire"},
            "lecture": "Fermé : plus rien à récupérer et sort motivé. Fermé n'est ni qualifié ni autorisé.", "lots": out, "autorises": 0}
