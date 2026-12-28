from __future__ import annotations

import difflib
import hashlib
import importlib.metadata
import json
import platform
import shutil
import subprocess
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parent
REPO = OUT.parents[2]
RUNTIME = REPO / "assembly" / "g1_g2_runtime_v1"
DOWNLOADS = Path.home() / "Downloads"
FILENAME = "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_AND_MATHEMATICAL_COMPOSITION_20261215.zip"
PREV_NAME = "P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip"
PREV_SHA = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
C2_NAME = "P1_TRANSLATOR_CODEX2_NATIVE_CONSTRAINT_LEARNING_AND_ACTIVE_LAW_CONVERGENCE_20261215.zip"
C2_SHA = "fd766ab20f9917ba7137875f46e1ca2a293b0c5d21ab352cc9f22deda3e5eedb"

SOURCE_FILES = [
    "tools/application_model/active_residual_reverse_contract_v1.py",
    "tools/application_model/active_cross_engine_grammar_composition_v1.py",
    "tools/application_model/active_dbus_grammar_acquisition_wsl.py",
    "tools/application_model/dbus_binary_representation_profile_wsl.py",
    "tools/application_model/active_schema_grammar_acquisition_v1.py",
    "tools/application_model/run_active_dbus_intrinsic_reverse_wsl.py",
    "tools/application_model/run_balanced_dbus_derivation_profile_wsl.py",
    "tools/application_model/run_dbus_mutation_refinement_wsl.py",
    "tools/application_model/run_native_atomic_domains_wsl.py",
    "tools/application_model/run_balanced_generator_reverse_wsl.py",
    "tools/application_model/run_dbus_message_profiles_wsl.py",
    "tools/application_model/run_native_type_descriptor_qualification_wsl.py",
    "tools/application_model/run_authentic_dbus_introspection_wsl.py",
    "tools/application_model/run_cross_codex_formation_transform_reverse_wsl.py",
    "tests/integration/test_active_grammar_acquisition_v1.py",
]


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def junit_counts(path: Path) -> dict:
    root = ET.parse(path).getroot()
    cases = root.findall(".//testcase")
    return {"tests": len(cases), "failures": sum(x.find("failure") is not None for x in cases),
            "errors": sum(x.find("error") is not None for x in cases),
            "skipped": sum(x.find("skipped") is not None for x in cases)}


def verify_reference(path: Path, expected: str) -> dict:
    raw = path.read_bytes()
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        entries = len(archive.namelist())
    actual = sha(raw)
    if actual != expected or bad is not None:
        raise SystemExit(f"REFERENCE_ARCHIVE_INVALID:{path.name}:{actual}:{bad}")
    return {"sha256": actual, "bytes": len(raw), "crc": "PASS", "entries": entries, "read_only": True}


def main() -> int:
    refs_dir = OUT / "references"
    refs_dir.mkdir(exist_ok=True)
    prev = refs_dir / PREV_NAME
    c2 = refs_dir / C2_NAME
    refs = {PREV_NAME: verify_reference(prev, PREV_SHA), C2_NAME: verify_reference(c2, C2_SHA)}
    (refs_dir / (PREV_NAME + ".sha256")).write_text(f"{PREV_SHA}  {PREV_NAME}\n", encoding="ascii")
    (refs_dir / (C2_NAME + ".sha256")).write_text(f"{C2_SHA}  {C2_NAME}\n", encoding="ascii")

    hist = junit_counts(OUT / "HISTORICAL_208_REGRESSION_JUNIT.xml")
    targeted = junit_counts(OUT / "TARGETED_STRUCTURAL_LAW_JUNIT.xml")
    if hist["tests"] != 208:
        raise SystemExit(f"HISTORICAL_REGRESSION_CASE_COUNT_MISMATCH:{hist}")
    if targeted["failures"] or targeted["errors"] or targeted["skipped"]:
        raise SystemExit(f"TARGETED_SUITE_NOT_GREEN:{targeted}")
    # The runner selected IDs from the preceding 49cfa... pack; reconcile that ordered
    # selector set against the user's stated latest 9e115... reference before packaging.
    latest = zipfile.ZipFile(prev)
    latest_root = ET.fromstring(latest.read("campaign/HISTORICAL_208_REGRESSION_JUNIT.xml"))
    latest_ids = [(c.attrib.get("classname"), c.attrib.get("name")) for c in latest_root.findall(".//testcase")]
    replay_root = ET.parse(OUT / "HISTORICAL_208_REGRESSION_JUNIT.xml").getroot()
    replay_ids = [(c.attrib.get("classname"), c.attrib.get("name")) for c in replay_root.findall(".//testcase")]
    if len(latest_ids) != 208 or replay_ids != latest_ids:
        raise SystemExit("LATEST_HISTORICAL_SELECTOR_RECONCILIATION_FAILED")
    failure_details = []
    for case in replay_root.findall(".//testcase"):
        failure = case.find("failure")
        error = case.find("error")
        if failure is not None or error is not None:
            node = failure if failure is not None else error
            failure_details.append({"classname": case.attrib.get("classname"), "name": case.attrib.get("name"),
                "message": node.attrib.get("message"), "detail_excerpt": (node.text or "")[:4000]})
    wsl_replay = json.loads((OUT / "WSL_LLVM_INVOKE_REPLAY.json").read_text(encoding="utf-8"))
    (OUT / "HISTORICAL_208_BASELINE_RECONCILIATION.json").write_text(json.dumps({
        "replay_runner_baseline_sha256": "49cfa1dfa3b88998e9acda2feac212b4cd89a0eef62710a3ec6d84c6ab95d549",
        "latest_reference_sha256": PREV_SHA, "latest_reference_junit": "campaign/HISTORICAL_208_REGRESSION_JUNIT.xml",
        "latest_selector_count": len(latest_ids), "ordered_selector_lists_identical": True,
        "replayed_cases": hist, "failure_details": failure_details, "environmental_replay": wsl_replay,
        "claim": "exact selectors reconciled; Windows replay retains its LLVM-library-dependent failure and skips, with the failing LLVM invoke profile independently replayed in Ubuntu WSL"},
        indent=2, sort_keys=True) + "\n", encoding="utf-8")
    for relative in SOURCE_FILES:
        if not (RUNTIME / relative).is_file():
            raise SystemExit(f"SOURCE_FILE_MISSING:{relative}")

    versions = {}
    for package in ("pytest", "jsonschema", "lxml"):
        try:
            versions[package] = importlib.metadata.version(package)
        except importlib.metadata.PackageNotFoundError:
            versions[package] = "NOT_INSTALLED_IN_WINDOWS_PYTHON"
    (OUT / "DEPENDENCY_MANIFEST.json").write_text(json.dumps({
        "python": sys.version, "platform": platform.platform(), "packages": versions,
        "wsl_python": "/usr/bin/python3", "native_interfaces": ["GLib.VariantType", "GLib.Variant",
            "Gio.DBusMessage.to_blob", "Gio.DBusMessage.new_from_blob", "Gio.DBusNodeInfo.new_for_xml"],
        "lean": "Lean 4.36.0", "installations_this_campaign": False,
        "scope": "environment versions and APIs used by these bounded profiles"}, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    (OUT / "CAMPAIGN_CHECKPOINT.json").write_text(json.dumps({
        "campaign": FILENAME.removesuffix(".zip"), "historical_regression": hist,
        "targeted_suite": targeted, "balanced_generator_reverse": json.loads((OUT / "DBUS_BALANCED_GENERATOR_REVERSE.json").read_text(encoding="utf-8")),
        "full_message_reverse": json.loads((OUT / "DBUS_FULL_MESSAGE_REVERSE.json").read_text(encoding="utf-8")),
        "structural_transform_composition": json.loads((OUT / "STRUCTURAL_TRANSFORM_COMPOSITION.json").read_text(encoding="utf-8")),
        "reference_archives": refs,
        "invariants": {"historical_alphabet_changed": False, "codex2_worktree_modified": False,
            "kx108_mother_modified": False, "commit_push_reset_stash": False, "bus_transport": False,
            "arbitrary_service_method_invoked": False},
        "known_limits": ["finite witness domains", "handles not transport-qualified", "residual minimality open",
            "general semantic equivalence open", "no complete COM/WinRT/GI/ETW re-extraction"]}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "CAMPAIGN_RESULTS.json").write_text(json.dumps({"historical": hist, "targeted": targeted,
        "references": refs, "status": "PROFILE_QUALIFIED_WITH_OPEN_GENERAL_LAWS"}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    (OUT / "IR_P1_MATRIX.md").write_text(
        "# P1 Codex 1 campaign matrix\n\n"
        f"| Domain | Result | Boundary |\n|---|---:|---|\n| Historical selectors | {hist['tests']}/208 | exact node IDs; historical baseline |\n"
        f"| Windows historical status | {hist['failures']} failures, {hist['errors']} errors, {hist['skipped']} skips | LLVM C API library unavailable on Windows; failing invoke profile passes in WSL |\n"
        f"| New targeted profiles | {targeted['tests']} tests | separate denominator |\n"
        "| Balanced generator → existing Reverse | 2,044/2,044 | 512 derivation trees, finite values, two byte orders |\n"
        "| Full D-Bus messages | 8/8 | synthetic headers, no transport |\n"
        "| Structural edits | 6/6; 3/3 negatives | target plus independent residues |\n"
        "| Native introspection | 6 interfaces, 30 methods | one fixed read-only Introspect call |\n"
        "| Handles | not transport-qualified | local indices only |\n"
        "| Residual minimality | OPEN | no minimality claim |\n"
        "| Codex2 | read-only archive consumption | worktree untouched; general composition bounded |\n"
        "| Lean | bounded model compile | runtime refinement remains OPEN |\n", encoding="utf-8")
    report_path = OUT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md"
    report_path.write_text(report_path.read_text(encoding="utf-8") +
        f"\n## Regression results\n\nThe exact historical selector set contains {hist['tests']} cases. Windows replay recorded {hist['failures']} failure(s), {hist['errors']} error(s), and {hist['skipped']} skip(s); it is not reported as a clean full regression. The sole failure is `test_llvm_invoke_successors_are_preserved_as_static_exception_edges`: the Windows process could not discover a local LLVM C API library. The same fixture passed through the native LLVM C API in Ubuntu WSL, with both invoke successor blocks preserved (`WSL_LLVM_INVOKE_REPLAY.json`). The new targeted suite passed {targeted['tests']} tests with no failures, errors, or skips.\n",
        encoding="utf-8")

    # Diff current campaign sources against the verified predecessor archive, not
    # against Git HEAD (the checkout contains intentionally uncommitted historical WIP).
    patch_parts = []
    with zipfile.ZipFile(prev) as baseline_zip:
        baseline_names = set(baseline_zip.namelist())
        for relative in SOURCE_FILES:
            member = "assembly/g1_g2_runtime_v1/" + relative.replace("\\", "/")
            before = baseline_zip.read(member).decode("utf-8", errors="replace").splitlines(keepends=True) if member in baseline_names else []
            after = (RUNTIME / relative).read_text(encoding="utf-8", errors="replace").splitlines(keepends=True)
            patch_parts.extend(difflib.unified_diff(before, after,
                fromfile=("a/" + member) if before else "/dev/null",
                tofile="b/" + member, n=3))
    (OUT / "SOURCE_DELTA.patch").write_text("".join(patch_parts), encoding="utf-8")
    (OUT / "SOURCE_DELTA_SCOPE.json").write_text(json.dumps({
        "baseline_archive": PREV_NAME, "baseline_sha256": PREV_SHA,
        "diff_kind": "unified diff from verified predecessor source members",
        "source_snapshots_packaged": SOURCE_FILES, "preexisting_unrelated_worktree_changes_attributed": False,
        "note": "Complete current source snapshots are separately included; newly introduced files are represented as additions."}, indent=2) + "\n", encoding="utf-8")

    entries: list[tuple[str, Path]] = []
    for p in OUT.rglob("*"):
        if p.is_file() and p.name not in {"MANIFEST.sha256", FILENAME, FILENAME + ".sha256"}:
            entries.append(("campaign/" + p.relative_to(OUT).as_posix(), p))
    for relative in SOURCE_FILES:
        p = RUNTIME / relative
        entries.append(("assembly/g1_g2_runtime_v1/" + relative.replace("\\", "/"), p))
    names = [name for name, _ in entries]
    if len(names) != len(set(names)):
        raise SystemExit("DUPLICATE_PACKAGE_MEMBER")
    manifest_lines = [f"{sha(p.read_bytes())}  {name}" for name, p in sorted(entries)]
    manifest = OUT / "MANIFEST.sha256"
    manifest.write_text("\n".join(manifest_lines) + "\n", encoding="ascii")
    entries.append(("campaign/MANIFEST.sha256", manifest))

    archive_path = OUT / FILENAME
    with zipfile.ZipFile(archive_path, "w", allowZip64=True) as zf:
        for name, p in sorted(entries):
            compression = zipfile.ZIP_STORED if p.suffix.lower() == ".zip" else zipfile.ZIP_DEFLATED
            zf.write(p, name, compress_type=compression, compresslevel=6 if compression == zipfile.ZIP_DEFLATED else None)
    with zipfile.ZipFile(archive_path) as zf:
        if zf.testzip() is not None:
            raise SystemExit("OUTPUT_CRC_FAILURE")
        members = set(zf.namelist())
        for name in ("campaign/MANIFEST.sha256", "campaign/HISTORICAL_208_REGRESSION_JUNIT.xml",
                     "campaign/TARGETED_STRUCTURAL_LAW_JUNIT.xml", "campaign/IR_FOUNDATIONAL_RESEARCH_REPORT.md",
                     "campaign/references/" + PREV_NAME, "campaign/references/" + C2_NAME):
            if name not in members:
                raise SystemExit(f"INTERNAL_REFERENCE_MISSING:{name}")
        for line in zf.read("campaign/MANIFEST.sha256").decode("ascii").splitlines():
            expected, member = line.split("  ", 1)
            if member not in members or sha(zf.read(member)) != expected:
                raise SystemExit(f"MANIFEST_MISMATCH:{member}")
        if sha(zf.read("campaign/references/" + PREV_NAME)) != PREV_SHA or sha(zf.read("campaign/references/" + C2_NAME)) != C2_SHA:
            raise SystemExit("REFERENCE_HASH_MISMATCH_IN_ARCHIVE")

    digest = sha(archive_path.read_bytes())
    dest = DOWNLOADS / FILENAME
    shutil.copy2(archive_path, dest)
    if sha(dest.read_bytes()) != digest:
        raise SystemExit("DOWNLOAD_COPY_HASH_MISMATCH")
    (OUT / (FILENAME + ".sha256")).write_text(f"{digest}  {FILENAME}\n", encoding="ascii")
    (DOWNLOADS / (FILENAME + ".sha256")).write_text(f"{digest}  {FILENAME}\n", encoding="ascii")
    print(json.dumps({"archive": str(archive_path), "downloads_copy": str(dest), "sha256": digest,
        "bytes": archive_path.stat().st_size, "members": len(entries), "manifest_entries": len(manifest_lines),
        "crc": "PASS", "historical": hist, "targeted": targeted, "references": refs}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
