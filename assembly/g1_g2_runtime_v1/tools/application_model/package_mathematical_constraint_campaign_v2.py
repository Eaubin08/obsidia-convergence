"""Package the bounded Codex1 mathematical-constraint campaign for audit."""
from __future__ import annotations

import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import xml.etree.ElementTree as ET
import zipfile

from build_mathematical_constraint_campaign_v2 import (  # noqa: E402
    CAMPAIGN, CODEX2_PACK, CODEX2_SHA, OUTPUT, OUTPUT_NAME, PREVIOUS_DIR,
    PREVIOUS_PACK, PREVIOUS_SHA, ROOT, VALIDATION_ROOT, check_zip, sha,
)

RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
DOWNLOADS = Path.home() / "Downloads" / OUTPUT_NAME
TARGET_JUNIT = CAMPAIGN / "P1_IR_NATIVE_FORMATION_CONSTRAINTS_TARGETED_JUNIT_20261215.xml"
CONSOLIDATED_JUNIT = CAMPAIGN / "P1_IR_MATHEMATICAL_CONSTRAINT_CONSOLIDATED_JUNIT_20261215.xml"
PROFILE_ROOT = VALIDATION_ROOT

SOURCES = {
    "assembly/g1_g2_runtime_v1/obsidia_native_formation_law_extraction_v1.py": RUNTIME / "obsidia_native_formation_law_extraction_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/codex2_predicate_consumer_v2.py": RUNTIME / "tools/application_model/codex2_predicate_consumer_v2.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/build_mathematical_constraint_campaign_v2.py": RUNTIME / "tools/application_model/build_mathematical_constraint_campaign_v2.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/package_mathematical_constraint_campaign_v2.py": RUNTIME / "tools/application_model/package_mathematical_constraint_campaign_v2.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/dbus_binary_representation_profile_wsl.py": RUNTIME / "tools/application_model/dbus_binary_representation_profile_wsl.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_native_formation_laws_v1.py": RUNTIME / "tests/integration/test_ir_native_formation_laws_v1.py",
    "tools/application_model/gtk_atspi_laboratory_wsl.py": ROOT / "tools/application_model/gtk_atspi_laboratory_wsl.py",
}
PROFILES = {
    "native_profiles/P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json": PROFILE_ROOT / "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
    "native_profiles/P1_WINMD_FAMILY_PROFILE_20261215.json": PROFILE_ROOT / "P1_WINMD_FAMILY_PROFILE_20261215.json",
    "native_profiles/P1_GOBJECT_FAMILY_PROFILE_20261215.json": PROFILE_ROOT / "P1_GOBJECT_FAMILY_PROFILE_20261215.json",
    "native_profiles/P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json": PROFILE_ROOT / "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json",
}
HISTORICAL = [
    "IR_NATIVE_FORMATION_RULE_EXTRACTION.json", "IR_NATIVE_IDENTITY_QUALIFICATION.json",
    "IR_STRUCTURAL_GENERALIZATION_V2.json", "IR_DBUS_BINARY_REPRESENTATION_RESULTS.json",
    "IR_GTK_ATSPI_APPLICATION_QUALIFICATION.json", "IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY.json",
]
CAMPAIGN_FILES = [
    "CAMPAIGN_RESULTS.json", "IR_TYPED_ANTI_UNIFICATION_RESULTS.json", "IR_RELATIONAL_CONSTRAINT_LEARNING.json",
    "IR_GENERATIVE_FORMATION_VALIDATION.json", "IR_INDEPENDENT_STRUCTURE_GENERALIZATION.json",
    "IR_NATIVE_IDENTITY_COLLISION_RESULTS.json", "IR_WINRT_FORMATION_GENERALIZATION.json",
    "IR_GOBJECT_GI_FORMATION_GENERALIZATION.json", "IR_DBUS_BINARY_FORMATION_LAWS.json",
    "IR_DBUS_BINARY_NATIVE_REPLAY_V2.json", "IR_GTK_ATSPI_IDENTITY_AND_LIFECYCLE.json",
    "IR_GTK_ATSPI_NATIVE_REPLAY_V2.json", "IR_APPLICATION_CROSS_FAMILY_REPRESENTATION.json",
    "IR_CROSS_CODEX_PREDICATE_INTEROPERABILITY_V2.json", "IR_CROSS_CODEX_MATHEMATICAL_CONTRACTS.json",
    "IR_FORMAL_RUNTIME_BINDING_REPORT.md", "IR_FOUNDATIONAL_RESEARCH_REPORT.md",
    "P1_IR_NATIVE_FORMATION_CONSTRAINTS_TARGETED_JUNIT_20261215.xml",
    "P1_IR_MATHEMATICAL_CONSTRAINT_CONSOLIDATED_JUNIT_20261215.xml",
    "LEAN_BRIDGE_STRICT_REPLAY_V2.log",
]


def junit_summary(path: Path) -> dict:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.findall("testsuite"))
    tests = sum(int(s.get("tests", 0)) for s in suites)
    failures = sum(int(s.get("failures", 0)) for s in suites)
    errors = sum(int(s.get("errors", 0)) for s in suites)
    skipped = sum(int(s.get("skipped", 0)) for s in suites)
    return {"tests": tests, "failures": failures, "errors": errors, "skipped": skipped,
            "passed": tests - failures - errors - skipped}


def make_documents() -> dict:
    target = junit_summary(TARGET_JUNIT)
    consolidated = junit_summary(CONSOLIDATED_JUNIT)
    checkpoint = {
        "schema": "P1_CODEX1_MATHEMATICAL_CONSTRAINT_CHECKPOINT_V2",
        "freeze": "HOLD", "release": "HOLD", "kx108_only": True,
        "historical_alphabet_unchanged": True, "codex2_worktree_modified": False,
        "previous_pack": check_zip(PREVIOUS_PACK, PREVIOUS_SHA),
        "codex2_reference": check_zip(CODEX2_PACK, CODEX2_SHA),
        "targeted_junit": target, "consolidated_targeted_junit": consolidated,
        "new_profile_counts": {"typed_motif_candidates": 4, "com_types": 10147, "com_methods": 60095,
            "com_properties": 27284, "winrt_methods": 30263, "gi_callables": 560,
            "dbus_base_profiles": 34, "dbus_extended_profiles": 12, "dbus_intrinsic_rebuild_total": 46,
            "gtk_controlled_widget_families": 5},
        "lean": {"version": "4.36.0", "strict_replay": "PASS", "historical_theorems_replayed": 4,
                 "theorems_with_axioms": 2, "theorems_without_axioms": 2, "new_theorems": 0},
        "qualification_boundary": "finite structural matcher tests and native profile tests only; no universal law, general semantic equivalence, or execution authority claim",
        "git_actions": {"commit": False, "push": False, "reset": False, "stash": False},
    }
    (CAMPAIGN / "CHECKPOINT_GLOBAL_C1_MATHEMATICAL_CONSTRAINTS.json").write_text(
        json.dumps(checkpoint, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    matrix = f"""# Codex 1 mathematical constraint campaign matrix\n\n| Area | Evidence | Status | Limit |\n|---|---|---|---|\n| Typed anti-unification | {target['passed']}/{target['tests']} targeted tests | TESTED | observed host kinds are not native type proofs |\n| Relational arity | `arity = length(parameter_types)` matcher counterexamples | CANDIDATE TESTED | induced from finite examples |\n| COM identity | 10,147 type descriptors; 3,354 null GUID fallbacks; 76 repeated-GUID scoped fallbacks | PROFILE ANALYZED | 43 repeated identical records; 0 conflicting identities after scoped fallback |\n| COM method forms | 60,095 descriptors; whole-library holdout is recorded in JSON | PROFILE TESTED | recurrence is not a validity law |\n| WinRT | 30,263 methods, deterministic assembly holdout | PROFILE TESTED | no class activation or method invocation |\n| GObject/GI | 21 namespaces / 560 callable descriptors in prior extracted corpus | PROFILE TESTED | metadata only |\n| D-Bus | 34 base + 12 nested signatures across byte orders; 46 intrinsic reconstructions | NATIVE PROFILE TESTED | local Gio only, no bus traffic |\n| GTK4/AT-SPI | entry, check button, dropdown, list, button; observed action and state transition | LAB QUALIFIED | WSLg, no persistent widget identity |\n| Codex2 predicates | exact archived evaluator loaded after SHA/CRC verification | INTEROPERABILITY TESTED | unsupported fragments remain UNKNOWN |\n| Lean | four historical bit-list/Fin bridge theorems replayed with warnings as errors | PASS | two use `propext, Quot.sound`; no Python/runtime correspondence theorem |\n\nJunit: targeted {target['passed']}/{target['tests']}; consolidated selected suites {consolidated['passed']}/{consolidated['tests']}.\n\n`KX108_ONLY`; `FREEZE=HOLD`; `RELEASE=HOLD`. No commit or push.\n"""
    (CAMPAIGN / "IR_CAMPAIGN_MATRIX.md").write_text(matrix, encoding="utf-8")
    (CAMPAIGN / "DEPENDENCY_MANIFEST.json").write_text(json.dumps({
        "schema": "IR_CAMPAIGN_DEPENDENCY_MANIFEST_V1",
        "python": "Windows Python runtime for extraction, tests, ZIP and reports",
        "native_linux": {"gi_gio_glib": "Ubuntu WSL2 installed system packages; /usr/bin/python3; no installation performed",
                         "gtk4": "4.14.5 WSLg synthetic lab", "atspi": "PyAT-SPI/GI Atspi with active registry observed"},
        "codex2_engine": {"source": "embedded read-only reference ZIP", "sha256": CODEX2_SHA,
                          "runtime_copy_extracted_to_temporary_directory": True},
        "lean": {"version": "4.36.0 historical toolchain", "new_theorems": 0},
        "no_new_mass_install": True}, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return {"targeted": target, "consolidated": consolidated}


def build_delta(previous: zipfile.ZipFile) -> bytes:
    rows = []
    for arc, path in sorted(SOURCES.items()):
        new = path.read_bytes()
        old = previous.read(arc) if arc in previous.namelist() else b""
        try:
            before = old.decode("utf-8-sig").splitlines(keepends=True)
            after = new.decode("utf-8-sig").splitlines(keepends=True)
        except UnicodeDecodeError:
            rows.append(f"\n# Binary change {arc}: sha256={sha(new)} bytes={len(new)}\n")
            continue
        if old != new:
            rows.extend(difflib.unified_diff(before, after, fromfile=f"previous/{arc}" if old else "/dev/null",
                tofile=f"current/{arc}", lineterm="\n"))
    data = ("# Codex1 source delta against audited previous pack\n" + "".join(rows)).encode("utf-8")
    (CAMPAIGN / "SOURCE_DELTA.patch").write_bytes(data)
    return data


def main() -> None:
    CAMPAIGN.mkdir(parents=True, exist_ok=True)
    summaries = make_documents()
    with zipfile.ZipFile(PREVIOUS_PACK, "r") as previous:
        if previous.testzip() is not None:
            raise RuntimeError("PREVIOUS_PACK_CRC_FAILURE")
        delta = build_delta(previous)
    material: dict[str, tuple[bytes, int]] = {}
    for arc, path in SOURCES.items():
        if not path.is_file():
            raise RuntimeError(f"SOURCE_MISSING:{arc}")
        material[arc] = (path.read_bytes(), zipfile.ZIP_DEFLATED)
    for arc, path in PROFILES.items():
        if not path.is_file():
            raise RuntimeError(f"NATIVE_PROFILE_MISSING:{path}")
        material[arc] = (path.read_bytes(), zipfile.ZIP_DEFLATED)
    for name in CAMPAIGN_FILES + ["CHECKPOINT_GLOBAL_C1_MATHEMATICAL_CONSTRAINTS.json", "IR_CAMPAIGN_MATRIX.md", "DEPENDENCY_MANIFEST.json"]:
        path = CAMPAIGN / name
        if not path.is_file():
            raise RuntimeError(f"CAMPAIGN_ARTIFACT_MISSING:{name}")
        material[f"campaign/{name}"] = (path.read_bytes(), zipfile.ZIP_DEFLATED)
    for name in HISTORICAL:
        path = PREVIOUS_DIR / name
        if not path.is_file():
            raise RuntimeError(f"HISTORICAL_ARTIFACT_MISSING:{name}")
        material[f"historical/{name}"] = (path.read_bytes(), zipfile.ZIP_DEFLATED)
    material["SOURCE_DELTA.patch"] = (delta, zipfile.ZIP_DEFLATED)
    material["references/P1_TRANSLATOR_CODEX1_STRUCTURAL_LEARNING_AND_APPLICATION_CONVERGENCE_20261215.zip"] = (PREVIOUS_PACK.read_bytes(), zipfile.ZIP_STORED)
    material["references/P1_TRANSLATOR_CODEX2_MATHEMATICAL_REVERSE_AND_BINARY_CONVERGENCE_20261215.zip"] = (CODEX2_PACK.read_bytes(), zipfile.ZIP_STORED)
    reference_report = {"previous_codex1": check_zip(PREVIOUS_PACK, PREVIOUS_SHA),
                        "codex2_read_only": check_zip(CODEX2_PACK, CODEX2_SHA),
                        "campaign_junit": summaries,
                        "internal_references": sorted(list(material.keys())),
                        "codex2_worktree_modified": False, "no_commit_or_push": True}
    material["INTERNAL_REFERENCE_REPORT.json"] = (json.dumps(reference_report, ensure_ascii=False,
        indent=2, sort_keys=True).encode("utf-8") + b"\n", zipfile.ZIP_DEFLATED)
    manifest = "\n".join(f"{sha(data)}  {name}" for name, (data, _) in sorted(material.items())) + "\n"
    material["MANIFEST.sha256"] = (manifest.encode("ascii"), zipfile.ZIP_DEFLATED)
    temp = OUTPUT.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp, "w", allowZip64=True) as archive:
        for name, (data, compression) in sorted(material.items()):
            archive.writestr(name, data, compress_type=compression, compresslevel=5 if compression == zipfile.ZIP_DEFLATED else None)
    os.replace(temp, OUTPUT)
    with zipfile.ZipFile(OUTPUT, "r") as archive:
        if archive.testzip() is not None:
            raise RuntimeError("FINAL_ZIP_CRC_FAILURE")
        lines = archive.read("MANIFEST.sha256").decode("ascii").splitlines()
        if len(lines) != len(archive.namelist()) - 1:
            raise RuntimeError("FINAL_MANIFEST_ENTRY_COUNT_MISMATCH")
        for line in lines:
            digest, name = line.split("  ", 1)
            if sha(archive.read(name)) != digest:
                raise RuntimeError("FINAL_MANIFEST_HASH_MISMATCH:" + name)
        required = ["campaign/IR_TYPED_ANTI_UNIFICATION_RESULTS.json",
                    "campaign/IR_NATIVE_IDENTITY_COLLISION_RESULTS.json",
                    "campaign/IR_DBUS_BINARY_NATIVE_REPLAY_V2.json",
                    "campaign/IR_GTK_ATSPI_NATIVE_REPLAY_V2.json",
                    "campaign/P1_IR_MATHEMATICAL_CONSTRAINT_CONSOLIDATED_JUNIT_20261215.xml",
                    "references/P1_TRANSLATOR_CODEX2_MATHEMATICAL_REVERSE_AND_BINARY_CONVERGENCE_20261215.zip"]
        if any(name not in archive.namelist() for name in required):
            raise RuntimeError("FINAL_INTERNAL_REFERENCE_MISSING")
    DOWNLOADS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT, DOWNLOADS)
    digest = sha(OUTPUT.read_bytes())
    (OUTPUT.with_suffix(OUTPUT.suffix + ".sha256")).write_text(f"{digest}  {OUTPUT.name}\n", encoding="ascii")
    (DOWNLOADS.with_suffix(DOWNLOADS.suffix + ".sha256")).write_text(f"{digest}  {DOWNLOADS.name}\n", encoding="ascii")
    print(json.dumps({"output": str(OUTPUT), "downloads": str(DOWNLOADS), "sha256": digest,
        "bytes": OUTPUT.stat().st_size, "entries": len(zipfile.ZipFile(OUTPUT).namelist()),
        "targeted_junit": summaries["targeted"], "consolidated_junit": summaries["consolidated"],
        "crc": "PASS", "manifest": "PASS"}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
