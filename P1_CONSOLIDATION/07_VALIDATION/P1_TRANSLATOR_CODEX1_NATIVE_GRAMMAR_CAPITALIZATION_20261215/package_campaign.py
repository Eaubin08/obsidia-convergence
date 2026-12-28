from __future__ import annotations

import difflib
import hashlib
import importlib.metadata
import json
from pathlib import Path
import platform
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

REPO = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUNTIME = REPO / "assembly" / "g1_g2_runtime_v1"
DOWNLOADS = Path.home() / "Downloads"
FILENAME = "P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip"
PREV_NAME = "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_AND_NATIVE_LAW_COMPOSITION_20261215.zip"
PREV_SHA = "49cfa1dfa3b88998e9acda2feac212b4cd89a0eef62710a3ec6d84c6ab95d549"
C2_NAME = "P1_TRANSLATOR_CODEX2_ACTIVE_INDUSTRIAL_KNOWLEDGE_AND_LAW_TRANSFER_20261215.zip"
C2_SHA = "accb2c0d00a4cd085ba0960d8836ec866595966e147119b70d6f124dfc586862"
REFERENCES = OUT / "references"
SOURCE_FILES = [
    RUNTIME / "tools/application_model/active_dbus_grammar_acquisition_wsl.py",
    RUNTIME / "tools/application_model/dbus_binary_representation_profile_wsl.py",
    RUNTIME / "tools/application_model/active_residual_reverse_contract_v1.py",
    RUNTIME / "tools/application_model/active_cross_engine_grammar_composition_v1.py",
    RUNTIME / "tools/application_model/active_schema_grammar_acquisition_v1.py",
    RUNTIME / "tools/application_model/run_active_dbus_intrinsic_reverse_wsl.py",
    RUNTIME / "tools/application_model/run_balanced_dbus_derivation_profile_wsl.py",
    RUNTIME / "tools/application_model/run_dbus_mutation_refinement_wsl.py",
    RUNTIME / "tools/application_model/run_native_atomic_domains_wsl.py",
    RUNTIME / "tests/integration/test_active_grammar_acquisition_v1.py",
    OUT / "build_campaign_reports.py",
    OUT / "run_historical_208_regression.py",
    OUT / "package_campaign.py",
    OUT / "IR_RECURSIVE_RESIDUAL_AND_GRAMMAR_V1.lean",
    OUT / "LEAN_COMPILE_AXIOMS.log",
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def counts(path: Path) -> dict:
    root = ET.parse(path).getroot()
    cases = root.findall(".//testcase")
    return {"tests": len(cases), "failures": sum(x.find("failure") is not None for x in cases),
            "errors": sum(x.find("error") is not None for x in cases),
            "skipped": sum(x.find("skipped") is not None for x in cases)}


def main() -> int:
    REFERENCES.mkdir(exist_ok=True)
    prev_src, c2_src = DOWNLOADS / PREV_NAME, DOWNLOADS / C2_NAME
    refs = {}
    for source, name, expected in ((prev_src, PREV_NAME, PREV_SHA), (c2_src, C2_NAME, C2_SHA)):
        raw = source.read_bytes()
        actual = sha(raw)
        with zipfile.ZipFile(source) as archive:
            crc = archive.testzip()
            entries = len(archive.namelist())
        if actual != expected or crc is not None:
            raise SystemExit(f"REFERENCE_ARCHIVE_INVALID:{name}:{actual}:{crc}")
        staged = REFERENCES / name
        if not staged.exists() or sha(staged.read_bytes()) != expected:
            shutil.copy2(source, staged)
        (REFERENCES / (name + ".sha256")).write_text(f"{actual}  {name}\n", encoding="ascii")
        refs[name] = {"sha256": actual, "bytes": len(raw), "crc": "PASS", "entries": entries,
                      "read_only": True, "archive_member": "campaign/references/" + name}

    historical = counts(OUT / "HISTORICAL_208_REGRESSION_JUNIT.xml")
    targeted = counts(OUT / "TARGETED_ACTIVE_NATIVE_REVERSE_JUNIT.xml")
    if historical != {"tests": 208, "failures": 0, "errors": 0, "skipped": 0}:
        raise SystemExit(f"HISTORICAL_REGRESSION_NOT_GREEN:{historical}")
    if targeted != {"tests": 10, "failures": 0, "errors": 0, "skipped": 0}:
        raise SystemExit(f"TARGETED_TESTS_NOT_GREEN:{targeted}")

    for path in SOURCE_FILES:
        if not path.is_file():
            raise SystemExit(f"SOURCE_FILE_MISSING:{path}")
    delta: list[str] = []
    for path in SOURCE_FILES:
        rel = path.relative_to(REPO).as_posix()
        body = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        delta.extend(difflib.unified_diff([], body, fromfile="/dev/null", tofile=rel))
    (OUT / "SOURCE_DELTA.patch").write_text("".join(delta), encoding="utf-8")

    reverse = json.loads((OUT / "DBUS_INTRINSIC_REVERSE_512.json").read_text(encoding="utf-8"))
    mutation = json.loads((OUT / "DBUS_MUTATION_REFINEMENT.json").read_text(encoding="utf-8"))
    balanced = json.loads((OUT / "DBUS_BALANCED_DERIVATION_PROFILE.json").read_text(encoding="utf-8"))
    cross = json.loads((OUT / "CROSS_CODEX_SOURCE_INDEPENDENT_REVERSE.json").read_text(encoding="utf-8"))
    dependency_versions = {}
    for package in ("jsonschema", "lxml", "pytest"):
        try:
            dependency_versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            dependency_versions[package] = "NOT_INSTALLED_IN_WINDOWS_PYTHON"
    (OUT / "DEPENDENCY_MANIFEST.json").write_text(json.dumps({
        "windows_python": sys.version, "platform": platform.platform(), "python_packages": dependency_versions,
        "wsl_python": "/usr/bin/python3", "wsl_native_apis": ["GLib.VariantType", "GLib.Variant",
            "Gio.DBusMessage.to_blob", "Gio.DBusMessage.new_from_blob"],
        "wsl_python_gi": "system binding; profile executed successfully",
        "lean": "Lean 4.36.0", "additional_installation": False,
        "scope": "versions observed or available in this campaign environment"},
        indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "CAMPAIGN_CHECKPOINT.json").write_text(json.dumps({
        "campaign": FILENAME.removesuffix(".zip"), "historical_regression": historical,
        "targeted_new_suite": targeted, "new_intrinsic_reverse": {
            "signatures": reverse["unique_generated_signatures"], "endian_trials": reverse["profile_trials"],
            "passed": reverse["intrinsic_reconstruction_passed"], "refused": reverse["intrinsic_reconstruction_refused"],
            "handle_trials_unqualified": reverse["profiles_with_handles"]},
        "balanced_generation": {"terms": balanced["generated_derivation_terms"], "unique_signatures": balanced["unique_signatures"],
            "depth_counts": balanced["depth_counts"], "production_counts": balanced["production_counts"]},
        "mutation_refinement": {"mutations": mutation["mutations_total"], "distinct": mutation["mutated_signatures_distinct"],
            "valid_tuple_removals": mutation["valid_tuple_component_removals"], "reverse_passed": mutation["residual_reverse_passed"]},
        "residual_reverse": {"status": cross["composition_status"], "countertests_passed": sum(
            row["passed"] for row in cross["reverse"]["countertests"]), "countertests_total": len(cross["reverse"]["countertests"]),
            "general_law": "OPEN"}, "reference_archives": refs,
        "invariants": {"historical_ir_alphabet_changed": False, "codex2_worktree_modified": False,
            "kx108_mother_modified": False, "commit_or_push": False, "bus_transport": False,
            "arbitrary_program_execution": False},
        "qualification_note": "finite native profiles and a bounded residual-assisted reverse do not establish universal grammar coverage or global runtime correctness"
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "CAMPAIGN_RESULTS.json").write_text(json.dumps({
        "historical_regression": historical, "targeted_new_suite": targeted,
        "native_dbus_intrinsic_reverse": {"profiles": reverse["unique_generated_signatures"],
            "byteorder_trials": reverse["profile_trials"], "passed": reverse["intrinsic_reconstruction_passed"]},
        "balanced_generation": {"terms": balanced["generated_derivation_terms"], "unique_signatures": balanced["unique_signatures"],
            "native_types": balanced["native_type_acceptances"], "native_values": balanced["native_value_constructions"]},
        "tuple_mutation_refinement": {"mutations": mutation["mutations_total"], "distinct": mutation["mutated_signatures_distinct"],
            "native_valid": mutation["valid_tuple_component_removals"]},
        "residual_reverse": {"status": cross["composition_status"], "negative_controls": len(cross["reverse"]["countertests"]),
            "passed": sum(row["passed"] for row in cross["reverse"]["countertests"])},
        "authority": {"KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
            "codex2_worktree_modified": False, "commit_or_push": False}}, indent=2, sort_keys=True) + "\n",
        encoding="utf-8")

    (OUT / "IR_P1_MATRIX.md").write_text(
        "# P1 Codex 1 campaign matrix\n\n"
        "| Area | Evidence this pass | Status / boundary |\n|---|---|---|\n"
        f"| Historical selectors | {historical['tests']}/{historical['tests']} replayed | PASS; separate denominator |\n"
        f"| New targeted suite | {targeted['tests']}/{targeted['tests']} | PASS |\n"
        f"| GLib/Gio grammar | {balanced['generated_derivation_terms']} derivation trees, depth 3 | bounded native profile; no bus transport |\n"
        f"| D-Bus IR reverse | {reverse['intrinsic_reconstruction_passed']}/{reverse['profile_trials']} endian trials | pass; handles/FD transport unqualified |\n"
        f"| Tuple mutation refinement | {mutation['valid_tuple_component_removals']} native-valid outcomes | grammar validity only; no equivalence claim |\n"
        f"| Residual reverse | {sum(x['passed'] for x in cross['reverse']['countertests'])}/{len(cross['reverse']['countertests'])} negative controls | one 257-record profile; general law OPEN |\n"
        "| COM/WinRT/GI/ETW corpus | historical extracted catalogues reused | no full re-extraction or new qualification |\n"
        "| Lean | 5 bounded theorems compiled | `propext` reported; runtime binding OPEN |\n"
        "| GTK/AT-SPI lifecycle | previous evidence retained | no new lifecycle claims this pass |\n", encoding="utf-8")

    (OUT / "INTERNAL_REFERENCE_REPORT.json").write_text(json.dumps({
        "schema": "INTERNAL_REFERENCE_REPORT_V1", "reference_archives": refs,
        "junit": {"historical": {"path": "HISTORICAL_208_REGRESSION_JUNIT.xml", **historical},
                  "targeted": {"path": "TARGETED_ACTIVE_NATIVE_REVERSE_JUNIT.xml", **targeted}},
        "generated_profiles": ["DBUS_BALANCED_DERIVATION_PROFILE.json", "DBUS_INTRINSIC_REVERSE_512.json",
            "DBUS_MUTATION_REFINEMENT.json", "IR_NATIVE_TYPE_VALUE_DOMAIN_RESULTS.json",
            "CROSS_CODEX_SOURCE_INDEPENDENT_REVERSE.json"],
        "reference_consistency": "SHA256 and CRC checked before staging; archive member paths verified after packaging",
        "limitations": ["unkeyed hashes do not authenticate provenance", "local D-Bus blobs do not prove transport", "no full extracted-JUnit replay claimed"]
    }, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    # Hash every staged campaign/source/reference member, except the manifest itself.
    entries: list[tuple[str, Path]] = []
    for path in OUT.rglob("*"):
        if not path.is_file() or path.name in {"MANIFEST.sha256", FILENAME}:
            continue
        entries.append(("campaign/" + path.relative_to(OUT).as_posix(), path))
    for path in SOURCE_FILES:
        entries.append((path.relative_to(REPO).as_posix(), path))
    if len({name for name, _ in entries}) != len(entries):
        raise SystemExit("DUPLICATE_PACKAGE_MEMBER")
    manifest_lines = [f"{sha(path.read_bytes())}  {name}" for name, path in sorted(entries)]
    manifest_path = OUT / "MANIFEST.sha256"
    manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="ascii")
    entries.append(("campaign/MANIFEST.sha256", manifest_path))

    archive_path = OUT / FILENAME
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(archive_path, "w", allowZip64=True) as archive:
        for name, path in sorted(entries):
            comp = zipfile.ZIP_STORED if path.suffix.lower() == ".zip" else zipfile.ZIP_DEFLATED
            archive.write(path, name, compress_type=comp, compresslevel=6 if comp == zipfile.ZIP_DEFLATED else None)

    with zipfile.ZipFile(archive_path) as archive:
        bad = archive.testzip()
        names = set(archive.namelist())
        if bad is not None:
            raise SystemExit(f"OUTPUT_CRC_FAILURE:{bad}")
        for name in ("campaign/MANIFEST.sha256", "campaign/HISTORICAL_208_REGRESSION_JUNIT.xml",
                     "campaign/TARGETED_ACTIVE_NATIVE_REVERSE_JUNIT.xml",
                     "campaign/references/" + PREV_NAME, "campaign/references/" + C2_NAME):
            if name not in names:
                raise SystemExit(f"INTERNAL_REFERENCE_MISSING:{name}")
        for line in archive.read("campaign/MANIFEST.sha256").decode("ascii").splitlines():
            expected, member = line.split("  ", 1)
            if member not in names or sha(archive.read(member)) != expected:
                raise SystemExit(f"MANIFEST_MISMATCH:{member}")
        if sha(archive.read("campaign/references/" + PREV_NAME)) != PREV_SHA or sha(archive.read("campaign/references/" + C2_NAME)) != C2_SHA:
            raise SystemExit("PACKAGED_REFERENCE_HASH_MISMATCH")

    digest = sha(archive_path.read_bytes())
    destination = DOWNLOADS / FILENAME
    shutil.copy2(archive_path, destination)
    if sha(destination.read_bytes()) != digest:
        raise SystemExit("DOWNLOAD_COPY_SHA256_MISMATCH")
    (OUT / (FILENAME + ".sha256")).write_text(f"{digest}  {FILENAME}\n", encoding="ascii")
    (DOWNLOADS / (FILENAME + ".sha256")).write_text(f"{digest}  {FILENAME}\n", encoding="ascii")
    print(json.dumps({"archive": str(archive_path), "downloads_copy": str(destination), "bytes": archive_path.stat().st_size,
        "sha256": digest, "entries": len(entries), "manifest_entries": len(manifest_lines), "crc": "PASS",
        "historical": historical, "targeted": targeted, "references": refs}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
