from __future__ import annotations

import difflib
import hashlib
import importlib.metadata
import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile

REPO = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUNTIME = REPO / "assembly" / "g1_g2_runtime_v1"
PREDECESSOR = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX1_RECURSIVE_REPRESENTATION_LEARNING_AND_MATHEMATICAL_CONVERGENCE_20261215.zip"
PREDECESSOR_SHA = "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2"
CODEX2 = Path.home() / "Downloads" / "P1_TRANSLATOR_CODEX2_GENERIC_MATHEMATICAL_LAW_ACQUISITION_AND_TRANSFER_20261215.zip"
CODEX2_SHA = "6a463e66ce7392b6ccef98b17759cfcde4922b6c767d00ebeab3f80aa906af1c"
FILENAME = "P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_AND_NATIVE_LAW_COMPOSITION_20261215.zip"

SOURCE_FILES = [
    RUNTIME / "tools/application_model/active_dbus_grammar_acquisition_wsl.py",
    RUNTIME / "tools/application_model/run_active_dbus_profile_wsl.py",
    RUNTIME / "tools/application_model/active_schema_grammar_acquisition_v1.py",
    RUNTIME / "tools/application_model/active_cross_engine_grammar_composition_v1.py",
    RUNTIME / "tools/application_model/build_active_grammar_campaign_reports.py",
    RUNTIME / "tests/integration/test_active_grammar_acquisition_v1.py",
    OUT / "run_historical_208_active_campaign.py",
    OUT / "package_active_grammar_campaign.py",
    OUT / "formal/IR_ACTIVE_RECURSIVE_FORMATION_OBLIGATIONS_V1.lean",
    OUT / "formal/lean_compile.log",
]


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def junit_counts(path: Path) -> dict:
    root = ET.parse(path).getroot()
    cases = root.findall(".//testcase")
    return {"tests": len(cases), "failures": sum(x.find("failure") is not None for x in cases),
            "errors": sum(x.find("error") is not None for x in cases),
            "skipped": sum(x.find("skipped") is not None for x in cases)}


def validate_references() -> dict:
    refs = {}
    for path, expected in ((PREDECESSOR, PREDECESSOR_SHA), (CODEX2, CODEX2_SHA)):
        raw = path.read_bytes()
        actual = sha256(raw)
        with zipfile.ZipFile(path) as archive:
            bad = archive.testzip()
            members = len(archive.namelist())
        if actual != expected or bad is not None:
            raise SystemExit(f"REFERENCE_ARCHIVE_INVALID:{path.name}:{actual}:{bad}")
        refs[path.name] = {"sha256": actual, "bytes": len(raw), "crc": "PASS",
                           "entries": members, "read_only": True}
    return refs


def make_delta() -> Path:
    delta = OUT / "SOURCE_DELTA.patch"
    chunks = []
    for path in SOURCE_FILES:
        if not path.exists():
            raise SystemExit(f"SOURCE_FILE_MISSING:{path}")
        rel = path.relative_to(REPO).as_posix()
        body = path.read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
        chunks.extend(difflib.unified_diff([], body, fromfile="/dev/null", tofile=rel))
    delta.write_text("".join(chunks), encoding="utf-8")
    return delta


def main() -> int:
    refs = validate_references()
    historical = junit_counts(OUT / "HISTORICAL_208_REGRESSION_JUNIT.xml")
    targeted = junit_counts(OUT / "TARGETED_ACTIVE_GRAMMAR_JUNIT.xml")
    extracted_path = OUT / "EXTRACTED_TARGETED_JUNIT.xml"
    extracted = junit_counts(extracted_path) if extracted_path.exists() else None
    if historical != {"tests": 208, "failures": 0, "errors": 0, "skipped": 0}:
        raise SystemExit(f"HISTORICAL_REGRESSION_NOT_GREEN:{historical}")
    if targeted != {"tests": 4, "failures": 0, "errors": 0, "skipped": 0}:
        raise SystemExit(f"TARGETED_TESTS_NOT_GREEN:{targeted}")
    if extracted is not None and extracted != {"tests": 4, "failures": 0, "errors": 0, "skipped": 0}:
        raise SystemExit(f"EXTRACTED_TARGETED_TESTS_NOT_GREEN:{extracted}")

    versions = {name: importlib.metadata.version(name) for name in ("jsonschema", "lxml")}
    (OUT / "DEPENDENCY_MANIFEST.json").write_text(json.dumps({
        "windows_python": sys.version.split()[0], "python_packages": versions,
        "wsl_guest": {"python": "3.12.3", "pygobject": "3.48.2", "glib": "2.80.0",
                      "native_apis": ["GLib.VariantType", "GLib.Variant", "Gio.DBusMessage"]},
        "lean": "4.36.0", "additional_installation": False,
        "scope": "versions observed in the execution environment for this campaign"},
        indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "IR_ACTIVE_GRAMMAR_MATRIX.md").write_text(
        "# Active grammar acquisition matrix\n\n"
        "| Authority | Acquired domain | Active evidence | Limit |\n|---|---|---|---|\n"
        "| GLib/Gio | GVariant type grammar, value construction, local message blob parse | 512 generated terms, 512 local roundtrips | no bus transport; `h` FD contract open |\n"
        "| JSON Schema | two Draft 2020-12 synthetic object grammars | 12 validator cases; 257 items accepted where no maximum is declared | bounded schema generator, not full JSON Schema synthesis |\n"
        "| XML Schema | one recursive synthetic signature grammar | 257 items accepted; duplicate/missing/type violations refused | one controlled XSD |\n"
        "| Codex 2 codec | unsigned 16-bit little-endian cardinality | one verified encode/decode transfer with residual reconstruction | general composition remains OPEN |\n"
        "| COM/WinRT/GI/ETW | prior extracted corpus | 154,969 records and 15,282 forms preserved as historical evidence | not reprocessed or requalified this pass |\n",
        encoding="utf-8")
    (OUT / "CAMPAIGN_RESULTS.json").write_text(json.dumps({
        "campaign": FILENAME.removesuffix(".zip"), "historical_regression": historical,
        "new_targeted_junit": targeted, "extracted_targeted_junit": extracted,
        "new_native_dbus_terms": 512,
        "new_automatic_mutation_probes": 1522, "cross_engine": "BOUNDED_PROFILE_EXECUTED_GENERAL_LAW_OPEN",
        "formal": {"lean": "4.36.0", "new_theorems": 3, "runtime_binding": "OPEN"},
        "reference_archives": refs,
        "authority": {"KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
                      "kx108_mother_modified": False, "codex2_worktree_modified": False,
                      "commit_or_push": False}}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    delta = make_delta()

    content: list[tuple[str, Path]] = []
    for path in sorted(OUT.rglob("*")):
        if not path.is_file() or path.suffix.lower() == ".zip" or path.name in {"MANIFEST.sha256", "INTERNAL_REFERENCE_REPORT.json"}:
            continue
        content.append(("campaign/" + path.relative_to(OUT).as_posix(), path))
    for path in SOURCE_FILES:
        content.append((path.relative_to(REPO).as_posix(), path))
    content.extend([
        ("references/P1_TRANSLATOR_CODEX1_RECURSIVE_REPRESENTATION_LEARNING_AND_MATHEMATICAL_CONVERGENCE_20261215.zip", PREDECESSOR),
        ("references/P1_TRANSLATOR_CODEX2_GENERIC_MATHEMATICAL_LAW_ACQUISITION_AND_TRANSFER_20261215.zip", CODEX2),
    ])
    if len({name for name, _ in content}) != len(content):
        raise SystemExit("DUPLICATE_ARCHIVE_PATH")

    lines = [f"{sha256(path.read_bytes())}  {name}" for name, path in sorted(content)]
    manifest = "\n".join(lines) + "\n"
    (OUT / "MANIFEST.sha256").write_text(manifest, encoding="ascii")
    content.append(("MANIFEST.sha256", OUT / "MANIFEST.sha256"))
    references = {"schema": "INTERNAL_REFERENCE_REPORT_V1", "manifest_entries": len(lines),
        "references": {"predecessor_pack": {"archive_member": "references/" + PREDECESSOR.name, **refs[PREDECESSOR.name]},
                       "codex2_pack": {"archive_member": "references/" + CODEX2.name, **refs[CODEX2.name]},
                       "historical_junit": {"archive_member": "campaign/HISTORICAL_208_REGRESSION_JUNIT.xml", "cases": historical["tests"]},
                       "targeted_junit": {"archive_member": "campaign/TARGETED_ACTIVE_GRAMMAR_JUNIT.xml", "cases": targeted["tests"]},
                       "extracted_targeted_junit": {"archive_member": "campaign/EXTRACTED_TARGETED_JUNIT.xml", "cases": extracted["tests"] if extracted else None}},
        "coherence": "all listed local references are included; internal archive members verified after packaging"}
    (OUT / "INTERNAL_REFERENCE_REPORT.json").write_text(json.dumps(references, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    content.append(("INTERNAL_REFERENCE_REPORT.json", OUT / "INTERNAL_REFERENCE_REPORT.json"))

    archive_path = OUT / FILENAME
    if archive_path.exists():
        archive_path.unlink()
    with zipfile.ZipFile(archive_path, "w", allowZip64=True) as archive:
        for name, path in sorted(content):
            compression = zipfile.ZIP_STORED if path.suffix.lower() == ".zip" else zipfile.ZIP_DEFLATED
            archive.write(path, name, compress_type=compression, compresslevel=6 if compression == zipfile.ZIP_DEFLATED else None)

    with zipfile.ZipFile(archive_path) as archive:
        bad = archive.testzip()
        names = set(archive.namelist())
        if bad is not None:
            raise SystemExit(f"OUTPUT_CRC_FAILURE:{bad}")
        for expected in ("MANIFEST.sha256", "INTERNAL_REFERENCE_REPORT.json",
                         "references/" + PREDECESSOR.name, "references/" + CODEX2.name,
                         "campaign/HISTORICAL_208_REGRESSION_JUNIT.xml",
                         "campaign/TARGETED_ACTIVE_GRAMMAR_JUNIT.xml"):
            if expected not in names:
                raise SystemExit(f"INTERNAL_REFERENCE_MISSING:{expected}")
        for line in archive.read("MANIFEST.sha256").decode("ascii").splitlines():
            expected_hash, member = line.split("  ", 1)
            if member not in names or sha256(archive.read(member)) != expected_hash:
                raise SystemExit(f"MANIFEST_MISMATCH:{member}")

    digest = sha256(archive_path.read_bytes())
    downloads = Path.home() / "Downloads" / FILENAME
    shutil.copy2(archive_path, downloads)
    if sha256(downloads.read_bytes()) != digest:
        raise SystemExit("DOWNLOAD_COPY_SHA256_MISMATCH")
    print(json.dumps({"archive": str(archive_path), "downloads_copy": str(downloads),
                      "bytes": archive_path.stat().st_size, "sha256": digest,
                      "entries": len(content), "crc": "PASS", "manifest_entries": len(lines),
                      "historical": historical, "targeted": targeted}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
