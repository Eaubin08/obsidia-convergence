"""P1 fonctionnalité 9 : projets de construction / réparation (BUILD09 + Obsidure natif) pilotés depuis la CLI.

Tout est CANDIDAT et NON SOUVERAIN. Ce module réutilise les fonctions natives :
  - contrat d'ingénierie : make/validate/revise_engineering_contract (hash canonique, hash parent, effets interdits échouant fermé) ;
  - préparation : NativePlan + build_native_repair_proposal + validate_repair_proposal d'Obsidure (en mémoire) ;
  - contrôle de patch : check_patch_candidate (git apply --check, jamais d'application) ;
  - qualification : qualify_candidate, compare_conservation, precondition_status (C132 / EAH / binder).
Une affectation d'exécutant est une DÉCLARATION liée à une version précise du contrat : jamais une autorisation d'exécuter.
Aucun fichier du dépôt n'est écrit : les candidats vivent dans le dossier de laboratoire du projet.
"""
from __future__ import annotations

import ast
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import obsidia_product_engineering_governance_v1 as G

RUNTIME = Path(__file__).resolve().parent
REPO = RUNTIME.parents[1]
LANGUAGE_FORMAT = {"python": "PYTHON_SOURCE", "sql": "SQL_SELECT", "html": "HTML_TEXT", "json": "JSON_TEXT", "csv": "CSV_BYTES"}
_AUTH = {"decision_authority": "KX108_ONLY", "authority": "NON_SOVEREIGN", "execution_authorized": False, "action_ticket_issued": False, "applied": False}


def _sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _dir(base: Path, nom: str) -> Path:
    return Path(base) / "projets" / nom


def _journal(d: Path, name: str) -> list[dict]:
    f = d / name
    return [json.loads(l) for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.is_file() else []


def _append(d: Path, name: str, entry: dict) -> dict:
    jr = _journal(d, name)
    entry = {**entry, "n": len(jr) + 1, "at": _now(), "parent_entry_sha256": jr[-1]["entry_sha256"] if jr else None}
    entry["entry_sha256"] = _sha(json.dumps(entry, sort_keys=True, ensure_ascii=False).encode("utf-8"))
    with open(d / name, "a", encoding="utf-8") as f:
        f.write(json.dumps(entry, sort_keys=True, ensure_ascii=False) + "\n")
    return entry


def _save_contract(d: Path, contract: dict, action: str, detail: dict) -> dict:
    v = contract["revision"]
    (d / f"contrat_v{v:03d}.json").write_text(json.dumps(contract, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    return _append(d, "journal.jsonl", {"action": action, "revision": v, "contract_sha256": contract["contract_sha256"],
                                         "parent_contract_sha256": contract.get("parent_contract_sha256"), "detail": detail})


def versions(base: Path, nom: str) -> list[dict]:
    return _journal(_dir(base, nom), "journal.jsonl")


def load(base: Path, nom: str, revision: int | None = None) -> dict | None:
    d = _dir(base, nom)
    jr = versions(base, nom)
    if not jr:
        return None
    rev = revision or jr[-1]["revision"]
    f = d / f"contrat_v{rev:03d}.json"
    return json.loads(f.read_text(encoding="utf-8")) if f.is_file() else None


def verify_history(base: Path, nom: str) -> list[str]:
    """Chaîne de journal, empreintes de contrat recalculées nativement, lignage parent_contract_sha256."""
    d = _dir(base, nom)
    jr = versions(base, nom)
    problems = []
    for i, e in enumerate(jr):
        body = {k: v for k, v in e.items() if k != "entry_sha256"}
        if e["entry_sha256"] != _sha(json.dumps(body, sort_keys=True, ensure_ascii=False).encode("utf-8")):
            problems.append(f"entrée {e['n']} falsifiée")
        if e["parent_entry_sha256"] != (jr[i - 1]["entry_sha256"] if i else None):
            problems.append(f"entrée {e['n']} : chaînage rompu")
        c = load(base, nom, e["revision"])
        if c is None or not G.validate_engineering_contract(c)["valid"] or c["contract_sha256"] != e["contract_sha256"]:
            problems.append(f"contrat v{e['revision']} absent, invalide ou altéré")
        elif i and c.get("parent_contract_sha256") != jr[i - 1]["contract_sha256"]:
            problems.append(f"contrat v{e['revision']} : lignage parent rompu")
    return problems


def create(base: Path, nom: str, *, objectif: str, operation: str, sources: list[str], protegees: list[str] | None = None,
           mission_id: str | None = None, langage: str = "python", features: list[str] | None = None, preserver: list[str] | None = None) -> dict:
    d = _dir(base, nom)
    if (d / "journal.jsonl").exists():
        return {"status": "REFUSED", "reason": "PROJECT_EXISTS"}
    contract = G.make_engineering_contract(
        engineering_id="eng-" + nom, mission_id=mission_id or "mission:" + nom, task_id="t1", source_contract="P1_BUILD07_GOVERNED_MISSION_V1",
        objective=objectif, operation_type=operation, reference_heritage={"features": {f: "present" for f in (preserver or [])}},
        authorized_sources=list(sources), protected_sources=list(protegees or []), expected_features=list(features or []),
        preserve_features=list(preserver or []), constraints=["NO_CLIENT_REAL_EFFECT"], dependencies=[], target_language=langage,
        target_environment="isole-laboratoire", validation_criteria=["syntax"], conservation_criteria=["preserve_features"],
        proposed_allowed_effects=["WRITE_CANDIDATE_ONLY"], forbidden_effects=sorted(G.FORBIDDEN_EFFECTS),
        resume_conditions=["source hashes match"], rollback_conditions=["discard candidate"], expected_evidence=["source digest", "qualification"],
        build08_provenance={"origine": "creation CLI P1 (laboratoire)"}, build07_restrictions={"effect_policy": "NO_CLIENT_REAL_EFFECT", "authorization": "NOT_GRANTED"})
    check = G.validate_engineering_contract(contract)
    if not check["valid"]:
        return {"status": "REFUSED", "reason": check["reason"], "check": check}
    d.mkdir(parents=True, exist_ok=True)
    e = _save_contract(d, contract, "creer", {"objectif": objectif, "operation": operation})
    return {"status": "CREATED", "revision": 1, "contract_sha256": contract["contract_sha256"], "entry": e, **_AUTH}


def revise(base: Path, nom: str, changes: dict) -> dict:
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    r = G.revise_engineering_contract(cur, changes)
    if r["status"] != "CANDIDATE_REVISION":
        return {"status": "REFUSED", "reason": r.get("reason") or r["validation"].get("reason"), "validation": r.get("validation")}
    d = _dir(base, nom)
    e = _save_contract(d, r["contract"], "modifier", {k: (v if len(json.dumps(v)) < 200 else "…") for k, v in changes.items()})
    stale = [a for a in _journal(d, "affectations.jsonl") if a.get("contract_sha256") != r["contract"]["contract_sha256"]]
    return {"status": "REVISED", "revision": r["contract"]["revision"], "contract_sha256": r["contract"]["contract_sha256"],
            "affectations_a_revalider": len({a["executant"] for a in stale}), "entry": e, **_AUTH}


def compare(base: Path, nom: str, v1: int, v2: int) -> dict:
    a, b = load(base, nom, v1), load(base, nom, v2)
    if a is None or b is None:
        return {"status": "REFUSED", "reason": "VERSION_UNKNOWN"}
    keys = sorted((set(a) | set(b)) - {"contract_sha256", "parent_contract_sha256", "revision"})
    diffs = {k: {"avant": a.get(k), "après": b.get(k)} for k in keys if a.get(k) != b.get(k)}
    lineage = []
    cur = b
    for rev in range(v2, v1, -1):
        c = load(base, nom, rev)
        lineage.append(bool(c and c.get("parent_contract_sha256") == load(base, nom, rev - 1)["contract_sha256"]))
    return {"status": "COMPARED", "v1": v1, "v2": v2, "champs_modifies": diffs, "lignage_parent_verifie": all(lineage) if lineage else True, "authorization_inferred": False}


def assign(base: Path, nom: str, *, executant: str, organisation: dict, role: str = "EXECUTANT_CANDIDAT") -> dict:
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    if executant not in {x["actor_ref"] for x in organisation["actor_assignment_extension"]["actors"]}:
        return {"status": "REFUSED", "reason": "ACTOR_NOT_DECLARED_IN_ORGANIZATION"}
    d = _dir(base, nom)
    e = _append(d, "affectations.jsonl", {"executant": executant, "role": role, "contract_sha256": cur["contract_sha256"], "revision": cur["revision"],
                                          "statut": "CANDIDAT_DECLARE_NON_AUTORISANT"})
    return {"status": "ASSIGNED_CANDIDATE", "executant": executant, "bound_to_revision": cur["revision"],
            "note": "Affectation = déclaration liée à cette version du contrat ; elle n'autorise jamais l'exécution.", "entry": e, **_AUTH}


def assignments(base: Path, nom: str) -> list[dict]:
    cur = load(base, nom)
    out = []
    for a in _journal(_dir(base, nom), "affectations.jsonl"):
        out.append({**a, "valide_pour_version_courante": bool(cur and a["contract_sha256"] == cur["contract_sha256"])})
    return out


def verify(base: Path, nom: str, mandate: dict | None, now: datetime | None = None) -> dict:
    """Mandat, capacités, dépendances et préconditions natives d'autorisation. Ne rend JAMAIS une autorisation."""
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    problems = []
    check = G.validate_engineering_contract(cur)
    if not check["valid"]:
        problems.append("CONTRAT_INVALIDE:" + check["reason"])
    if not isinstance(mandate, dict):
        problems.append("MANDAT_ABSENT")
    else:
        exp = mandate.get("expires_at")
        if exp:
            try:
                if (now or datetime.now(timezone.utc)) >= datetime.fromisoformat(str(exp).replace("Z", "+00:00")):
                    problems.append("MANDAT_EXPIRE")
            except ValueError:
                problems.append("MANDAT_EXPIRATION_INVALIDE")
        if cur["operation_type"] not in mandate.get("allowed_operations", []):
            problems.append("OPERATION_HORS_MANDAT:" + cur["operation_type"])
        fmt = LANGUAGE_FORMAT.get(cur["target_language"])
        if fmt is None:
            problems.append("LANGAGE_CIBLE_NON_PRIS_EN_CHARGE:" + cur["target_language"])
        else:
            import obsidia_p1_capability_resolver_v1 as R
            r = R.resolve_capability(source_format=fmt, mandate={**mandate, "allowed_formats": mandate.get("allowed_formats", [])})
            if r["status"] != "CAPABILITY_SELECTION_CANDIDATE":
                problems.append("CAPACITE:" + r["reason"])
        missing = [x for x in cur["dependencies"] if x not in mandate.get("resources", [])]
        if missing:
            problems.append("DEPENDANCES_NON_COUVERTES:" + ",".join(missing))
        if mandate.get("rights") is not None and "BUILD_CANDIDATE" not in mandate["rights"]:
            problems.append("DROITS_INSUFFISANTS:BUILD_CANDIDATE")
    pre = G.precondition_status()
    return {"status": "MANDAT_ET_CAPACITES_COMPATIBLES_NON_AUTORISANT" if not problems else "REFUSED", "problemes": problems,
            "preconditions_autorisation_natives": pre,
            "note": "Compatible ne veut pas dire autorisé : C132, EAH et binder restent en HOLD tant que les preuves indépendantes manquent.", **_AUTH}


def prepare(base: Path, nom: str, *, cible: str, source: str) -> dict:
    """Prépare un candidat par le plan Obsidure NATIF, en mémoire ; vérifie le patch (check-only) ; qualifie. N'écrit rien dans le dépôt."""
    cur = load(base, nom)
    if cur is None:
        return {"status": "REFUSED", "reason": "PROJECT_UNKNOWN"}
    if not G.validate_engineering_contract(cur)["valid"]:
        return {"status": "REFUSED", "reason": "CONTRAT_INVALIDE"}
    if cible not in cur["authorized_sources"]:
        return {"status": "REFUSED", "reason": "CIBLE_HORS_SOURCES_AUTORISEES"}
    if cible in cur["protected_sources"] or cible.replace("\\", "/").startswith(G.PROHIBITED_PREFIXES):
        return {"status": "REFUSED", "reason": "CIBLE_PROTEGEE_OU_INTERDITE"}
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return {"status": "REFUSED", "reason": "SYNTAXE_INVALIDE", "detail": str(exc)[:120]}
    from periphery.agents.obsidure_native_plan import NativePlan, NativePlanStep
    from periphery.agents.obsidure_native_repair_proposal import build_native_repair_proposal
    from periphery.agents.obsidure_repair_contract import RepairRequest, validate_repair_proposal
    from scripts.obsidia_candidate_patch_v1 import CandidatePatchSpec
    plan = NativePlan("p1-" + nom, "spec-" + nom, cur["objective"], steps=[NativePlanStep("create", "CREATE_FILE", cible, "création bornée candidate", {"source": source})])
    res = build_native_repair_proposal(plan, request=RepairRequest(request_id="p1-" + nom, objective=cur["objective"], repo_targets=[cible]), repo_root=RUNTIME)
    errors = validate_repair_proposal(res.proposal) if res.proposal else [{"type": "NO_PROPOSAL"}]
    content = res.proposal.candidate_files[0].full_content if res.proposal and res.proposal.candidate_files else ""
    lines = content.rstrip().splitlines()
    patch_rel = cible
    patch = (f"diff --git a/{patch_rel} b/{patch_rel}\nnew file mode 100644\nindex 0000000..0000000\n--- /dev/null\n+++ b/{patch_rel}\n@@ -0,0 +1,{len(lines)} @@\n"
             + "\n".join("+" + l for l in lines) + "\n")
    patch_check = G.check_patch_candidate(CandidatePatchSpec("p1-" + nom, patch, hashlib.sha256(patch.encode()).hexdigest(), (patch_rel,)), REPO)
    funcs = {n.name: "present" for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)}
    reference = cur["reference_heritage"]
    conservation = G.compare_conservation(reference, {"features": funcs}, protected=cur["preserve_features"])   # le candidat n'est jugé que sur SES fonctions
    qual = G.qualify_candidate(contract=cur, candidate_files={cible: content}, tests=[{"name": "syntaxe", "status": "PASS"}],
                               dependency_status={x: "AVAILABLE" for x in cur["dependencies"]}, conservation=conservation, expected_scope=cur["authorized_sources"])
    d = _dir(base, nom)
    prep = {"schema": "P1_ENGINEERING_PREPARATION_V1", "contract_sha256": cur["contract_sha256"], "revision": cur["revision"], "cible": cible,
            "candidate_sha256": _sha(content.encode("utf-8")), "obsidure_proposal_status": res.status, "proposal_validation_errors": errors,
            "patch_check": patch_check, "conservation": conservation, "qualification": qual, "candidate_content": content, **_AUTH}
    n = len(_journal(d, "preparations.jsonl")) + 1
    (d / f"preparation_{n:03d}.json").write_text(json.dumps(prep, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    e = _append(d, "preparations.jsonl", {"preparation": n, "contract_sha256": cur["contract_sha256"], "candidate_sha256": prep["candidate_sha256"], "qualification": qual["status"]})
    return {"status": "PREPARED_CANDIDATE_ONLY", "preparation": n, "obsidure": res.status, "patch_check": patch_check["status"], "qualification": qual["status"],
            "reasons": qual["reasons"], "candidate_sha256": prep["candidate_sha256"], "entry": e, **_AUTH}


def results(base: Path, nom: str) -> dict:
    d = _dir(base, nom)
    preps = _journal(d, "preparations.jsonl")
    return {"versions": len(versions(base, nom)), "historique_problemes": verify_history(base, nom), "affectations": assignments(base, nom),
            "preparations": preps, "derniere_qualification": preps[-1]["qualification"] if preps else None, "dossier": str(d), **_AUTH}
