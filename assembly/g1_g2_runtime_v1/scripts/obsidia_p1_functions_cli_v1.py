#!/usr/bin/env python3
"""Zone « fonctions » de la CLI P1 : parcours terminal complets des fonctionnalités 3, 7, 10 et de la mémoire C16.

Appelée par `python obsidia_p1_cli_v1.py fonctions …`. NON SOUVERAIN : tout est candidat ou lecture ; aucune exécution réelle,
aucun ticket ; KX108 seul décide, et il répond HOLD tant que l'exécution n'est pas libérée.
Les données de laboratoire vivent dans --base (par défaut ~/.obsidia_p1_lab) : rien n'est écrit ailleurs.

  intake      --fichier demande.json [--sortie c.json] | relire c.json      (F1 : candidat persisté, scellé, relu et revérifié)
  traducteurs catalogue | relire f.json | traduire --format F (--texte T | --fichier P) [--cible C]
  capacites   liste | resoudre --format F --mandat M.json [--domaine D] [--ressource R] [--ecriture : simple demande, n'accorde rien]
  workflow    affecter ID --etape E --acteur A --organisation org.json | creer --nom N --etapes a,b,c | lister | voir ID | modifier ID --ajouter X --apres Y | valider ID | executer ID
  skips       [--fichier F | --scenario S]  les 124 SKIP historiques : nœud de laboratoire, classification, résultats, cinq dimensions
  reference   [--json | --ecrire DOSSIER [--remplacer]]   référence canonique des fonctions (paramètres, résultats, préconditions, erreurs, preuves, limites)
  optimisation analyser MODELE | mesurer MESURE | comparer CANDIDATS   analyse structurelle et mesure comparative (C19, BUILD08)
  reste       [--nature CONSTRUCTION|DECISION|INFRASTRUCTURE]  ce qui reste : construction technique, décision humaine seule, infrastructure externe
  criteres    audit des 150 critères (statut valide, preuve écrite)
  parcours    [N …]   rejoue les parcours réels des 15 fonctionnalités et affiche les critères de contrat
  diagnostic  [--entree enveloppe.json] [--at ISO]      (C19, niveau 2)
  construire  --besoin besoin.json [--mandat M.json]    (C20, niveau 3)
  organisation historique|restaurer --version N|comparer --v1 A --v2 B --entree f.json  (versionnement, journal chaîné)
  mission     modifier REF --entree org.json [--objectif …] [--responsable …] [--ajouter-candidat …] …
  organisation modele --sortie f.json | ajouter acteur|service|ressource|responsabilite REF --entree f.json | affecter --acteur A --fonction F --entree f.json
  ancrage     contrat | etat | fraicheur --temoin-courant t.json (détecte une restauration) | enregistrer --etat f.json --temoin t.json --cle-publique-b64 K   (C26 : témoin externe ; indépendance non démontrée)
  projet      creer|voir|modifier|comparer|affecter|verifier|preparer|resultats NOM …   (F9 : contrat d'ingénierie BUILD09 + Obsidure natif, candidats seulement)
  fondateur   k1-procedure | k1-etat | k1-rejouer --confirmer | finalite-qualifier --confirmer      (qualification K1 : la clé n'est jamais lue par la CLI hors test natif)
  mission     declarer REF … --entree org.json | creer NOM … | etat|suspendre|decision|reprendre|verifier-reprise NOM
  offres      perimetre [--domaine D] | modele --segment B2B|B2C|B2G --sortie f.json | verifier f.json     (C22 : structure vide, aucune offre inventée)
  metadonnees synthese | contrat | chercher TEXTE | voir UID | relations | omissions | lots | verifier   catalogue du patrimoine (P1, Codex 1, Codex 2, historique), lecture seule
  reunification gouverner | optimiser AVANT APRES | construire | organes | programmes | questions | representer | induire | equivalence | analyser | lois | registres | portabilite | lots | couverture   moteurs des trois Codex composés, porte KX108 = HOLD
  service     inscrire | confiance | quotas | operations | appeler OPERATION --organisation O --acteur A [--entree f.json] | modele   organisations, missions, approbations et plans persistants (mêmes opérations que l'API)
  ordonnanceur demarrer [--nombre N --heures H --strategie S] | arreter | etat [--organisation O --acteur A]   travailleurs de fond bornés, missions confiées seulement
  sauvegarde  creer D | verifier D | restaurer D | reconnaitre [--declaration r.json | --sans-temoin MOTIF]   état du service ; restaurer n'est pas légitimer
  temoin      declarer f.json | reconnaitre T | demande --sortie d.json | enregistrer r.json --demande d.json | fraicheur | revoquer | remplacer | etat   témoin externe (C26, non qualifiée)
  pilote      observer --sortie r.json [--sans-acquis] | lancer | etat [--json]   chantiers Obsidia : lecture et propositions seulement
  metiers     catalogue | traduire besoin.json | parcours A|B|C|D|E [--relecture-fictive]   opérations métiers, besoins composés, organisations fictives
  memoire     creer --session S --relation src,cible,TYPE,FORCE,preuve | lister | voir ID | reprendre ID --session S
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace

REPO = Path(__file__).resolve().parents[3]
RUNTIME = REPO / "assembly" / "g1_g2_runtime_v1"
sys.path[:0] = [str(RUNTIME), str(RUNTIME / "scripts"), str(REPO)]
QUARANTAINE = REPO / "P1_CONSOLIDATION" / "10_S19_F10_CLOSURE_COMPLEMENT" / "QUARANTAINE"
DEFAULT_BASE = Path(os.environ.get("OBSIDIA_P1_LAB", str(Path.home() / ".obsidia_p1_lab")))
LIMITE = "Aucun effet réel : sélection, traduction et workflows restent des candidats ; KX108 seul décide."


def out(t: str = "") -> None:
    print(t)


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _json(v) -> str:
    return json.dumps(v, ensure_ascii=False, indent=1, sort_keys=True, default=str)


# ───────────────────────── F3 : traducteurs industriels ─────────────────────────
def cmd_trad_catalogue(a) -> int:
    from obsidia_product_structural_router_v1 import CAPABILITIES
    from obsidia_translation_composition_v1 import describe_transformation_catalogue, discover_transformation_edges
    out("Formats d'entrée acceptés par les traducteurs (liste blanche native, lecture seule) :")
    for n, c in sorted(CAPABILITIES.items()):
        out(f"  {n:<20} adaptateur {c['adapter']}")
    edges = discover_transformation_edges()
    desc = describe_transformation_catalogue()
    out(f"\nArêtes de transformation découvertes sur cette machine : {len(edges)}")
    out("Catalogue : " + ", ".join(f"{k}={v}" for k, v in desc.items() if isinstance(v, (int, str)))[:400])
    out("Formats image : utilisez --format IMAGE_BYTES:<FORMAT> avec --cible.\n" + LIMITE)
    return 0


def cmd_trad_traduire(a) -> int:
    from obsidia_product_structural_router_v1 import translate_product_input
    if a.fichier:
        data = Path(a.fichier).read_bytes()
        source = data if a.format.endswith("_BYTES") or a.format.startswith("IMAGE_BYTES") else data.decode("utf-8")
        ref = "fichier:" + Path(a.fichier).name
    else:
        source, ref = a.texte or "", "texte:cli"
    r = translate_product_input(source_format=a.format, source=source, source_ref=ref, target_format=a.cible)
    out(f"Statut : {r.get('status')}\nRaison : {r.get('reason')}")
    out(f"Lecture seule : {r.get('readonly')} · exécution autorisée : {r.get('execution_authorized')} · ticket : {r.get('action_ticket_issued')}")
    ok = r.get("status") == "STRUCTURAL_TRANSLATION_CANDIDATE"
    out("Ce que cela veut dire : " + ("la structure a été traduite et vérifiée ; aucune sémantique métier n'est affirmée."
                                      if ok else "refus ou information manquante ; rien n'a été produit (voir la raison)."))
    if a.sortie:
        p = Path(a.sortie)
        p.parent.mkdir(parents=True, exist_ok=True)
        if p.exists():
            out(f"Refus : {p} existe déjà (jamais écrasé).")
            return 2
        raw = _json(_sceller(r)).encode("utf-8")
        p.write_bytes(raw)
        out(f"Preuve écrite : {p} (sha256 {_sha(raw)[:16]}…)")
    out(LIMITE)
    return 0 if ok else 2


# ───────────────────────── F10 : sélection des capacités ─────────────────────────
def cmd_cap_liste(a) -> int:
    import obsidia_p1_capability_resolver_v1 as R
    rows = R.list_capabilities()
    out(f"{len(rows)} capacités natives (liste blanche) ; santé sondée à l'appel :")
    for r in rows:
        miss = (" — manque : " + ", ".join(r["health"]["missing"])) if r["health"]["missing"] else ""
        out(f"  {r['format']:<18} {r['health']['status']:<10} {r['adapter']}{miss}")
    return 0


def cmd_cap_resoudre(a) -> int:
    import obsidia_p1_capability_resolver_v1 as R
    mandate = json.loads(Path(a.mandat).read_text(encoding="utf-8")) if a.mandat else None
    r = R.resolve_capability(source_format=a.format, mandate=mandate, domain=a.domaine, target_format=a.cible,
                             requested_write=a.ecriture, required_resources=a.ressource or None)
    out(_json(r))
    ok = r["status"] == "CAPABILITY_SELECTION_CANDIDATE"
    out("Ce que cela veut dire : " + ("capacité sélectionnée comme CANDIDAT, dans le mandat et en bonne santé ; elle n'est pas exécutée."
                                      if ok else f"aucune sélection ({r['reason']}). Pour poursuivre : fournir un mandat valide couvrant ce format et ce domaine."))
    if a.journal:
        line = json.dumps({"format": a.format, "domaine": a.domaine, "statut": r["status"], "raison": r["reason"]}, sort_keys=True)
        with open(a.journal, "a", encoding="utf-8") as f:
            f.write(line + "\n")
        out(f"Décision consignée dans {a.journal}")
    return 0 if ok else 2


# ───────────────────────── F7 : workflows gouvernés ─────────────────────────
def _registry(base: Path):
    from assembly.g1_g2_runtime_v1.apps.p1_governance_console.registry.store import ConsoleRegistry
    base.mkdir(parents=True, exist_ok=True)
    return ConsoleRegistry(db_path=base / "workflows.db")


def _validate(wf):
    from assembly.g1_g2_runtime_v1.apps.p1_governance_console.adapters.workflow_validator import validate_candidate_workflow_graph
    return validate_candidate_workflow_graph(wf)


def cmd_wf_creer(a) -> int:
    steps = [s.strip() for s in a.etapes.split(",") if s.strip()]
    nodes = [{"id": s, "label": s} for s in steps]
    edges = [{"from": steps[i], "to": steps[i + 1]} for i in range(len(steps) - 1)]
    wf = _registry(Path(a.base)).save_workflow({"name": a.nom, "workflow_id": a.id, "planned_nodes": nodes, "planned_edges": edges}, actor_id=a.acteur)
    out(f"Workflow candidat enregistré : {wf['workflow_id']} ({len(nodes)} étapes) · empreinte {wf['fingerprint_sha256'][:16]}…")
    out("Il n'exécute rien : c'est un graphe candidat. Prochaine étape : `fonctions workflow valider " + wf["workflow_id"] + "`.")
    return 0


def cmd_wf_lister(a) -> int:
    for w in _registry(Path(a.base)).list_workflows():
        out(f"  {w['workflow_id']:<28} {len(w.get('planned_nodes', [])):>2} étapes  {w.get('name')}")
    return 0


def cmd_wf_voir(a) -> int:
    wf = _registry(Path(a.base)).get_workflow(a.id)
    if not wf:
        out("Workflow introuvable.")
        return 2
    out(_json(wf))
    return 0


def cmd_wf_modifier(a) -> int:
    reg = _registry(Path(a.base))
    wf = reg.get_workflow(a.id)
    if not wf:
        out("Workflow introuvable.")
        return 2
    wf["planned_nodes"].append({"id": a.ajouter, "label": a.ajouter})
    if a.apres:
        wf["planned_edges"].append({"from": a.apres, "to": a.ajouter})
    new = reg.save_workflow(wf, actor_id=a.acteur)
    out(f"Modifié : {new['workflow_id']} · {len(new['planned_nodes'])} étapes · nouvelle empreinte {new['fingerprint_sha256'][:16]}…")
    return 0


def cmd_wf_valider(a) -> int:
    wf = _registry(Path(a.base)).get_workflow(a.id)
    if not wf:
        out("Workflow introuvable.")
        return 2
    r = _validate(wf)
    out(_json(r))
    ok = not r.get("errors")
    out("Ce que cela veut dire : " + ("le graphe candidat est cohérent (références, dépendances, cycles) ; ce n'est pas une autorisation."
                                      if ok else "le graphe a des erreurs listées ci-dessus ; corrigez avant toute préparation."))
    return 0 if ok else 2


def cmd_wf_executer(a) -> int:
    """Demande d'exécution : toujours soumise au noyau, qui répond HOLD tant que l'exécution n'est pas libérée."""
    wf = _registry(Path(a.base)).get_workflow(a.id)
    if not wf:
        out("Workflow introuvable.")
        return 2
    p = subprocess.run([sys.executable, "-X", "utf8", str(RUNTIME / "obsidia_governance_cli_v1.py"), "execute", "--operation", "WORLD_ACTION"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(RUNTIME), timeout=300)
    out((p.stdout or p.stderr or "").strip()[:1200])
    out(f"\nCe que cela veut dire : la demande d'exécution du workflow {a.id} a été présentée au noyau. HOLD = aucune exécution réelle, "
        "aucun ticket. La levée exige la décision du Fondateur et l'attestation indépendante.")
    return 2


# ───────────────────────── C16 : mémoire fractale persistante ─────────────────────────
def _memoire_racine(base: Path) -> Path:
    """Copie de travail de l'arbre Brody : le magasin natif vit sous <racine>/data/native_memory (jamais dans le dépôt)."""
    racine = base / "memoire"
    if not (racine / "brody").is_dir():
        racine.mkdir(parents=True, exist_ok=True)
        shutil.copytree(QUARANTAINE / "brody", racine / "brody", ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
    (racine / "periphery").mkdir(exist_ok=True)           # marqueur de racine exigé par le module natif des associations de session
    return racine


def _pfm(base: Path):
    racine = _memoire_racine(base)
    if str(racine) not in sys.path:
        sys.path.insert(0, str(racine))
    import importlib
    return importlib.import_module("brody.linguistic.f10_foundations.native_forge.x138_x144_integration.live_memory.persistent_fractal_memory")


def _session(sid: str, relations: list[str]):
    rels, proofs = [], []
    for r in relations:
        src, dst, typ, force, proof = [x.strip() for x in r.split(",")]
        rels.append({"source": src, "target": dst, "type": typ.upper(), "strength": force.upper(), "direction": "->",
                     "evidence": proof, "governance": "KX108_ONLY"})
        proofs.append(proof)
    return SimpleNamespace(session_id=sid, cognitive_ledger={"active_proofs": proofs, "rejected_proofs": [], "active_relations": rels})


def cmd_mem_creer(a) -> int:
    P = _pfm(Path(a.base))
    ck = P.build_fractal_checkpoint(_session(a.session, a.relation or []))
    if ck.get("status") != "CHECKPOINT_CANDIDATE":
        out(f"Refus : {ck.get('status')} / {ck.get('reason')}")
        return 2
    P.validate_checkpoint(ck)
    if a.persister:
        r = P.persist_session_checkpoint_association(_session(a.session, a.relation or []), explicit_local_save=True)
        out(f"Checkpoint + association de session : {r.get('status')}" + (f" — {r.get('reason')} {r.get('detail', '')}" if r.get("reason") else ""))
        if r.get("status") not in ("SESSION_CHECKPOINT_ASSOCIATION_PERSISTED", "SESSION_CHECKPOINT_ALREADY_ASSOCIATED"):
            return 2
        out(f"Checkpoint {r['checkpoint_id']} · séquence d'association {r['association']['body']['sequence']} · après un redémarrage : `fonctions memoire session-retrouver --session {a.session}`.")
        out("Aucune admission de connaissance, aucune promotion de méthode (KX108 seul).")
        return 0
    r = P.persist_fractal_checkpoint(ck, explicit_local_save=True)
    out(f"Checkpoint {r['status']} : {ck['checkpoint_id']}\nLiens retenus : {len(ck['body']['links'])} · preuves : {len(ck['body'].get('proof_references', []))}")
    out("Aucune admission de connaissance, aucune promotion de méthode (KX108 seul). Reprise : `fonctions memoire reprendre <id> --session <S>`.")
    return 0


def cmd_mem_lister(a) -> int:
    d = _memoire_racine(Path(a.base)) / "data" / "native_memory" / "fractal_checkpoints"
    ids = sorted(p.stem for p in d.glob("*.json")) if d.is_dir() else []
    out(f"{len(ids)} checkpoint(s) :" + "".join("\n  " + i for i in ids))
    return 0


def cmd_mem_voir(a) -> int:
    r = _pfm(Path(a.base)).reload_fractal_checkpoint(a.id)
    out(_json({k: r[k] for k in r if k != "body"} | {"liens": len(r.get("body", {}).get("links", []))}))
    return 0 if r.get("status") == "CHECKPOINT_RELOADED" else 2


def cmd_mem_reprendre(a) -> int:
    P = _pfm(Path(a.base))
    s = _session(a.session, [])
    ctx = P.project_checkpoint_continuity(s, a.id)
    ass = P.associate_checkpoint(s, a.id)
    out(f"Continuité : {ctx.get('status')} · association : {ass.get('status')}")
    out(f"Mutation du registre de session : {ass.get('session_ledger_mutated')} · admission de connaissance : {ass.get('knowledge_admission')}")
    if ass.get("status") != "SESSION_CHECKPOINT_ASSOCIATED":
        return 2
    return 0


def cmd_mem_retrouver(a) -> int:
    """Après redémarrage : retrouve la référence persistée d'une session et la ré-associe. Ne restaure NI le registre cognitif NI l'autorité des preuves."""
    P = _pfm(Path(a.base))
    s = _session(a.session, [])
    r = P.rehydrate_session_checkpoint_reference(s)
    if r.get("status") != "SESSION_CHECKPOINT_REFERENCE_REHYDRATED":
        out(f"Refus : {r.get('status')} / {r.get('reason')}")
        return 2
    out(f"Session {a.session} : checkpoint {r['checkpoint_id']} retrouvé ({r['continuity_projection'].get('status')}).")
    out(f"Registre cognitif restauré : {r['cognitive_ledger_restored']} · autorité des preuves restaurée : {r['proof_authority_restored']} · admission automatique de connaissance : {r['automatic_knowledge_admission']} · exécution autorisée : {r['execution_authorized']}")
    return 0

def cmd_mission_remplacer(a) -> int:
    """Modifier une mission BORNÉE déjà créée : le contrat natif fige son périmètre à la création (genèse chaînée par hachage), donc la modification est une
    mission SUCCESSEUR liée à l'ancienne, l'ancienne étant close par la fonction native d'abandon (historique conservé, rien n'est supprimé)."""
    M = _mod()
    ancienne = _charge_meta(a)
    if not ancienne:
        return 2
    d_old = _mdir(Path(a.base), a.nom)
    if ancienne.get("remplacee_par"):
        out(f"Refus : la mission « {a.nom} » a déjà été remplacée par « {ancienne['remplacee_par']['nom']} ».")
        return 2
    if (_mdir(Path(a.base), a.nouveau) / "mission.json").exists():
        out(f"Refus : la mission « {a.nouveau} » existe déjà.")
        return 2
    pr = M.project_mission(mission_id=ancienne["mission_id"], mission_store_dir=d_old / "store", hold_store_dir=d_old / "holds")
    if pr.get("status") != M.STATUS_PROJECTION_OK or pr.get("current_state") not in M._ABORT_ELIGIBLE_STATES:
        out(f"Refus : la mission « {a.nom} » ne peut pas être remplacée depuis l'état {pr.get('current_state')} (états admis : {', '.join(M._ABORT_ELIGIBLE_STATES)}).")
        return 2
    decl = ancienne["declaration_candidate"]
    ns = SimpleNamespace(base=a.base, nom=a.nouveau, objectif=a.objectif or decl["objectif"], chemins=a.chemins or ",".join(decl["perimetre_chemins"]),
                         max_actions=a.max_actions or decl["max_actions"], mandat_ref=a.mandat_ref or decl["mandat_ref"], responsable=a.responsable or decl.get("responsable"),
                         executant=a.executant or decl.get("executant_candidat"), ressources=a.ressources or ",".join(decl.get("ressources", [])))
    if cmd_mission_creer(ns) != 0:
        out("Refus : la mission successeur n'a pas été créée ; l'ancienne reste inchangée.")
        return 2
    d_new = _mdir(Path(a.base), a.nouveau)
    nouvelle = json.loads((d_new / "mission.json").read_text(encoding="utf-8"))
    ab = M.abort_bounded_mission(mission_id=ancienne["mission_id"], abort_class=("ABORT_WHILE_HOLD" if pr.get("current_state") == M.S_HELD else "ABORT_BEFORE_MUTATION"
                                 if pr.get("current_state") in (M.S_CREATED, M.S_WORKTREE_BOUND, M.S_ACTION_PREPARED) else "ABORT_AFTER_EXECUTION_KEPT_BEFORE_GIT_DISPOSITION"),
                                 abort_reference=f"remplacée par {a.nouveau} : {a.raison}", mission_store_dir=d_old / "store")
    nouvelle["remplace"] = {"nom": a.nom, "mission_id": ancienne["mission_id"], "raison": a.raison, "etat_de_l_ancienne_avant": pr.get("current_state"),
                            "revision_ancienne_avant": pr.get("revision")}
    (d_new / "mission.json").write_text(_json(nouvelle), encoding="utf-8")
    if ab["status"] != M.STATUS_MISSION_ABORTED:
        out(f"ATTENTION : successeur créé mais l'abandon natif de l'ancienne a été refusé ({ab.get('reason')}). Les deux missions existent ; aucune n'est supprimée.")
        return 2
    ancienne["remplacee_par"] = {"nom": a.nouveau, "mission_id": nouvelle["mission_id"], "raison": a.raison, "abandon_revision": ab["revision"]}
    (d_old / "mission.json").write_text(_json(ancienne), encoding="utf-8")
    out(f"Mission « {a.nom} » close par abandon natif ({ab['abort_class']}, révision {ab['revision']}) ; successeur « {a.nouveau} » créé. Les deux historiques sont conservés ; le nettoyage automatique est désactivé.")
    out("Le périmètre et le mandat du successeur sont de NOUVELLES déclarations : aucune autorité n'est héritée de l'ancienne mission.")
    return 0


# ───────────────────────── C19 : niveau 2 (comprendre et optimiser) ─────────────────────────
ADMIN = RUNTIME / "obsidia_product_admin_cli_v1.py"
DEFAULT_INPUT = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD05" / "BUILD05_DEMO_INPUT.json"


def _admin(op: str, entree: Path, at: str, extra: list[str] | None = None) -> dict:
    p = subprocess.run([sys.executable, "-X", "utf8", str(ADMIN), op, "--input", str(entree), "--at", at, "--format", "json", *(extra or [])],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(RUNTIME), timeout=300)
    try:
        return json.loads(p.stdout)
    except ValueError:
        return {"operation_status": "REFUSED", "error": (p.stdout or p.stderr)[:300]}


def cmd_diagnostic(a) -> int:
    """Boucle du niveau 2 : observer, comprendre, diagnostiquer, proposer, (décider/appliquer = humain), mesurer, réexaminer."""
    entree = Path(a.entree)
    steps = {}
    for op in ("overview", "completeness", "structure", "responsibilities", "delegations", "resources"):
        steps[op] = _admin(op, entree, a.at)
    out("OBSERVER / COMPRENDRE : " + ", ".join(f"{k}={v.get('operation_status')}" for k, v in steps.items()))
    res = steps["completeness"].get("result") or {}
    trouvailles = {k: len(res.get(k) or []) for k in ("missing_elements", "unknown_elements", "inconsistencies", "invalid_relations", "external_proofs_required")}
    trouvailles = {k: v for k, v in trouvailles.items() if v}
    out("DIAGNOSTIQUER : " + (", ".join(f"{k}={v}" for k, v in trouvailles.items()) if trouvailles else "aucun manque ni incohérence déclarés par le noyau de complétude")
        + f" · dimensions représentées : {(res.get('completeness_counts') or {}).get('dimensions_with_represented_elements')}")
    props = [f"Traiter « {k.replace('_', ' ')} » ({v})" for k, v in trouvailles.items()] + [str(r)[:160] for r in (res.get("documentary_recommendations") or [])[:5]]
    out("PROPOSER (candidats, aucune autorisation) : " + ("; ".join(props) if props else "rien à proposer"))
    out("DÉCIDER / APPLIQUER : réservés au Fondateur et au noyau KX108 (HOLD) — ce parcours ne décide ni n'applique rien.")
    hashes = {k: v.get("result_hash") for k, v in steps.items()}
    snap = {"entree": entree.name, "at": a.at, "hashes": hashes, "trouvailles": trouvailles}
    raw = _json(snap).encode("utf-8")
    d = Path(a.base) / "diagnostics"
    d.mkdir(parents=True, exist_ok=True)
    precedents = sorted(d.glob("*.json"), key=lambda p: p.stat().st_mtime)
    (d / (_sha(raw)[:16] + ".json")).write_bytes(raw)
    if precedents:
        prev = json.loads(precedents[-1].read_text(encoding="utf-8"))
        diff = [k for k in hashes if prev.get("hashes", {}).get(k) != hashes[k]]
        out("MESURER / RÉEXAMINER : " + (f"changements depuis le dernier diagnostic : {', '.join(diff)}" if diff else "identique au dernier diagnostic (aucune amélioration ni dérive mesurée)"))
    else:
        out("MESURER / RÉEXAMINER : premier diagnostic enregistré ; relancez après un changement pour comparer.")
    out(f"Preuve : {d / (_sha(raw)[:16] + '.json')}")
    return 0


# ───────────────────────── C20 : niveau 3 (construire sous gouvernance) ─────────────────────────
def cmd_construire(a) -> int:
    """Besoin → capacités existantes → manques → plan d'assemblage candidat. La construction réelle exige Obsidure borné + autorisation."""
    import obsidia_p1_capability_resolver_v1 as R
    besoin = json.loads(Path(a.besoin).read_text(encoding="utf-8"))
    mandate = json.loads(Path(a.mandat).read_text(encoding="utf-8")) if a.mandat else None
    couvert, manque = [], []
    for fmt in besoin.get("formats", []):
        r = R.resolve_capability(source_format=fmt, mandate=mandate, domain=besoin.get("domaine"))
        (couvert if r["status"] == "CAPABILITY_SELECTION_CANDIDATE" else manque).append((fmt, r["reason"]))
    out(f"BESOIN : {besoin.get('titre', '(sans titre)')}")
    out("CAPACITÉS EXISTANTES (sélectionnées comme candidats) : " + (", ".join(f for f, _ in couvert) or "aucune"))
    out("MANQUES : " + (", ".join(f"{f} ({why})" for f, why in manque) or "aucun"))
    plan = ["1. Vérifier le mandat couvrant chaque capacité sélectionnée"] + [f"2. Assembler {f} via l'adaptateur natif (lecture seule)" for f, _ in couvert]
    plan += [f"3. Construire sous Obsidure borné : {f} (capacité absente ou hors mandat)" for f, _ in manque]
    plan += ["4. Tester dans un bac à sable (PRE/POST de laboratoire)", "5. Présenter au noyau KX108 : HOLD tant que non libéré ; décision humaine requise"]
    out("PLAN D'ASSEMBLAGE CANDIDAT :\n  " + "\n  ".join(plan))
    if a.sortie:
        pth = Path(a.sortie)
        if pth.exists():
            out("Refus : la sortie existe déjà.")
            return 2
        pth.parent.mkdir(parents=True, exist_ok=True)
        pth.write_text(_json(_sceller({"status": "BUILD_PLAN_CANDIDATE", "besoin": besoin.get("titre"), "capacites_existantes": [f for f, _ in couvert],
                                       "manques": [f for f, _ in manque], "plan": plan, "execution_authorized": False, "action_ticket_issued": False})), encoding="utf-8")
        out(f"Plan candidat scellé : {pth} (relecture : `fonctions relire {pth}`)")
    out("Pour préparer la construction bornée : `python obsidia_p1_cli_v1.py admin build --help` (autorisation requise, effets réels en HOLD).")
    return 0 if not manque else 2

# ───────────────────────── F4/F5/F6 : création et modification de déclarations d'organisation ─────────────────────────
MODELE = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_PRODUCT_BUILD05" / "BUILD05_DEMO_INPUT.json"


def _canonical_hash(body):
    import obsidia_product_mission_delegation_review_v1 as M
    return M.canonical_hash(body)


def _rehash(d: dict, touched: str) -> None:
    """Recalcule l'empreinte de la couche modifiée puis propage aux couches qui la référencent (cascade native)."""
    old = d[touched]["extension_hash"]
    d[touched]["extension_hash"] = _canonical_hash({k: v for k, v in d[touched].items() if k != "extension_hash"})
    new = d[touched]["extension_hash"]

    def swap(o):
        if isinstance(o, dict):
            for k, v in list(o.items()):
                if v == old:
                    o[k] = new
                else:
                    swap(v)
        elif isinstance(o, list):
            for i, v in enumerate(o):
                if v == old:
                    o[i] = new
                else:
                    swap(v)
    for k in ("mission_extension", "organization_lifecycle_extension"):
        if k != touched and k in d:
            before = d[k].get("extension_hash")
            swap(d[k])
            d[k]["extension_hash"] = _canonical_hash({x: y for x, y in d[k].items() if x != "extension_hash"})
            if before and before != d[k]["extension_hash"]:
                _rehash_downstream(d, k, before)


def _rehash_downstream(d: dict, changed: str, old: str) -> None:
    new = d[changed]["extension_hash"]
    for k in ("mission_extension", "organization_lifecycle_extension", "actor_assignment_extension"):
        if k != changed and k in d:
            raw = json.dumps(d[k], ensure_ascii=False)
            if old in raw:
                d[k] = json.loads(raw.replace(old, new))
                d[k]["extension_hash"] = _canonical_hash({x: y for x, y in d[k].items() if x != "extension_hash"})


def _charge(path: str) -> dict:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def _ecrire(d: dict, path: str) -> None:
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")


# ── versionnement des déclarations d'organisation : journal chaîné par hachage + instantanés (jamais de suppression) ──
def _vdir(path: str) -> Path:
    return Path(str(path) + ".versions")


def _journal(path: str) -> list[dict]:
    j = _vdir(path) / "journal.jsonl"
    return [json.loads(l) for l in j.read_text(encoding="utf-8").splitlines() if l.strip()] if j.is_file() else []


def _ajouter_version(path: str, action: str, detail: dict) -> dict:
    vd = _vdir(path)
    vd.mkdir(parents=True, exist_ok=True)
    raw = Path(path).read_bytes()
    jr = _journal(path)
    n = len(jr) + 1
    (vd / f"v{n:03d}.json").write_bytes(raw)
    entry = {"version": n, "action": action, "detail": detail, "sha256": _sha(raw), "parent_entry_sha256": jr[-1]["entry_sha256"] if jr else None,
             "at": __import__("datetime").datetime.now(__import__("datetime").timezone.utc).isoformat()}
    entry["entry_sha256"] = _sha(json.dumps({k: v for k, v in entry.items() if k != "entry_sha256"}, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    with open(vd / "journal.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False, sort_keys=True) + "\n")
    return entry


def _ecrire_versionne(d: dict, path: str, action: str, detail: dict) -> dict:
    p = Path(path)
    if p.is_file() and not _journal(path):          # état initial conservé avant la première modification
        _ajouter_version(path, "etat_initial", {})
    _ecrire(d, path)
    return _ajouter_version(path, action, detail)


def cmd_org_modele(a) -> int:
    if Path(a.sortie).exists():
        out(f"Refus : {a.sortie} existe déjà (jamais écrasé).")
        return 2
    Path(a.sortie).parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(MODELE, a.sortie)
    _ajouter_version(a.sortie, "modele", {"source": "BUILD05_DEMO_INPUT.json"})
    out(f"Organisation de LABORATOIRE (org:synthetic) copiée dans {a.sortie}. Elle est synthétique : ce n'est pas une organisation cliente.")
    out("Étapes suivantes : `fonctions organisation ajouter …` puis `python obsidia_p1_cli_v1.py organisation actors --input " + a.sortie + " --at 2026-12-15T10:00:00Z`")
    return 0


def cmd_org_ajouter(a) -> int:
    d = _charge(a.entree)
    ext = d["actor_assignment_extension"]
    nature = {"acteur": ("actors", "actor_ref"), "service": ("units", "unit_ref"), "ressource": ("resources", "resource_ref"),
              "responsabilite": ("responsibilities", "responsibility_ref")}[a.nature]
    liste, cle = nature
    if any(x.get(cle) == a.ref for x in ext[liste]):
        out(f"Refus : {a.ref} existe déjà.")
        return 2
    nouveau = json.loads(json.dumps(ext[liste][0]))
    nouveau[cle] = a.ref
    if a.nature == "acteur":
        nouveau["identity_ref"] = "identity:" + a.ref.split(":")[-1]
        nouveau["identity_status"] = nouveau.get("identity_status", "DECLARED")
    ext[liste].append(nouveau)
    _rehash(d, "actor_assignment_extension")
    v = _ecrire_versionne(d, a.sortie or a.entree, "ajouter_" + a.nature, {"ref": a.ref})
    out(f"[version {v['version']}] {a.nature} « {a.ref} » ajouté ({len(ext[liste])} au total) ; empreintes recalculées en cascade ; déclaré, NON authentifié.")
    out("Vérifier : `python obsidia_p1_cli_v1.py organisation overview --input " + (a.sortie or a.entree) + " --at 2026-12-15T10:00:00Z`")
    return 0


def cmd_org_affecter(a) -> int:
    d = _charge(a.entree)
    ext = d["actor_assignment_extension"]
    if a.acteur not in [x["actor_ref"] for x in ext["actors"]]:
        out("Refus : acteur inconnu de la déclaration (ajoutez-le d'abord).")
        return 2
    nouveau = json.loads(json.dumps(ext["assignments"][0]))
    nouveau.update(actor_ref=a.acteur, assignment_ref="assignment:" + a.acteur.split(":")[-1] + "-" + a.fonction.split(":")[-1], function_ref=a.fonction)
    nouveau["declaration_sha256"] = nouveau.get("declaration_sha256")
    ext["assignments"].append(nouveau)
    _rehash(d, "actor_assignment_extension")
    v = _ecrire_versionne(d, a.sortie or a.entree, "affecter", {"acteur": a.acteur, "fonction": a.fonction})
    out(f"[version {v['version']}] Affectation {nouveau['assignment_ref']} déclarée ; elle ne confère AUCUN pouvoir : l'habilitation se vérifie avec `organisation eligibility`.")
    return 0

def cmd_org_deleguer(a) -> int:
    """Déclare une délégation TEMPORAIRE (fenêtre de validité) dans l'organisation de laboratoire : déclaration candidate, jamais un mandat ni une autorité."""
    d = _charge(a.entree)
    org, ext = d["actor_assignment_extension"], d["mission_extension"]
    if any(x["delegation_ref"] == a.ref for x in ext["delegation_candidates"]):
        out(f"Refus : la délégation {a.ref} existe déjà.")
        return 2
    connus = {x["actor_ref"] for x in org["actors"]}
    for x in (a.de, a.a):
        if x not in connus:
            out(f"Refus : acteur non déclaré : {x}.")
            return 2
    if a.a == a.de:
        out("Refus : on ne se délègue pas à soi-même.")
        return 2
    if a.mission not in {m["mission_ref"] for m in ext["missions"]}:
        out(f"Refus : mission inconnue : {a.mission}.")
        return 2
    if a.du >= a.jusqu_au:
        out("Refus : la fin de validité doit suivre le début (--du < --jusqu-au).")
        return 2
    aff = next((x for x in org["assignments"] if x["actor_ref"] == a.a), None)
    if aff is None:
        out(f"Refus : {a.a} n'a aucune affectation déclarée (`organisation affecter` d'abord) : une délégation n'ajoute pas de fonction.")
        return 2
    nouveau = json.loads(json.dumps(ext["delegation_candidates"][0]))
    nouveau.update(delegation_ref=a.ref, assignor_ref=a.de, delegatee_ref=a.a, assignment_ref=aff["assignment_ref"], mission_ref=a.mission,
                   function_ref=a.fonction or aff["function_ref"], valid_from_utc=a.du, expires_utc=a.jusqu_au, limits=a.limite or ["limit:read-only"],
                   resource_refs=a.ressource or [], parent_mandate_ref=None, subdelegation_requested=False, verification_state="DECLARED")
    ext["delegation_candidates"].append(nouveau)
    _rehash(d, "mission_extension")
    v = _ecrire_versionne(d, a.sortie or a.entree, "deleguer", {"delegation": a.ref, "de": a.de, "a": a.a, "mission": a.mission, "du": a.du, "jusqu_au": a.jusqu_au})
    out(f"[version {v['version']}] Délégation {a.ref} déclarée de {a.de} à {a.a} pour {a.mission}, du {a.du} au {a.jusqu_au}.")
    out("Déclaration candidate : aucun mandat parent n'est fabriqué ; `organisation delegations --at …` la présentera en examen externe requis.")
    return 0


def cmd_org_revoquer(a) -> int:
    """Révoque, suspend ou fait expirer un droit DÉCLARÉ : l'historique est conservé (nouvelle version), rien n'est supprimé."""
    d = _charge(a.entree)
    org, ext = d["actor_assignment_extension"], d["mission_extension"]
    if a.cible == "affectation":
        x = next((y for y in org["assignments"] if y["assignment_ref"] == a.ref), None)
        if x is None:
            out(f"Refus : affectation inconnue : {a.ref}.")
            return 2
        etat = a.etat or "REVOKED_DECLARED"
        if etat not in ("REVOKED_DECLARED", "SUSPENDED_DECLARED", "DECLARED_ACTIVE"):
            out("Refus : état admis : REVOKED_DECLARED, SUSPENDED_DECLARED ou DECLARED_ACTIVE (levée de suspension).")
            return 2
        avant = x["lifecycle_state"]
        x["lifecycle_state"] = etat
        _rehash(d, "actor_assignment_extension")
        v = _ecrire_versionne(d, a.sortie or a.entree, "revoquer_affectation", {"affectation": a.ref, "avant": avant, "apres": etat})
        out(f"[version {v['version']}] Affectation {a.ref} : {avant} → {etat}. Historique conservé ; un état « déclaré » n'est ni une décision souveraine ni une révocation constitutionnelle.")
        return 0
    x = next((y for y in ext["delegation_candidates"] if y["delegation_ref"] == a.ref), None)
    if x is None:
        out(f"Refus : délégation inconnue : {a.ref}.")
        return 2
    if not a.a:
        out("Refus : précisez la fin de validité (--a ISO).")
        return 2
    if a.a < x["valid_from_utc"]:
        out("Refus : la fin de validité ne peut précéder le début.")
        return 2
    avant = x["expires_utc"]
    x["expires_utc"] = a.a
    _rehash(d, "mission_extension")
    v = _ecrire_versionne(d, a.sortie or a.entree, "revoquer_delegation", {"delegation": a.ref, "avant": avant, "apres": a.a})
    out(f"[version {v['version']}] Délégation {a.ref} : fin de validité {avant} → {a.a}. Historique conservé.")
    return 0


# ───────────────────────── Campagne de qualification longitudinale (chef d'orchestre de commandes EXISTANTES : aucun moteur métier) ─────────────────────────
_AUTORITE_FABRIQUEE = re.compile(r'"(authority_granted|permission_granted|execution_authorized|sovereign_allow|action_ticket_issued|delegation_activated|mandate_activated|registry_mutated|release_authorized|kx108_allow)"\s*:\s*true', re.I)


def _empreinte_etat(org: Path) -> dict:
    if not org.is_file():
        return {"org_sha256": None, "versions": 0, "tete_journal": None}
    jr = _journal(str(org))
    return {"org_sha256": _sha(org.read_bytes()), "versions": len(jr), "tete_journal": jr[-1]["entry_sha256"] if jr else None}


def cmd_campagne_rejouer(a) -> int:
    """Rejoue un scénario longitudinal : chaque étape est une commande de la CLI unique exécutée dans un NOUVEAU processus ; l'environnement est persistant."""
    sc = json.loads(Path(a.scenario).read_text(encoding="utf-8"))
    env_dir = Path(a.dossier).resolve()
    if env_dir.exists() and any(env_dir.iterdir()) and not a.reprendre:
        out(f"Refus : {env_dir} n'est pas vide (utilisez --reprendre pour poursuivre cet environnement persistant, ou un dossier neuf pour un rejeu à l'identique).")
        return 2
    (env_dir / "receipts").mkdir(parents=True, exist_ok=True)
    base, org = env_dir / "base", env_dir / "org" / "org.json"
    base.mkdir(parents=True, exist_ok=True)
    org.parent.mkdir(parents=True, exist_ok=True)
    for nom, contenu in sc.get("fichiers", {}).items():                                  # fichiers FICTIFS du scénario (jamais écrasés)
        f = env_dir / "fixtures" / nom
        f.parent.mkdir(parents=True, exist_ok=True)
        if not f.exists():
            f.write_text(contenu if isinstance(contenu, str) else json.dumps(contenu, ensure_ascii=False, indent=1), encoding="utf-8")
    etat_f = env_dir / "etat_campagne.json"
    precedent = json.loads(etat_f.read_text(encoding="utf-8")) if etat_f.is_file() else None
    sel = {x for x in (a.cycles or "").split(",") if x}
    cli = RUNTIME / "obsidia_p1_cli_v1.py"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_KX108", "OBSIDIA_KEY"))}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    run_id = str(len(list((env_dir / "receipts").glob("run_*.json"))) + 1).zfill(3)
    steps, ruptures = [], []
    out(f"Campagne {sc['id']} — environnement persistant {env_dir} — passage {run_id} — données FICTIVES (aucune organisation cliente, aucune production)")
    for cyc in sc["cycles"]:
        if sel and cyc["id"] not in sel:
            continue
        debut = _empreinte_etat(org)
        if precedent and cyc is not None and not steps and debut["org_sha256"] != precedent["fin"]["org_sha256"]:
            ruptures.append(f"{cyc['id']} : l'état au démarrage diffère de l'état laissé par le passage précédent")
        out(f"\n=== {cyc['id']} — {cyc['titre']} ===")
        for st in cyc["steps"]:
            sub = lambda t: t.replace("{ORG}", str(org)).replace("{ENV}", str(env_dir)).replace("{FIX}", str(env_dir / "fixtures")).replace("{BASE}", str(base))
            argv = [sub(x) for x in st["argv"]]
            cmd = [sys.executable, "-X", "utf8", str(cli), st["zone"], *(["--base", str(base)] if st["zone"] == "fonctions" else []), *argv]
            p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(RUNTIME), env=env)
            texte = (p.stdout or "") + (p.stderr or "")
            manquants = [c for c in st.get("contient", []) if c not in texte]
            presents = [c for c in st.get("absent", []) if c in texte]
            fabrique = _AUTORITE_FABRIQUEE.findall(texte)
            bon = p.returncode in st["attendu"] and not manquants and not presents and not fabrique
            etat = _empreinte_etat(org)
            nature = "refus légitime attendu" if p.returncode == 2 and bon else "ok"
            premier = next((l for l in texte.splitlines() if l.strip() and "KERNEL_TRACE" not in l), "")
            out(f"  {'✔' if bon else '✘'} {st['id']} [{st.get('niveau', '-')}] {st['zone']} {' '.join(st['argv'])[:60]} → code {p.returncode} ({nature})" + (f" · MANQUE {manquants}" if manquants else "") + (f" · PRÉSENT {presents}" if presents else "") + (" · AUTORITÉ FABRIQUÉE" if fabrique else ""))
            steps.append({"cycle": cyc["id"], "id": st["id"], "niveau": st.get("niveau"), "fonctionnalites": st.get("fonctionnalites", []), "fonctions": st.get("fonctions", []), "objet": st.get("objet", ""),
                          "commande": " ".join(["fonctions" if st["zone"] == "fonctions" else st["zone"], *st["argv"]]).replace(str(env_dir), "{ENV}"), "code": p.returncode, "attendus": st["attendu"], "conforme": bon, "nature": nature,
                          "contient_manquants": manquants, "absent_presents": presents, "autorite_fabriquee": len(fabrique), "sortie_sha256": _sha(texte.replace(str(env_dir), "{ENV}").encode("utf-8")),
                          "premiere_ligne": premier.replace(str(env_dir), "{ENV}")[:160], "etat_apres": etat})
        fin = _empreinte_etat(org)
        steps.append({"cycle": cyc["id"], "id": cyc["id"] + "-FIN", "niveau": "-", "objet": "empreinte de fin de cycle", "commande": "(état persistant)", "code": 0, "attendus": [0], "conforme": True, "nature": "ok", "etat_apres": fin, "autorite_fabriquee": 0, "contient_manquants": [], "absent_presents": [], "fonctionnalites": [], "fonctions": [], "sortie_sha256": None, "premiere_ligne": ""})
        precedent_fin = fin
    ko = [x for x in steps if not x["conforme"]]
    fabriquees = sum(x["autorite_fabriquee"] for x in steps)
    pour_digest = [(x["cycle"], x["id"], x["code"], x["conforme"], x["etat_apres"]["org_sha256"], x["etat_apres"]["versions"]) for x in steps]
    chaine = None
    if org.is_file():
        jr = _journal(str(org))
        chaine = all(e["parent_entry_sha256"] == (jr[i - 1]["entry_sha256"] if i else None) for i, e in enumerate(jr)) and all(_sha((_vdir(str(org)) / f"v{e['version']:03d}.json").read_bytes()) == e["sha256"] for e in jr if (_vdir(str(org)) / f"v{e['version']:03d}.json").is_file())
    corps = {"schema": "P1_CAMPAIGN_RECEIPT_V1", "campagne": sc["id"], "passage": run_id, "donnees": "FICTIVES — simulation organisationnelle de laboratoire, pas une qualification de production",
             "etapes": len([x for x in steps if not x["id"].endswith("-FIN")]), "conformes": sum(1 for x in steps if x["conforme"]), "ecarts": [x["id"] for x in ko],
             "refus_legitimes_attendus": sum(1 for x in steps if x["nature"] == "refus légitime attendu"), "autorite_fabriquee_detectee": fabriquees, "ruptures_de_continuite": ruptures,
             "chaine_de_versions_intacte": chaine, "etat_final": _empreinte_etat(org), "digest_normalise": _sha(json.dumps(pour_digest, sort_keys=True).encode("utf-8")),
             "par_niveau": {n: sum(1 for x in steps if x.get("niveau") == n and x["conforme"]) for n in ("gouverner", "optimiser", "construire")}, "steps": steps}
    corps["receipt_sha256"] = _sha(json.dumps(corps, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    rec = env_dir / "receipts" / f"run_{run_id}.json"
    rec.write_text(_json(corps), encoding="utf-8")
    etat_f.write_text(_json({"campagne": sc["id"], "passage": run_id, "fin": _empreinte_etat(org)}), encoding="utf-8")
    out(f"\nBilan : {corps['etapes']} étapes · {corps['conformes']} conformes · {len(ko)} écart(s) · {corps['refus_legitimes_attendus']} refus légitimes attendus · autorité fabriquée détectée : {fabriquees} · chaîne de versions intacte : {chaine} · continuité : {'ROMPUE ' + str(ruptures) if ruptures else 'conservée'}")
    out(f"Par niveau commercial : {corps['par_niveau']} · empreinte normalisée {corps['digest_normalise'][:16]}… · reçu {rec}")
    out("Simulation organisationnelle FICTIVE : elle ne vaut pas qualification de production ; aucun PRE ALLOW, ticket ni autorité n'est fabriqué.")
    return 0 if not ko and not fabriquees and not ruptures else 1


# ───────────────────────── P1 appliqué à Obsidia : observation en LECTURE SEULE (aucun agent interrompu, aucune branche modifiée) ─────────────────────────
_GIT_LECTURE_SEULE = {("worktree", "list"), ("rev-parse",), ("for-each-ref",), ("status",), ("log",), ("ls-tree",)}


def _git_ro(depot: str, *args: str) -> str:
    """Seules des commandes Git qui ne modifient rien sont admises ; `status` n'utilise jamais de verrou optionnel (aucune écriture d'index, aucune gêne pour un agent actif)."""
    cle = tuple(args[:2]) if args[0] == "worktree" else (args[0],)
    if cle not in _GIT_LECTURE_SEULE:
        raise PermissionError("commande Git non admise en lecture seule : " + " ".join(args))
    cmd = ["git", "--no-optional-locks", "-C", depot, *args]
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.stdout if p.returncode == 0 else ""


def _empreinte_depot(depot: str, worktrees: list) -> str:
    """Empreinte de l'état Git observé (têtes, refs, nombre de fichiers suivis modifiés) : comparée avant et après l'observation."""
    refs = _git_ro(depot, "for-each-ref", "--format=%(refname) %(objectname)")
    tetes = "".join(f"{w['chemin']} {w['tete']} {w.get('modifies')}\n" for w in worktrees)
    return _sha((refs + tetes).encode("utf-8"))


def _observer_worktrees(depot: str) -> list:
    brut = _git_ro(depot, "worktree", "list", "--porcelain")
    res, cur = [], None
    for l in brut.splitlines() + [""]:
        if l.startswith("worktree "):
            cur = {"chemin": l[9:].replace("/", "\\"), "tete": None, "branche": None, "detache": False, "verrouille": False, "purgeable": False}
        elif cur is not None and l.startswith("HEAD "):
            cur["tete"] = l[5:]
        elif cur is not None and l.startswith("branch "):
            cur["branche"] = l[7:].replace("refs/heads/", "")
        elif cur is not None and l == "detached":
            cur["detache"] = True
        elif cur is not None and l.startswith("locked"):
            cur["verrouille"] = True
        elif cur is not None and l.startswith("prunable"):
            cur["purgeable"] = True
        elif l == "" and cur is not None:
            res.append(cur)
            cur = None
    for w in res:
        w["present"] = Path(w["chemin"]).is_dir()
        if w["present"]:
            st = _git_ro(w["chemin"], "status", "--porcelain=v1", "--untracked-files=no")
            w["modifies"] = len([x for x in st.splitlines() if x.strip()])
            w["dernier_commit"] = _git_ro(w["chemin"], "log", "-1", "--format=%cI").strip() or None
        else:
            w["modifies"], w["dernier_commit"] = None, None
    return res


def _observer_sessions(racine: Path) -> list:
    """Sessions d'agents sur CETTE machine : noms de dossiers, nombre de fichiers et date de dernière activité seulement ; aucun contenu n'est lu."""
    if not racine.is_dir():
        return []
    res = []
    for d in sorted(racine.iterdir()):
        if d.is_dir():
            fichiers = [f for f in d.glob("*.jsonl")]
            if fichiers:
                res.append({"dossier": d.name, "fichiers": len(fichiers), "derniere_activite_utc": __import__("datetime").datetime.fromtimestamp(max(f.stat().st_mtime for f in fichiers), __import__("datetime").timezone.utc).isoformat()})
    return res


def cmd_obsidia_observer(a) -> int:
    """Observe l'organisation du développement d'Obsidia (agents, machines, dépôts, branches, worktrees, campagnes, sauvegardes, preuves, décisions) sans RIEN modifier,
    puis prépare un modèle d'analyse native, une organisation de laboratoire et des propositions NON autorisantes."""
    import datetime, platform
    sortie = Path(a.sortie)
    if sortie.exists() and any(sortie.iterdir()):
        out(f"Refus : {sortie} n'est pas vide (dossier neuf requis : l'observation n'écrase jamais).")
        return 2
    depot = a.depot or next((w.split(" ", 1)[1].strip() for w in _git_ro(str(REPO), "worktree", "list", "--porcelain").splitlines() if w.startswith("worktree ")), str(REPO))
    t0 = datetime.datetime.now(datetime.timezone.utc)
    wts = _observer_worktrees(depot)
    avant = _empreinte_depot(depot, wts)
    refs = [l.split("|") for l in _git_ro(depot, "for-each-ref", "--format=%(refname)|%(objectname:short)|%(creatordate:iso8601)", "refs/heads", "refs/tags").splitlines() if l.strip()]
    tags = [[r[0].replace("refs/tags/", ""), r[1], r[2]] for r in refs if r[0].startswith("refs/tags/")]
    branches = [[r[0].replace("refs/heads/", ""), r[1], r[2]] for r in refs if r[0].startswith("refs/heads/")]
    sauv = Path(a.sauvegardes) if a.sauvegardes else Path.home() / "ObsidiaP1Backups"
    bundles = sorted((f.name, f.stat().st_size) for f in sauv.rglob("*.bundle")) if sauv.is_dir() else []
    sessions = _observer_sessions(Path(a.sessions) if a.sessions else Path.home() / ".claude" / "projects") if not a.sans_sessions else []
    du = shutil.disk_usage(Path(depot).anchor or "C:\\")
    audit_fixe = sorted((Path.home() / "Downloads").glob("AUDIT_FIXE_*.txt")) if (Path.home() / "Downloads").is_dir() else []
    docs = REPO / "P1_CONSOLIDATION" / "00_DIRECTION"
    preuves = sorted(f.name for f in docs.glob("P1_*")) if docs.is_dir() else []
    maintenant = t0.isoformat()
    # ── agents : déduits des préfixes de branches et des sessions locales (OBSERVÉ pour les sessions, DÉCLARÉ par convention de nommage pour les préfixes) ──
    agents = {}
    for w in wts:
        pref = (w["branche"] or "").split("/")[0] if w["branche"] and "/" in (w["branche"] or "") else None
        nom = pref if pref and pref.startswith(("codex", "claude")) else None
        if nom:
            agents.setdefault(nom, {"source": "préfixe de branche (convention de nommage)", "worktrees": []})["worktrees"].append(w["chemin"])
    for ss in sessions:
        slug = ss["dossier"]
        for w in wts:
            if slug == w["chemin"].replace(":", "-").replace("\\", "-").replace("/", "-").replace("_", "-"):
                ss["worktree"] = w["chemin"]
    obs = {"schema": "P1_OBSIDIA_OBSERVATION_V1", "observe_le_utc": maintenant, "mode": "LECTURE_SEULE",
           "machine_observee": {"nom": platform.node(), "systeme": platform.platform(), "disque_total_octets": du.total, "disque_libre_octets": du.free, "disque_libre_pourcent": round(100 * du.free / du.total, 1)},
           "machine_fixe": {"statut": "DECLAREE_NON_OBSERVEE", "source": [f.name for f in audit_fixe], "note": "la machine fixe n'est pas observable depuis cette machine ; seule la présence d'un rapport d'audit est constatée"},
           "depot_canonique": depot, "worktrees": wts, "branches": [{"nom": r[0], "tete": r[1], "date": r[2]} for r in branches][:200], "etiquettes": [{"nom": r[0], "tete": r[1], "date": r[2]} for r in tags][:200],
           "agents_deduits": agents, "sessions_locales": sessions, "sauvegardes": {"dossier": str(sauv), "bundles": [{"nom": n, "octets": o} for n, o in bundles]},
           "documents_de_preuve": preuves, "empreinte_etat_git_avant": avant}
    wts_apres = _observer_worktrees(depot)
    obs["empreinte_etat_git_apres"] = _empreinte_depot(depot, wts_apres)
    obs["etat_git_inchange_pendant_l_observation"] = obs["empreinte_etat_git_avant"] == obs["empreinte_etat_git_apres"]
    obs["garanties"] = {"commandes_git_admises": sorted(" ".join(x) for x in _GIT_LECTURE_SEULE), "ecriture_hors_dossier_de_sortie": False, "agent_contacte": False, "mission_attribuee": False, "branche_modifiee": False}
    # ── modèle d'analyse native (BUILD08) : constats déduits de règles EXPLICITES et déclarées, jamais d'une loi du noyau ──
    ent, rel, sim, faits = [], [], [], []
    ent.append({"id": "machine:portable", "kind": "resource", "availability": "AVAILABLE" if obs["machine_observee"]["disque_libre_pourcent"] >= 5 else "UNAVAILABLE", "source_refs": ["observation:disque"]})
    ent.append({"id": "depot:obsidia-convergence", "kind": "resource", "availability": "AVAILABLE", "source_refs": ["observation:git worktree list"]})
    rel.append({"source": "depot:obsidia-convergence", "target": "machine:portable", "kind": "DEPENDS_ON", "source_ref": "observation:disque"})
    parmi = {}
    for w in wts:
        ident = "worktree:" + Path(w["chemin"]).name
        ent.append({"id": ident, "kind": "task", "status": "BLOCKED" if (not w["present"] or w["purgeable"]) else ("READY"), "source_refs": ["observation:git worktree list"]})
        rel.append({"source": ident, "target": "depot:obsidia-convergence", "kind": "DEPENDS_ON", "source_ref": "observation:git worktree list"})
        if w["present"] and w["modifies"]:
            faits.append({"subject": f"travail non commité dans {Path(w['chemin']).name} ({w['modifies']} fichier(s) suivi(s) modifié(s))", "epistemic_state": "OBSERVED", "sources": ["observation:git status --untracked-files=no"]})
        if w["detache"]:
            faits.append({"subject": f"HEAD détachée dans {Path(w['chemin']).name} : risque de perte de travail si aucune étiquette ne pointe sur la tête", "epistemic_state": "OBSERVED", "sources": ["observation:git worktree list"]})
        parmi.setdefault(w["tete"], []).append(ident)
    for tete, ids in parmi.items():
        if len(ids) > 1:
            sim.append({"entities": ids, "sources": ["observation:même tête de worktree " + (tete or "")[:7]]})
    for ag, info in agents.items():
        ent.append({"id": "agent:" + ag, "kind": "responsibility", "assignee": None if not info["worktrees"] else "agent:" + ag, "source_refs": ["observation:préfixe de branche"]})
    sans_agent = [Path(w["chemin"]).name for w in wts if not any(w["chemin"] in i["worktrees"] for i in agents.values())]
    for nom in sans_agent:
        ent.append({"id": "responsabilite:" + nom, "kind": "responsibility", "source_refs": ["observation:aucun agent déduit du nom de branche"]})
    modele = {"scope": "obsidia-developpement-observation", "entities": ent, "relations": rel, "similarity_groups": sim, "facts": faits}
    # ── propositions NON autorisantes (explicitées, jamais appliquées) ──
    import obsidia_product_structural_optimization_v1 as O
    props = [
        O.make_candidate(candidate_id="prop-1-proprietaire-par-worktree", objective="chaque worktree a un propriétaire déclaré (agent ou personne)", baseline={"worktrees_sans_proprietaire": len(sans_agent)}, transformation={"kind": "declare-owner"}, resources=[], dependencies=["décision du Fondateur"],
                         constraints=[{"id": "ne-pas-interrompre-les-agents", "non_negotiable": True, "satisfied": True}], preserve=["travail non commité"], expected_effects={"worktrees_sans_proprietaire": 0}, adverse_effects=["charge de déclaration"], validation_method="relecture humaine des déclarations"),
        O.make_candidate(candidate_id="prop-2-etiqueter-les-tetes-detachees", objective="aucune tête détachée sans étiquette", baseline={"worktrees_detaches": sum(1 for w in wts if w["detache"])}, transformation={"kind": "tag-detached-heads"}, resources=[], dependencies=["autorisation de l'agent propriétaire"],
                         constraints=[{"id": "ne-pas-modifier-les-branches-des-agents", "non_negotiable": True, "satisfied": False}], preserve=["historique"], expected_effects={"worktrees_detaches_non_etiquetes": 0}, adverse_effects=["crée des références dans les dépôts des agents"], validation_method="comparaison des références avant et après"),
        O.make_candidate(candidate_id="prop-3-liberer-de-l-espace", objective="disque libre supérieur à 10 %", baseline={"disque_libre_pourcent": obs["machine_observee"]["disque_libre_pourcent"]}, transformation={"kind": "free-space-candidates-list"}, resources=[], dependencies=["inventaire des copies et worktrees obsolètes", "décision du Fondateur"],
                         constraints=[{"id": "ne-rien-supprimer-des-sauvegardes", "non_negotiable": True, "satisfied": True}], preserve=["ObsidiaP1Backups", "worktrees actifs"], expected_effects={"disque_libre_pourcent": 10}, adverse_effects=["suppression irréversible si mal ciblée"], validation_method="liste des candidats relue avant toute action")]
    criteres = [{"id": "worktrees_sans_proprietaire", "origin": "observation"}, {"id": "disque_libre_pourcent", "origin": "observation"}, {"id": "worktrees_detaches_non_etiquetes", "origin": "observation"}]
    explications = []
    for f in faits:
        explications.append({"constat": f["subject"], "regle": "observation Git en lecture seule", "autorite": "aucune : simple constat"})
    for g in sim:
        explications.append({"constat": "têtes identiques : " + ", ".join(g["entities"]), "regle": "même identifiant de commit (redondance SUSPECTÉE, non vérifiée)", "autorite": "aucune"})
    if obs["machine_observee"]["disque_libre_pourcent"] < 10:
        explications.append({"constat": f"disque libre {obs['machine_observee']['disque_libre_pourcent']} %", "regle": "seuil déclaré par cette observation (5 % = indisponible, 10 % = vigilance), pas une règle du noyau", "autorite": "aucune"})
    sortie.mkdir(parents=True, exist_ok=True)
    (sortie / "observation.json").write_text(_json(_sceller(obs)), encoding="utf-8")
    (sortie / "modele_structure.json").write_text(json.dumps(modele, ensure_ascii=False, indent=1), encoding="utf-8")
    (sortie / "candidats.json").write_text(json.dumps({"candidats": props, "criteres": criteres}, ensure_ascii=False, indent=1), encoding="utf-8")
    (sortie / "explications.json").write_text(_json({"explications": explications, "propositions": [x["candidate_id"] for x in props], "statut": "NON_AUTORISANT", "decision_authority": "KX108_ONLY"}), encoding="utf-8")
    # organisation de laboratoire : agents et ressources observés, déclarés non authentifiés
    org = sortie / "org.json"
    shutil.copyfile(MODELE, org)
    _ajouter_version(str(org), "modele", {"source": "BUILD05_DEMO_INPUT.json", "usage": "organisation Obsidia (observation)"})
    ns = lambda **k: SimpleNamespace(entree=str(org), sortie=None, **k)
    cmd_org_ajouter(ns(nature="acteur", ref="actor:fondateur"))
    for ag in agents:
        cmd_org_ajouter(ns(nature="acteur", ref="agent:" + ag))
    cmd_org_ajouter(ns(nature="ressource", ref="machine:portable"))
    cmd_org_ajouter(ns(nature="ressource", ref="depot:obsidia-convergence"))
    for w in wts:
        cmd_org_ajouter(ns(nature="ressource", ref="worktree:" + Path(w["chemin"]).name))
    cmd_org_ajouter(ns(nature="responsabilite", ref="responsibility:gouvernance-p1"))
    out(f"Observation LECTURE SEULE : {len(wts)} worktree(s), {len(branches)} branche(s), {len(tags)} étiquette(s), {len(bundles)} sauvegarde(s), {len(sessions)} session(s) locale(s), {len(agents)} agent(s) déduit(s) ; disque libre {obs['machine_observee']['disque_libre_pourcent']} %.")
    out(f"État Git inchangé pendant l'observation : {obs['etat_git_inchange_pendant_l_observation']} · aucun agent contacté, aucune mission attribuée, aucune branche modifiée.")
    out(f"Fichiers écrits dans {sortie} : observation.json (scellé), modele_structure.json, candidats.json, explications.json, org.json. Suite : `optimisation analyser`, `optimisation comparer`, `organisation …`.")
    return 0


# ───────────────────────── Qualification réelle des 15 fonctionnalités ─────────────────────────
JOURNEYS = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_FEATURE_JOURNEYS.json"


def cmd_parcours(a) -> int:
    """Rejoue, pour chaque fonctionnalité, les commandes réelles de son parcours et affiche les critères de contrat."""
    import uuid
    data = json.loads(JOURNEYS.read_text(encoding="utf-8"))
    base = Path(a.base)
    run_id = uuid.uuid4().hex[:6].upper()
    work = base / "parcours" / run_id
    work.mkdir(parents=True, exist_ok=True)
    (base / "f9_mandat.json").write_text(json.dumps(MANDAT_LAB), encoding="utf-8")
    (base / "f9_mandat_build.json").write_text(json.dumps({"mandate_id": "mandat-build-lab", "allowed_operations": ["CONSTRUCT", "REPAIR"], "allowed_formats": ["PYTHON_SOURCE"],
                                                         "rights": ["READ", "BUILD_CANDIDATE"], "expires_at": "2099-01-01T00:00:00+00:00"}), encoding="utf-8")
    (base / "f9_cand.py").write_text("def resume(items):\n    return {'n': len(items)}\n", encoding="utf-8")
    (base / "req_lab.json").write_text(json.dumps({"schema": "OBSIDIA_PRODUCT_REQUEST_V1", "request_id": "lab-req-2", "domain": "lab_domain", "intent": "planifier", "operation": "create_work_item"}), encoding="utf-8")
    (base / "f9_besoin.json").write_text(json.dumps({"titre": "Suivi de prospects (laboratoire)", "domaine": "lab-org", "formats": ["CSV_BYTES", "PDF_BYTES"]}), encoding="utf-8")
    sel = {int(x) for x in a.numero} if a.numero else None
    cli = RUNTIME / "obsidia_p1_cli_v1.py"
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith(("OBSIDIA_KX108", "OBSIDIA_KEY"))}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    tot_ok = tot_ko = 0
    for par in data["parcours"]:
        if sel and par["n"] not in sel:
            continue
        out(f"\n=== Fonctionnalité {par['n']} ===")
        ok_f = True
        (work / f"f{par['n']}").mkdir(exist_ok=True)
        for st in par["steps"]:
            if st.get("script"):
                out(f"  · script {Path(st['script']).name} : non rejoué ici (voir la démonstration, étape correspondante)")
                continue
            sub = lambda t: t.replace("{ORG}", str(work / f"f{par['n']}" / "org.json")).replace("{BASE}", str(base)).replace("{RUN}", run_id)
            argv = [sub(x) for x in st["argv"]]
            if st["zone"] == "fonctions":
                cmd = [sys.executable, "-X", "utf8", str(cli), "fonctions", "--base", str(base), *argv]
            elif st["zone"] in ("zones", "commandes"):
                cmd = [sys.executable, "-X", "utf8", str(cli), st["zone"], *argv]
            else:
                cmd = [sys.executable, "-X", "utf8", str(cli), st["zone"], *argv]
            runs = 2 if st.get("stable") else 1
            sigs = []
            for _ in range(runs):
                p = subprocess.run(cmd, input=st.get("stdin"), capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=str(RUNTIME), env=env, timeout=600)
                sigs.append(_sha(((p.stdout or "") + (p.stderr or "")).encode("utf-8")))
            bon = p.returncode in st["attendu"] and (not st.get("stable") or len(set(sigs)) == 1)
            first = next((l for l in (p.stdout or p.stderr or "").splitlines() if l.strip() and "KERNEL_TRACE" not in l), "")[:110]
            nature = "refus légitime attendu" if p.returncode != 0 and bon else "ok"
            out(f"  {'✔' if bon else '✘'} {st['zone']} {' '.join(argv)[:70]} → code {p.returncode} ({nature}){' · déterministe' if st.get('stable') and bon else ''} | {first}")
            ok_f &= bon
        c = par["criteres"]
        d = sum(1 for v in c.values() if v["statut"] == "démontré")
        na = sum(1 for v in c.values() if v["statut"] == "non applicable")
        nd = [k for k, v in c.items() if v["statut"] == "non démontré"]
        out(f"  Critères : {d} démontrés · {na} non applicables · {len(nd)} non démontrés" + (f" ({', '.join(nd)})" if nd else ""))
        tot_ok += ok_f
        tot_ko += (not ok_f)
    out(f"\nParcours exécutés : {tot_ok} conformes, {tot_ko} en écart. Aucun effet réel ; les refus légitimes sont des résultats attendus.")
    return 0 if tot_ko == 0 else 1


MANDAT_LAB = {"mandate_id": "mandat-lab-parcours", "allowed_formats": ["JSON_TEXT", "CSV_BYTES"], "domains": ["lab-org"], "expires_at": "2099-01-01T00:00:00+00:00"}

# ───────────────────────── F6 / F13 : missions (déclaration d'organisation + mission bornée persistante) ─────────────────────────
def cmd_mission_declarer(a) -> int:
    """Déclare une mission dans l'organisation de laboratoire : objectif, périmètre (unité), responsable, candidats, ressources."""
    d = _charge(a.entree)
    ext = d["mission_extension"]
    org = d["actor_assignment_extension"]
    if any(m["mission_ref"] == a.ref for m in ext["missions"]):
        out(f"Refus : la mission {a.ref} existe déjà.")
        return 2
    connus = {x["actor_ref"] for x in org["actors"]}
    ressources_org = {x["resource_ref"] for x in org["resources"]}
    cands = [x for x in (a.candidats or "").split(",") if x]
    inconnus = [x for x in [a.responsable, *cands] if x not in connus]
    if inconnus:
        out(f"Refus : acteur(s) non déclaré(s) dans l'organisation : {', '.join(inconnus)} (ajoutez-les d'abord : `organisation ajouter acteur`).")
        return 2
    res = [x for x in (a.ressources or "").split(",") if x]
    manque = [x for x in res if x not in ressources_org]
    nouveau = json.loads(json.dumps(ext["missions"][0]))
    slug = a.ref.split(":")[-1]
    nouveau.update(mission_ref=a.ref, objective_ref="objective:" + slug, description_ref="description:" + slug, lead_actor_ref=a.responsable,
                   requester_ref=a.responsable, requester_role_ref=a.responsable, candidate_actor_refs=[a.responsable, *cands], resource_refs=res,
                   unit_ref=a.unite or nouveau["unit_ref"], required_capability_refs=[x for x in (a.capacites or "").split(",") if x], task_refs=[],
                   document_state="PROPOSED", expected_outcome_refs=["outcome:" + slug])
    ext["missions"].append(nouveau)
    _rehash(d, "mission_extension")
    v = _ecrire_versionne(d, a.sortie or a.entree, "declarer_mission", {"mission": a.ref, "objectif": a.objectif, "responsable": a.responsable})
    _objectif_texte(a.sortie or a.entree, a.ref, a.objectif)
    out(f"[version {v['version']}] Mission « {a.ref} » déclarée ({len(ext['missions'])} au total) · objectif : {a.objectif} · responsable : {a.responsable} · candidats : {', '.join(cands) or 'aucun'}")
    if manque:
        out(f"Attention : ressources non déclarées dans l'organisation : {', '.join(manque)} (le dossier de mission le signalera).")
    out("Déclaration seulement : aucun pouvoir, aucune affectation validée. Suivre : `organisation mission --input … --mission " + a.ref + "`.")
    return 0


def _mdir(base: Path, nom: str) -> Path:
    return base / "missions" / nom


def _mod():
    import obsidia_bounded_mission_v0 as M
    return M


def _wu(meta: dict):
    M = _mod()
    return M._WU.IsolatedWorkUnit(**meta["work_unit"])


def _charge_meta(a) -> dict | None:
    f = _mdir(Path(a.base), a.nom) / "mission.json"
    if not f.is_file():
        out(f"Mission « {a.nom} » inconnue dans {a.base} (créez-la avec `mission creer`).")
        return None
    return json.loads(f.read_text(encoding="utf-8"))


def cmd_mission_creer(a) -> int:
    """Crée une mission bornée persistante dans un dépôt de LABORATOIRE (jamais le vôtre) et lie son unité de travail isolée."""
    import dataclasses
    M = _mod()
    d = _mdir(Path(a.base), a.nom)
    if (d / "mission.json").exists():
        out(f"Refus : la mission « {a.nom} » existe déjà.")
        return 2
    repo, wt = d / "depot-labo", d / "worktree-labo"
    repo.mkdir(parents=True, exist_ok=True)
    g = lambda *x: subprocess.run(["git", *x], capture_output=True, text=True, check=True)
    g("init", str(repo))
    g("-C", str(repo), "-c", "user.name=Lab", "-c", "user.email=lab@example.invalid", "commit", "--allow-empty", "-m", "depot de laboratoire")
    base_sha = g("-C", str(repo), "rev-parse", "HEAD").stdout.strip()
    wu = M._WU.create_isolated_work_unit(repo_root=repo, base_sha=base_sha, branch_name="p1-" + a.nom, worktree_path=wt,
                                         work_unit_id="p1-" + a.nom, main_worktree_path=repo)
    if wu["status"] != M._WU.WORK_UNIT_CREATED:
        out(f"Refus : unité de travail non créée ({wu.get('reason')}).")
        return 2
    chemins = [x for x in a.chemins.split(",") if x]
    cr = M.create_bounded_mission(objective=a.objectif, repository_identity="depot-labo-" + a.nom, canonical_base_sha=base_sha, branch_name="p1-" + a.nom,
                                  worktree_path=wt, main_worktree_path=repo,
                                  scope={"allowed_operation_shapes": ["APPLY_CANDIDATE_PATCH"], "allowed_target_paths": chemins, "max_actions": a.max_actions, "max_retries_per_action": 0},
                                  human_mandate_reference=a.mandat_ref, mission_store_dir=d / "store", created_by="LAB_FIXTURE")
    if cr["status"] != M.STATUS_MISSION_CREATED:
        out(f"Refus : {cr.get('status')} / {cr.get('reason')}")
        return 2
    b = M.bind_work_unit(mission_id=cr["mission_id"], work_unit=wu["work_unit"], mission_store_dir=d / "store")
    meta = {"nom": a.nom, "mission_id": cr["mission_id"], "work_unit": dataclasses.asdict(wu["work_unit"]),
            "declaration_candidate": {"objectif": a.objectif, "perimetre_chemins": chemins, "max_actions": a.max_actions, "mandat_ref": a.mandat_ref,
                                      "responsable": a.responsable, "executant_candidat": a.executant, "ressources": [x for x in (a.ressources or "").split(",") if x],
                                      "statut": "CANDIDAT_NON_AUTORISANT"}}
    (d / "mission.json").write_text(_json(meta), encoding="utf-8")
    out(f"Mission bornée créée : {cr['mission_id']} · état {b.get('current_state') or cr['current_state']} · périmètre {', '.join(chemins)} · {a.max_actions} action(s) max")
    out(f"Responsable : {a.responsable or '—'} · exécutant candidat : {a.executant or '—'} (déclarations ; aucune autorité accordée). Contrat préparé : {d / 'mission.json'}")
    out("Suivre : `fonctions mission etat " + a.nom + "`.")
    return 0


def cmd_mission_etat(a) -> int:
    meta = _charge_meta(a)
    if not meta:
        return 2
    M = _mod()
    d = _mdir(Path(a.base), a.nom)
    pr = M.project_mission(mission_id=meta["mission_id"], mission_store_dir=d / "store", hold_store_dir=d / "holds")
    out(f"Mission {a.nom} ({meta['mission_id']}) : état {pr.get('current_state')} · révision {pr.get('revision')} · statut de projection {pr.get('status')}")
    if pr.get("active_hold_id"):
        out(f"HOLD actif : {pr['active_hold_id']} (décision humaine requise)")
    ref = d / "reprise.json"
    out("Checkpoint de reprise persisté : " + ("oui (" + str(ref) + ")" if ref.is_file() else "non"))
    out(f"Déclaration candidate : {_json(meta['declaration_candidate'])[:400]}")
    return 0 if pr.get("status") == M.STATUS_PROJECTION_OK else 2


def cmd_mission_suspendre(a) -> int:
    meta = _charge_meta(a)
    if not meta:
        return 2
    M = _mod()
    d = _mdir(Path(a.base), a.nom)
    r = M.open_mission_hold(mission_id=meta["mission_id"], hold_type=a.type, reason=a.raison, question_for_human=a.question,
                            evidence_refs=a.preuve or [], bounded_options=a.option or ["MAINTAIN_HOLD", "REQUEST_MORE_EVIDENCE"],
                            mission_store_dir=d / "store", hold_store_dir=d / "holds")
    out(f"{r.get('status')} · {r.get('reason') or ''}")
    if r.get("hold_id"):
        meta["hold"] = {"hold_id": r["hold_id"], "hold_record_hash": r.get("hold_record_hash") or r.get("mission_hold_record_hash")}
        (d / "mission.json").write_text(_json(meta), encoding="utf-8")
        out(f"HOLD ouvert : {r['hold_id']} · options bornées : {', '.join(a.option or ['MAINTAIN_HOLD', 'REQUEST_MORE_EVIDENCE'])}")
    return 0 if r.get("status") == M.STATUS_HOLD_OPENED else 2


def cmd_mission_decision(a) -> int:
    """Enregistre la décision HUMAINE d'un HOLD de mission. La CLI n'invente rien : l'option et la référence sont les vôtres."""
    meta = _charge_meta(a)
    if not meta or "hold" not in meta:
        out("Aucun HOLD enregistré pour cette mission." if meta else "")
        return 2
    M = _mod()
    d = _mdir(Path(a.base), a.nom)
    r = M.record_human_mission_decision(mission_id=meta["mission_id"], hold_id=meta["hold"]["hold_id"], hold_record_hash=meta["hold"]["hold_record_hash"],
                                        chosen_option=a.option, human_decision_ref=a.ref_humaine, mission_store_dir=d / "store",
                                        hold_store_dir=d / "holds", decision_store_dir=d / "decisions")
    out(f"{r.get('status')} · {r.get('reason') or ''}")
    if r.get("decision_id") or r.get("human_mission_decision_id"):
        meta["decision_id"] = r.get("decision_id") or r.get("human_mission_decision_id")
        (d / "mission.json").write_text(_json(meta), encoding="utf-8")
    return 0 if "RECORDED" in str(r.get("status")) or meta.get("decision_id") else 2


def cmd_mission_reprendre(a) -> int:
    """Reprise : exige un HOLD, la décision humaine liée, le dépôt propre ; sinon refus constitutionnel. Persiste le checkpoint de reprise."""
    meta = _charge_meta(a)
    if not meta:
        return 2
    M = _mod()
    d = _mdir(Path(a.base), a.nom)
    if "hold" not in meta or "decision_id" not in meta:
        out("Refus : reprise impossible sans HOLD ouvert ET décision humaine enregistrée (aucune reprise sans preuve).")
        return 2
    r = M.resolve_mission_hold(mission_id=meta["mission_id"], hold_id=meta["hold"]["hold_id"], human_mission_decision_id=meta["decision_id"],
                               work_unit=_wu(meta), mission_store_dir=d / "store", hold_store_dir=d / "holds", decision_store_dir=d / "decisions")
    out(f"{r.get('status')} · {r.get('reason') or ''}")
    if r.get("status") != M.STATUS_HOLD_RESOLVED:
        return 2
    (d / "reprise.json").write_text(_json(r["resume_reference"]), encoding="utf-8")
    out(f"Reprise effective : état {r['current_state']} · révision {r['revision']} · checkpoint persisté dans {d / 'reprise.json'}")
    out("Aucun ticket, aucun EAH créé par la reprise ; l'exécution réelle reste soumise au noyau (HOLD).")
    return 0


def cmd_mission_verifier_reprise(a) -> int:
    """Après redémarrage : revalide le checkpoint de reprise persisté contre l'état courant (dérive, dépôt, décision)."""
    meta = _charge_meta(a)
    if not meta:
        return 2
    M = _mod()
    d = _mdir(Path(a.base), a.nom)
    f = d / "reprise.json"
    if not f.is_file():
        out("Refus : aucun checkpoint de reprise persisté.")
        return 2
    r = M.check_resume_preconditions(resume_reference=json.loads(f.read_text(encoding="utf-8")), mission_id=meta["mission_id"], work_unit=_wu(meta),
                                     mission_store_dir=d / "store", hold_store_dir=d / "holds", decision_store_dir=d / "decisions")
    out(_json(r))
    return 0 if r.get("resumable") else 2

# ───────────────────────── C22 : structure des offres commerciales (aucune offre, aucun prix inventés) ─────────────────────────
SCOPE = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_COMMERCIAL_SCOPE_V1.json"
OFFER_SEGMENTS = ("B2B", "B2C", "B2G")
OFFER_FOUNDER_FIELDS = ("prix", "devise", "conditions_contractuelles", "perimetre_juridique", "duree", "support")
FEATURES_P1 = list(range(1, 16))


def offer_template(segment: str) -> dict:
    return {"schema": "P1_COMMERCIAL_OFFER_DECLARATION_V1", "segment": segment, "offre_ref": None, "intitule": None,
            "fonctionnalites_incluses": [], "niveaux_inclus": [], "domaines_inclus": [], "mesures_de_valeur_retenues": [], "statut": "NON_DEFINIE",
            **{k: None for k in OFFER_FOUNDER_FIELDS},
            "decision_fondateur_ref": None, "validee": False,
            "avertissement": "Structure vide. Prix, conditions, périmètre juridique, durée et support relèvent d'une décision du Fondateur ; la CLI n'en invente aucun et ne valide aucune offre."}


def verify_offer(o: dict) -> list[str]:
    err = []
    if o.get("schema") != "P1_COMMERCIAL_OFFER_DECLARATION_V1":
        err.append("SCHEMA_INVALIDE")
    if o.get("segment") not in OFFER_SEGMENTS:
        err.append("SEGMENT_INVALIDE")
    hors = sorted(set(o) - set(offer_template("")))
    if hors:                                                                 # un prix écrit sous un autre nom ne doit pas passer inaperçu
        err.append(f"CHAMPS_HORS_SCHEMA:{hors}")
    bad = [f for f in o.get("fonctionnalites_incluses", []) if f not in FEATURES_P1]
    if bad:
        err.append(f"FONCTIONNALITES_INCONNUES:{bad}")
    scope = json.loads(SCOPE.read_text(encoding="utf-8"))
    if any(n not in (1, 2, 3) for n in o.get("niveaux_inclus", [])):
        err.append("NIVEAU_INCONNU (1, 2 ou 3)")
    inconnus = [x for x in o.get("domaines_inclus", []) if x not in {d["domaine"] for d in scope["domaines"]}]
    if inconnus:
        err.append(f"DOMAINES_HORS_CATALOGUE:{inconnus}")
    badm = [x for x in o.get("mesures_de_valeur_retenues", []) if x not in {m["dimension"] for m in scope["mesures_de_valeur"]}]
    if badm:
        err.append(f"MESURES_HORS_CATALOGUE:{badm}")
    founder_filled = [k for k in OFFER_FOUNDER_FIELDS if o.get(k) is not None]
    if (founder_filled or o.get("validee")) and not o.get("decision_fondateur_ref"):
        err.append("CHAMPS_DU_FONDATEUR_RENSEIGNES_SANS_DECISION_FONDATEUR_REF")
    if o.get("validee") is True and any(o.get(k) is None for k in OFFER_FOUNDER_FIELDS):
        err.append("OFFRE_DECLAREE_VALIDEE_AVEC_CHAMPS_MANQUANTS")
    if o.get("validee") is True:
        err.append("VALIDATION_COMMERCIALE_NON_PORTEE_PAR_LA_CLI")
    return err


def cmd_offre_modele(a) -> int:
    if Path(a.sortie).exists():
        out(f"Refus : {a.sortie} existe déjà.")
        return 2
    _ecrire(offer_template(a.segment), a.sortie)
    out(f"Structure d'offre {a.segment} vide écrite dans {a.sortie}. Prix, conditions et validation : décision du Fondateur (rien n'est inventé).")
    return 0


def cmd_offre_perimetre(a) -> int:
    sc = json.loads(SCOPE.read_text(encoding="utf-8"))
    out("Périmètre commercial P1 (livre blanc, annexe E.2) — AUCUNE offre, AUCUN prix :")
    for n, v in sc["niveaux"].items():
        out(f"  Niveau {n} · {v['nom']} · fonctionnalités P1 {v['fonctionnalites_p1']}" + (f" · {v['capacite']}" if v.get("capacite") else ""))
    out(f"\n  {len(sc['domaines'])} domaines : " + ", ".join(d["domaine"] for d in sc["domaines"]))
    if a.domaine:
        for d in sc["domaines"]:
            if d["domaine"].lower() == a.domaine.lower():
                out(f"  {d['domaine']} → N1 {d['niveau_1_gouverner']} · N2 {d['niveau_2_optimiser']} · N3 {d['niveau_3_construire']}")
    out("\nMesures de valeur proposées : " + ", ".join(m["dimension"] for m in sc["mesures_de_valeur"]))
    for w in sc["avertissements"]:
        out("  ! " + w)
    return 0


def cmd_offre_verifier(a) -> int:
    o = _charge(a.fichier)
    err = verify_offer(o)
    if err:
        out("Offre REFUSÉE : " + ", ".join(err))
        return 2
    manquants = [k for k in OFFER_FOUNDER_FIELDS if o.get(k) is None]
    out(f"Structure conforme · statut {o.get('statut')} · à définir par le Fondateur : {', '.join(manquants) or 'rien'}")
    out("Aucune offre validée, aucun prix : la conformité de structure n'est pas une validation commerciale.")
    return 0

def _objectif_texte(path: str, ref: str, texte: str | None = None) -> str | None:
    """Texte libre de l'objectif : sidecar descriptif (le natif ne porte que des références)."""
    f = _vdir(path) / "objectifs.json"
    data = json.loads(f.read_text(encoding="utf-8")) if f.is_file() else {}
    if texte is not None:
        _vdir(path).mkdir(parents=True, exist_ok=True)
        data[ref] = texte
        f.write_text(_json(data), encoding="utf-8")
    return data.get(ref)


def cmd_org_historique(a) -> int:
    jr = _journal(a.entree)
    if not jr:
        out("Aucun historique : ce fichier n'a pas encore été versionné par la CLI.")
        return 2
    problemes = []
    for i, e in enumerate(jr):
        if e["parent_entry_sha256"] != (jr[i - 1]["entry_sha256"] if i else None):
            problemes.append(f"v{e['version']:03d} : chaînage rompu")
        if e["entry_sha256"] != _sha(json.dumps({k: v for k, v in e.items() if k != "entry_sha256"}, sort_keys=True, ensure_ascii=False).encode("utf-8")):
            problemes.append(f"v{e['version']:03d} : entrée falsifiée")
        snap = _vdir(a.entree) / f"v{e['version']:03d}.json"
        if not snap.is_file() or _sha(snap.read_bytes()) != e["sha256"]:
            problemes.append(f"v{e['version']:03d} : instantané absent ou altéré")
    ok = not problemes
    out(f"{len(jr)} version(s) · chaîne de hachage {'INTACTE' if ok else 'ROMPUE'}" + ("" if ok else " : " + "; ".join(problemes)))
    for e in jr:
        out(f"  v{e['version']:03d}  {e['at'][:19]}  {e['action']:<20} {json.dumps(e['detail'], ensure_ascii=False)[:100]}")
    return 0 if ok else 2


def cmd_org_restaurer(a) -> int:
    snap = _vdir(a.entree) / f"v{a.version:03d}.json"
    if not snap.is_file():
        out(f"Refus : version {a.version} inconnue.")
        return 2
    d = json.loads(snap.read_text(encoding="utf-8"))
    v = _ecrire_versionne(d, a.entree, "restaurer", {"depuis_version": a.version})
    out(f"Contenu de la version {a.version} rétabli comme NOUVELLE version {v['version']} (aucune version supprimée).")
    return 0


def _profil_missions(fichier: str | Path, at: str) -> dict:
    import obsidia_product_admin_journey_v1 as J
    pr = J.build_profiles(json.loads(Path(fichier).read_text(encoding="utf-8")), at)
    return next(v for v in pr.values() if isinstance(v, dict) and "missions" in v)


def cmd_org_comparer(a) -> int:
    import obsidia_product_mission_delegation_review_v1 as M
    vd = _vdir(a.entree)
    f1, f2 = vd / f"v{a.v1:03d}.json", vd / f"v{a.v2:03d}.json"
    if not (f1.is_file() and f2.is_file()):
        out("Refus : version inconnue.")
        return 2
    r = M.compare_mission_review_dossiers(_profil_missions(f1, a.at), _profil_missions(f2, a.at))
    out(f"Comparaison native des missions v{a.v1} → v{a.v2} : ajoutées {r['added_missions']} · retirées {r['removed_missions']} · modifiées {r['modified_missions']}")
    d1, d2 = json.loads(f1.read_text(encoding="utf-8")), json.loads(f2.read_text(encoding="utf-8"))

    def idx(d, ext, liste, cle):
        return {x[cle]: x for x in d[ext][liste]}
    for ext, liste, cle, nom in (("actor_assignment_extension", "actors", "actor_ref", "acteurs"), ("actor_assignment_extension", "assignments", "assignment_ref", "affectations"),
                                 ("actor_assignment_extension", "resources", "resource_ref", "ressources"), ("actor_assignment_extension", "responsibilities", "responsibility_ref", "responsabilités"),
                                 ("mission_extension", "delegation_candidates", "delegation_ref", "délégations")):
        i1, i2 = idx(d1, ext, liste, cle), idx(d2, ext, liste, cle)
        modif = sorted(k for k in i1.keys() & i2.keys() if i1[k] != i2[k])
        out(f"  {nom} : ajoutés {sorted(i2.keys() - i1.keys())} · retirés {sorted(i1.keys() - i2.keys())} · modifiés {modif}")
        for k in modif:
            champs = sorted(c for c in set(i1[k]) | set(i2[k]) if i1[k].get(c) != i2[k].get(c))
            out(f"      {k} : " + ", ".join(f"{c} {i1[k].get(c)!r} → {i2[k].get(c)!r}" for c in champs)[:300])
    out(f"Autorisation inférée : {r['authorization_inferred']} (jamais)")
    return 0


def cmd_mission_modifier(a) -> int:
    """Modifie une mission DÉCLARÉE : nouvelle version horodatée, ancienne conservée, comparaison native possible."""
    d = _charge(a.entree)
    ext, org = d["mission_extension"], d["actor_assignment_extension"]
    cible = next((m for m in ext["missions"] if m["mission_ref"] == a.ref), None)
    if cible is None:
        out(f"Refus : mission {a.ref} inconnue.")
        return 2
    connus = {x["actor_ref"] for x in org["actors"]}
    ressources = {x["resource_ref"] for x in org["resources"]}
    changes = {}
    if a.responsable:
        if a.responsable not in connus:
            out(f"Refus : acteur non déclaré : {a.responsable}.")
            return 2
        cible["lead_actor_ref"] = cible["requester_ref"] = cible["requester_role_ref"] = a.responsable
        if a.responsable not in cible["candidate_actor_refs"]:
            cible["candidate_actor_refs"].append(a.responsable)
        changes["responsable"] = a.responsable
    if a.verificateur:
        if a.verificateur not in connus:
            out(f"Refus : acteur non déclaré : {a.verificateur}.")
            return 2
        cible["verifier_role_ref"] = a.verificateur
        changes["verificateur"] = a.verificateur
    for x in a.ajouter_candidat or []:
        if x not in connus:
            out(f"Refus : acteur non déclaré : {x}.")
            return 2
        if x not in cible["candidate_actor_refs"]:
            cible["candidate_actor_refs"].append(x)
        changes.setdefault("candidats_ajoutes", []).append(x)
    for x in a.retirer_candidat or []:
        if x == cible["lead_actor_ref"]:
            out("Refus : le responsable ne peut pas être retiré des candidats (changez d'abord le responsable).")
            return 2
        if x in cible["candidate_actor_refs"]:
            cible["candidate_actor_refs"].remove(x)
        changes.setdefault("candidats_retires", []).append(x)
    for x in a.ajouter_ressource or []:
        if x not in cible["resource_refs"]:
            cible["resource_refs"].append(x)
        changes.setdefault("ressources_ajoutees", []).append(x)
        if x not in ressources:
            out(f"Attention : ressource {x} non déclarée dans l'organisation (le dossier de mission le signalera).")
    for x in a.retirer_ressource or []:
        if x in cible["resource_refs"]:
            cible["resource_refs"].remove(x)
        changes.setdefault("ressources_retirees", []).append(x)
    if a.echeance:
        cible["deadline_utc"] = a.echeance
        changes["echeance"] = a.echeance
    if a.objectif:
        changes["objectif"] = a.objectif
    if not changes:
        out("Rien à modifier : précisez au moins une option.")
        return 2
    _rehash(d, "mission_extension")
    v = _ecrire_versionne(d, a.sortie or a.entree, "modifier_mission", {"mission": a.ref, **changes})
    if a.objectif:
        _objectif_texte(a.sortie or a.entree, a.ref, a.objectif)
    out(f"[version {v['version']}] Mission {a.ref} modifiée : {json.dumps(changes, ensure_ascii=False)}")
    out("Version précédente conservée ; comparer : `fonctions organisation comparer --entree … --v1 N --v2 M`. Aucune autorité accordée.")
    return 0

# ───────────────────────── Qualification fondatrice K1 (le Fondateur seul la déclenche ; la clé n'est jamais lue ici) ─────────────────────────
K1_TEST = "tests/integration/test_p1_admin_cli_v1.py::test_current_pre_status_revalidates_the_persisted_hold_and_build_approval"


FOUNDER_QUALIF = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_FOUNDER_QUALIFICATIONS_V1.json"


def cmd_fond_etat(a) -> int:
    """État des préconditions sur CETTE machine : existence de fichiers seulement. La clé K1 n'est ni lue, ni déchiffrée, ni affichée."""
    if FOUNDER_QUALIF.is_file():
        k = json.loads(FOUNDER_QUALIF.read_text(encoding="utf-8"))["qualifications"][0]
        out(f"Qualification K1 du Fondateur : {k['resultat']} — exécution personnelle du Fondateur (déclaration conservée telle que rapportée : {k['pass']} PASS, {k['duree_secondes']} s, clé DPAPI locale non lue par la CLI).")
        out("  Elle établit l'authenticité cryptographique LOCALE de l'enregistrement PRE ; elle n'est NI une attestation externe de l'identité civile, NI une ratification constitutionnelle.\n")
    import obsidia_p1_trust_location_v1 as TL
    v = TL.verifier()
    out(f"  Emplacement de confiance : {v['racine']} ({v['origine']})" + (" — REFUSÉ : " + ", ".join(v["ecarts"]) if v["ecarts"] else ""))
    noms = {"cle_k1_protegee": "Clé K1 protégée (DPAPI) présente", "enregistrement_pre": "Enregistrement PRE présent", "demande_d_approbation": "Demande d'approbation de build présente", "approbation_de_build": "Approbation de build présente", "enveloppe_d_execution": "Enveloppe d'exécution présente", "correctif_candidat": "Correctif candidat présent", "proposition_de_lot": "Proposition de lot présente"}
    rows = [(noms[k], ok) for k, ok in v["presents"].items()]
    for lab, ok in rows:
        out(f"  {'✔' if ok else '✘'} {lab}")
    pret = v["rejouable"]
    out("\nPrêt pour la qualification K1 : " + ("oui" if pret else "non — ces éléments sont personnels au Fondateur ; procédure : P1_OPERATIONAL_01/04_PROCEDURE_RESTAURATION_FONDATEUR.md. Le reçu historique du Fondateur reste valide ; seul le rejeu actuel est indisponible."))
    out("Rejeu : `python obsidia_p1_cli_v1.py fonctions fondateur k1-rejouer --confirmer` (à lancer par vous ; la clé n'est jamais copiée ni affichée).")
    return 0 if pret else 2


def cmd_fond_rejouer(a) -> int:
    if not a.confirmer:
        out("Refus : cette commande utilise VOTRE clé K1 locale. Elle n'est lancée que par le Fondateur, avec --confirmer.")
        return 2
    import obsidia_p1_trust_location_v1 as TL
    if TL.verifier()["ecarts"]:
        out("Refus : emplacement de confiance invalide : " + ", ".join(TL.verifier()["ecarts"]))
        return 2
    env = TL.environnement()
    p = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "--tb=line", K1_TEST], cwd=str(RUNTIME), env=env,
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=900)
    sortie = (p.stdout or "") + (p.stderr or "")
    lignes = [l for l in sortie.splitlines() if l.strip() and "KERNEL_TRACE" not in l][-6:]
    out("\n".join(lignes))
    ok = p.returncode == 0
    out("\nQualification K1 du Fondateur : " + ("RÉUSSIE — l'enregistrement PRE persisté est revalidé avec votre clé." if ok else
        "NON RÉUSSIE — conservez la sortie ci-dessus : elle distingue enregistrement absent, clé absente et authenticité invalide."))
    out("Aucune clé n'a été copiée ni affichée par la CLI.")
    return 0 if ok else 2

# ───────────────────────── C26 : vérificateur de témoin monotone EXTERNE (contrat ; indépendance non démontrée ici) ─────────────────────────
WITNESS_SCHEMA = "P1_C26_MONOTONIC_WITNESS_V1"
WITNESS_FIELDS = ("schema", "witness_id", "counter", "state_head_sha256", "issued_at_utc")


def _canon(v) -> bytes:
    return json.dumps(v, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def verify_witness(temoin: dict, *, public_key_b64: str, state_head_sha256: str, high_water_mark: int) -> tuple[bool, str]:
    """Contrat C26 : signature Ed25519 de la clé reconnue par le Fondateur ; tête d'état liée ; compteur STRICTEMENT croissant."""
    import base64
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PublicKey
    if not isinstance(temoin, dict) or temoin.get("schema") != WITNESS_SCHEMA or not all(k in temoin for k in (*WITNESS_FIELDS, "signature_b64")):
        return False, "WITNESS_SHAPE_INVALID"
    if type(temoin["counter"]) is not int or temoin["counter"] < 0:
        return False, "WITNESS_COUNTER_INVALID"
    try:
        pub = Ed25519PublicKey.from_public_bytes(base64.b64decode(public_key_b64))
        pub.verify(base64.b64decode(temoin["signature_b64"]), _canon({k: temoin[k] for k in WITNESS_FIELDS}))
    except (InvalidSignature, ValueError, TypeError):
        return False, "WITNESS_SIGNATURE_INVALID"
    if temoin["state_head_sha256"] != state_head_sha256:
        return False, "STATE_HEAD_MISMATCH_POSSIBLE_ROLLBACK_OR_FORK"
    if temoin["counter"] <= high_water_mark:
        return False, f"COUNTER_NOT_INCREASING_ROLLBACK_SUSPECTED(counter={temoin['counter']} <= high_water_mark={high_water_mark})"
    return True, "WITNESS_ACCEPTED_COUNTER_INCREASED"


def _tete_etat(a) -> str:
    """Tête d'état = empreinte de la dernière entrée du journal de versions, ou du fichier lui-même."""
    jr = _journal(a.etat)
    return jr[-1]["entry_sha256"] if jr else _sha(Path(a.etat).read_bytes())


def cmd_anc_contrat(a) -> int:
    out("Contrat C26 (anti-rollback indépendant) — préconditions à fournir par le Fondateur :")
    out("  1. Un témoin EXTERNE à ce poste (matériel qualifié ou service tiers) tient un compteur strictement croissant.")
    out("  2. Il signe en Ed25519 : " + ", ".join(WITNESS_FIELDS) + " (clé publique reconnue par le Fondateur).")
    out("  3. P1 vérifie la signature, la tête d'état liée et la croissance du compteur AVANT d'admettre un état (`ancrage enregistrer`).")
    out("  4. Une preuve produite et conservée seulement sur ce poste ne démontre PAS l'indépendance : cette commande ne la revendique jamais.")
    out("Décision requise : modèle d'assurance (matériel / service), clé publique du témoin, fréquence d'ancrage.")
    return 0


def cmd_anc_enregistrer(a) -> int:
    hw = Path(a.base) / "ancrage" / "hwm.json"
    etat = json.loads(hw.read_text(encoding="utf-8")) if hw.is_file() else {"high_water_mark": -1, "journal": []}
    ok, why = verify_witness(_charge(a.temoin), public_key_b64=a.cle_publique_b64, state_head_sha256=_tete_etat(a), high_water_mark=etat["high_water_mark"])
    out(f"{'ACCEPTÉ' if ok else 'REFUSÉ'} : {why}")
    if ok:
        t = _charge(a.temoin)
        etat["high_water_mark"] = t["counter"]
        etat["journal"].append({"counter": t["counter"], "state_head_sha256": t["state_head_sha256"], "witness_id": t["witness_id"]})
        hw.parent.mkdir(parents=True, exist_ok=True)
        hw.write_text(_json(etat), encoding="utf-8")
    out("Indépendance du témoin : NON DÉMONTRÉE par cette commande (elle vérifie un contrat ; l'exploitation hors poste reste à fournir). C26 n'est pas qualifiée.")
    return 0 if ok else 2


def cmd_anc_etat(a) -> int:
    hw = Path(a.base) / "ancrage" / "hwm.json"
    etat = json.loads(hw.read_text(encoding="utf-8")) if hw.is_file() else None
    out("Aucun témoin enregistré." if not etat else f"Plus haut compteur accepté : {etat['high_water_mark']} · {len(etat['journal'])} ancrage(s)")
    return 0

# ───────────────────────── F1 intake / F2-F3 traductions : persistance et reprise (relecture revérifiée) ─────────────────────────
def _sceller(valeur: dict) -> dict:
    corps = _json(valeur)
    return {"schema": "P1_PERSISTED_CANDIDATE_V1", "candidate_sha256": _sha(corps.encode("utf-8")), "candidate": valeur}


def _relire_scelle(fichier: str) -> tuple[bool, dict | None, str]:
    try:
        d = json.loads(Path(fichier).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False, None, "FICHIER_ILLISIBLE"
    if d.get("schema") != "P1_PERSISTED_CANDIDATE_V1" or _sha(_json(d.get("candidate")).encode("utf-8")) != d.get("candidate_sha256"):
        return False, d, "EMPREINTE_NON_CONFORME_CANDIDAT_ALTERE"
    c = d["candidate"]
    for k in ("execution_authorized", "action_ticket_issued"):
        if c.get(k) is True:
            return False, d, f"AUTORITE_REVENDIQUEE:{k}"
    return True, d, "CANDIDAT_CONFORME_NON_AUTORISANT"


def cmd_intake(a) -> int:
    from obsidia_domain_translator_v0 import canonicalize_product_request
    req = _charge(a.fichier)
    r = canonicalize_product_request(req)
    out(f"Statut : {r.get('status')} · raison : {r.get('reason')}")
    out(f"Exécution autorisée : {r.get('execution_authorized')} · ticket : {r.get('action_ticket_issued')} (jamais pour un intake)")
    if a.sortie:
        p = Path(a.sortie)
        if p.exists():
            out("Refus : la sortie existe déjà.")
            return 2
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(_json(_sceller(r)), encoding="utf-8")
        out(f"Candidat persisté et scellé : {p}")
    return 0 if r.get("status") not in ("HOLD", "REJECTED") else 2


def cmd_relire(a) -> int:
    ok, d, why = _relire_scelle(a.fichier)
    out(f"{'CONFORME' if ok else 'REFUSÉ'} : {why}" + (f" · statut du candidat : {d['candidate'].get('status')}" if d else ""))
    return 0 if ok else 2


def cmd_wf_affecter(a) -> int:
    """Affecte un acteur (candidat) à une étape d'un workflow candidat ; l'acteur doit être déclaré dans l'organisation fournie."""
    org = _charge(a.organisation)
    if a.acteur not in {x["actor_ref"] for x in org["actor_assignment_extension"]["actors"]}:
        out(f"Refus : acteur {a.acteur} non déclaré dans l'organisation.")
        return 2
    reg = _registry(Path(a.base))
    wf = reg.get_workflow(a.id)
    if not wf:
        out("Workflow introuvable.")
        return 2
    node = next((n for n in wf["planned_nodes"] if n.get("id") == a.etape), None)
    if node is None:
        out(f"Refus : étape {a.etape} inconnue.")
        return 2
    node["actor_ref"] = a.acteur
    node["assignment_state"] = "CANDIDATE_DECLARED_NO_AUTHORITY"
    new = reg.save_workflow(wf, actor_id=a.acteur_operateur)
    out(f"Étape « {a.etape} » : acteur candidat {a.acteur} déclaré · nouvelle empreinte {new['fingerprint_sha256'][:16]}… · aucune autorité accordée.")
    return 0

# ───────────────────────── F9 : projets de construction / réparation (BUILD09 + Obsidure natif) ─────────────────────────
def _EP():
    import obsidia_p1_engineering_projects_v1 as EP
    return EP


def cmd_proj_creer(a) -> int:
    r = _EP().create(Path(a.base), a.nom, objectif=a.objectif, operation=a.operation, sources=[x for x in a.sources.split(",") if x],
                     protegees=[x for x in (a.protegees or "").split(",") if x], langage=a.langage, features=[x for x in (a.fonctions or "").split(",") if x],
                     preserver=[x for x in (a.preserver or "").split(",") if x])
    if r["status"] != "CREATED":
        out(f"Refus : {r['reason']}")
        return 2
    out(f"Projet « {a.nom} » créé · contrat v1 · empreinte {r['contract_sha256'][:16]}… · opération {a.operation} · aucun effet réel, aucune autorité.")
    out("Suite : `projet verifier` (mandat et capacités), `projet affecter`, `projet preparer`, `projet resultats`.")
    return 0


def cmd_proj_voir(a) -> int:
    EP = _EP()
    c = EP.load(Path(a.base), a.nom, a.version)
    if c is None:
        out("Projet ou version inconnu(e).")
        return 2
    out(f"Projet {a.nom} · version {c['revision']} · empreinte {c['contract_sha256'][:16]}… · parent {str(c.get('parent_contract_sha256'))[:16]}")
    for k in ("objective", "operation_type", "authorized_sources", "protected_sources", "expected_features", "preserve_features", "target_language", "proposed_allowed_effects"):
        out(f"  {k:<26}: {c[k]}")
    for v in EP.versions(Path(a.base), a.nom):
        out(f"  · v{v['revision']:02d} {v['at'][:19]} {v['action']:<9} {json.dumps(v['detail'], ensure_ascii=False)[:90]}")
    return 0


def cmd_proj_modifier(a) -> int:
    EP = _EP()
    cur = EP.load(Path(a.base), a.nom)
    if cur is None:
        out("Projet inconnu.")
        return 2
    ch = {}
    if a.objectif:
        ch["objective"] = a.objectif
    if a.operation:
        ch["operation_type"] = a.operation
    if a.ajouter_source or a.retirer_source:
        srcs = [x for x in cur["authorized_sources"] if x not in (a.retirer_source or [])] + [x for x in (a.ajouter_source or []) if x not in cur["authorized_sources"]]
        ch["authorized_sources"] = srcs
    if a.ajouter_effet:
        ch["proposed_allowed_effects"] = cur["proposed_allowed_effects"] + a.ajouter_effet
    if not ch:
        out("Rien à modifier : précisez une option.")
        return 2
    r = EP.revise(Path(a.base), a.nom, ch)
    if r["status"] != "REVISED":
        out(f"Refus : {r['reason']}")
        return 2
    out(f"Contrat révisé : v{r['revision']} (version précédente conservée, lignage par hash parent natif).")
    if r["affectations_a_revalider"]:
        out(f"Attention : {r['affectations_a_revalider']} affectation(s) liée(s) à une version antérieure : à revalider.")
    return 0


def cmd_proj_comparer(a) -> int:
    r = _EP().compare(Path(a.base), a.nom, a.v1, a.v2)
    if r["status"] != "COMPARED":
        out(f"Refus : {r['reason']}")
        return 2
    out(f"Comparaison v{a.v1} → v{a.v2} · lignage parent vérifié : {r['lignage_parent_verifie']} · autorisation inférée : {r['authorization_inferred']}")
    for k, v in r["champs_modifies"].items():
        out(f"  {k}: {json.dumps(v['avant'], ensure_ascii=False)[:80]}  →  {json.dumps(v['après'], ensure_ascii=False)[:80]}")
    return 0


def cmd_proj_affecter(a) -> int:
    r = _EP().assign(Path(a.base), a.nom, executant=a.executant, organisation=_charge(a.organisation))
    if r["status"] != "ASSIGNED_CANDIDATE":
        out(f"Refus : {r['reason']}")
        return 2
    out(f"Exécutant candidat {a.executant} déclaré pour la version {r['bound_to_revision']} du contrat. {r['note']}")
    return 0


def cmd_proj_verifier(a) -> int:
    mandat = _charge(a.mandat) if a.mandat else None
    r = _EP().verify(Path(a.base), a.nom, mandat)
    out(f"Statut : {r['status']}")
    for p in r.get("problemes", []):
        out("  ✘ " + p)
    for k, v in (r.get("preconditions_autorisation_natives") or {}).items():
        out(f"  · {k} : {v}")
    out(r.get("note", ""))
    return 0 if r["status"].startswith("MANDAT_ET_CAPACITES") else 2


def cmd_proj_preparer(a) -> int:
    src = Path(a.source_fichier).read_text(encoding="utf-8")
    tests = json.loads(Path(a.tests).read_text(encoding="utf-8")) if a.tests else None
    actuelle = Path(a.source_actuelle).read_text(encoding="utf-8") if a.source_actuelle else None
    r = _EP().prepare(Path(a.base), a.nom, cible=a.cible, source=src, tests=tests, operation=a.operation, fonction=a.fonction, actuelle=actuelle, confinement=("aucun" if a.sans_confinement else "wsl"))
    if r["status"] != "PREPARED_CANDIDATE_ONLY":
        out(f"Refus : {r['reason']} {r.get('detail', '')}")
        return 2
    out(f"Préparation {r['preparation']} (candidat seulement, rien n'est écrit dans le dépôt) : Obsidure {r['obsidure']} · patch {r['patch_check']} · bac à sable {r['bac_a_sable']} · qualification {r['qualification']}")
    if r["reasons"]:
        out("  motifs : " + ", ".join(r["reasons"]))
    if r["bac_a_sable"].startswith("REFUSED"):
        out("  Aucun candidat n'a été exécuté : confinement indisponible ou construction interdite hors confinement (voir `projet resultats`).")
    if r["bac_a_sable"] == "NO_CASES":
        out("  Aucun test fonctionnel fourni (--tests) : seule la syntaxe est qualifiée.")
    out(f"Candidat sha256 {r['candidate_sha256'][:16]}… · appliqué : {r['applied']} · exécution autorisée : {r['execution_authorized']}. L'application réelle exige KX108 et une décision humaine.")
    return 0 if r["qualification"] == "TECHNICAL_CANDIDATE_READY_FOR_REVIEW" else 2


def cmd_proj_resultats(a) -> int:
    r = _EP().results(Path(a.base), a.nom)
    out(f"Projet {a.nom} : {r['versions']} version(s) · historique : {'INTACT' if not r['historique_problemes'] else 'ANOMALIES ' + '; '.join(r['historique_problemes'])}")
    for x in r["affectations"]:
        out(f"  affectation {x['executant']} ({x['role']}) v{x['revision']} · valide pour la version courante : {x['valide_pour_version_courante']} · {x['statut']}")
    for x in r["preparations"]:
        out(f"  préparation {x['preparation']} : {x['qualification']} · candidat {x['candidate_sha256'][:16]}…")
    out(f"Preuves : {r['dossier']} (contrats versionnés, journaux chaînés, préparations scellées). Autorité : aucune.")
    return 0 if not r["historique_problemes"] else 2

def audit_criteres() -> tuple[dict, list[str]]:
    """Contrôle d'intégrité des 150 critères : statut valide, preuve écrite, parcours exécutable, 15 fonctionnalités × 10 critères."""
    data = json.loads(JOURNEYS.read_text(encoding="utf-8"))
    ordre = data["criteres_ordre"]
    anomalies, compte = [], {"démontré": 0, "non applicable": 0, "non démontré": 0}
    if sorted(p["n"] for p in data["parcours"]) != list(range(1, 16)):
        anomalies.append("les 15 fonctionnalités ne sont pas toutes présentes")
    for p in data["parcours"]:
        if list(p["criteres"]) != ordre:
            anomalies.append(f"F{p['n']} : jeu de critères incomplet ou désordonné")
        if not any(not st.get("script") for st in p["steps"]):
            anomalies.append(f"F{p['n']} : aucune commande exécutable dans le parcours")
        for k, v in p["criteres"].items():
            if v["statut"] not in compte:
                anomalies.append(f"F{p['n']}.{k} : statut invalide")
                continue
            compte[v["statut"]] += 1
            if not str(v.get("preuve", "")).strip():
                anomalies.append(f"F{p['n']}.{k} : {v['statut']} sans preuve ni justification")
    return compte, anomalies


def cmd_criteres(a) -> int:
    compte, anomalies = audit_criteres()
    out(f"150 critères attendus · démontrés {compte['démontré']} · non applicables {compte['non applicable']} · non démontrés {compte['non démontré']} · total {sum(compte.values())}")
    for x in anomalies:
        out("  ✘ " + x)
    out("Audit : " + ("CONFORME (chaque critère a un statut valide et une preuve ou justification écrite)" if not anomalies else "ANOMALIES à corriger"))
    out("Les « démontrés » sont rejoués par `fonctions parcours` ; les « non applicables » sont justifiés par le contrat de la fonctionnalité.")
    return 0 if not anomalies and sum(compte.values()) == 150 else 2

def freshness(temoin_courant: dict, *, public_key_b64: str, local_head: str, local_hwm: int) -> tuple[str, str]:
    """Détection de restauration : on compare l'état LOCAL à la déclaration FRAÎCHE du témoin (état propre du témoin, hors stockage local).
    Un compteur local seul ne détecte rien : une restauration complète du disque restaurerait aussi ce compteur."""
    ok, why = verify_witness(temoin_courant, public_key_b64=public_key_b64, state_head_sha256=temoin_courant.get("state_head_sha256", ""), high_water_mark=-1) \
        if isinstance(temoin_courant, dict) else (False, "WITNESS_SHAPE_INVALID")
    if not ok and why != "WITNESS_ACCEPTED_COUNTER_INCREASED":
        return "INDETERMINE", why
    c = temoin_courant["counter"]
    if c > local_hwm:
        return "ROLLBACK_SUSPECTE", f"le témoin a vu le compteur {c} alors que l'état local s'arrête à {local_hwm} : état local antérieur (restauration possible)"
    if c == local_hwm and temoin_courant["state_head_sha256"] != local_head:
        return "FORK_SUSPECT", "même compteur mais tête d'état différente : divergence (fork) ou falsification"
    if c == local_hwm:
        return "A_JOUR", "l'état local correspond à la dernière déclaration du témoin"
    return "TEMOIN_EN_RETARD", "le témoin est en retard sur l'état local : témoin à resynchroniser (pas une preuve de rollback local)"


def cmd_anc_fraicheur(a) -> int:
    hw = Path(a.base) / "ancrage" / "hwm.json"
    etat = json.loads(hw.read_text(encoding="utf-8")) if hw.is_file() else {"high_water_mark": -1, "journal": []}
    verdict, why = freshness(_charge(a.temoin_courant), public_key_b64=a.cle_publique_b64, local_head=_tete_etat(a), local_hwm=etat["high_water_mark"])
    out(f"Fraîcheur : {verdict} — {why}")
    out("La comparaison n'a de valeur que si la déclaration fraîche vient d'un témoin exploité HORS de ce poste et de ce stockage (indépendance non démontrée ici).")
    return 0 if verdict == "A_JOUR" else 2

# ───────────────────────── Les 124 SKIP historiques : matrice individuelle et cinq dimensions séparées ─────────────────────────
SKIP_MATRIX = REPO / "P1_CONSOLIDATION" / "00_DIRECTION" / "P1_SKIP_QUALIFICATION_MATRIX.json"


def cmd_skips(a) -> int:
    m = json.loads(SKIP_MATRIX.read_text(encoding="utf-8"))
    sc = m["officiels_S32_S34"]["scenarios"]
    if a.scenario or a.fichier:
        sel = [x for x in sc if (not a.fichier or x["fichier"] == a.fichier) and (not a.scenario or a.scenario in x["id"])]
        for x in sel:
            out(f"- {x['id'].split('::')[-1]}  ({x['fichier']})\n    nœud de laboratoire : {x['noeud_laboratoire']}\n    classification      : {x['classification'][:70]}…\n"
                f"    S32 13/12 : {x['resultat_runtime_S32_13_12']} · runtime consolidé 23/12 : {x['resultat_runtime_consolide_23_12']}")
        out(f"\n{len(sel)} scénario(s).")
        return 0 if sel else 2
    out(f"Les {len(sc)} SKIP historiques : correspondance individuelle (cinq dimensions SÉPARÉES)")
    for k, v in m["cinq_dimensions"].items():
        out(f"  {k.replace('_', ' ', 1)} : {v}")
    import collections
    cl = collections.Counter(x["classification"].split(":")[0] for x in sc)
    out("\nClassification :")
    for k, v in cl.most_common():
        out(f"  {v:>4}  {k}")
    ok = sum(1 for x in sc if x["resultat_runtime_consolide_23_12"] == "PASS")
    out(f"\nRésultats : {ok}/{len(sc)} scénarios PASS sur le runtime consolidé (les autres : voir `--scenario test_07`).")
    out("Les SKIP restent des SKIP dans la suite native : c'est une qualification de REMPLACEMENT en laboratoire, jamais une levée. Rejeu : `rejeu-consolide --suites s35`.")
    return 0

# ───────────────────────── Référence canonique des fonctions (pour le futur chantier interface) ─────────────────────────
FUNC_META = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_FUNCTION_METADATA_V1.json"
CONVENTIONS = {
    "codes_de_sortie": {"0": "succès (ou parcours conforme)", "2": "REFUS LÉGITIME ou précondition non remplie : un résultat attendu, pas une panne (HOLD, mandat absent, reprise sans preuve, etc.)", "1": "erreur d'usage ou d'exécution (argument invalide, fichier illisible, exception)", "3": "refus d'export natif (zone organisation : cible existante)"},
    "invariants": {"KX108_ONLY": True, "CLI_AUTHORITY": "NONE", "SIGMA_AUTHORITY": "CONSULTATIVE_ONLY", "NO_CLIENT_REAL_EFFECT": True, "FREEZE": "HOLD", "RELEASE": "HOLD", "VOIE_B": "HOLD"},
    "option_commune": "--base DOSSIER (avant la zone) : dossier de laboratoire (défaut ~/.obsidia_p1_lab ou $OBSIDIA_P1_LAB). Rien n'est écrit ailleurs que dans --base et les fichiers explicitement nommés.",
    "effets": {"LECTURE": "aucune écriture", "ÉCRIT dans --base (laboratoire)": "écriture limitée au dossier de laboratoire ou à un fichier explicitement nommé, jamais écrasé", "CANDIDAT (aucun effet réel)": "produit un candidat non autorisant ; rien n'est appliqué"},
    "vocabulaire_des_statuts": {"HOLD": "suspension : preuve ou autorité manquante ; pas une panne", "CANDIDAT": "proposition non autorisante", "CANDIDAT_DECLARE_NON_AUTORISANT": "déclaration (affectation, mission) sans pouvoir", "NON_SOVEREIGN": "aucune autorité propre ; KX108 seul décide", "MISSING_INFORMATION": "preuves absentes : jamais interprété comme un accord"},
    "drapeaux_d_autorite_presents_dans_les_sorties_JSON": ["decision_authority = KX108_ONLY", "execution_authorized = false", "action_ticket_issued = false", "authority = NON_SOVEREIGN", "applied = false"],
    "formats_des_fichiers_d_entree": {
        "mandat (capacites resoudre, construire, projet verifier)": {"mandate_id": "str", "allowed_formats": "[str]", "allowed_operations": "[str] (projet)", "domains": "[str] optionnel", "rights": "[READ|WRITE|BUILD_CANDIDATE] optionnel (défaut [READ])", "resources": "[str] optionnel", "expires_at": "ISO-8601 avec fuseau, optionnel"},
        "besoin (construire)": {"titre": "str", "domaine": "str", "formats": "[str]"},
        "organisation (--entree)": "enveloppe versionnée C1 + BUILD02-04 (copie de laboratoire par `organisation modele`)",
        "temoin (ancrage)": {"schema": "P1_C26_MONOTONIC_WITNESS_V1", "witness_id": "str", "counter": "int", "state_head_sha256": "str", "issued_at_utc": "str", "signature_b64": "Ed25519 sur le JSON canonique des 5 premiers champs"},
        "demande produit (intake)": "OBSIDIA_PRODUCT_REQUEST_V1 : schema, request_id, domain, intent, operation + champs optionnels (actor_ref, organization_ref, mandate_ref, …)",
        "offre (offres verifier)": "P1_COMMERCIAL_OFFER_DECLARATION_V1 (modèle fourni par `offres modele`)"},
}


def _param(act) -> dict:
    return {"nom": (act.option_strings[-1] if act.option_strings else act.dest), "positionnel": not act.option_strings, "obligatoire": bool(act.required or not act.option_strings),
            "repetable": act.__class__.__name__ == "_AppendAction", "drapeau": act.__class__.__name__ in ("_StoreTrueAction", "_StoreFalseAction"),
            "choix": list(act.choices) if act.choices else None, "defaut": (None if act.default in (None, argparse.SUPPRESS) else act.default), "aide": act.help or ""}


ZONES_META = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_ZONES_METADATA_V1.json"
_INTROSPECT = r'''
import argparse, importlib.util, json, sys
from pathlib import Path
path = Path(sys.argv[1]).resolve()
class _Cap(Exception):
    pass
cap = {}
def _grab(self, *a, **k):
    cap["p"] = self
    raise _Cap()
argparse.ArgumentParser.parse_args = _grab
argparse.ArgumentParser.parse_known_args = _grab
sys.path[:0] = [str(path.parent), str(path.parent.parent)]
spec = importlib.util.spec_from_file_location("zone_mod", str(path))
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
try:
    try:
        m.main([])
    except TypeError:
        sys.argv = [str(path)]
        m.main()
except (_Cap, SystemExit):
    pass
p = cap.get("p")
def prm(a):
    return {"nom": (a.option_strings[-1] if a.option_strings else a.dest), "positionnel": not a.option_strings, "obligatoire": bool(a.required or not a.option_strings),
            "repetable": a.__class__.__name__ == "_AppendAction", "drapeau": a.__class__.__name__ in ("_StoreTrueAction", "_StoreFalseAction"),
            "choix": list(a.choices) if a.choices else None, "defaut": (None if a.default in (None, argparse.SUPPRESS) else "<valeur par défaut>"), "aide": a.help or ""}
def walk(par, prefix):
    subs = [x for x in par._actions if isinstance(x, argparse._SubParsersAction)]
    own = [prm(x) for x in par._actions if not isinstance(x, (argparse._HelpAction, argparse._SubParsersAction))]
    if not subs:
        return [{"commande": prefix.strip(), "parametres": own}]
    res = []
    for name, sp in subs[0].choices.items():
        res += walk(sp, prefix + " " + name)
    return res
print("JSON:" + json.dumps({"commandes": (walk(p, "") if p else [])}, ensure_ascii=False))
'''
_ZONE_SCRIPTS = {"admin": "scripts/obsidia_p1_admin_cli_v1.py", "organisation": "obsidia_product_admin_cli_v1.py", "gouvernance": "obsidia_governance_cli_v1.py",
                 "approbation-pre": "scripts/obsidia_build_pre_approval_cli_v1.py", "produit": "apps/p1_governance_console/cli/obsidia_p1.py",
                 "qualification": "apps/p1_governance_console/cli/p1_capacites.py", "rejeu-consolide": "scripts/p1_s34_consolidated_replay_v1.py",
                 "rejeu-s34": "scripts/p1_s34_replay_v1.py"}


def _effet_d_apres_les_parametres(params: list) -> str:
    noms = " ".join(p["nom"] for p in params)
    if "--db" in noms or "--replay-db" in noms or "--registry-db" in noms:
        return "ÉCRITURE possible dans une base de LABORATOIRE fournie (paramètre --db / --replay-db) — à confirmer dans la source native"
    if "--output" in noms or "--sortie" in noms:
        return "ÉCRIT le fichier candidat demandé (--output) ; sans autre effet connu — à confirmer dans la source native"
    return "LECTURE (aucun paramètre de sortie ou de base)"


def _introspecter_zone(zone: str) -> list:
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("OBSIDIA_")}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1")
    p = subprocess.run([sys.executable, "-I", "-X", "utf8", "-c", _INTROSPECT, str(RUNTIME / _ZONE_SCRIPTS[zone])], capture_output=True, text=True, encoding="utf-8",
                       errors="replace", cwd=str(RUNTIME), env={**env, "PYTHONPATH": str(RUNTIME)})
    ligne = next((l for l in p.stdout.splitlines() if l.startswith("JSON:")), None)
    if ligne is None:
        raise RuntimeError(f"introspection impossible pour la zone {zone}: {p.stderr[-300:]}")
    cmds = json.loads(ligne[5:])["commandes"]
    for c in cmds:
        c["commande"] = c["commande"] or "(sans sous-commande)"
        c["effet_d_apres_les_parametres"] = _effet_d_apres_les_parametres(c["parametres"])
    return cmds


def _zones_natives() -> dict:
    meta = json.loads(ZONES_META.read_text(encoding="utf-8"))["zones"]
    res = {}
    for zone, m in meta.items():
        z = dict(m)
        z["commandes"] = _introspecter_zone(zone)
        res[zone] = z
    return res


def build_reference() -> dict:
    meta = json.loads(FUNC_META.read_text(encoding="utf-8"))["commandes"]
    ap = build_parser()
    cmds = {}
    top = next(x for x in ap._actions if isinstance(x, argparse._SubParsersAction))
    for zone, zp in top.choices.items():
        subs = [x for x in zp._actions if isinstance(x, argparse._SubParsersAction)]
        entries = ([(f"{zone} {c}", cp) for c, cp in subs[0].choices.items()] if subs else [(zone, zp)])
        for key, cp in entries:
            params = [_param(x) for x in cp._actions if not isinstance(x, (argparse._HelpAction, argparse._SubParsersAction))]
            cmds[key] = {"commande": "python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py fonctions [--base DOSSIER] " + key, "parametres": params, **meta.get(key, {"resume": "MÉTADONNÉES MANQUANTES"})}
    n_demo = len(json.loads((RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_DEMO_SCENARIO.json").read_text(encoding="utf-8"))["etapes"])
    autres = {"demo": f"[--pause] : démonstration ({n_demo} étapes) dans une copie jetable ; chaque étape est étiquetée EXÉCUTÉ ou CONSULTÉ ; `--pause` ne bloque jamais hors terminal."}
    return {"schema": "P1_FUNCTION_REFERENCE_V1", "date": "2026-12-24", "point_d_entree": "assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py", "conventions": CONVENTIONS, "zone_fonctions": cmds, "zones_natives": _zones_natives(), "autres_commandes": autres,
            "usage_pour_une_interface": "Une interface appelle ces commandes comme des fonctions non souveraines : elle transmet les paramètres, affiche les statuts et les refus (code 2) tels quels, n'invente aucune autorisation et ne contourne aucun HOLD. Elle ne décide rien (FRONTEND_AUTHORITY = NONE)."}


def render_markdown(ref: dict) -> str:
    L = ["# P1 — Référence canonique des fonctions (pour le futur chantier interface)", "", f"Généré le {ref['date']} par `fonctions reference` à partir de l'analyseur d'arguments réel et de `P1_FUNCTION_METADATA_V1.json`. **Ne pas modifier à la main** : modifier les métadonnées puis régénérer.", "",
         ref["usage_pour_une_interface"], "", "## Conventions", ""]
    c = ref["conventions"]
    L += ["**Codes de sortie**", ""] + [f"- `{k}` : {v}" for k, v in c["codes_de_sortie"].items()] + ["", f"**Option commune** : {c['option_commune']}", "", "**Effets**", ""]
    L += [f"- {k} : {v}" for k, v in c["effets"].items()] + ["", "**Vocabulaire des statuts**", ""] + [f"- `{k}` : {v}" for k, v in c["vocabulaire_des_statuts"].items()]
    L += ["", "**Drapeaux d'autorité des sorties JSON** : " + " · ".join(c["drapeaux_d_autorite_presents_dans_les_sorties_JSON"]), "", "**Formats des fichiers d'entrée**", ""]
    for k, v in c["formats_des_fichiers_d_entree"].items():
        L.append(f"- *{k}* : `{json.dumps(v, ensure_ascii=False)}`" if isinstance(v, dict) else f"- *{k}* : {v}")
    L += ["", "## Zone `fonctions` (" + str(len(ref["zone_fonctions"])) + " commandes)", ""]
    for key, v in ref["zone_fonctions"].items():
        L += [f"### `fonctions {key}`", "", v["resume"], "", f"- **Commande** : `{v['commande']}`"]
        ps = v["parametres"]
        L.append("- **Paramètres** : " + ("; ".join(f"`{p['nom']}`{' (obligatoire)' if p['obligatoire'] else ''}{' (répétable)' if p['repetable'] else ''}{' [' + '|'.join(map(str, p['choix'])) + ']' if p['choix'] else ''}" for p in ps) or "aucun"))
        L += [f"- **Fonctions natives réutilisées** : {', '.join(v['fonctions_natives'])}", f"- **Résultat** : {v['sortie']}", f"- **Préconditions** : {v['preconditions']}", f"- **Refus et erreurs** : {v['refus_et_erreurs']}",
              f"- **Preuves** : {v['preuves']}", f"- **Effet** : {v['effet']}", f"- **Limites** : {v['limites']}", ""]
    L += ["## Zones natives (introspection de leurs analyseurs réels)", "",
          "Appelables par la même porte unique : `python assembly/g1_g2_runtime_v1/obsidia_p1_cli_v1.py <zone> <commande> [options]`. Chaque zone garde son contrat natif ; la CLI unique ne les réécrit pas.", ""]
    for zone, z in ref["zones_natives"].items():
        L += [f"### Zone `{zone}`", "", z["role"], "", f"- **Source native** : {z['source']}", f"- **Entrées** : {z['entrees']}", f"- **Sorties** : {z['sorties']}",
              "- **Codes de sortie** : " + " ; ".join(f"`{k}` = {v}" for k, v in z["codes_de_sortie"].items()), f"- **Préconditions** : {z['preconditions']}",
              f"- **Refus et erreurs** : {z['erreurs']}", f"- **Preuves** : {z['preuves']}", f"- **Effet** : {z['effet']}", f"- **Limites d'autorité** : {z['limites_d_autorite']}", ""]
        if z.get("groupes"):
            L += ["**Groupes**", ""] + [f"- `{g}` : {t}" for g, t in z["groupes"].items()] + [""]
        L += [f"**Commandes de la zone `{zone}` ({len(z['commandes'])})**", ""]
        for c in z["commandes"]:
            ps = c["parametres"]
            L.append(f"- `{zone} {c['commande']}`" + (" — " + "; ".join(f"`{q['nom']}`{' (obligatoire)' if q['obligatoire'] else ''}{' (répétable)' if q['repetable'] else ''}{' [' + '|'.join(map(str, q['choix'])) + ']' if q['choix'] else ''}" for q in ps) if ps else " — aucun paramètre") + f" · effet d'après les paramètres : {c['effet_d_apres_les_parametres']}")
        L.append("")
    L += ["## Autres commandes de la porte unique", ""] + [f"- **{k}** : {v}" for k, v in ref["autres_commandes"].items()]
    return "\n".join(L) + "\n"


def cmd_reference(a) -> int:
    ref = build_reference()
    manquants = [k for k, v in ref["zone_fonctions"].items() if v["resume"].startswith("MÉTADONNÉES MANQUANTES")]
    if a.ecrire:
        d = Path(a.ecrire)
        d.mkdir(parents=True, exist_ok=True)
        for nom, contenu in (("P1_FUNCTION_REFERENCE_V1.json", _json(ref)), ("P1_FUNCTION_REFERENCE_FR.md", render_markdown(ref))):
            if (d / nom).exists() and not a.remplacer:
                out(f"Refus : {d / nom} existe déjà (utilisez --remplacer pour régénérer).")
                return 2
            (d / nom).write_text(contenu, encoding="utf-8")
        out(f"Référence écrite dans {d} (2 fichiers).")
    else:
        out(render_markdown(ref) if not a.json else _json(ref))
    if manquants:
        out("MÉTADONNÉES MANQUANTES : " + ", ".join(manquants))
        return 2
    return 0

REMAINING = RUNTIME / "apps" / "p1_governance_console" / "reference" / "P1_REMAINING_WORK_V1.json"
K1_DOC = REPO / "P1_CONSOLIDATION" / "00_DIRECTION" / "P1_FOUNDER_REPLAY_COMMANDS.md"


def cmd_reste(a) -> int:
    d = json.loads(REMAINING.read_text(encoding="utf-8"))
    out("Ce qui reste, par nature :")
    for nat, lab in d["legende"].items():
        items = [x for x in d["elements"] if x["nature"] == nat]
        if a.nature and a.nature.upper() not in nat:
            continue
        if not items:
            continue
        out(f"\n== {nat} ({len(items)}) — {lab}")
        for x in items:
            out(f"  {x['id']:<3} [{x['objet']}] {x['quoi']}\n       condition : {x['condition']}")
    out("\n" + d["note"])
    return 0


def cmd_fond_procedure(a) -> int:
    if not K1_DOC.is_file():
        out("Procédure introuvable : " + str(K1_DOC))
        return 2
    out(K1_DOC.read_text(encoding="utf-8"))
    return 0


# ───────────────────────── C19 : analyse structurelle et optimisation gouvernée (BUILD08, module natif réutilisé tel quel) ─────────────────────────
def _OPT():
    import obsidia_product_structural_optimization_v1 as O
    return O


def _sortie_scellee(a, corps: dict) -> int:
    if not getattr(a, "sortie", None):
        return 0
    pth = Path(a.sortie)
    if pth.exists():
        out("Refus : la sortie existe déjà.")
        return 2
    pth.parent.mkdir(parents=True, exist_ok=True)
    pth.write_text(_json(_sceller(corps)), encoding="utf-8")
    out(f"Résultat scellé : {pth} (relecture : `fonctions relire {pth}`)")
    return 0


def cmd_opt_analyser(a) -> int:
    """Analyse structurelle d'un modèle (entités, relations, faits) : cycles, tâches bloquées, ressources indisponibles, responsabilités sans titulaire, redondances SUSPECTÉES."""
    r = _OPT().analyze_structure(json.loads(Path(a.modele).read_text(encoding="utf-8")))
    if r["status"] != "ANALYZED":
        out(f"Refus : modèle invalide ({r.get('reason')}).")
        return 2
    out(f"Analyse structurelle (non autorisante) : {len(r['findings'])} constat(s), {len(r['unknowns'])} inconnue(s). Empreinte du modèle {r['model_sha256'][:16]}…")
    for f in r["findings"]:
        cible = f.get("entity") or f.get("entities") or f.get("subject")
        out(f"  [{f['status']}] {f['kind']} — {cible}")
    out("Un constat n'est une preuve que s'il est VERIFIED (sources fournies). SUSPECTED_NOT_VERIFIED = similarité seulement.")
    return _sortie_scellee(a, {"status": "STRUCTURAL_ANALYSIS", "analyse": r, "authorizing": False})


def cmd_opt_mesurer(a) -> int:
    """Compare une situation initiale et une situation mesurée EN LABORATOIRE ; refuse l'intégration si une fonction à préserver est perdue."""
    d = json.loads(Path(a.mesure).read_text(encoding="utf-8"))
    manque = [k for k in ("baseline", "projected", "measured", "required_preserve") if k not in d]
    if manque:
        out("Refus : clés manquantes : " + ", ".join(manque))
        return 2
    r = _OPT().evaluate_synthetic_effects(baseline=d["baseline"], projected=d["projected"], measured=d["measured"], required_preserve=d["required_preserve"])
    out(f"Mesure comparative (classe de preuve {r['evidence_class']}) : écarts {json.dumps(r['delta'], ensure_ascii=False)} · fonctions à préserver perdues : {r['lost_preserved'] or 'aucune'}")
    out(f"Statut d'intégration : {r['integration_status']}")
    out("Cette mesure vaut pour VOS conditions initiales et finales documentées ; elle ne prouve aucun gain métier général.")
    rc = _sortie_scellee(a, {"status": "OPTIMIZATION_MEASUREMENT", "mesure": r, "authorizing": False})
    return rc or (2 if r["lost_preserved"] else 0)


def cmd_opt_comparer(a) -> int:
    """Compare des candidats d'optimisation selon des critères SANS pondération universelle : aucun classement n'est produit."""
    O = _OPT()
    d = json.loads(Path(a.candidats).read_text(encoding="utf-8"))
    cands = []
    for c in d.get("candidats", []):
        cands.append(c if "candidate_sha256" in c else O.make_candidate(**c))
        if "candidate_sha256" in c and not O.verify_candidate(c)["valid"]:
            out(f"Refus : candidat {c.get('candidate_id')} altéré (empreinte invalide).")
            return 2
    if not cands:
        out("Refus : aucun candidat.")
        return 2
    r = O.compare_candidates(cands, criteria=d.get("criteres", []))
    for row in r["candidates"]:
        inc = row["incompatible_constraints"]
        out(f"  {row['candidate_id']} : " + ("recevable pour relecture" if row["admissible_for_review"] else "INCOMPATIBLE avec " + ", ".join(inc)) + " · " + ", ".join(f"{k}={v['value']}({v['status']})" for k, v in row["criteria"].items()))
    out(f"Classement : {r['ranking']} — {r['ranking_reason']}")
    return _sortie_scellee(a, {"status": "OPTIMIZATION_COMPARISON", "comparaison": r, "authorizing": False})


# ───────────────────────── P1-METADATA-01 : consultation du catalogue des métadonnées (LECTURE SEULE) ─────────────────────────
CATALOGUE = REPO / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_METADATA_01" / "CATALOGUE"


def _MG():
    import obsidia_p1_metadata_governance_v1 as m
    return m


def _cat(a, nom: str):
    return json.loads((Path(a.catalogue) / nom).read_text(encoding="utf-8"))


def cmd_meta_synthese(a) -> int:
    s = _cat(a, "SYNTHESE.json")
    if a.json:
        out(_json(s))
        return 0
    for p, v in s["sources"].items():
        out(f"  {p:<11} commit {v['commit'][:12]} · {v['fichiers']} fichiers · {s['symboles_par_perimetre'][p]} symboles de code")
    out(f"{s['documents_json']} documents JSON ({s['documents_lisibles']} lisibles, {s['schemas_distincts']} schémas) · {s['objets_de_registres']} objets de registres · {s['symboles']} symboles distincts")
    out("Correspondances : " + " · ".join(f"{k} {v}" for k, v in s["correspondances_par_relation"].items()))
    for k, v in s["bilan"].items():
        out(f"  {k} : " + json.dumps(v, ensure_ascii=False))
    out(f"Lots proposés : {s['lots']} {s['lots_par_categorie']} · invariants d'autorité divergents : {s['invariants_divergents'] or 'aucun'}")
    out("Catalogue descriptif : aucune fusion effectuée, aucune autorité ; FREEZE, RELEASE et VOIE_B = HOLD.")
    return 0


def cmd_meta_contrat(a) -> int:
    c = _cat(a, "CONTRAT_COMMUN.json")
    if a.nature:
        if a.nature not in c["correspondances_de_schemas"]:
            out("Nature inconnue. Natures : " + ", ".join(c["correspondances_de_schemas"]))
            return 2
        out(_json({a.nature: c["correspondances_de_schemas"][a.nature]}))
    else:
        out(_json({k: v for k, v in c.items() if k != "correspondances_de_schemas"} | {"natures": {n: v["objets"] for n, v in c["correspondances_de_schemas"].items()}}))
    return 0


def cmd_meta_chercher(a) -> int:
    t, n = a.texte.lower(), 0
    for fichier in ("OBJETS.jsonl.gz", "SYMBOLES.jsonl.gz"):
        for x in _MG().lire(Path(a.catalogue), fichier):
            code = fichier.startswith("SYM")
            nature = x["type"] if code else x["nature"]
            per = sorted(x["blobs"]) if code else sorted({p for pr in x["provenance"] for p in pr["chemins"]})
            libelle = f"{x['chemin']}::{x['q']}" if code else f"{x['id']} — {next(iter(x.get('nom', {}).values()), '')} [{x['famille']}]"
            texte = libelle + " " + (x.get("doc") or "" if code else json.dumps(x.get("objectif", ""), ensure_ascii=False))
            if t in texte.lower() and (not a.nature or a.nature == nature) and (not a.perimetre or a.perimetre in per):
                n += 1
                if n <= a.limite:
                    out(f"  {x['uid']}  {nature:<20} {'+'.join(per):<28} {libelle[:170]}")
    out(f"{n} résultat(s)" + (f", {a.limite} affichés (--limite pour davantage)" if n > a.limite else "") + ". Détail : `metadonnees voir UID`.")
    return 0 if n else 2


def cmd_meta_voir(a) -> int:
    m, cat = _MG(), Path(a.catalogue)
    x = next((x for f in ("OBJETS.jsonl.gz", "SYMBOLES.jsonl.gz") for x in m.lire(cat, f) if x["uid"] == a.uid), None)
    if x is None:
        out("Identifiant introuvable dans le catalogue.")
        return 2
    corps = {"metadonnees": x}
    if "provenance" in x and x["nature"] != "THEOREME_LEAN":
        pr = x["provenance"][0]
        natif = m.source_native(REPO, pr["blob"], pr["pointeur"])
        corps["enregistrement_natif"] = natif
        corps["empreinte_verifiee_a_la_source"] = m.sha(m.canon(natif)) == x["empreinte"]
    corps["relations"] = [c for c in m.lire(cat, "CORRESPONDANCES.jsonl.gz") if a.uid in (c["de"].get("uid"), c["vers"].get("uid"))][:a.limite]
    out(_json(corps))
    return 0 if corps.get("empreinte_verifiee_a_la_source", True) else 1


def cmd_meta_relations(a) -> int:
    n = 0
    for c in _MG().lire(Path(a.catalogue), "CORRESPONDANCES.jsonl.gz"):
        if (a.type and c["relation"] != a.type) or (a.portee and c["portee"] != a.portee) or (a.texte and a.texte.lower() not in json.dumps([c["de"], c["vers"]], ensure_ascii=False).lower()):
            continue
        n += 1
        if n <= a.limite:
            out(_json(c) if a.json else f"  {c['relation']:<24} {c['portee']:<10} {json.dumps(c['de'], ensure_ascii=False)[:170]}  →  {json.dumps(c['vers'], ensure_ascii=False)[:170]}  ({c['methode']})")
    out(f"{n} correspondance(s)" + (f", {a.limite} affichées" if n > a.limite else ""))
    return 0 if n else 2


def cmd_meta_omissions(a) -> int:
    s, b = _cat(a, "SYNTHESE.json"), _cat(a, "AMBIGUITES.json")
    out(f"Acquisitions absentes de P1 (contenus distincts) : {s['acquisitions_manquantes_distinctes']}")
    out(f"Contradictions à arbitrer : {len(b['contradictions'])}")
    for c in b["contradictions"]:
        out(f"  {c['de']['objet']} : « {c['preuve']['statut_de'][:110]} » ≠ « {c['preuve']['statut_vers'][:110]} »")
    out(f"Homonymes ou identifiants non rapprochés : {b['homonymes_et_identifiants_non_rapproches']} · objets sans identité unique : {b['objets_sans_identite']} · imports ambigus : {len(b['imports_ambigus'])}")
    out(f"Collections JSON non classées : {len(b['collections_non_classees'])} · documents JSON illisibles : {len(b['documents_illisibles'])} · Python non analysables : {len(b['python_non_analysables'])}")
    if a.detail:
        out(_json(b[a.detail]))
    return 0


def cmd_meta_lots(a) -> int:
    d = _cat(a, "LOTS_REUNIFICATION.json")
    sel = [l for l in d["lots"] if (not a.categorie or l["categorie"] == a.categorie) and (not a.id or l["lot"] == a.id)]
    for l in sel if a.id else sel[:a.limite]:
        out(_json(l) if a.id else f"  {l['lot']}  {l['categorie']:<36} variantes {l['symboles_variants']:>3} · absents {l['symboles_absents'] + sum(l.get('objets_absents', {}).values()):>3} · {l['module'][-110:]}" + (" · ZONE PROTÉGÉE" if l["zone_protegee"] else ""))
    out(f"{len(sel)} lot(s). {d['regle']}")
    return 0 if sel else 2


def cmd_meta_verifier(a) -> int:
    bon, pb = _MG().verifier(Path(a.catalogue), REPO)
    out("CONFORME : empreintes du catalogue, commits de conservation et blobs cités vérifiés dans Git." if bon else "REFUSÉ : " + " ; ".join(pb))
    return 0 if bon else 2


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(DEFAULT_BASE), help="dossier de laboratoire (par défaut ~/.obsidia_p1_lab)")
    top = ap.add_subparsers(dest="zone", required=True)

    t = top.add_parser("traducteurs").add_subparsers(dest="cmd", required=True)
    t.add_parser("catalogue").set_defaults(fn=cmd_trad_catalogue)
    x = t.add_parser("relire"); x.add_argument("fichier"); x.set_defaults(fn=cmd_relire)
    x = t.add_parser("traduire"); x.add_argument("--format", required=True); x.add_argument("--texte"); x.add_argument("--fichier")
    x.add_argument("--cible"); x.add_argument("--sortie"); x.set_defaults(fn=cmd_trad_traduire)

    c = top.add_parser("capacites").add_subparsers(dest="cmd", required=True)
    c.add_parser("liste").set_defaults(fn=cmd_cap_liste)
    x = c.add_parser("resoudre"); x.add_argument("--format", required=True); x.add_argument("--mandat"); x.add_argument("--domaine")
    x.add_argument("--cible"); x.add_argument("--ecriture", action="store_true", help="DEMANDE d'écriture (critère) : n'accorde aucun droit"); x.add_argument("--ressource", action="append"); x.add_argument("--journal"); x.set_defaults(fn=cmd_cap_resoudre)

    w = top.add_parser("workflow").add_subparsers(dest="cmd", required=True)
    x = w.add_parser("creer"); x.add_argument("--nom", required=True); x.add_argument("--etapes", required=True)
    x.add_argument("--id"); x.add_argument("--acteur", default="operator:cli-fondateur"); x.set_defaults(fn=cmd_wf_creer)
    w.add_parser("lister").set_defaults(fn=cmd_wf_lister)
    for n, f in (("voir", cmd_wf_voir), ("valider", cmd_wf_valider), ("executer", cmd_wf_executer)):
        x = w.add_parser(n); x.add_argument("id"); x.set_defaults(fn=f)
    x = w.add_parser("affecter"); x.add_argument("id"); x.add_argument("--etape", required=True); x.add_argument("--acteur", required=True); x.add_argument("--organisation", required=True)
    x.add_argument("--acteur-operateur", dest="acteur_operateur", default="operator:cli-fondateur"); x.set_defaults(fn=cmd_wf_affecter)
    x = w.add_parser("modifier"); x.add_argument("id"); x.add_argument("--ajouter", required=True); x.add_argument("--apres")
    x.add_argument("--acteur", default="operator:cli-fondateur"); x.set_defaults(fn=cmd_wf_modifier)

    x = top.add_parser("diagnostic"); x.add_argument("--entree", default=str(DEFAULT_INPUT)); x.add_argument("--at", default="2026-12-15T10:00:00Z"); x.set_defaults(fn=cmd_diagnostic)
    x = top.add_parser("construire"); x.add_argument("--besoin", required=True); x.add_argument("--mandat"); x.add_argument("--sortie"); x.set_defaults(fn=cmd_construire)

    o = top.add_parser("organisation").add_subparsers(dest="cmd", required=True)
    x = o.add_parser("modele"); x.add_argument("--sortie", required=True); x.set_defaults(fn=cmd_org_modele)
    x = o.add_parser("ajouter"); x.add_argument("nature", choices=["acteur", "service", "ressource", "responsabilite"]); x.add_argument("ref")
    x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_org_ajouter)
    x = o.add_parser("affecter"); x.add_argument("--acteur", required=True); x.add_argument("--fonction", required=True)
    x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_org_affecter)

    top.add_parser("criteres").set_defaults(fn=cmd_criteres)
    x = top.add_parser("reste"); x.add_argument("--nature", help="CONSTRUCTION | DECISION | INFRASTRUCTURE | MIXTE"); x.set_defaults(fn=cmd_reste)
    x = top.add_parser("reference"); x.add_argument("--ecrire"); x.add_argument("--remplacer", action="store_true"); x.add_argument("--json", action="store_true"); x.set_defaults(fn=cmd_reference)
    x = top.add_parser("skips"); x.add_argument("--fichier"); x.add_argument("--scenario"); x.set_defaults(fn=cmd_skips)
    x = top.add_parser("parcours"); x.add_argument("numero", nargs="*"); x.set_defaults(fn=cmd_parcours)

    x = o.add_parser("historique"); x.add_argument("--entree", required=True); x.set_defaults(fn=cmd_org_historique)
    x = o.add_parser("restaurer"); x.add_argument("--entree", required=True); x.add_argument("--version", type=int, required=True); x.set_defaults(fn=cmd_org_restaurer)
    x = o.add_parser("comparer"); x.add_argument("--entree", required=True); x.add_argument("--v1", type=int, required=True); x.add_argument("--v2", type=int, required=True)
    x.add_argument("--at", default="2026-12-15T10:00:00Z"); x.set_defaults(fn=cmd_org_comparer)
    x = o.add_parser("deleguer"); x.add_argument("ref"); x.add_argument("--de", required=True); x.add_argument("--a", required=True); x.add_argument("--mission", required=True)
    x.add_argument("--du", required=True); x.add_argument("--jusqu-au", dest="jusqu_au", required=True); x.add_argument("--fonction"); x.add_argument("--limite", action="append"); x.add_argument("--ressource", action="append")
    x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_org_deleguer)
    x = o.add_parser("revoquer"); x.add_argument("cible", choices=["affectation", "delegation"]); x.add_argument("ref"); x.add_argument("--etat"); x.add_argument("--a"); x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_org_revoquer)

    fd = top.add_parser("fondateur").add_subparsers(dest="cmd", required=True)
    fd.add_parser("k1-etat").set_defaults(fn=cmd_fond_etat)
    fd.add_parser("k1-procedure").set_defaults(fn=cmd_fond_procedure)
    x = fd.add_parser("k1-rejouer"); x.add_argument("--confirmer", action="store_true"); x.set_defaults(fn=cmd_fond_rejouer)

    an = top.add_parser("ancrage").add_subparsers(dest="cmd", required=True)
    an.add_parser("contrat").set_defaults(fn=cmd_anc_contrat)
    an.add_parser("etat").set_defaults(fn=cmd_anc_etat)
    x = an.add_parser("fraicheur"); x.add_argument("--etat", required=True); x.add_argument("--temoin-courant", dest="temoin_courant", required=True)
    x.add_argument("--cle-publique-b64", dest="cle_publique_b64", required=True); x.set_defaults(fn=cmd_anc_fraicheur)
    x = an.add_parser("enregistrer"); x.add_argument("--etat", required=True, help="fichier d'état (organisation versionnée) dont la tête est ancrée")
    x.add_argument("--temoin", required=True); x.add_argument("--cle-publique-b64", dest="cle_publique_b64", required=True); x.set_defaults(fn=cmd_anc_enregistrer)

    x = top.add_parser("intake"); x.add_argument("--fichier", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_intake)
    x = top.add_parser("relire"); x.add_argument("fichier"); x.set_defaults(fn=cmd_relire)

    op = top.add_parser("optimisation").add_subparsers(dest="cmd", required=True)
    x = op.add_parser("analyser"); x.add_argument("modele"); x.add_argument("--sortie"); x.set_defaults(fn=cmd_opt_analyser)
    x = op.add_parser("mesurer"); x.add_argument("mesure"); x.add_argument("--sortie"); x.set_defaults(fn=cmd_opt_mesurer)
    x = op.add_parser("comparer"); x.add_argument("candidats"); x.add_argument("--sortie"); x.set_defaults(fn=cmd_opt_comparer)
    ob = top.add_parser("obsidia").add_subparsers(dest="cmd", required=True)
    x = ob.add_parser("observer"); x.add_argument("--sortie", required=True); x.add_argument("--depot"); x.add_argument("--sauvegardes"); x.add_argument("--sessions"); x.add_argument("--sans-sessions", dest="sans_sessions", action="store_true"); x.set_defaults(fn=cmd_obsidia_observer)
    cp = top.add_parser("campagne").add_subparsers(dest="cmd", required=True)
    x = cp.add_parser("rejouer"); x.add_argument("scenario"); x.add_argument("--dossier", required=True); x.add_argument("--reprendre", action="store_true"); x.add_argument("--cycles", help="liste de cycles séparés par des virgules (ex. C1,C2)"); x.set_defaults(fn=cmd_campagne_rejouer)
    pj = top.add_parser("projet").add_subparsers(dest="cmd", required=True)
    x = pj.add_parser("creer"); x.add_argument("nom"); x.add_argument("--objectif", required=True)
    x.add_argument("--operation", required=True, choices=["CONSTRUCT", "ADAPT", "REPAIR", "EXTEND", "INTEGRATE", "TRANSFORM", "MIGRATE", "OPTIMIZE", "REUNIFY"])
    x.add_argument("--sources", required=True, help="chemins autorisés (séparés par des virgules)"); x.add_argument("--protegees"); x.add_argument("--langage", default="python")
    x.add_argument("--fonctions"); x.add_argument("--preserver"); x.set_defaults(fn=cmd_proj_creer)
    x = pj.add_parser("voir"); x.add_argument("nom"); x.add_argument("--version", type=int); x.set_defaults(fn=cmd_proj_voir)
    x = pj.add_parser("modifier"); x.add_argument("nom"); x.add_argument("--objectif"); x.add_argument("--operation")
    x.add_argument("--ajouter-source", dest="ajouter_source", action="append"); x.add_argument("--retirer-source", dest="retirer_source", action="append")
    x.add_argument("--ajouter-effet", dest="ajouter_effet", action="append"); x.set_defaults(fn=cmd_proj_modifier)
    x = pj.add_parser("comparer"); x.add_argument("nom"); x.add_argument("--v1", type=int, required=True); x.add_argument("--v2", type=int, required=True); x.set_defaults(fn=cmd_proj_comparer)
    x = pj.add_parser("affecter"); x.add_argument("nom"); x.add_argument("--executant", required=True); x.add_argument("--organisation", required=True); x.set_defaults(fn=cmd_proj_affecter)
    x = pj.add_parser("verifier"); x.add_argument("nom"); x.add_argument("--mandat"); x.set_defaults(fn=cmd_proj_verifier)
    x = pj.add_parser("preparer"); x.add_argument("nom"); x.add_argument("--cible", required=True); x.add_argument("--source-fichier", dest="source_fichier", required=True)
    x.add_argument("--tests", help="JSON : liste de cas {nom, expression, attendu | leve} exécutés dans un bac à sable isolé"); x.add_argument("--operation", choices=["creer", "ajouter-fonction", "modifier-fonction"], default="creer")
    x.add_argument("--fonction", help="nom de la fonction à modifier (modifier-fonction)"); x.add_argument("--source-actuelle", dest="source_actuelle", help="source existante à adapter ou réparer (ajouter-fonction, modifier-fonction)")
    x.add_argument("--sans-confinement", dest="sans_confinement", action="store_true", help="DÉCISION EXPLICITE : exécute les tests hors confinement WSL (filtre statique + processus isolé) ; par défaut aucun candidat n'est exécuté sans confinement"); x.set_defaults(fn=cmd_proj_preparer)
    x = pj.add_parser("resultats"); x.add_argument("nom"); x.set_defaults(fn=cmd_proj_resultats)

    ms = top.add_parser("mission").add_subparsers(dest="cmd", required=True)
    x = ms.add_parser("declarer"); x.add_argument("ref"); x.add_argument("--objectif", required=True); x.add_argument("--responsable", required=True)
    x.add_argument("--candidats"); x.add_argument("--ressources"); x.add_argument("--unite"); x.add_argument("--capacites")
    x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_mission_declarer)
    x = ms.add_parser("modifier"); x.add_argument("ref"); x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.add_argument("--objectif")
    x.add_argument("--responsable"); x.add_argument("--verificateur"); x.add_argument("--ajouter-candidat", dest="ajouter_candidat", action="append"); x.add_argument("--retirer-candidat", dest="retirer_candidat", action="append")
    x.add_argument("--ajouter-ressource", dest="ajouter_ressource", action="append"); x.add_argument("--retirer-ressource", dest="retirer_ressource", action="append")
    x.add_argument("--echeance"); x.set_defaults(fn=cmd_mission_modifier)
    x = ms.add_parser("creer"); x.add_argument("nom"); x.add_argument("--objectif", required=True); x.add_argument("--chemins", required=True)
    x.add_argument("--max-actions", dest="max_actions", type=int, default=1); x.add_argument("--mandat-ref", dest="mandat_ref", required=True)
    x.add_argument("--responsable"); x.add_argument("--executant"); x.add_argument("--ressources"); x.set_defaults(fn=cmd_mission_creer)
    x = ms.add_parser("remplacer"); x.add_argument("nom"); x.add_argument("--nouveau", required=True); x.add_argument("--raison", required=True)
    x.add_argument("--objectif"); x.add_argument("--chemins"); x.add_argument("--max-actions", dest="max_actions", type=int); x.add_argument("--mandat-ref", dest="mandat_ref")
    x.add_argument("--responsable"); x.add_argument("--executant"); x.add_argument("--ressources"); x.set_defaults(fn=cmd_mission_remplacer)
    for n, f in (("etat", cmd_mission_etat), ("reprendre", cmd_mission_reprendre), ("verifier-reprise", cmd_mission_verifier_reprise)):
        x = ms.add_parser(n); x.add_argument("nom"); x.set_defaults(fn=f)
    x = ms.add_parser("suspendre"); x.add_argument("nom"); x.add_argument("--type", default="SECURITY_OR_PROTECTED_BOUNDARY"); x.add_argument("--raison", required=True)
    x.add_argument("--question", required=True); x.add_argument("--option", action="append"); x.add_argument("--preuve", action="append"); x.set_defaults(fn=cmd_mission_suspendre)
    x = ms.add_parser("decision"); x.add_argument("nom"); x.add_argument("--option", required=True); x.add_argument("--ref-humaine", dest="ref_humaine", required=True)
    x.set_defaults(fn=cmd_mission_decision)

    of = top.add_parser("offres").add_subparsers(dest="cmd", required=True)
    x = of.add_parser("modele"); x.add_argument("--segment", choices=OFFER_SEGMENTS, required=True); x.add_argument("--sortie", required=True); x.set_defaults(fn=cmd_offre_modele)
    x = of.add_parser("verifier"); x.add_argument("fichier"); x.set_defaults(fn=cmd_offre_verifier)
    x = of.add_parser("perimetre"); x.add_argument("--domaine"); x.set_defaults(fn=cmd_offre_perimetre)

    md = top.add_parser("metadonnees").add_subparsers(dest="cmd", required=True)
    metas = {}
    for n, f in (("synthese", cmd_meta_synthese), ("contrat", cmd_meta_contrat), ("chercher", cmd_meta_chercher), ("voir", cmd_meta_voir), ("relations", cmd_meta_relations),
                 ("omissions", cmd_meta_omissions), ("lots", cmd_meta_lots), ("verifier", cmd_meta_verifier)):
        metas[n] = md.add_parser(n)
        metas[n].set_defaults(fn=f, catalogue=str(CATALOGUE))
        if n in ("chercher", "voir", "relations", "lots"):
            metas[n].add_argument("--limite", type=int, default=30)
    metas["synthese"].add_argument("--json", action="store_true"); metas["contrat"].add_argument("--nature")
    metas["chercher"].add_argument("texte"); metas["chercher"].add_argument("--nature"); metas["chercher"].add_argument("--perimetre", choices=["P1", "CODEX1", "CODEX2", "HISTORIQUE"])
    metas["voir"].add_argument("uid")
    metas["relations"].add_argument("--type", choices=["IDENTITE_EXACTE", "VARIANTE", "COMPLEMENTARITE", "EQUIVALENCE_DEMONTREE", "EQUIVALENCE_CANDIDATE", "CONTRADICTION", "DEPENDANCE", "ACQUISITION_MANQUANTE", "INFORMATION_INSUFFISANTE"])
    metas["relations"].add_argument("--portee", choices=["OBJET", "SYMBOLE", "FICHIER", "EXPRESSION"]); metas["relations"].add_argument("--texte"); metas["relations"].add_argument("--json", action="store_true")
    metas["omissions"].add_argument("--detail", choices=["contradictions", "collections_non_classees", "documents_illisibles", "imports_ambigus", "invariants_d_autorite"])
    metas["lots"].add_argument("--categorie"); metas["lots"].add_argument("--id")

    import obsidia_p1_service_cli_v1 as _SC
    _SC.enregistrer(top, sys.modules[__name__])
    import obsidia_p1_reunification_cli_v1 as _RC
    _RC.enregistrer(top, sys.modules[__name__])
    import obsidia_p1_exploitation_cli_v1 as _XC
    _XC.enregistrer(top, sys.modules[__name__])

    m = top.add_parser("memoire").add_subparsers(dest="cmd", required=True)
    x = m.add_parser("creer"); x.add_argument("--session", required=True); x.add_argument("--relation", action="append"); x.add_argument("--persister", action="store_true", help="enregistre aussi l\'association de session (chaînée) pour la retrouver après un redémarrage"); x.set_defaults(fn=cmd_mem_creer)
    m.add_parser("lister").set_defaults(fn=cmd_mem_lister)
    x = m.add_parser("voir"); x.add_argument("id"); x.set_defaults(fn=cmd_mem_voir)
    x = m.add_parser("reprendre"); x.add_argument("id"); x.add_argument("--session", required=True); x.set_defaults(fn=cmd_mem_reprendre)
    x = m.add_parser("session-retrouver"); x.add_argument("--session", required=True); x.set_defaults(fn=cmd_mem_retrouver)

    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
