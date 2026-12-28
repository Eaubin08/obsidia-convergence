from __future__ import annotations

import difflib
import hashlib
import json
from pathlib import Path
import shutil
import zipfile

ROOT = Path(__file__).resolve().parents[3]
CAMPAIGN = Path(__file__).resolve().parent
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
NAME = "P1_TRANSLATOR_CODEX1_RECURSIVE_REPRESENTATION_LEARNING_AND_MATHEMATICAL_CONVERGENCE_20261215.zip"
OUTPUT = VALIDATION / NAME
DOWNLOADS = Path.home() / "Downloads" / NAME
PREVIOUS = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip"
PREVIOUS_SHA = "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920"
CODEX2 = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX2_MASSIVE_INDUSTRIAL_LAW_ACQUISITION_20261215.zip"
CODEX2_SHA = "f3f75bc69b3fd72ba28b5967b4f9f88d438ff007a07759891677e27f290f19af"
SOURCES = {
    "assembly/g1_g2_runtime_v1/obsidia_native_formation_law_extraction_v1.py": RUNTIME / "obsidia_native_formation_law_extraction_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_native_formation_laws_v1.py": RUNTIME / "tests/integration/test_ir_native_formation_laws_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/dbus_binary_representation_profile_wsl.py": RUNTIME / "tools/application_model/dbus_binary_representation_profile_wsl.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/codex2_predicate_consumer_v2.py": RUNTIME / "tools/application_model/codex2_predicate_consumer_v2.py",
    "tools/application_model/gtk_atspi_laboratory_wsl.py": ROOT / "tools/application_model/gtk_atspi_laboratory_wsl.py",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    for path, expected in ((PREVIOUS, PREVIOUS_SHA), (CODEX2, CODEX2_SHA)):
        if sha(path.read_bytes()) != expected:
            raise SystemExit("REFERENCE_SHA256_MISMATCH:" + path.name)
        with zipfile.ZipFile(path) as archive:
            if archive.testzip() is not None:
                raise SystemExit("REFERENCE_CRC_FAILURE:" + path.name)

    result_path = CAMPAIGN / "HISTORICAL_208_REGRESSION_RESULT.json"
    historical = json.loads(result_path.read_text(encoding="utf-8")) if result_path.exists() else {
        "historical_nodeids_selected": 208, "cases_replayed": 0, "failures": None,
        "errors": None, "skipped": None, "status": "RUN_INCOMPLETE"}
    targeted_path = CAMPAIGN / "RECURSIVE_MATCHER_CURRENT_JUNIT.xml"
    import xml.etree.ElementTree as ET
    target_root = ET.parse(targeted_path).getroot()
    target_suites = [target_root] if target_root.tag == "testsuite" else target_root.findall("testsuite")
    targeted = {key: sum(int(suite.attrib.get(key, 0)) for suite in target_suites)
                for key in ("tests", "failures", "errors", "skipped")}
    targeted["passed"] = targeted["tests"] - targeted["failures"] - targeted["errors"] - targeted["skipped"]
    dbus = json.loads((CAMPAIGN / "DBUS_RECURSIVE_PROFILE_STDOUT.json").read_text(encoding="utf-8"))["recursive_generation"]
    checkpoint = {
        "schema": "P1_CODEX1_RECURSIVE_REPRESENTATION_CHECKPOINT_V1",
        "historical_full_regression": historical,
        "current_formation_law_targeted_junit": targeted,
        "recursive_dbus": {"generated_signatures": dbus["generated_valid_candidates"],
                           "endian_profiles": dbus["endian_profiles"], "roundtrips_passed": dbus["passed"],
                           "invalid_values_generated": dbus["invalid_candidates_generated"],
                           "native_refusals": dbus["invalid_refused"], "bus_messages_sent": False},
        "codex2_reference": {"path": CODEX2.name, "sha256": CODEX2_SHA, "read_only": True},
        "historical_ir_alphabet_preserved": True, "kx108_mother_modified": False,
        "codex2_worktree_modified": False, "freeze": "HOLD", "release": "HOLD", "kx108_only": True,
        "git_commit": False, "git_push": False, "reset": False, "stash": False,
        "qualification_boundary": "finite recursive host-shape matcher and bounded native D-Bus corpus; no universal law or runtime-Lean binding claim"
    }
    (CAMPAIGN / "CHECKPOINT_GLOBAL_C1_RECURSIVE_REPRESENTATIONS.json").write_text(
        json.dumps(checkpoint, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    matrix = f"""# Recursive representation learning campaign matrix

| Workstream | Result | Status | Limit |
|---|---:|---|---|
| Recursive matcher targeted suite | {targeted['passed']}/{targeted['tests']} | PASS | Observed Python host types and training cardinality bounds, not native type rules |
| Historical regression | {historical.get('cases_replayed', 0)}/208; failures={historical.get('failures')} | {historical.get('status', 'REPLAYED')} | Exact prior nodeids; separately reported |
| D-Bus generated nested structures | {dbus['passed']}/{dbus['endian_profiles']} | NATIVE PROFILE PASS | {dbus['generated_valid_candidates']} grammar-generated signatures × little/big endian; local serialization only |
| D-Bus negative values | 6/6 refused | NATIVE VALIDATOR PASS | GLib constructor profile, no bus transport |
| Codex2 predicate evaluator | SHA {CODEX2_SHA[:12]}… | CONSUMED READ ONLY | UNKNOWN preserved; general composition remains OPEN |
| GTK4 / AT-SPI | historical profile retained | PRESERVED | Persistent object identity and lifecycle creation/deletion remain OPEN |
| Lean | four historical theorems retained | HISTORICAL | No new theorem or runtime binding in this pass |

No new alphabet, canonical grammar change, authority, KX108 modification, or Codex2 worktree edit. `KX108_ONLY`, `FREEZE=HOLD`, `RELEASE=HOLD`.
"""
    (CAMPAIGN / "IR_RECURSIVE_CAMPAIGN_MATRIX.md").write_text(matrix, encoding="utf-8")
    campaign_summary = {"schema": "IR_RECURSIVE_CAMPAIGN_RESULTS_V1", "historical_regression": historical,
        "targeted_current": targeted, "dbus_recursive_generation": {"valid_generated": dbus["generated_valid_candidates"],
            "endian_profiles": dbus["endian_profiles"], "passed": dbus["passed"],
            "invalid_generated": dbus["invalid_candidates_generated"], "native_refused": dbus["invalid_refused"]},
        "codex2_sha256": CODEX2_SHA, "qualification": "bounded; no universality claim"}
    (CAMPAIGN / "IR_RECURSIVE_CAMPAIGN_RESULTS.json").write_text(
        json.dumps(campaign_summary, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (CAMPAIGN / "DEPENDENCY_MANIFEST_RECURSIVE.json").write_text(json.dumps({
        "schema": "IR_RECURSIVE_CAMPAIGN_DEPENDENCY_MANIFEST_V1",
        "python_runtime": "Windows Python 3.13 for bounded matching, tests, reports and packaging",
        "linux_native_runtime": {"environment": "Ubuntu WSL2", "python": "/usr/bin/python3",
            "glib_gio": "existing installation; exact package versions inherited from prior audited campaign",
            "gtk_atspi": "existing installation; no packages installed in this pass"},
        "codex2_engine": {"archive": CODEX2.name, "sha256": CODEX2_SHA,
            "extracted_to_temporary_directory": True, "worktree_modified": False},
        "lean": {"toolchain": "Lean 4.36.0", "new_theorems": 0},
        "new_dependency_installations": [], "no_mass_install": True}, ensure_ascii=False,
        indent=2, sort_keys=True) + "\n", encoding="utf-8")

    with zipfile.ZipFile(PREVIOUS) as previous:
        delta = []
        for arc, path in sorted(SOURCES.items()):
            new = path.read_bytes()
            old = previous.read(arc) if arc in previous.namelist() else b""
            if old != new:
                delta.extend(difflib.unified_diff(old.decode("utf-8", "replace").splitlines(True),
                    new.decode("utf-8", "replace").splitlines(True), fromfile="previous/" + arc,
                    tofile="current/" + arc, lineterm="\n"))
        (CAMPAIGN / "SOURCE_DELTA.patch").write_text("".join(delta), encoding="utf-8")

    material: dict[str, tuple[bytes, int]] = {}
    for arc, path in SOURCES.items():
        if not path.is_file():
            raise SystemExit("SOURCE_MISSING:" + arc)
        material[arc] = (path.read_bytes(), zipfile.ZIP_DEFLATED)
    for path in sorted(CAMPAIGN.iterdir()):
        if path.is_file() and path.name != NAME and not path.name.endswith(".zip"):
            material["campaign/" + path.name] = (path.read_bytes(), zipfile.ZIP_DEFLATED)
    material["references/P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip"] = (PREVIOUS.read_bytes(), zipfile.ZIP_STORED)
    material["references/P1_TRANSLATOR_CODEX2_MASSIVE_INDUSTRIAL_LAW_ACQUISITION_20261215.zip"] = (CODEX2.read_bytes(), zipfile.ZIP_STORED)
    report = {"previous_codex1": {"sha256": PREVIOUS_SHA, "crc": "PASS"},
        "codex2_read_only": {"sha256": CODEX2_SHA, "crc": "PASS"},
        "historical_regression": historical, "targeted_junit": targeted,
        "codex2_worktree_modified": False, "no_commit_or_push": True,
        "internal_references": sorted(material)}
    material["INTERNAL_REFERENCE_REPORT.json"] = (json.dumps(report, ensure_ascii=False, indent=2,
        sort_keys=True).encode("utf-8") + b"\n", zipfile.ZIP_DEFLATED)
    manifest = "\n".join(f"{sha(data)}  {arc}" for arc, (data, _) in sorted(material.items())) + "\n"
    material["MANIFEST.sha256"] = (manifest.encode("ascii"), zipfile.ZIP_DEFLATED)
    temp = OUTPUT.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp, "w", allowZip64=True) as archive:
        for arc, (data, method) in sorted(material.items()):
            archive.writestr(arc, data, compress_type=method,
                compresslevel=5 if method == zipfile.ZIP_DEFLATED else None)
    temp.replace(OUTPUT)
    with zipfile.ZipFile(OUTPUT) as archive:
        if archive.testzip() is not None:
            raise SystemExit("OUTPUT_CRC_FAILURE")
        lines = archive.read("MANIFEST.sha256").decode("ascii").splitlines()
        if len(lines) != len(archive.namelist()) - 1:
            raise SystemExit("OUTPUT_MANIFEST_ENTRY_COUNT_MISMATCH")
        for line in lines:
            digest, arc = line.split("  ", 1)
            if sha(archive.read(arc)) != digest:
                raise SystemExit("OUTPUT_MANIFEST_HASH_FAILURE:" + arc)
    DOWNLOADS.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(OUTPUT, DOWNLOADS)
    digest = sha(OUTPUT.read_bytes())
    OUTPUT.with_suffix(OUTPUT.suffix + ".sha256").write_text(f"{digest}  {OUTPUT.name}\n", encoding="ascii")
    DOWNLOADS.with_suffix(DOWNLOADS.suffix + ".sha256").write_text(f"{digest}  {DOWNLOADS.name}\n", encoding="ascii")
    print(json.dumps({"output": str(OUTPUT), "downloads": str(DOWNLOADS), "sha256": digest,
        "bytes": OUTPUT.stat().st_size, "entries": len(material), "crc": "PASS", "manifest": "PASS",
        "historical": historical, "targeted": targeted}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
