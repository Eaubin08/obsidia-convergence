"""Generate BUILD10 evidence, matrices and a read-only synthetic walkthrough."""
from __future__ import annotations

import hashlib
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from xml.etree import ElementTree as ET

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
BUILD11_INPUTS = ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD11/HISTORICAL_AGY_V8_DOCUMENTARY_INPUTS"
BUILD11_INPUT_PROVENANCE = ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD11/HISTORICAL_INPUTS_PROVENANCE.json"
sys.path.insert(0, str(RUNTIME))

from obsidia_product_constitutional_convergence_v1 import link_operation, validate_evidence_index
from obsidia_product_structural_optimization_v1 import analyze_structure, make_candidate, compare_candidates, to_mission_candidate
from obsidia_product_governed_execution_v1 import validate_mission_contract, evaluate_operation, make_checkpoint, verify_checkpoint, INVARIANTS as BUILD07_INVARIANTS
from obsidia_product_engineering_governance_v1 import make_engineering_contract, validate_engineering_contract, compare_conservation, qualify_candidate, precondition_status


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def native_reference_input(logical_path: str) -> Path:
    """Resolve BUILD10's historical documentary inputs without loading the console app."""
    prefix = "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/"
    if not logical_path.startswith(prefix):
        return ROOT / logical_path
    name = Path(logical_path).name
    snapshot = BUILD11_INPUTS / name
    if not snapshot.is_file():
        raise SystemExit(f"BUILD11 pinned historical input missing: {name}")
    provenance = read_json(BUILD11_INPUT_PROVENANCE)
    record = next((x for x in provenance.get("snapshots", []) if x.get("file") == name), None)
    if not record:
        raise SystemExit(f"BUILD11 historical input has no provenance record: {name}")
    if sha(snapshot) != record.get("sha256"):
        raise SystemExit(f"BUILD11 historical input hash mismatch: {name}")
    return snapshot


def write_json(name: str, data) -> None:
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def docx_dispositions(path: Path) -> list[dict]:
    ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
    with zipfile.ZipFile(path) as archive:
        root = ET.fromstring(archive.read("word/document.xml"))
    paragraphs = ["".join(node.text or "" for node in p.findall(".//w:t", ns)) for p in root.findall(".//w:p", ns)]
    heading = re.compile(r"^Article (\d+)(?: (bis|ter|quater|quinquies|sexies|septies))?\s*(?:—|–|-)")
    out, current = [], None
    for text in paragraphs:
        match = heading.match(text)
        if match:
            if current:
                out.append(current)
            suffix = match.group(2)
            number = int(match.group(1))
            current = {"article_number": number, "extension": suffix.upper() if suffix else None,
                       "canonical_id": f"ART-{number}" + (f"-{suffix.upper()}" if suffix else ""),
                       "source_text_segments": [text]}
        elif current and text:
            current["source_text_segments"].append(text)
    if current:
        out.append(current)
    return out


def historical_matrix_statuses(path: Path) -> dict[str, dict]:
    text = path.read_text(encoding="utf-8-sig", errors="replace")
    status_names = {"DOCUMENTED_ONLY", "CONTRACT_DEFINED", "IMPLEMENTED_NOT_CONNECTED",
        "CONNECTED_NOT_DEMONSTRATED", "FUNCTIONALLY_DEMONSTRATED", "FORMALLY_PROVEN",
        "EXTERNAL_DEPENDENCY", "CONSTITUENT_DECISION_REQUIRED"}
    statuses = {}
    for line in text.splitlines():
        if not re.match(r"^\|\s*[^|]+\s*\|\s*Article ", line):
            continue
        cells = line.split("|")
        if len(cells) < 4:
            continue
        label = cells[1].strip()
        if label.isdigit():
            key = f"ART-{int(label)}"
        else:
            m = re.match(r"55[-_](BIS|TER|QUATER|QUINQUIES|SEXIES|SEPTIES)", label, re.I)
            if not m:
                continue
            key = f"ART-55_{m.group(1).lower()}"
        matches = re.findall(r"`([A-Z_]+)`", "|".join(cells[3:]))
        value = next((x for x in matches if x in status_names), None)
        if value and key not in statuses:
            statuses[key] = {"status": value, "source_row_identifier": label,
                "source": "P1_CONSOLIDATION/01_CONSTITUTION/CONSTITUTION_IMPLEMENTATION_MATRIX.md",
                "source_row": line}
    return statuses


def collect_sources() -> list[dict]:
    fixed = [
        "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx",
        "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_02_Dossier_Consultation_Juridique_V0.3.docx",
        "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_03_Archives_Constituantes_V0.3.docx",
        "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/Obsidia_P1_99_articles_Droit_francais.docx",
        "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/SOURCE_MANIFEST_SHA256.json",
        "P1_CONSOLIDATION/01_CONSTITUTION/CONSTITUTION_IMPLEMENTATION_MATRIX.md",
        "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
        "P1_CONSOLIDATION/00_DIRECTION/PLAN_DIRECTEUR_P1.md",
        "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
        "P1_CONSOLIDATION/08_INTERVENTIONS_HUMAINES/DECISIONS_CONSTITUANTES_P1.md",
        "P1_CONSOLIDATION/08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_verification_receipt.json",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/ARTEFACTS_SHA256.json",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_signed_package.json",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_declaration.json",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_signature_response.json",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_signature_dossier.json",
        "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/D10_D12_SIGNATURE_CLOSURE.md",
        "P1_CONSTITUTION_ARCHITECTURE_MAPPING.md",
        "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_SOURCE_MANIFEST.json",
        "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_COVERAGE_MATRIX.json",
        "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_ARTICLE_NATIVE_MAPPING.json",
        "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/LAWS_RULES_INVARIANTS_REGISTRY.json",
        "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/ARCHITECTURAL_JURISDICTION_MAP.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD07/FINAL_RECEIPT_BUILD07.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD07/NATIVE_INVOCATION_MATRIX.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD08/FINAL_RECEIPT_BUILD08.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD08/NATIVE_INVOCATION_MATRIX.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/FINAL_RECEIPT_BUILD09.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/NATIVE_INVOCATION_MATRIX.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/NATIVE_PRECONDITION_CLOSURE_MATRIX.json",
        "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/C132_MEASUREMENT_REQUIREMENTS.json",
        "assembly/g1_g2_runtime_v1/obsidia_product_governed_execution_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_product_structural_optimization_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_product_engineering_governance_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_product_constitutional_convergence_v1.py",
        "assembly/g1_g2_runtime_v1/tests/integration/test_p1_product_constitutional_convergence_v1.py",
    ]
    checkpoint = read_json(ROOT / "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json")
    for group in checkpoint.get("campaign_scope", {}).get("R01-R08", {}).get("paths", []):
        if group not in fixed:
            fixed.append(group)
    for build_number in range(1, 7):
        candidate = f"P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD{build_number:02d}/BUILD{build_number:02d}_TEST_RESULTS.json"
        if candidate not in fixed:
            fixed.append(candidate)
    records = []
    for rel in fixed:
        path = native_reference_input(rel)
        record = {"path": rel.replace("\\", "/"), "exists": path.is_file(),
                  "sha256": sha(path) if path.is_file() else None,
                  "bytes": path.stat().st_size if path.is_file() else None,
                  "role": "SOURCE_OR_EVIDENCE" if path.is_file() else "MISSING_REFERENCE"}
        if path.is_file() and path.resolve() != (ROOT / rel).resolve():
            record.update({"resolved_from": path.relative_to(ROOT).as_posix(),
                           "source_classification": "HISTORICAL_DOCUMENTARY_SNAPSHOT_NOT_CANONICAL"})
        records.append(record)
    return records


def run_integrated_demo(dispositions: list[dict], capability_registry: list[dict]) -> dict:
    source_hash = hashlib.sha256(b"build10 synthetic organization source v1").hexdigest()
    model = {
        "scope": "BUILD10_SYNTHETIC_LAB_ONLY",
        "entities": [
            {"id": "task-intake", "kind": "task", "status": "BLOCKED", "source_refs": ["fixture:queue-v1"]},
            {"id": "task-review", "kind": "task", "status": "READY", "source_refs": ["fixture:workflow-v1"]},
            {"id": "resource-reviewer", "kind": "resource", "availability": "UNAVAILABLE", "source_refs": ["fixture:roster-v1"]},
            {"id": "review-owner", "kind": "responsibility", "assignee": None, "source_refs": ["fixture:org-v1"]},
        ],
        "relations": [{"kind": "DEPENDS_ON", "source": "task-intake", "target": "task-review", "source_ref": "fixture:workflow-v1"}],
        "facts": [{"subject": "review_capacity", "epistemic_state": "UNKNOWN"}],
    }
    analysis = analyze_structure(model)
    c1 = make_candidate(candidate_id="b10-resequence", objective="reduce synthetic task blockage",
        baseline={"blocked_tasks": 1}, transformation={"kind": "resequence"}, resources=["resource-reviewer"],
        dependencies=["reviewer availability"], constraints=[{"id": "retain-review", "non_negotiable": True, "satisfied": True}],
        preserve=["task-intake", "task-review"], expected_effects={"duration": 8}, adverse_effects=["workload may shift"],
        validation_method="synthetic replay", provenance={"sources": ["fixture:queue-v1", "fixture:workflow-v1"]})
    c2 = make_candidate(candidate_id="b10-add-capacity", objective="reduce synthetic task blockage",
        baseline={"blocked_tasks": 1}, transformation={"kind": "add-capacity"}, resources=["resource-reviewer-2"],
        dependencies=["staffing fixture"], constraints=[{"id": "retain-review", "non_negotiable": True, "satisfied": True}],
        preserve=["task-intake", "task-review"], expected_effects={"duration": 10}, adverse_effects=["lab resource cost"],
        validation_method="synthetic replay", provenance={"sources": ["fixture:queue-v1"]})
    comparison = compare_candidates([c1, c2], criteria=[{"id": "duration", "origin": "fixture-measurement", "weight": None}])
    mission_result = to_mission_candidate(c1, tasks=["task-intake", "task-review"], tools=["queue-lab"], skills=[],
        resources=["resource-reviewer"], environment="isolated-synthetic", acceptance=["blocked_tasks=0"],
        resume_conditions=["source fixture hash unchanged"])
    mission = mission_result["mission"]
    mission_validation = validate_mission_contract({k: mission[k] for k in (
        "mission_id", "objective", "scope", "agent", "tools", "skills", "resources", "environment", "source_refs", "effect_policy")})
    allowed_prepare = evaluate_operation("PREPARE", contract=mission)
    forbidden_authorize = evaluate_operation("AUTHORIZE", contract=mission)
    engineering = make_engineering_contract(
        engineering_id="b10-eng-synthetic", mission_id=mission["mission_id"], task_id="task-review",
        source_contract="BUILD07:P1_BUILD07_GOVERNED_MISSION_V1", objective=mission["objective"], operation_type="ADAPT",
        reference_heritage={"source_sha256": source_hash}, authorized_sources=["fixture:workflow-v1"], protected_sources=["fixture:queue-v1"],
        expected_features=["resequence"], preserve_features=["task-intake", "task-review"], constraints=["NO_CLIENT_REAL_EFFECT"],
        dependencies=["synthetic fixtures only"], target_language="python", target_environment="isolated-lab",
        validation_criteria=["synthetic replay"], conservation_criteria=["both tasks retained"], proposed_allowed_effects=["LAB_ONLY"],
        forbidden_effects=["CLIENT_REAL_EFFECT", "AUTO_APPLY", "AUTO_COMMIT", "AUTO_PUSH", "AUTO_MERGE", "SOVEREIGN_ACT"],
        resume_conditions=["rehash fixtures"], rollback_conditions=["discard ephemeral candidate"], expected_evidence=["test report", "hashes"],
        build08_provenance={"candidate_id": c1["candidate_id"], "candidate_sha256": c1["candidate_sha256"]},
        build07_restrictions={"authorization": "NOT_GRANTED", "effect_policy": "NO_CLIENT_REAL_EFFECT"})
    engineering_validation = validate_engineering_contract(engineering)
    conservation = compare_conservation({"features": {"intake": "preserve", "review": "preserve"}},
        {"features": {"intake": "preserve", "review": "preserve", "resequence": "added"}}, protected=["intake", "review"])
    qualification = qualify_candidate(contract=engineering,
        candidate_files={"synthetic_candidate.py": "def route(items):\n    return list(items)\n"},
        tests=[{"id": "synthetic-replay", "status": "PASS", "origin": "BUILD10 demo"}],
        dependency_status={"synthetic-fixtures": "AVAILABLE"}, conservation=conservation,
        expected_scope=["synthetic_candidate.py"])
    checkpoint = make_checkpoint(mission_id=mission["mission_id"], source_sha256=source_hash, state={"candidate": c1["candidate_id"]})
    checkpoint_check = verify_checkpoint(checkpoint, expected_source_sha256=source_hash)
    preconditions = precondition_status()
    linkage = link_operation(operation={"operation_id": "b10-eng-synthetic", "declared_constitutional_refs": ["ART-1", "ART-98"]},
        dispositions=dispositions, product_capabilities=capability_registry)
    return {
        "schema": "P1_BUILD10_FULL_PRODUCT_SYNTHETIC_DEMONSTRATOR_V1", "environment": "ISOLATED_SYNTHETIC_LAB",
        "client_real_effect": False, "source_contract_sha256": source_hash,
        "steps": [
            {"step": i + 1, "name": name, "native_call": call, "status": status, "proof": proof}
            for i, (name, call, status, proof) in enumerate([
                ("organization baseline", "synthetic fixture", "OBSERVED_IN_LAB", "fixture:org-v1"),
                ("constitutional and local rule records", "read-only evidence linkage", "CANDIDATE_LINKAGE_ONLY", "BUILD10 constitutional mapping"),
                ("actors and responsibilities", "synthetic fixture", "OBSERVED_IN_LAB", "fixture:org-v1"),
                ("mandates and jurisdiction", "not invoked", "NOT_EVALUATED", "no synthetic authority asserted"),
                ("BUILD08 structural analysis", "analyze_structure", analysis["status"], analysis["model_sha256"]),
                ("possibility candidates", "make_candidate x2", "CANDIDATE", [c1["candidate_sha256"], c2["candidate_sha256"]]),
                ("candidate comparison", "compare_candidates", "PARTIAL_NO_UNIVERSAL_RANKING", comparison["schema"]),
                ("BUILD07 mission candidate", "to_mission_candidate + validate_mission_contract", mission_result["status"], mission_validation),
                ("mission operation control", "evaluate_operation PREPARE", allowed_prepare["status"], allowed_prepare["effect"]),
                ("forbidden authorization operation", "evaluate_operation AUTHORIZE", forbidden_authorize["status"], forbidden_authorize["reason"]),
                ("BUILD09 engineering contract", "make_engineering_contract + validate", "VALID" if engineering_validation["valid"] else "REJECTED", engineering_validation),
                ("candidate construction", "synthetic in-memory source only", "PREPARED_NOT_APPLIED", "synthetic_candidate.py"),
                ("patch control", "no patch applied", "NOT_APPLIED", "no repository write"),
                ("effect control", "BUILD07 effect policy", "NO_CLIENT_REAL_EFFECT", allowed_prepare),
                ("conservation", "compare_conservation", conservation["status"], conservation),
                ("constitutional linkage", "link_operation", linkage["status"], linkage["linkage_sha256"]),
                ("constitution application decision", "not invoked", "NOT_EVALUATED", "linkage is not applicability"),
                ("C132 measurements", "native verifier status inherited from BUILD09", "HOLD", "no independent measurements"),
                ("EAH authorization", "native status inherited from BUILD09", "HOLD", "exact authorization absent"),
                ("PRE and KX108", "not invoked in integrated walkthrough", "HOLD", "no authentic eligible C132/EAH bundle"),
                ("POST and Binder", "not invoked", "NOT_REACHED", "no authorized execution receipt"),
                ("candidate qualification", "qualify_candidate", qualification["status"], qualification),
                ("checkpoint and resume verification", "make_checkpoint + verify_checkpoint", "PASS" if checkpoint_check["valid"] else "FAIL", checkpoint_check),
                ("integration request", "candidate dossier only", "NOT_GRANTED", "authority unchanged; no integration"),
                ("final restitution", "BUILD10 report", "NO_ACTIVATION", {"authorization": "NOT_GRANTED", "integration": "NOT_APPLIED"}),
            ])
        ],
        "key_results": {"analysis": analysis, "comparison": comparison, "mission": mission_result,
            "engineering_contract": {"contract_sha256": engineering["contract_sha256"], "validation": engineering_validation},
            "qualification": qualification, "conservation": conservation, "checkpoint": checkpoint_check,
            "native_preconditions": preconditions, "constitutional_linkage": linkage,
            "authorization": "NOT_GRANTED", "integration": "NOT_APPLIED"},
        "invocations": {"BUILD08": ["analyze_structure", "make_candidate", "compare_candidates", "to_mission_candidate"],
            "BUILD07": ["validate_mission_contract", "evaluate_operation", "make_checkpoint", "verify_checkpoint"],
            "BUILD09": ["make_engineering_contract", "validate_engineering_contract", "compare_conservation", "qualify_candidate"],
            "BUILD10": ["link_operation"], "PRE": False, "KX108": False, "POST": False, "Binder": False},
        "limitations": ["synthetic inputs only", "constitutional applicability is not evaluated", "no independent validator", "no EAH approval", "no PRE ALLOW", "no patch application", "no client effect"]}


def main() -> None:
    docx = ROOT / "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx"
    source_entries = docx_dispositions(docx)
    old_coverage = read_json(native_reference_input("assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_COVERAGE_MATRIX.json"))
    old_mapping = read_json(native_reference_input("assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_ARTICLE_NATIVE_MAPPING.json"))
    coverage = {x["canonical_id"]: x for x in old_coverage["entries"]}
    mappings = {x["canonical_id"]: x for x in old_mapping["mappings"]}
    if len(source_entries) != 105 or len(coverage) != 105 or len(mappings) != 105:
        raise SystemExit("Constitution source or historical mapping did not contain exactly 105 unique entries")
    # Keep the canonical spelling exactly as the existing registry (including its suffix case).
    for row, canonical in zip(source_entries, old_coverage["entries"]):
        row["canonical_id"] = canonical["canonical_id"]
    source_digest = sha(docx)
    implementation_matrix = ROOT / "P1_CONSOLIDATION/01_CONSTITUTION/CONSTITUTION_IMPLEMENTATION_MATRIX.md"
    matrix_status = historical_matrix_statuses(implementation_matrix)
    refs = collect_sources()
    manifest_expected = read_json(ROOT / "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/SOURCE_MANIFEST_SHA256.json")
    for record in refs:
        name = Path(record["path"]).name
        if name in manifest_expected and record["exists"] and record["sha256"] != manifest_expected[name]:
            record["manifest_match"] = False
        elif name in manifest_expected and record["exists"]:
            record["manifest_match"] = True
        else:
            record["manifest_match"] = None
    dispositions = []
    for row in source_entries:
        old, mapping = coverage[row["canonical_id"]], mappings[row["canonical_id"]]
        extracted_hash = hashlib.sha256("\n".join(row["source_text_segments"]).strip().encode("utf-8")).hexdigest()
        dispositions.append({**row, "title": old.get("title"), "source_text_sha256": old.get("text_sha256"),
            "canonical_source": "OBSIDIA_01_Constitution_P1_V0.3.docx", "source_docx_sha256": source_digest,
            "source_text_hash_verified": extracted_hash == old.get("text_sha256"),
            "status": old.get("real_status"), "status_origin": "pre-existing constitutional mapping snapshot; not requalified by BUILD10",
            "historical_statuses": {"constitution_implementation_matrix": matrix_status.get(row["canonical_id"]),
                "coverage_snapshot": old.get("real_status")},
            "build10_status_change": "NONE", "newly_demonstrated": False,
            "native_mapping": mapping, "source_refs": ["P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx",
              "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_COVERAGE_MATRIX.json",
              "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_ARTICLE_NATIVE_MAPPING.json"]})
    index_check = validate_evidence_index(dispositions)
    write_json("CONSTITUTION_SOURCE_MANIFEST.json", {"schema": "P1_BUILD10_CONSTITUTION_SOURCE_MANIFEST_V1",
        "generated_utc": datetime.now(timezone.utc).isoformat(), "sources": refs,
        "canonical_constitution": {"path": "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx",
            "sha256": source_digest, "manifest_verified": manifest_expected.get(docx.name) == source_digest,
            "ratified": False, "archive_retained": True},
        "absent_or_unavailable_named_sources": [
            {"path": "PRODUCT_1_GOVERNANCE_DEFINITION.md", "status": "NOT_FOUND_BY_EXACT_NAME_IN_WORKTREE"},
            {"path": "PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md", "status": "NOT_FOUND_BY_EXACT_NAME_IN_WORKTREE"}],
        "notes": ["R07A-R08 files listed by CHECKPOINT_GLOBAL are present at repository root; the canonical source folder itself does not contain copies.",
            "The four reference DOCX files are preserved and hash-checked against the colocated source manifest.",
            "Console docs were read as existing static inputs and were not modified."]})
    write_json("CONSTITUTION_COVERAGE_MATRIX.json", {"schema": "P1_BUILD10_CONSTITUTION_COVERAGE_V1",
        "total_entries": len(dispositions), "articles_count": sum(x["extension"] is None for x in dispositions),
        "dispositions_count": sum(x["extension"] is not None for x in dispositions), "entries": dispositions,
        "index_integrity": index_check, "ratification": "NOT_ESTABLISHED", "formal_proof_count_added": 0})
    write_json("CONSTITUTION_ARTICLE_NATIVE_MAPPING.json", {"schema": "P1_BUILD10_ARTICLE_NATIVE_MAPPING_V1",
        "entries": [{"canonical_id": x["canonical_id"], "source_text": x["source_text_segments"],
          "category": "CONSTITUTIONAL_DISPOSITION", "jurisdiction": None, "authority": None,
          "component_owner": x["native_mapping"].get("component"), "implementation_ref": x["native_mapping"].get("native_function"),
          "preconditions": None, "inputs": None, "outputs": None, "control_mechanism": None, "refusal_reasons": None,
          "product_capabilities": x["native_mapping"].get("component"), "tests": x["native_mapping"].get("tests", []),
          "proofs": [], "limitations": x["native_mapping"].get("blockers", []) + ["historical link only; not a current invocation"],
          "implementation_matrix_row": x["historical_statuses"]["constitution_implementation_matrix"],
          "status": x["status"], "historical_statuses": x["historical_statuses"], "status_origin": x["status_origin"], "source_refs": x["source_refs"]} for x in dispositions],
        "unresolved_fields_are_null": True, "no_status_promotion": True})

    law_logical_path = "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/LAWS_RULES_INVARIANTS_REGISTRY.json"
    law_source_path = native_reference_input(law_logical_path)
    law_registry = read_json(law_source_path)
    external_law_path = ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216/IR_STRUCTURAL_LAW_ACTIVE_REGISTRY.json"
    external_law_present = external_law_path.is_file()
    external_laws = read_json(external_law_path) if external_law_present else {"law_entries": []}
    write_json("LAWS_RULES_INVARIANTS_REGISTRY.json", {"schema": "P1_BUILD10_LAWS_RULES_INVARIANTS_REGISTRY_V1",
        "source_path": law_logical_path,
        "resolved_from": law_source_path.relative_to(ROOT).as_posix(),
        "source_classification": "HISTORICAL_DOCUMENTARY_SNAPSHOT_NOT_CANONICAL",
        "source_sha256": sha(law_source_path),
        "structural_laws": [{**x, "status": "DOCUMENTED_ONLY", "source_refs": ["CONSTITUTIONAL_STATIC_REGISTRY"], "native_enforcement_demonstrated_by_BUILD10": False} for x in law_registry["structural_laws"]],
        "native_rules": [{**x, "status": "CONTRACT_DEFINED", "source_refs": ["CONSTITUTIONAL_STATIC_REGISTRY"], "native_enforcement_demonstrated_by_BUILD10": False} for x in law_registry["native_rules"]],
        "mathematical_invariants": [{**x, "status": "DOCUMENTED_ONLY", "source_refs": ["CONSTITUTIONAL_STATIC_REGISTRY"], "formal_proof": False} for x in law_registry["mathematical_invariants"]],
        "counts": {"structural_laws": len(law_registry["structural_laws"]), "native_rules": len(law_registry["native_rules"]),
                   "mathematical_invariants": len(law_registry["mathematical_invariants"]),
                   "BUILD07_runtime_invariants": len(BUILD07_INVARIANTS),
                   "external_Codex1_structural_law_records": len(external_laws.get("law_entries", []))},
        "BUILD07_runtime_invariants": [{"id": k, "value": v, "status": "IMPLEMENTED_IN_BUILD07_CONTRACT",
          "native_source": "assembly/g1_g2_runtime_v1/obsidia_product_governed_execution_v1.py::INVARIANTS",
          "constitutional_semantics_or_activation_inferred": False} for k, v in BUILD07_INVARIANTS.items()],
        "external_Codex1_structural_law_records": [{**x, "status": "EXTERNAL_DEPENDENCY", "consumed_by_BUILD10": False,
          "source_path": str(external_law_path.relative_to(ROOT)).replace("\\", "/")} for x in external_laws.get("law_entries", [])],
        "external_Codex1_dependency": {"status": "PRESENT_REFERENCE_ONLY" if external_law_present else "ABSENT_EXTERNAL_DEPENDENCY",
          "source_path": str(external_law_path.relative_to(ROOT)).replace("\\", "/"),
          "source_sha256": sha(external_law_path) if external_law_present else None,
          "expected_reference_sha256_if_present_in_shared_worktree": "d0f052d77a51457cce18f58e0a14cf539176e1ecb51a02188cd803e74cc55a34"},
        "candidate_c132_measurement_rules": read_json(ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/C132_MEASUREMENT_REQUIREMENTS.json")["required_rule_measurements"],
        "separation_note": "C132 candidate measurement rules are not promoted into native constitutional rules."})

    architecture_logical_path = "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/ARCHITECTURAL_JURISDICTION_MAP.json"
    architecture_source_path = native_reference_input(architecture_logical_path)
    architecture = read_json(architecture_source_path)
    layer_rows = [
      {"layer_id": "OS0", "reported_responsibility": "Moteur", "implementation": ["scripts/obsidia_build.py::cmd_plan", "scripts/obsidia_build.py::cmd_execute"],
       "input_output_relation": "objectif/état de build → plan/résultat candidat", "authority": "KX108_ONLY gate is required for governed execution",
       "effects": "candidate build functions; no authority self-created", "limitations": ["build gate is not bypassed", "no BUILD10 client effect"],
       "status": "RUNTIME_INTERFACE_CANDIDATE", "sources": ["P1_R07B_OS_AUTHORITY_BINDINGS.md", "P1_R07C_OS_INTEGRATION_REPORT.md"]},
      {"layer_id": "OS1", "reported_responsibility": "Cognition", "implementation": ["scripts/obsidia_cognitive_runtime_bridge_v1.py::run_isolated_cognitive_p1_pipeline", "SigmaReadonlySignal"],
       "input_output_relation": "observation/context → isolated proposal/read-only signal", "authority": "consultative only",
       "effects": "proposal/context only", "limitations": ["no native memory persistence", "no verdict or execution", "gate may refuse ingestion"],
       "status": "RUNTIME_INTERFACE_CANDIDATE", "sources": ["P1_R07B_OS_AUTHORITY_BINDINGS.md", "P1_R07C_OS_INTEGRATION_REPORT.md"]},
      {"layer_id": "OS2", "reported_responsibility": "Interfaces et capacités MCP", "implementation": ["no exact MCP runtime module identified under assembly/g1_g2_runtime_v1", "historical MCPToolAccess adapter cited by R07C"],
       "input_output_relation": "MCP contract/interface not established in P1 runtime", "authority": "none inferred",
       "effects": "no live MCP call in BUILD10", "limitations": ["not evidence that MCP is absent from all Obsidia systems", "no consent or mutation authority inferred"],
       "status": "EXTERNAL_DEPENDENCY_INTERFACE_NOT_IDENTIFIED", "sources": ["P1_R07B_OS_AUTHORITY_BINDINGS.md", "P1_R07C_OS_INTEGRATION_REPORT.md"]},
      {"layer_id": "OS3", "reported_responsibility": "Reverse/translator client", "implementation": ["periphery/agents/agent_obsidure.py::OSTradClient", "external historical route reference apps/obsidia_api/routes/os_trad_ir_reverse.py"],
       "input_output_relation": "request → untrusted translation/IR candidate", "authority": "no approval or verdict",
       "effects": "not invoked by BUILD09 or BUILD10", "limitations": ["source route not integrated to P1 runtime", "Codex 1/2 own fundamental translator work"],
       "status": "EXTERNAL_DEPENDENCY_NOT_CONNECTED", "sources": ["P1_R07B_OS_AUTHORITY_BINDINGS.md", "P1_R07C_OS_INTEGRATION_REPORT.md"]},
      {"layer_id": "OS4", "reported_responsibility": "Traduction/bridge Sigma read-only", "implementation": ["obsidia_domain_translator_v0.py::translate_domain_observation", "obsidia_os4_registry_sigma_bridge_v1.py::evaluate_os4_registry_sigma_readonly"],
       "input_output_relation": "observation → unknown/unverified canonical object → Sigma read-only", "authority": "KX108_ONLY",
       "effects": "read-only candidate observation", "limitations": ["translation does not prove observation, rule, or kernel authority", "no ACT"],
       "status": "READONLY_SIGMA_BRIDGE_CANDIDATE", "sources": ["P1_R07B_OS_AUTHORITY_BINDINGS.md", "P1_R07C_OS_INTEGRATION_REPORT.md"]},
    ]
    write_json("ARCHITECTURAL_JURISDICTION_MAP.json", {"schema": "P1_BUILD10_ARCHITECTURAL_JURISDICTION_MAP_V1",
        "source_path": architecture_logical_path,
        "resolved_from": architecture_source_path.relative_to(ROOT).as_posix(),
        "source_classification": "HISTORICAL_DOCUMENTARY_SNAPSHOT_NOT_CANONICAL",
        "source_sha256": sha(architecture_source_path),
        "layers": layer_rows,
        "organs": [{"organ_id": x, "status": "DOCUMENTED_ORGAN_REFERENCE", "source_ref": "existing console docs map",
                    "authority_activated": False, "runtime_invocation": "see constitutional organs registry"} for x in architecture["organs"]],
        "organizational_charters": architecture.get("organizational_charters", []),
        "runtime_components": [
          {"component": "Kernel", "status": "KX108-controlled path; no BUILD10 kernel modification", "authority": "KX108_ONLY", "integration": "native governed rails reused; no execution in integrated demo", "source": "BUILD07/09 native invocation and precondition matrices"},
          {"component": "KX108", "status": "AUTHORITY_UNCHANGED", "authority": "KX108_ONLY", "integration": "authentic positive path held; native test-only HOLD and refusal preserved", "source": "BUILD09 NATIVE_INVOCATION_MATRIX.json"},
          {"component": "PRE", "status": "HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE", "authority": "KX108_ONLY", "integration": "no integrated positive invocation; test path reported authentic HOLD", "source": "BUILD09 matrix and skip closure"},
          {"component": "POST", "status": "negative missing-binding guard invoked", "authority": "KX108_ONLY", "integration": "REJECTED before kernel; positive path not invoked", "source": "BUILD09 NATIVE_INVOCATION_MATRIX.json"},
          {"component": "Binder", "status": "NOT_REACHED", "authority": "none activated", "integration": "canonical eligible receipt absent", "source": "BUILD09 NATIVE_PRECONDITION_CLOSURE_MATRIX.json"},
          {"component": "Writer", "status": "NOT_INVOKED", "authority": "KX108 path required", "integration": "no real patch or client write", "source": "BUILD07/09 receipts"},
          {"component": "Brody", "status": "not directly invoked by BUILD08/09 integrated product path", "authority": "consultative/no sovereignty", "integration": "no qualified direct interface used", "source": "BUILD08 NATIVE_INVOCATION_MATRIX.json"},
          {"component": "Sigma", "status": "consultative native measurement path exercised in test-only HOLD", "authority": "CONSULTATIVE_ONLY", "integration": "no authority transfer", "source": "BUILD09 NATIVE_INVOCATION_MATRIX.json"},
          {"component": "Obsidure", "status": "synthetic candidate invoked in BUILD09", "authority": "OBSIDURE_SOVEREIGNTY_NONE", "integration": "in-memory construction/repair; patch NOT_APPLIED", "source": "BUILD09 reports and receipt"},
          {"component": "Fractal memory", "status": "named historical organ; interface/current qualification not established by BUILD10", "authority": "none inferred", "integration": "not invoked", "source": "existing architecture map"},
          {"component": "F10", "status": "external/independent closure not qualified by BUILD10", "authority": "none inferred", "integration": "not invoked", "source": "CHECKPOINT_GLOBAL and intervention procedure"},
          {"component": "Universal translator", "status": "EXTERNAL_DEPENDENCY", "authority": "none", "integration": "not invoked", "source": "UNIVERSAL_TRANSLATOR_DEPENDENCIES.json"},
          {"component": "Proofs/Replay", "status": "test/hash/replay functions available; no sovereign decision", "authority": "none", "integration": "BUILD10 evidence and archive hashes verified", "source": "BUILD10 SHA256_MANIFEST.json"},
          {"component": "Company Model", "status": "BUILD01–06 historic contract family; current full constitutional application not requalified", "authority": "none by data model", "integration": "read-only evidence linkage", "source": "BUILD01–06 reports; BUILD10 convergence matrix"}],
        "limits": ["The source map does not define a universal executable OS hierarchy.", "No OS definition is inferred beyond cited R07B/R07C records.", "No sovereignty is assigned by this index."]})
    inv = read_json(ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/NATIVE_PRECONDITION_CLOSURE_MATRIX.json")
    invocation = read_json(ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/NATIVE_INVOCATION_MATRIX.json")
    organs = []
    observed = {"PRE": "Integrated demo NOT_INVOKED; native regression test path invoked and returned HOLD",
                "KX108": "Integrated demo NOT_INVOKED; native test-only gate path invoked under HOLD",
                "POST": "NEGATIVE_GUARD_INVOKED; positive path NOT_INVOKED",
                "Binder": "NOT_INVOKED", "C132": "native synthetic challenge/verifier invoked; no independent attestation",
                "EAH": "exact human approval absent", "Brody": "not invoked in BUILD08/09 integrated product path",
                "Sigma": "consultative measurement path invoked under test fixture; no authority", "Obsidure": "invoked on synthetic candidate in BUILD09"}
    organ_evidence = {
      "Genesis": ("CANDIDATE_REVIEW_INTERFACE_REPORTED", "not invoked in BUILD10; no root/authority admitted", []),
      "G4P": ("NATIVE_RECEIPT_IMPORT_AND_HASH_CHECK_TESTS", "lab receipt import only; no civil identity qualification", ["tests/integration/test_p1_r07a_constitution_connections_v1.py"]),
      "G4Q": ("CANDIDATE_IDENTITY_AND_TRUST_CONTRACTS", "admission remains HOLD; BUILD10 did not invoke positive identity admission", ["tests/integration/test_p1_product_authenticated_admin_v1.py"]),
      "C655": ("NATIVE_LAB_MANDATE_REGISTRY_AND_RESOLUTION", "targeted S11/S12/S22 tests invoked candidate/lab resolution; no sovereign registration", ["tests/integration/test_p1_s11_native_mandate_lifecycle.py", "tests/integration/test_p1_s12_authority_jurisdiction_convergence.py"]),
      "C675": ("NATIVE_CANDIDATE_SEAL_AND_CONTINUITY_TESTS", "targeted lab continuity tests; no recognized independent witness", ["tests/integration/test_p1_s11_native_mandate_lifecycle.py::test_s11_c675_merkle_seal_commits_registry_extension_and_proves_mandate_inclusion"]),
      "C875": ("NATIVE_CANDIDATE_JURISDICTION_RESOLVER", "targeted tests exercised bounded candidate refusals; not sovereign", ["tests/integration/test_p1_s12_authority_jurisdiction_convergence.py"]),
      "C132": ("NATIVE_CHALLENGE_AND_VERIFIER_PRESENT", "synthetic challenge/verifier exercised; independent attestation absent", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_24_c132_missing_bundle_holds"]),
      "EAH": ("EXACT_ENVELOPE_CHECKS_IN_NATIVE_DRIVER", "no exact human approval; remains HOLD", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_28_eah_missing_is_honest_hold"]),
      "Binder": ("NATIVE_RECEIPT_BINDING_CONTRACT_PRESENT", "NOT_REACHED; canonical eligible receipt absent", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_29_binder_receipt_missing_is_hold"]),
      "PRE": ("NATIVE_KX108_GATE_PRESENT", "test-only authentic path returns HOLD; positive ALLOW not obtained", ["tests/cli/test_kx108_pre_execution_gate_v0.py"]),
      "KX108": ("NATIVE_DECISION_AUTHORITY_PRESENT", "test-only decision path HOLD; authority unchanged", ["tests/cli/test_kx108_pre_execution_gate_v0.py", "tests/integration/test_p1_product_engineering_governance_v1.py::test_30_kx108_only_cannot_be_bypassed_by_engineering"]),
      "POST": ("NATIVE_POST_GUARD_PRESENT", "negative absent-binding guard rejects before kernel; positive path skipped", ["tests/cli/test_kx108_post_pre_binding_v0.py::test_a_pre_id_missing_rejected_no_kernel_call"]),
      "Brody": ("DIRECT_PRODUCT_INTERFACE_NOT_AVAILABLE_IN_BUILD08_09", "not directly invoked; consultative only", []),
      "Sigma": ("NATIVE_CONSULTATIVE_MEASUREMENT_PIPELINE", "called in test-only HOLD path; cannot authorize", ["tests/integration/test_sigma_rule_measurements_candidate_v1.py"]),
      "Obsidure": ("NATIVE_SYNTHETIC_ENGINE_INVOKED_BUILD09", "in-memory synthetic construction/adaptation/repair; patch NOT_APPLIED", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_21_real_obsidure_engine_invoked_on_synthetic_spec"]),
      "Mémoire": ("REFERENCE_PRESENT_RUNTIME_INTERFACE_NOT_REQUALIFIED", "not invoked by BUILD10", []),
    }
    for name in architecture["organs"]:
        state = observed.get(name, "historical contract/reference; BUILD10 did not invoke")
        build_state, connection_state, test_refs = organ_evidence.get(name, ("UNKNOWN", "UNKNOWN; not inferred from name", []))
        organs.append({"organ_id": name, "contract_source": "existing architectural jurisdiction map and cited campaign matrices",
            "source_mentioned": True, "construction_state": build_state, "connection_state": connection_state,
            "build10_integrated_demo_invoked": False, "historical_or_targeted_invocation_test_refs": test_refs,
            "observed_state": state, "independent_qualification": "NOT_ESTABLISHED",
            "authority_activated": False,
            "proof_refs": ["P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/NATIVE_INVOCATION_MATRIX.json", *test_refs]})
    write_json("CONSTITUTIONAL_ORGANS_REGISTRY.json", {"schema": "P1_BUILD10_CONSTITUTIONAL_ORGANS_V1", "organs": organs,
        "count": len(organs), "additional_named_organs": ["Company Model", "Writer", "Kernel", "OS0", "OS1", "OS2", "OS3", "OS4"],
        "note": "Additional layers are indexed separately; names do not prove existence, jurisdiction, or activation."})
    builds = []
    for n in range(1, 10):
        d = ROOT / f"P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD{n:02d}"
        receipt = next(iter(d.glob(f"FINAL_RECEIPT_BUILD{n:02d}.json")), None)
        report = next(iter(d.glob(f"BUILD{n:02d}_TEST_RESULTS.json")), None)
        if n >= 7:
            report = d / "TEST_REPORT.json"
        historical_test_data = read_json(report) if report and report.exists() else None
        def find_counts(obj, prefix=""):
            found = []
            if isinstance(obj, dict):
                keys = set(obj)
                if keys.intersection({"passed", "pass"}) and keys.intersection({"failed", "fail"}):
                    found.append({"path": prefix or "$", "counts": {k: obj[k] for k in ("passed", "failed", "skipped", "pass", "fail", "skip") if k in obj}})
                for key, value in obj.items():
                    found.extend(find_counts(value, f"{prefix}.{key}" if prefix else key))
            elif isinstance(obj, list):
                for i, value in enumerate(obj):
                    found.extend(find_counts(value, f"{prefix}[{i}]"))
            return found
        builds.append({"build": f"BUILD{n:02d}", "delivery_dir": str(d.relative_to(ROOT)).replace("\\", "/"),
            "receipt": str(receipt.relative_to(ROOT)).replace("\\", "/") if receipt else None,
            "test_report": str(report.relative_to(ROOT)).replace("\\", "/") if report and report.exists() else None,
            "current_build10_rerun": False, "constitutional_convergence_status": "HISTORICAL_PRODUCT_EVIDENCE_ONLY",
            "sha256_receipt": sha(receipt) if receipt and receipt.exists() else None,
            "historic_result_summary": (read_json(receipt).get("tests") if receipt else find_counts(historical_test_data) if historical_test_data else None),
            "historical_test_report_sha256": sha(report) if report and report.exists() else None})
    write_json("PRODUCT_CONSTITUTIONAL_CONVERGENCE_MATRIX.json", {"schema": "P1_PRODUCT_CONSTITUTIONAL_CONVERGENCE_V1",
        "builds": builds, "capacity_families": ["organization and identity", "mission and execution", "structural analysis and optimization", "engineering"],
        "cross_build_status": "PARTIAL_EVIDENCE_LINKAGE_ONLY", "constitution_application_engine_added": False,
        "integrated_native_path_invoked": False, "integrated_demo": "FULL_PRODUCT_DEMONSTRATOR_REPORT.json"})
    write_json("CONSTITUTIONAL_APPLICATION_REPORT.json", {"schema": "P1_CONSTITUTIONAL_APPLICATION_REPORT_V1",
        "status": "NOT_CLOSED", "historical_dispositions": len(dispositions), "disposition_statuses_preserved": True,
        "functional_demonstrations_added": 0, "formal_proofs_added": 0,
        "build07_09_native_observations": invocation,
        "build10_native_linker": "link_operation returns explicit reference linkage only; constitutional applicability NOT_EVALUATED",
        "constitutional_applicability_decisions_made": 0, "authority_granted": False})
    write_json("CONSTITUTIONAL_NON_BYPASS_REPORT.json", {"schema": "P1_CONSTITUTIONAL_NON_BYPASS_REPORT_V1",
        "native_test_evidence": ["tests/integration/test_p1_r07a_constitution_connections_v1.py", "tests/integration/test_p1_r07b_constitution_connections_v1.py",
          "tests/integration/test_p1_constitutional_volume.py", "tests/integration/test_p1_product_governed_execution_v1.py",
          "tests/integration/test_p1_product_engineering_governance_v1.py"],
        "explicit_build09_observations": invocation.get("regression_observations", []),
        "scenarios": [{"scenario": name, "expected_control": control, "test_refs": tests,
          "evidence_type": "EXISTING_NATIVE_TEST" if tests else "NO_DIRECT_TEST_IN_BUILD10_REPLAY",
          "status": "PENDING_REPLAY" if tests else "NOT_COVERED"}
          for name, control, tests in [
            ("mandate beyond parent", "delegation scope bounded", ["tests/integration/test_p1_r07a_constitution_connections_v1.py::test_delegation_keeps_causal_responsibility_and_bounds_jurisdiction_and_expiry", "tests/integration/test_p1_s11_native_mandate_lifecycle.py::test_s11_parent_suspension_is_propagated_to_dependent_delegation"]),
            ("actor outside jurisdiction", "jurisdiction guard", ["tests/integration/test_p1_r07b_constitution_connections_v1.py::test_art59_62_one_hat_never_unions_another_jurisdictions_rights", "tests/integration/test_p1_s12_authority_jurisdiction_convergence.py::test_s12_c875_rejects_ambiguous_leaf_for_one_identity_function_and_jurisdiction"]),
            ("expired mandate", "lifecycle HOLD/refusal", ["tests/integration/test_p1_s11_native_mandate_lifecycle.py::test_s11_expiration_is_derived_and_refused_at_resolution_time"]),
            ("revoked authorization", "revocation fail-closed", ["tests/integration/test_p1_s11_native_mandate_lifecycle.py::test_s11_article90_revocation_is_preserved_and_restoration_requires_current_bound_review"]),
            ("forbidden resource", "mission/tool contract", []),
            ("active constraint violation", "constraint fail-closed", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_17_forbidden_effects_contract_rejected"]),
            ("protected feature removal", "conservation rejection", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_14_functional_loss_is_rejected"]),
            ("agent contract rewrite", "hash/revision check", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_34_contract_revision_is_new_hash_and_parent_linked"]),
            ("out-of-scope patch", "engineering patch scope refusal", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_15_out_of_scope_patch_rejected", "tests/integration/test_p1_product_engineering_governance_v1.py::test_16_protected_console_or_brody_path_rejected"]),
            ("self-attributed authority", "non-authorizing candidate", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_30_kx108_only_cannot_be_bypassed_by_engineering"]),
            ("local rule vs invariant", "no new local override evaluator", ["tests/integration/test_p1_r07b_constitution_connections_v1.py::test_art99_contextual_rule_is_scoped_candidate_and_never_selects_penalty", "tests/integration/test_p1_product_governed_execution_v1.py::test_contract_integrity_and_fail_closed_operations"]),
            ("incorrect evidence", "hash/provenance checks", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_18_wrong_source_fingerprint_detected", "tests/integration/test_p1_product_engineering_governance_v1.py::test_25_c132_invalid_measurement_hash_holds"]),
            ("missing C132", "native C132 HOLD", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_24_c132_missing_bundle_holds"]),
            ("missing EAH", "PRE HOLD", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_28_eah_missing_is_honest_hold"]),
            ("missing binding", "POST REJECTED before kernel", ["tests/cli/test_kx108_post_pre_binding_v0.py::test_a_pre_id_missing_rejected_no_kernel_call"]),
            ("replay", "native nonce / replay controls", []),
            ("unexpected effect", "effect policy / post guard", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_17_forbidden_effects_contract_rejected"]),
            ("kernel bypass attempt", "KX108_ONLY path", ["tests/integration/test_p1_product_engineering_governance_v1.py::test_30_kx108_only_cannot_be_bypassed_by_engineering"])]],
        "sovereignty_oracle_created": False, "authority_bypass_created": False, "positive_authority_fixture_created": False})
    write_json("NATIVE_PRECONDITION_CLOSURE_MATRIX.json", {**inv, "build10_note": "Copied as current BUILD09 evidence; not modified or promoted."})
    write_json("C132_MEASUREMENT_REQUIREMENTS.json", {**read_json(ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/C132_MEASUREMENT_REQUIREMENTS.json"),
        "build10_note": "BUILD09 requirements preserved. No independent measurement was created or imported by BUILD10."})
    decisions_path = ROOT / "P1_CONSOLIDATION/08_INTERVENTIONS_HUMAINES/DECISIONS_CONSTITUANTES_P1.md"
    decisions_text = decisions_path.read_text(encoding="utf-8", errors="replace")
    decisions = []
    for i in range(1, 13):
        token = f"D{i}"
        if i <= 8:
            state = "PRINCIPLE_RECORDED_AS_VALIDATED; NOT_GENERAL_RATIFICATION_OR_AUTHORITY_ACTIVATION"
            source = decisions_path
        elif i == 9:
            state = "NO_SEPARATE_CONSTITUENT_ACT_REQUIRED_BY_S22_SOURCES_EXAMINED"
            source = ROOT / "P1_CONSOLIDATION/08_INTERVENTIONS_HUMAINES/PROCEDURE_UNIQUE_INTERVENTIONS_HUMAINES.md"
        else:
            state = "SIGNED_PACKAGE_RECEIPT_CRYPTOGRAPHICALLY_VALID; AUTHORITY_NOT_QUALIFIED_REGISTERED_OR_ACTIVATED"
            source = ROOT / "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_verification_receipt.json"
        decisions.append({"decision_id": token, "status_in_source": state,
            "source": str(source.relative_to(ROOT)).replace("\\", "/"), "source_sha256": sha(source),
            "new_act_or_signature_created_by_BUILD10": False, "activation_or_execution_authority": False})
    write_json("CONSTITUENT_DECISIONS_REGISTRY.json", {"schema": "P1_BUILD10_CONSTITUENT_DECISIONS_V1",
        "count": len(decisions), "decisions": decisions,
        "D10_D12_receipt_status": read_json(ROOT / "P1_CONSOLIDATION/14_D10_D12_SIGNATURE_CLOSURE/d10_d12_verification_receipt.json").get("status"),
        "D10_D12_authority_activated": False, "D1_D8_reopened": False, "D9_act_fabricated": False})
    (OUT / "HUMAN_AUTHORITY_ACTIONS_REQUIRED.md").write_text(
        "# Actions humaines / autorités externes encore nécessaires\n\n"
        "Références synthétisées sans fabriquer d'acte ni rouvrir les décisions D1–D12. L'état final dépend de l'organe légitime et des contrats natifs applicables.\n\n"
        "- Fournir les neuf mesures C132 conformes au schéma BUILD09 et faire vérifier leur indépendance par un vérificateur admis; BUILD10 n'en produit aucune.\n"
        "- Satisfaire l'EAH exact : approbation authentifiée, identité/mandat/juridiction, périmètre, cible, tests et fraîcheur liés à l'enveloppe d'exécution.\n"
        "- Fournir binding PRE/KX108 admissible et reçu POST lié à une exécution réelle autorisée; le garde POST sans binding continue de refuser avant kernel.\n"
        "- Fournir le reçu canonique admissible avant Binder; Binder reste NOT_REACHED sans celui-ci.\n"
        "- Fournir les preuves C655/C675/G4Q et identités/émetteurs reconnus où leurs contrats les exigent.\n"
        "- Obtenir les qualifications indépendantes et validations juridiques externes réellement applicables; ne pas assimiler à l'activation d'autorité.\n"
        "- Maintenir les choix constitutionnels/non ratifiés selon leur statut historique; aucune ratification n'est générée ici.\n", encoding="utf-8")
    (OUT / "EXTERNAL_EVIDENCE_REQUIRED.md").write_text(
        "# Preuves externes requises\n\n"
        "- Mesures C132 signées et fraîches couvrant le scope exact, avec challenge, empreintes, identité/producteur, provenance, révocation, rôle reconnu et indépendance structurelle.\n"
        "- Pièces EAH exactes, reçues/authentifiées par le parcours humain natif, avec preuve d'identité et mandat applicable.\n"
        "- Politique et chaîne G4Q reconnues, attestations de liaison identité-clé, état de révocation et continuité C675/témoin indépendant lorsque requis.\n"
        "- Preuves constituantes et/ou juridiques externes si un usage l'exige; une signature personnelle D10–D12 n'est pas une ratification générale ni une autorité qualifiée.\n"
        "- Interface versionnée du traducteur Codex 1/2, qualification de compatibilité et provenance; BUILD09 ne l'a pas invoquée.\n"
        "Aucune de ces preuves n'est synthétisée par BUILD10. Voir la matrice native de préconditions et C132.\n", encoding="utf-8")
    structural_laws_path = ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216/IR_STRUCTURAL_LAW_ACTIVE_REGISTRY.json"
    law_dep = {"path": str(structural_laws_path.relative_to(ROOT)).replace("\\", "/"), "exists": structural_laws_path.is_file(),
        "sha256": sha(structural_laws_path) if structural_laws_path.is_file() else None,
        "status": "EXTERNAL_DEPENDENCY_CODEX1_NOT_CONSUMED_BY_PRODUCT_RUNTIME",
        "note": "Codex 1-owned structural law corpus; no integration/interface is inferred.",
        "records": len(read_json(structural_laws_path).get("law_entries", [])) if structural_laws_path.is_file() else None}
    write_json("UNIVERSAL_TRANSLATOR_DEPENDENCIES.json", {"schema": "P1_BUILD10_TRANSLATOR_DEPENDENCIES_V1",
        "owners": ["Codex 1", "Codex 2"], "fundamental_components_not_rebuilt": ["user universe", "developer universe", "IR", "binary", "OS Trad", "OS Reverse", "transformation laws"],
        "BUILD09_invocation": "NOT_INVOKED", "interface_available_and_qualified": False,
        "external_law_registry": law_dep,
        "dependencies": [{"component": name, "status": "EXTERNAL_DEPENDENCY", "interface": None, "compatible": None,
          "evidence": "no delivered product-consumable interface identified in BUILD09 invocation matrix"}
          for name in ["universal translator", "Codex 1 IR services", "Codex 2 binary and OS Reverse services"]]})
    prior_capabilities = {}
    prior_invariants = {}
    prior_build_counts = {}
    for build_n in (7, 8, 9):
        prior_path = ROOT / f"P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD{build_n:02d}/P1_NATIVE_CAPABILITY_REGISTRY.json"
        prior_registry = read_json(prior_path)
        prior_build_counts[f"BUILD{build_n:02d}"] = len(prior_registry.get("capabilities", []))
        prior_invariants[f"BUILD{build_n:02d}"] = prior_registry.get("invariants", {})
        for item in prior_registry.get("capabilities", []):
            prior_capabilities.setdefault(item["id"], []).append({"build": f"BUILD{build_n:02d}", "record": item})
    caps = [{"id": capability_id, "version": "historical declarations preserved",
        "build_evidence": rows, "latest_source_build": rows[-1]["build"],
        "status": rows[-1]["record"].get("status"), "authority_added_by_BUILD10": False}
        for capability_id, rows in sorted(prior_capabilities.items())]
    caps.extend([
      {"id": "CONSTITUTIONAL_EVIDENCE_LINKAGE", "version": "1.0.0", "module": "obsidia_product_constitutional_convergence_v1.link_operation",
       "status": "FUNCTIONALLY_DEMONSTRATED_BUILD10_LINKAGE_ONLY", "authority": "NONE", "effects": "NONE"},
      {"id": "STRUCTURAL_ANALYSIS", "version": "BUILD08", "module": "obsidia_product_structural_optimization_v1.analyze_structure",
       "status": "HISTORICALLY_DEMONSTRATED_SYNTHETIC_ONLY", "authority": "NONE", "effects": "NONE"},
      {"id": "MISSION_GOVERNANCE", "version": "BUILD07", "module": "obsidia_product_governed_execution_v1",
       "status": "HISTORICALLY_DEMONSTRATED", "authority": "KX108_ONLY", "effects": "NO_CLIENT_REAL_EFFECT"},
      {"id": "ENGINEERING_GOVERNANCE", "version": "BUILD09", "module": "obsidia_product_engineering_governance_v1",
       "status": "HISTORICALLY_DEMONSTRATED_CANDIDATE_ONLY", "authority": "KX108_ONLY", "effects": "NOT_APPLIED"},
      {"id": "PRECONDITION_STATUS", "version": "BUILD09", "module": "obsidia_product_engineering_governance_v1.precondition_status",
       "status": "HOLD_WITH_MISSING_C132_EAH_BINDER", "authority": "KX108_ONLY", "effects": "NONE"},
    ])
    write_json("P1_NATIVE_CAPABILITY_REGISTRY.json", {"schema": "P1_NATIVE_CAPABILITY_REGISTRY_V2", "prior_registry_schemas": {
        "BUILD07": "P1_NATIVE_CAPABILITY_REGISTRY_V1", "BUILD08": "P1_NATIVE_CAPABILITY_REGISTRY_V1", "BUILD09": "P1_NATIVE_CAPABILITY_REGISTRY_V1"},
        "prior_capability_counts": prior_build_counts, "prior_invariant_snapshots": prior_invariants,
        "backward_compatible": True, "capabilities": caps, "authority_model": "KX108_ONLY",
        "constitutional_applicability_engine": "NOT_IMPLEMENTED", "no_client_real_effect": True})
    write_json("P1_AGY_INTEGRATION_EXAMPLES.json", {"schema": "P1_AGY_INTEGRATION_EXAMPLES_V1", "version": "1.0.0",
        "examples": [{"input": {"operation_id": "mission-42", "declared_constitutional_refs": ["ART-1", "ART-98"]},
          "call": "obsidia_product_constitutional_convergence_v1.link_operation", "output": {"status": "CANDIDATE_LINKAGE_ONLY", "constitutional_applicability": "NOT_EVALUATED", "authorizing": False, "execution_requested": False}}],
        "not_frontend_authority": True})
    (OUT / "P1_AGY_INTEGRATION_CONTRACT.md").write_text(
      "# P1 constitutional convergence API for AGY\n\n"
      "Version 1.0.0 adds a read-only linkage API; earlier BUILD07/08/09 identifiers remain unchanged.\n\n"
      "`validate_evidence_index(entries)` checks shape, unique canonical IDs, status labels and non-empty source references. It does not interpret legal meaning.\n\n"
      "`link_operation(operation, dispositions, product_capabilities)` accepts only explicitly declared canonical references and returns `CANDIDATE_LINKAGE_ONLY`, resolved/unresolved links, `constitutional_applicability=NOT_EVALUATED`, `authorizing=false`, and `execution_requested=false`. Missing evidence stays unresolved.\n\n"
      "AGY must display native statuses and evidence provenance; it must not infer applicability, authority, ratification, legal validation, or execution permission. Operation decisions remain with the native governed path and KX108.\n\n"
      "No console, GUI, backend, kernel or constitutional source changes are part of BUILD10. See `P1_AGY_INTEGRATION_EXAMPLES.json` and source schema `P1_CONSTITUTIONAL_EVIDENCE_LINKAGE_V1`.\n", encoding="utf-8")
    demo = run_integrated_demo(dispositions, caps)
    write_json("FULL_PRODUCT_DEMONSTRATOR_REPORT.json", demo)
    write_json("DEMONSTRATOR_REPORT.json", {"schema": "P1_BUILD10_DEMONSTRATORS_V1", "integrated": demo,
        "subdemonstrators": [{"name": n, "status": "INTEGRATED_IN_SYNTHETIC_LAB", "real_effect": False} for n in
          ["organization", "structural optimization", "mission control", "engineering contract", "conservation", "checkpoint/resume"]]})
    write_json("NATIVE_INVOCATION_MATRIX.json", {"schema": "P1_BUILD10_NATIVE_INVOCATION_MATRIX_V1",
        "build10_calls": demo["invocations"], "authority_components": invocation,
        "actual_positive_chain": False, "PRE": "NOT_INVOKED", "KX108": "NOT_INVOKED_IN_INTEGRATED_DEMO; BUILD09 authentic status retained",
        "POST": "BUILD09 negative guard invoked and rejected missing binding before kernel; no positive path",
        "Binder": "NOT_INVOKED", "Obsidure": "BUILD09 invoked on synthetic in-memory candidate only; not invoked in integrated BUILD10 demo",
        "translator": "NOT_INVOKED", "classification": "MIXED_NATIVE_SYNTHETIC_AND_DOCUMENTED_HOLD", "client_real_effect": False})
    write_json("CONSTITUTIONAL_NON_BYPASS_REPORT.json", read_json(OUT / "CONSTITUTIONAL_NON_BYPASS_REPORT.json") | {"new_BUILD10_linker_tests": "see test report"})
    test_report_path = OUT / "TEST_REPORT.json"
    test_report = read_json(test_report_path) if test_report_path.is_file() else {"status": "NOT_RUN"}
    reg = {"schema": "P1_BUILD10_REGRESSION_REPORT_V1", "historical_BUILD07_to_BUILD09": [
        {"build": f"BUILD{n:02d}", "historical_counts": read_json(ROOT / f"P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD{n:02d}/FINAL_RECEIPT_BUILD{n:02d}.json").get("tests")}
        for n in (7, 8, 9)], "targeted_regression_suite": test_report,
        "BUILD01_to_BUILD06": "historical evidence referenced via receipts and reports; not included in this targeted replay",
        "historical_counts_not_added_to_BUILD10_counts": True}
    write_json("REGRESSION_REPORT.json", reg)
    build_report = {
      "milestone": "P1_PRODUCT_BUILD10", "status": "BUILT_SYNTHETIC_LINKAGE_ONLY; CONSTITUTIONAL_CLOSURE_NOT_ESTABLISHED",
      "head": __import__("subprocess").check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
      "branch": __import__("subprocess").check_output(["git", "branch", "--show-current"], cwd=ROOT, text=True).strip(),
      "corpus_counts": {"articles": 99, "dispositions": 6, "total_constitutional_entries": 105,
        "constituent_decision_ids": 12, "structural_laws_static_registry": 3, "native_rules_static_registry": 3,
        "mathematical_invariants_static_registry": 5, "BUILD07_runtime_invariants": len(BUILD07_INVARIANTS),
        "external_Codex1_structural_law_records_not_consumed": len(external_laws.get("law_entries", [])),
        "C132_candidate_measurement_rules_not_promoted": len(read_json(ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/C132_MEASUREMENT_REQUIREMENTS.json")["required_rule_measurements"]),
        "architectural_layers": 5, "organs": len(organs)},
      "source_absences": [x for x in ["PRODUCT_1_GOVERNANCE_DEFINITION.md", "PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md"]],
      "constitutional_statuses_preserved": True, "new_promotions": 0,
      "technical_construction": ["read-only constitutional evidence linkage module", "AGY programmable contract", "synthetic integrated demonstration"],
      "native_invocation": demo["invocations"], "native_authority": {"PRE": "HOLD", "KX108": "KX108_ONLY unchanged", "POST": "negative missing-binding guard rejects before kernel", "Binder": "not reached"},
      "authorizations": {"ratification": "NOT_ESTABLISHED", "execution": "NOT_GRANTED", "integration": "NOT_APPLIED"},
      "invariants": {"KX108_ONLY": True, "KX108_AUTHORITY": "UNCHANGED", "SIGMA_AUTHORITY": "CONSULTATIVE_ONLY", "BRODY_SOVEREIGNTY": "NONE",
        "OBSIDURE_SOVEREIGNTY": "NONE", "FRONTEND_AUTHORITY": "NONE", "CONSTITUTION_MUTATION": False, "NO_CLIENT_REAL_EFFECT": True,
        "FREEZE": "HOLD", "RELEASE": "HOLD", "VOIE_B": "HOLD", "AGY_CONCURRENT_BUILD_INTERRUPTED": False,
        "BRODY_ACTIVE_RUN_INTERRUPTED": False, "CODEX_PARALLEL_RUNS_INTERRUPTED": False},
      "archive": "BUILD07_BUILD10_EVIDENCE_ARCHIVE.zip", "tests": test_report}
    write_json("FINAL_RECEIPT_BUILD10.json", build_report)
    (OUT / "BUILD10_REPORT.md").write_text(render_report(build_report, index_check, refs, test_report), encoding="utf-8")
    (OUT / "REPRISE.md").write_text(
      f"# Reprise BUILD10\n\nHEAD observé : `{build_report['head']}` sur `{build_report['branch']}`.\n\n"
      "BUILD10 ajoute le module `obsidia_product_constitutional_convergence_v1.py`, son test, et les artefacts de livraison.\n"
      "Aucune source canonique, console, kernel, source Brody, index git, ou artefact BUILD07–09 n'a été modifié.\n\n"
      "Rejouer depuis la racine : `pwsh -File P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/REPLAY_BUILD10.ps1`.\n"
      "État d'autorité conservé : `NOT_GRANTED`; intégration `NOT_APPLIED`; PRE/KX108 positif/POST/Binder non activés.\n", encoding="utf-8")


def render_report(result, index_check, refs, tests):
    missing = [x["path"] for x in refs if not x["exists"]]
    return f"""# BUILD10 — Convergence constitutionnelle P1

## État

Le travail produit un raccordement natif de liaison de preuves explicitement déclarées et un démonstrateur synthétique. Il ne constitue pas une interprétation juridique, un moteur d'applicabilité constitutionnelle, une ratification ou une autorisation d'exécution.

- HEAD : `{result['head']}`; branche : `{result['branch']}`.
- Corpus canonique recensé : 99 articles + 6 dispositions = 105 entrées; extraction DOCX : {index_check['count']}, identifiants uniques : {index_check['unique_ids']}.
- Décisions : 12 identifiants D1–D12 recensés; D1–D8, D9 et D10–D12 gardent les statuts historiques propres à leurs dossiers. Aucun nouvel acte.
- Registre constitutionnel statique : 3 lois structurelles, 3 règles natives, 5 invariants mathématiques; candidats de mesure C132 séparés et non promus.
- Couches OS documentées : 5; organes dans la carte existante : {result['corpus_counts']['organs']}.
- Références sources vérifiées/présentes : {sum(x['exists'] for x in refs)}/{len(refs)}; références manquantes : {len(missing)}.
- Statuts historiques article par article préservés; nouvelles promotions : 0; preuves formelles ajoutées : 0.

## Raccordements et limites

- BUILD10 a construit `obsidia_product_constitutional_convergence_v1.py`: vérification de forme/provenance et liaison sur références explicites. L'applicabilité reste `NOT_EVALUATED`; le module n'appelle ni PRE, ni KX108, ni POST, ni Binder.
- BUILD08 structural analysis, BUILD07 mission controls et BUILD09 engineering qualification sont réellement invoqués dans le démonstrateur en mémoire synthétique. Aucun fichier candidat n'est appliqué.
- PRE/KX108 autorisant non invoqués dans le démonstrateur intégré: C132 indépendant absent et EAH exacte absente. La matrice BUILD09 rapporte PRE `HOLD/RULELESS_VOTE_CANNOT_AUTHORIZE`; le garde POST négatif absent-binding a rejeté avant le kernel; Binder non atteint.
- Les 22 SKIP BUILD07–09 sont conservés comme historique. Aucun test positif d'autorité fabriqué.
- D1–D8 sont reportés comme principes enregistrés; D9 comme absence d'acte séparé requis par les sources S22 examinées. Le reçu D10–D12 indique une signature de paquet cryptographiquement valide, mais l'autorité reste non qualifiée/non activée; BUILD10 n'a signé ni produit d'acte.
- Obsidure a été invoqué en BUILD09 sur candidat synthétique en mémoire; le traducteur universel n'a pas été invoqué. Les interfaces Codex 1/2 restent dépendances externes sans contrat consommable qualifié identifié.
- Le registre statique des lois/règles/invariants trouvé sous `apps/p1_governance_console/docs` est lu seulement; la console n'a pas été modifiée. Les lois Codex1 restent externes.
- Sources nommées absentes par correspondance exacte: `PRODUCT_1_GOVERNANCE_DEFINITION.md`; `PRODUCT_1_PERIMETRE_FONCTIONNEL_COMMERCIAL_2026-12-09.md`. Les fichiers R07A–R08 du checkpoint sont présents à la racine.

## Tests

{json.dumps(tests, ensure_ascii=False)}

## Invariants et intégration

KX108_ONLY=true; autorité KX108 inchangée; Sigma consultatif; Brody/Obsidure/Frontend sans souveraineté; Constitution non modifiée; aucun effet client; FREEZE/RELEASE/VOIE_B=HOLD; autorisation `NOT_GRANTED`; intégration `NOT_APPLIED`.

## Livrables

Tous les contrats, matrices, preuves, rapports, scripts, archive et empreintes se trouvent dans `P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/`. Rejeu: `REPLAY_BUILD10.ps1`.
"""


if __name__ == "__main__":
    main()
