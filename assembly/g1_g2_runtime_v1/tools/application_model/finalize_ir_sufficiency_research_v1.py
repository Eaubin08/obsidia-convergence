"""Record the bounded Codex 1 IR sufficiency research without changing canon."""
from __future__ import annotations

import hashlib
import json
import shutil
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
RESEARCH = VALIDATION / "P1_IR_SUFFICIENCY_20261215"
CHECKPOINT = ROOT / "P1_CONSOLIDATION" / "00_DIRECTION" / "CHECKPOINT_GLOBAL.json"
SOURCE_MANIFEST = ROOT / "P1_CONSOLIDATION" / "06_SOURCES_ET_DEPENDANCES" / "SOURCE_MANIFEST.json"
CAP_MATRIX = ROOT / "P1_CONSOLIDATION" / "02_ARCHITECTURE" / "PRODUCT_1_CAPABILITY_MATRIX.md"
JUNIT = VALIDATION / "P1_IR_SUFFICIENCY_CONSOLIDATED_JUNIT_20261215.xml"
BASE_ZIP = VALIDATION / "P1_TRANSLATOR_APPLICATION_OPERATIONAL_ATSPI_CONVERGENCE_20261215.zip"
EXPECTED_BASE_SHA256 = "0916977695d8bc6c4ba67bfdf63a7ef4825487ede8b295fc5b55093c5ec1cfb3"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def write_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def junit_summary() -> dict:
    root = ET.parse(JUNIT).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    return {"tests": tests, "passed": tests - failures - errors - skipped,
            "failures": failures, "errors": errors, "skipped": skipped}


def append_once(path: Path, marker: str, text: str) -> None:
    existing = path.read_text(encoding="utf-8")
    if marker not in existing:
        path.write_text(existing.rstrip() + "\n\n" + text.strip() + "\n", encoding="utf-8")


def main() -> None:
    if sha_file(BASE_ZIP) != EXPECTED_BASE_SHA256:
        raise RuntimeError("AUDITED_BASE_PACK_HASH_MISMATCH")
    junit = junit_summary()
    if junit != {"tests": 70, "passed": 70, "failures": 0, "errors": 0, "skipped": 0}:
        raise RuntimeError(f"CURRENT_JUNIT_NOT_70_PASS:{junit}")
    corpus = read_json(RESEARCH / "IR_CORPUS_INDEX.json")
    gtk = read_json(VALIDATION / "P1_ATSPI_TARGETED_APT_SIMULATION_20261215.json")
    now = datetime.now(timezone.utc).isoformat(timespec="seconds")

    # Keep an exact pre-research byte copy before touching the active checkpoint.
    checkpoint_backup = VALIDATION / "CHECKPOINT_GLOBAL_PRE_IR_SUFFICIENCY_20261215.json"
    if not checkpoint_backup.exists():
        shutil.copy2(CHECKPOINT, checkpoint_backup)
    checkpoint = read_json(CHECKPOINT)
    evidence = {
        "as_of_utc": now,
        "campaign": "P1_TRANSLATOR_CODEX1_IR_SUFFICIENCY_APPLICATION_REVERSE_CONVERGENCE_20261215",
        "status": "BOUNDED_FINITE_CORPUS_RESEARCH; UNIVERSAL_SUFFICIENCY_NOT_ESTABLISHED",
        "base_pack": {"name": BASE_ZIP.name, "sha256": EXPECTED_BASE_SHA256, "preserved": True},
        "new_junit": {**junit, "path": "P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_CONSOLIDATED_JUNIT_20261215.xml"},
        "historical_junit_results_preserved_not_replayed": [
            {"tests": 61, "passed": 61, "source": "prior 2026-12-15 application/AT-SPI convergence pack"},
            {"tests": 130, "passed": 130, "source": "earlier historical application-model pack"},
            {"tests": 8, "passed": 8, "source": "earlier extracted replay"}],
        "corpus": corpus,
        "graph_verifier": {"node_and_relation_required_fields_checked": True,
                           "deterministic_node_ids_checked": True, "known_relation_domains_checked": True,
                           "optional_source_model_reprojection_checked": True,
                           "hash_is_authenticity": False},
        "dbus_lab": {"typed_fixture_associations_added": True,
                     "native_serial_and_reply_serial": "NOT_CAPTURED",
                     "causality": "NOT_ASSERTED", "capture_order": "NOT_CAUSAL"},
        "atspi": {"bindings_already_installed": True,
                  "active_registry_and_application": "NOT_QUALIFIED_IN_OBSERVED_ENVIRONMENT",
                  "gtk_targeted_simulation": gtk},
        "research_conclusion": {
            "historical_alphabet_unchanged": True, "historical_token_count": 12,
            "new_canonical_tokens_added": 0, "primitive_irreducibility_proved": False,
            "current_losses_classified_mainly_as": ["adapter", "native data not recovered", "schema",
                "grammar", "composition", "type system", "relation model", "fidelity contract"],
            "payload_json_alone_counts_as_intrinsic_ir": "NOT_DEFINED",
            "source_restoration_counts_as_intrinsic_inverse": False,
            "formal_universal_sufficiency": "OPEN"},
        "invariants": {"KX108_ONLY": True, "KX108_MOTHER_MODIFIED": False,
                       "FREEZE": "HOLD", "RELEASE": "HOLD", "Codex2_worktree_modified": False,
                       "commit": False, "push": False, "reset": False, "stash": False},
        "deliverables": [f"P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_20261215/{name}"
                         for name in sorted(p.name for p in RESEARCH.iterdir())]
    }
    checkpoint["product1_codex1_ir_sufficiency_application_reverse_20261215"] = evidence
    checkpoint["latest_codex1_ir_sufficiency"] = {
        "campaign": evidence["campaign"], "status": evidence["status"],
        "tests": junit, "raw_descriptors": corpus["raw_descriptor_total"],
        "new_canonical_tokens": 0, "FREEZE": "HOLD", "RELEASE": "HOLD"}
    checkpoint["latest_phase"] = "P1_TRANSLATOR_IR_SUFFICIENCY_RESEARCH_CODEX1_20261215"
    checkpoint["updated_utc"] = now
    write_json(CHECKPOINT, checkpoint)

    source_manifest = read_json(SOURCE_MANIFEST)
    entries = source_manifest.setdefault("files", [])
    by_path = {item.get("path"): item for item in entries if isinstance(item, dict)}
    additions = [
        RUNTIME / "obsidia_application_model_discovery_v1.py",
        RUNTIME / "contracts" / "P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
        RUNTIME / "tests" / "integration" / "test_application_model_discovery_v1.py",
        RUNTIME / "tests" / "integration" / "test_ir_sufficiency_research_v1.py",
        RUNTIME / "tools" / "application_model" / "build_ir_sufficiency_research_v1.py",
        RUNTIME / "tools" / "application_model" / "finalize_ir_sufficiency_research_v1.py",
        RUNTIME / "tools" / "application_model" / "package_ir_sufficiency_research_v1.py",
        JUNIT,
        VALIDATION / "P1_ATSPI_TARGETED_APT_SIMULATION_20261215.json",
        VALIDATION / "P1_IR_SUFFICIENCY_CAMPAIGN_20261215.json",
        VALIDATION / "P1_IR_SUFFICIENCY_CONSOLIDATED_JUNIT_20261215.xml",
        checkpoint_backup,
    ] + list(RESEARCH.iterdir()) + [
        VALIDATION / name for name in (
            "P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md", "P1_USER_PATHWAY_MATRIX_20261215.md",
            "P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md", "P1_APPLICATION_REVERSE_MATRIX_20261215.md",
            "P1_APPLICATION_BLOCKER_MATRIX_20261215.md", "P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md",
            "P1_IR_SUFFICIENCY_APPLICATION_REVERSE_REPORT_20261215.md")]
    for path in additions:
        if not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        rec = by_path.get(rel, {"path": rel, "kind": "Source et preuve de qualification",
                                "execution_location_preserved": True, "tracked_state": "worktree_wip_preserved"})
        rec.update({"path": rel, "bytes": path.stat().st_size, "sha256": sha_file(path)})
        if rel not in by_path:
            entries.append(rec)
            by_path[rel] = rec
    source_manifest["files"] = sorted(entries, key=lambda x: x.get("path", ""))
    source_manifest["file_count"] = len(source_manifest["files"])
    source_manifest["updated_utc"] = now
    source_manifest["latest_ir_sufficiency_research"] = {
        "campaign": evidence["campaign"], "corpus_index": "P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_20261215/IR_CORPUS_INDEX.json",
        "raw_descriptor_total_not_capability_count": corpus["raw_descriptor_total"],
        "new_junit": junit, "alphabet_unchanged": True}
    write_json(SOURCE_MANIFEST, source_manifest)

    cp_file = CHECKPOINT.relative_to(ROOT).as_posix()
    sm_file = SOURCE_MANIFEST.relative_to(ROOT).as_posix()
    # Avoid a mutually recursive pair of hashes: the checkpoint inventory omits
    # both checkpoint and source-manifest self references; the source manifest
    # carries the final checkpoint digest.
    source_manifest["files"] = [x for x in source_manifest["files"]
                                 if x.get("path") not in {sm_file}]
    source_manifest["file_count"] = len(source_manifest["files"])
    checkpoint["files"] = [dict(x) for x in source_manifest["files"]
                           if x.get("path") not in {cp_file, sm_file}]
    checkpoint["file_count"] = len(checkpoint["files"])
    write_json(CHECKPOINT, checkpoint)
    for item in source_manifest["files"]:
        if item.get("path") == cp_file:
            item.update({"bytes": CHECKPOINT.stat().st_size, "sha256": sha_file(CHECKPOINT)})
    write_json(SOURCE_MANIFEST, source_manifest)

    append_once(CAP_MATRIX, "## IR structural expressivity research (2026-12-15)", """
## IR structural expressivity research (2026-12-15)

The application corpus now drives a finite-corpus sufficiency study (137,804 raw descriptors, not unique or qualified capabilities). The 12 historical tokens remain unchanged. Candidate graph verification checks complete node/relation fields, deterministic IDs, known relation domains and optional exact reprojection against the source model. The result is a tested P1 candidate binding, not a canonical grammar or authenticity proof. New targeted run: 70/70 PASS. Universal sufficiency and new-token irreducibility remain OPEN. See `P1_CONSOLIDATION/07_VALIDATION/P1_IR_SUFFICIENCY_20261215/IR_SUFFICIENCY_RESEARCH_REPORT.md`.
""")

    append_once(VALIDATION / "P1_APPLICATION_FAMILY_STATUS_MATRIX_20261215.md",
                "## Corpus-level IR sufficiency profile", """
## Corpus-level IR sufficiency profile

391/397 accessible COM libraries, 20/20 WinMD files, 21 GI namespaces and six ETW manifests supplied 137,804 raw descriptors. Automated grouping found recurring signature shapes (1,983 COM method shapes; 5,866 WinRT method shapes; 174 GI method shapes; 2,722 ETW descriptor shapes). Group identity is structural-profile-specific and not a capability qualification. See `P1_IR_SUFFICIENCY_20261215/IR_CORPUS_INDEX.json`.
""")
    append_once(VALIDATION / "P1_USER_PATHWAY_MATRIX_20261215.md",
                "## Sufficiency research update", """
## Sufficiency research update

The synthetic D-Bus pathway now projects CALL/RETURN/EVENT/STATE nodes with harness-association and capture-order relations; relation evidence is explicit and `causality=NOT_ASSERTED`. Native message serials and per-event timestamps were not captured. AT-SPI remains without an active registry owner/application in the observed WSLg profile. This is an environment qualification gap, not an AT-SPI structural impossibility.
""")
    append_once(VALIDATION / "P1_APPLICATION_IR_CORRESPONDENCE_MATRIX_20261215.md",
                "## IR sufficiency counterexamples", """
## IR sufficiency counterexamples

Counterexamples distinguish equal-valued native types, equal-property entities, homonymous methods, declared vs invoked operations, event declarations vs instances, containment vs dependency, reference vs copy, capture order vs causality, sync vs async, and constraints vs runtime conditions. Token-only sequences lose some of these distinctions; the current candidate graph retains them using `node_kind`, typed payload, source reference, epistemic status and relation labels. This identifies grammar/type/relation/complement questions; it does not prove a new primitive necessary.
""")
    append_once(VALIDATION / "P1_APPLICATION_REVERSE_MATRIX_20261215.md",
                "## Reverse fidelity research", """
## Reverse fidelity research

The new corpus defines separate lexical, syntactic, structural, relational, operational, semantic and behavioral fidelity dimensions. Source restoration is explicitly not an intrinsic inverse. Eighteen counterexamples and formal obligations are indexed in `P1_IR_SUFFICIENCY_20261215/IR_REVERSE_COUNTEREXAMPLES.json` and `IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json`.
""")
    append_once(VALIDATION / "P1_APPLICATION_BLOCKER_MATRIX_20261215.md",
                "## Targeted AT-SPI dependency simulation", """
## Targeted AT-SPI dependency simulation

The pyatspi/GI Atspi bindings remain installed. `apt-get -s --no-install-recommends install gir1.2-gtk-4.0 at-spi2-core` reports 13 additional GTK 4 packages, approximately 20.21 MiB installed and 5.09 MiB downloaded; `at-spi2-core` is already installed. No installation was performed. GTK introspection/runtime alone does not ensure a running AT-SPI registry or accessible app. Exact package versions and estimates: `P1_ATSPI_TARGETED_APT_SIMULATION_20261215.json`.
""")
    append_once(VALIDATION / "P1_APPLICATION_MODEL_REUNIFICATION_CONTRACT_20261215.md",
                "## Codex 1 / Codex 2 independent corpus boundary", """
## Codex 1 / Codex 2 independent corpus boundary

This pack records only Codex 1 application-model evidence and the finite-corpus IR research. Codex 2's worktree was not read or modified. A later comparison is pending and must retain independent provenance; no Codex 2 conclusion is assumed here.
""")
    report = VALIDATION / "P1_IR_SUFFICIENCY_APPLICATION_REVERSE_REPORT_20261215.md"
    report.write_text((RESEARCH / "IR_SUFFICIENCY_RESEARCH_REPORT.md").read_text(encoding="utf-8") +
                      "\n## Additional integration evidence\n\n"+
                      f"New cross-family targeted regression: **{junit['passed']}/{junit['tests']} PASS**, "
                      f"{junit['failures']} failures, {junit['errors']} errors, {junit['skipped']} skips.\n\n"
                      f"GTK 4 targeted APT simulation: {gtk['estimated_additional_packages']} packages, "
                      f"{gtk['estimated_installed_size_mib']} MiB installed estimate, "
                      f"{gtk['estimated_download_size_mib']} MiB download estimate; not installed.\n",
                      encoding="utf-8")
    campaign = {"schema": "P1_IR_SUFFICIENCY_CAMPAIGN_RESULT_20261215", "base_pack_sha256": EXPECTED_BASE_SHA256,
                "current_junit": junit, "historical_results_not_replayed": [61, 130, 8],
                "corpus_raw_descriptors": corpus["raw_descriptor_total"], "alphabet_tokens": 12,
                "new_canonical_tokens": 0, "primitive_irreducibility_proved": False,
                "dbus_lab_relations": "typed fixture association and order; causality not asserted",
                "atspi_gtk_install": gtk, "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD"}
    write_json(VALIDATION / "P1_IR_SUFFICIENCY_CAMPAIGN_20261215.json", campaign)
    print(json.dumps({"junit": junit, "checkpoint_sha256": sha_file(CHECKPOINT),
                      "source_manifest_entries": len(source_manifest["files"]),
                      "report": report.relative_to(ROOT).as_posix()}, indent=2))


if __name__ == "__main__":
    main()
