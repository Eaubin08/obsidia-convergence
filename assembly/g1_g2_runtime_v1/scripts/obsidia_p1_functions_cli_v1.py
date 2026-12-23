#!/usr/bin/env python3
"""Zone « fonctions » de la CLI P1 : parcours terminal complets des fonctionnalités 3, 7, 10 et de la mémoire C16.

Appelée par `python obsidia_p1_cli_v1.py fonctions …`. NON SOUVERAIN : tout est candidat ou lecture ; aucune exécution réelle,
aucun ticket ; KX108 seul décide, et il répond HOLD tant que l'exécution n'est pas libérée.
Les données de laboratoire vivent dans --base (par défaut ~/.obsidia_p1_lab) : rien n'est écrit ailleurs.

  traducteurs catalogue | traduire --format F (--texte T | --fichier P) [--cible C]
  capacites   liste | resoudre --format F --mandat M.json [--domaine D] [--lecture-seule/--ecriture]
  workflow    creer --nom N --etapes a,b,c | lister | voir ID | modifier ID --ajouter X --apres Y | valider ID | executer ID
  parcours    [N …]   rejoue les parcours réels des 15 fonctionnalités et affiche les critères de contrat
  diagnostic  [--entree enveloppe.json] [--at ISO]      (C19, niveau 2)
  construire  --besoin besoin.json [--mandat M.json]    (C20, niveau 3)
  organisation modele --sortie f.json | ajouter acteur|service|ressource|responsabilite REF --entree f.json | affecter --acteur A --fonction F --entree f.json
  memoire     creer --session S --relation src,cible,TYPE,FORCE,preuve | lister | voir ID | reprendre ID --session S
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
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
        raw = _json(r).encode("utf-8")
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
                             restrictions={"read_only": not a.ecriture})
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
    return 0 if ass.get("status") == "SESSION_CHECKPOINT_ASSOCIATED" else 2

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


def cmd_org_modele(a) -> int:
    if Path(a.sortie).exists():
        out(f"Refus : {a.sortie} existe déjà (jamais écrasé).")
        return 2
    shutil.copyfile(MODELE, a.sortie)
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
    _ecrire(d, a.sortie or a.entree)
    out(f"{a.nature} « {a.ref} » ajouté ({len(ext[liste])} au total) ; empreintes recalculées en cascade ; déclaré, NON authentifié.")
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
    _ecrire(d, a.sortie or a.entree)
    out(f"Affectation {nouveau['assignment_ref']} déclarée ; elle ne confère AUCUN pouvoir : l'habilitation se vérifie avec `organisation eligibility`.")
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


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=str(DEFAULT_BASE), help="dossier de laboratoire (par défaut ~/.obsidia_p1_lab)")
    top = ap.add_subparsers(dest="zone", required=True)

    t = top.add_parser("traducteurs").add_subparsers(dest="cmd", required=True)
    t.add_parser("catalogue").set_defaults(fn=cmd_trad_catalogue)
    x = t.add_parser("traduire"); x.add_argument("--format", required=True); x.add_argument("--texte"); x.add_argument("--fichier")
    x.add_argument("--cible"); x.add_argument("--sortie"); x.set_defaults(fn=cmd_trad_traduire)

    c = top.add_parser("capacites").add_subparsers(dest="cmd", required=True)
    c.add_parser("liste").set_defaults(fn=cmd_cap_liste)
    x = c.add_parser("resoudre"); x.add_argument("--format", required=True); x.add_argument("--mandat"); x.add_argument("--domaine")
    x.add_argument("--cible"); x.add_argument("--ecriture", action="store_true"); x.add_argument("--journal"); x.set_defaults(fn=cmd_cap_resoudre)

    w = top.add_parser("workflow").add_subparsers(dest="cmd", required=True)
    x = w.add_parser("creer"); x.add_argument("--nom", required=True); x.add_argument("--etapes", required=True)
    x.add_argument("--id"); x.add_argument("--acteur", default="operator:cli-fondateur"); x.set_defaults(fn=cmd_wf_creer)
    w.add_parser("lister").set_defaults(fn=cmd_wf_lister)
    for n, f in (("voir", cmd_wf_voir), ("valider", cmd_wf_valider), ("executer", cmd_wf_executer)):
        x = w.add_parser(n); x.add_argument("id"); x.set_defaults(fn=f)
    x = w.add_parser("modifier"); x.add_argument("id"); x.add_argument("--ajouter", required=True); x.add_argument("--apres")
    x.add_argument("--acteur", default="operator:cli-fondateur"); x.set_defaults(fn=cmd_wf_modifier)

    x = top.add_parser("diagnostic"); x.add_argument("--entree", default=str(DEFAULT_INPUT)); x.add_argument("--at", default="2026-12-15T10:00:00Z"); x.set_defaults(fn=cmd_diagnostic)
    x = top.add_parser("construire"); x.add_argument("--besoin", required=True); x.add_argument("--mandat"); x.set_defaults(fn=cmd_construire)

    o = top.add_parser("organisation").add_subparsers(dest="cmd", required=True)
    x = o.add_parser("modele"); x.add_argument("--sortie", required=True); x.set_defaults(fn=cmd_org_modele)
    x = o.add_parser("ajouter"); x.add_argument("nature", choices=["acteur", "service", "ressource", "responsabilite"]); x.add_argument("ref")
    x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_org_ajouter)
    x = o.add_parser("affecter"); x.add_argument("--acteur", required=True); x.add_argument("--fonction", required=True)
    x.add_argument("--entree", required=True); x.add_argument("--sortie"); x.set_defaults(fn=cmd_org_affecter)

    x = top.add_parser("parcours"); x.add_argument("numero", nargs="*"); x.set_defaults(fn=cmd_parcours)

    m = top.add_parser("memoire").add_subparsers(dest="cmd", required=True)
    x = m.add_parser("creer"); x.add_argument("--session", required=True); x.add_argument("--relation", action="append"); x.set_defaults(fn=cmd_mem_creer)
    m.add_parser("lister").set_defaults(fn=cmd_mem_lister)
    x = m.add_parser("voir"); x.add_argument("id"); x.set_defaults(fn=cmd_mem_voir)
    x = m.add_parser("reprendre"); x.add_argument("id"); x.add_argument("--session", required=True); x.set_defaults(fn=cmd_mem_reprendre)

    a = ap.parse_args(argv)
    return a.fn(a)


if __name__ == "__main__":
    raise SystemExit(main())
