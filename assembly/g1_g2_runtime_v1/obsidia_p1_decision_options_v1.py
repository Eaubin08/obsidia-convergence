"""Options préparées pour le Fondateur (P1-METADATA-04) : Obsidure, attestation, GObject, correctifs candidats.

Rien n'est appliqué : aucune empreinte, aucun manifeste, aucun fichier canonique n'est modifié, et les HOLD restent posés.
"""
from __future__ import annotations

import ast
import dataclasses
import json
import os
import secrets
import subprocess
import tempfile
import time
from pathlib import Path

import obsidia_p1_lots_depth_v1 as D
import obsidia_p1_native_reunification_state_v1 as M3
import obsidia_p1_reunification_state_v1 as S

ATTENDUE = S.REPO / "candidate/codex2_tinygrad_reverse/references/kernel_native_action_search_index/c515_abi/agent_obsidure.py"
PRESENTE = S.RUNTIME / "periphery/agents/agent_obsidure.py"
GI_ANCIENNE_LISTE = ("GLib", "GModule", "GObject", "Gio")


def _client(f: Path) -> dict:
    """Garanties du client OS3, lues dans la source."""
    c = next(n for n in ast.parse(f.read_text(encoding="utf-8-sig")).body if getattr(n, "name", "") == "OSTradClient")
    t = ast.unparse(c)
    methodes = {n.name: ast.unparse(n) for n in c.body if isinstance(n, ast.FunctionDef)}
    return {"methodes": sorted(methodes), "refuse_un_hote_distant": all("OS3_REMOTE_FLOW_AUTHORITY_NOT_RECOGNIZED" in v for v in methodes.values() if "_requests.post" in v), "lie_le_contexte_constitutionnel": "bind_native_layer_context" in t,
            "signale_un_retour_incomplet": "PARTIAL_BACKEND" in t, "envois_http": t.count("_requests.post(")}


def obsidure() -> dict:
    a, b = _client(ATTENDUE), _client(PRESENTE)
    c = D.comparer(ATTENDUE.read_bytes(), PRESENTE.read_bytes())
    return {"id": "OBSIDURE", "statut_courant": "HOLD conservé : empreinte attendue différente", "attendue": a, "presente": b, "differences": {k: c[k] for k in ("identiques", "corps_modifies", "absentes", "ajoutees", "signatures_incompatibles", "codes_retires")},
            "garanties_perdues_en_restaurant": [k for k in ("refuse_un_hote_distant", "lie_le_contexte_constitutionnel", "signale_un_retour_incomplet") if b[k] and not a[k]], "garanties_perdues_en_gardant": [k for k in ("refuse_un_hote_distant", "lie_le_contexte_constitutionnel", "signale_un_retour_incomplet") if a[k] and not b[k]],
            "options": [{"option": "RECONNAITRE la version présente", "effet": "la portabilité peut se fermer ; les garanties ajoutées sont conservées", "geste": "le Fondateur épingle l'empreinte présente dans le manifeste"},
                        {"option": "RESTAURER la version attendue", "effet": "empreinte conforme, mais un texte peut partir vers un hôte distant et la projection en lecture seule disparaît", "geste": "remplacement du fichier et rejeu des suites OS3"},
                        {"option": "NE RIEN CHANGER", "effet": "HOLD maintenu", "geste": "aucun"}], "recommandation": "RECONNAITRE : aucune fonction ni signature n'est perdue, et la restauration retirerait des garanties"}


def eprouver_attestation() -> dict:
    """Contrat du module, exercé avec une clé éphémère et des magasins jetables. N'établit pas l'authenticité d'une source réelle."""
    import periphery.ecom_attestation as E
    source, metriques, cle = "pos_gateway_alpha", {k: 0.5 for k in E.ECOM_BUSINESS_METRIC_NAMES}, secrets.token_bytes(32)
    precedent, revoquees, cas = E._ECOM_KEY_REGISTRY.get(source), set(E._REVOKED_KEYS), {}
    with tempfile.TemporaryDirectory(prefix="p1att_") as d:
        nonces, revs = str(Path(d) / "n.jsonl"), str(Path(d) / "r.jsonl")
        for f in (nonces, revs):
            Path(f).write_text("", encoding="utf-8")
        E.register_ecom_source_key(source, cle)
        try:
            t = time.time()
            signer = lambda **k: E.sign_ecom_attestation(source, "lab", "s1", metriques, secret_key=k.pop("secret_key", cle), observed_at_utc=k.pop("t", t), **k)  # noqa: E731
            voir = lambda a, m=metriques, s="s1", **k: E.verify_ecom_attestation(a, m, s, nonce_store_path=k.pop("n", nonces), revocation_store_path=k.pop("r", revs), current_time=t, **k)  # noqa: E731
            bon = signer()
            cas["valide"] = voir(bon)[0] == "VERIFIED"
            cas["rejeu_refuse"] = voir(bon)[1].startswith("REPLAY_NONCE_DETECTED")
            cas["absence_non_verifiee"] = voir(None)[0] == "PRESENT_UNVERIFIED"
            cas["mesure_alteree"] = voir(signer(), {**metriques, "roas": 9.0})[1] == "PAYLOAD_DIGEST_MISMATCH"
            cas["autre_cle"] = voir(signer(secret_key=secrets.token_bytes(32)))[1] == "SIGNATURE_VERIFICATION_FAILED"
            cas["autre_session"] = voir(signer(), s="s2")[0] == "INVALID"
            cas["perimee"] = voir(signer(t=t - 900))[0] == "STALE"
            cas["future"] = voir(signer(t=t + 60))[0] == "INVALID"
            cas["source_inconnue"] = voir(dataclasses.replace(signer(), source_id="inconnue"))[1].startswith("UNAUTHORIZED_SOURCE")
            cas["diagnostic_ne_verifie_pas"] = voir(signer(), consume_nonce=False)[0] == "PRESENT_UNVERIFIED"
            cas["magasin_absent"] = voir(signer(), n=str(Path(d) / "absent"))[0] == "INVALID"
            abime = Path(d) / "x.jsonl"
            abime.write_text("{", encoding="utf-8")
            cas["magasin_abime"] = voir(signer(), n=str(abime))[0] == "INVALID" and voir(signer(), r=str(abime))[0] == "INVALID"
            cas["cle_revoquee"] = E.revoke_ecom_source_key(source, store_path=revs) and voir(signer())[1].endswith(("REVOKED_IN_MEMORY", f"{source}:k1"))
        finally:
            E._ECOM_KEY_REGISTRY.pop(source, None)
            E._REVOKED_KEYS.clear()
            E._REVOKED_KEYS.update(revoquees)
            if precedent is not None:
                E.register_ecom_source_key(source, precedent)
    return {"cas": {k: bool(v) for k, v in cas.items()}, "reussis": sum(map(bool, cas.values())), "nombre": len(cas), "cle": "éphémère", "production_authority": False}


def attestation() -> dict:
    p = next(x for x in M3.portabilite()["elements"] if x["module"] == "periphery.ecom_attestation")
    return {"id": "ATTESTATION", "statut_courant": "UNPINNED_PRESENT : HOLD conservé", "empreinte_presente": p["empreinte_presente"], "filiation": p["filiation"], "contrat": eprouver_attestation(),
            "options": [{"option": "EPINGLER d72a0528…", "effet": "le module devient une référence reconnue ; le contrôle de portabilité ne le signale plus", "geste": "ajout de l'empreinte au manifeste par le Fondateur"},
                        {"option": "RESTAURER une révision antérieure", "effet": "revient à S32 V2 ou G575, sans les corrections de portée de V3", "geste": "non recommandé"}, {"option": "GARDER non épinglé", "effet": "conforme à la notice V3.1 : HOLD", "geste": "aucun"}],
            "recommandation": "EPINGLER seulement si la voie Ecom doit entrer dans P1 ; sinon GARDER. Le contrat fonctionne en laboratoire, mais une clé partagée par source n'est pas une identité attestée"}


def gobject(sonder: bool = False) -> dict:
    """`sonder` : liste les fichiers typelib installés (lecture de noms de fichiers dans WSL, aucun espace de noms importé)."""
    r = {"id": "GOBJECT", "ancienne_liste": list(GI_ANCIENNE_LISTE), "regle_actuelle": "tout typelib installé dont le nom est valide",
         "informations_exposees": ["types, méthodes et noms de symboles", "arguments, sens et nullité", "propriétés et indicateurs bruts", "signaux", "versions installées, donc un inventaire partiel des bibliothèques du poste"],
         "consequences": ["aucune méthode ni aucun constructeur de l'espace de noms n'est appelé par P1", "mais importer un espace de noms charge sa bibliothèque native dans le processus de sonde : du code d'initialisation s'exécute, dans WSL", "plus d'espaces lus signifie plus de code natif chargé et un inventaire plus révélateur"],
         "options": [{"option": "LISTE DE QUATRE", "effet": "surface minimale ; les autres modèles d'application ne sont plus lisibles"}, {"option": "TOUT TYPELIB INSTALLE", "effet": "couverture maximale, règle actuelle"},
                     {"option": "LISTE DECLAREE", "effet": "les quatre par défaut, tout ajout nommé explicitement et journalisé"}], "recommandation": "LISTE DECLAREE : la capacité reste disponible, l'élargissement devient un acte visible"}
    if sonder:
        code = "import json,os,re\nr={}\nfor d in ('/usr/lib/girepository-1.0','/usr/lib/x86_64-linux-gnu/girepository-1.0','/usr/local/lib/girepository-1.0'):\n for f in (os.listdir(d) if os.path.isdir(d) else []):\n  m=re.fullmatch(r'([A-Za-z][A-Za-z0-9_]*)-([0-9.]+)\\.typelib',f)\n  if m: r.setdefault(m[1],[]).append(m[2])\nprint(json.dumps(r))"
        p = subprocess.run(["wsl.exe", "-e", "python3", "-c", code], capture_output=True, env={**os.environ, "WSL_UTF8": "1"})
        if p.returncode:
            r["sondage"] = {"statut": "WSL_INDISPONIBLE"}
        else:
            n = json.loads(p.stdout)
            r["sondage"] = {"statut": "NOMS_LUS", "installes": len(n), "supplementaires": sorted(set(n) - set(GI_ANCIENNE_LISTE)), "de_l_ancienne_liste": sorted(set(n) & set(GI_ANCIENNE_LISTE))}
    return r


CORRECTIFS = [
    {"id": "FINALITE_NEGATIVE_C2", "fichier": "scripts/obsidia_governed_apply_v0.py", "correctif": "P1_METADATA_03/CORRECTIF_CANDIDAT_FINALITE_NEGATIVE_C2.diff", "epreuve": "EPREUVE_FINALITE_NEGATIVE/RESULTAT.json", "effet": "le reçu scellé d'annulation est produit et rejouable ; les opérations suivantes ne restent plus bloquées",
     "a_savoir": "fichier épinglé par la qualification consolidée du 23/12 : l'appliquer oblige à rejouer cette qualification, y compris la vérification K1 réservée au Fondateur"},
    {"id": "EXECUTION_SANS_ALLOW", "fichier": "scripts/obsidia_canonical_receipt_replay_v1.py", "correctif": "P1_METADATA_04/EPREUVE_REJEU_R8_R12/CORRECTIF_CANDIDAT_EXECUTION_SANS_ALLOW.diff", "epreuve": "EPREUVE_REJEU_R8_R12/RESULTAT.json", "effet": "un reçu qui déclare un effet sans ALLOW de KX108 devient CONFLICTING au lieu de VERIFIED", "a_savoir": "les quatre tests historiques resteront rouges : ils décrivent des reçus non signés ou une décision périmée"},
    {"id": "STATUT_INVOCATION", "fichier": "obsidia_ir_candidate_grammar_v1.py", "correctif": "P1_METADATA_04/EPREUVE_F06/CORRECTIF_CANDIDAT_STATUT_INVOCATION.diff", "epreuve": "EPREUVE_F06/RESULTAT.json", "effet": "une invocation seulement disponible, ou seulement déclarée comme événement, est refusée", "a_savoir": "ferme les deux écarts de l'obligation I de F-06 ; l'énoncé constitutionnel n'est pas modifié"},
    {"id": "LAMBDA_EN_ARGUMENT", "fichier": "candidate/codex2_tinygrad_reverse/obsidia_codex2/python_language.py", "correctif": "P1_METADATA_04/EPREUVE_ANALYSEUR_CODEX2/CORRECTIF_CANDIDAT_LAMBDA_EN_ARGUMENT.diff", "epreuve": "EPREUVE_ANALYSEUR_CODEX2/RESULTAT.json", "effet": "un code qui passe une lambda en argument redevient analysable ; aujourd'hui il est refusé à tort",
     "a_savoir": "défaut trouvé par METADATA-04 ; fichier inscrit au manifeste de Codex 2, dont l'empreinte serait à renouveler"}]


def dossier(sonder: bool = False) -> dict:
    return {"schema": "P1_METADATA_04_DECISION_OPTIONS_V1", "correctifs_candidats": CORRECTIFS, "portabilite": [obsidure(), attestation(), gobject(sonder)],
            "autres_decisions": [{"id": "F-06", "question": "scinder l'obligation en preuve du modèle et conformité du programme"}, {"id": "RELATIONS_DE_CONTROLE", "question": "garder l'ancien registre comme divergence ouverte (recommandé) ou le marquer remplacé"},
                                 {"id": "RESOURCES", "question": "adopter ou non le contrat de planification de capacité, acquisition NOUVELLE, sans pouvoir d'allocation"}], "applique": False, "empreintes_modifiees": 0, "HOLD": "CONSERVES", **{"decision_authority": "KX108_ONLY", "decideur": "Fondateur"}}
