from __future__ import annotations

import difflib
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
OUT = VALIDATION / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215"
PREVIOUS = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215.zip")
CODEX2 = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_MATHEMATICAL_LAW_EXTRACTION_CONVERGENCE_20261215.zip")
DEST = VALIDATION / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAW_EXTRACTION_CONVERGENCE_20261215.zip"
DOWNLOAD = Path(r"C:\Users\User\Downloads") / DEST.name
PREVIOUS_SHA = "5a8b05897a7cfabc8e323d07a7ebd77b73cf311cfae829d6fb269680dbc4f047"
CODEX2_SHA = "fe5d94949b766f14f728622bc8f17fc7c2af9164ec13da8c1ae8e150efa9e1a3"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha(path.read_bytes())


def write_json(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def junit_counts(path: Path) -> dict[str, int]:
    import xml.etree.ElementTree as ET
    suite = ET.parse(path).getroot()
    nodes = [suite] if suite.tag == "testsuite" else list(suite.iter("testsuite"))
    return {key: sum(int(n.attrib.get(key, "0")) for n in nodes)
            for key in ("tests", "errors", "failures", "skipped")}


if DEST.exists() and sha_file(DEST) != "7847ab4f5e7cc6ceeaffce17387391d734d4e6149a0adc5754da1b98d5ffcd85":
    raise SystemExit("Refusing to overwrite a pack not created by this campaign run")
if DOWNLOAD.exists() and sha_file(DOWNLOAD) != "7847ab4f5e7cc6ceeaffce17387391d734d4e6149a0adc5754da1b98d5ffcd85":
    raise SystemExit("Refusing to overwrite an unrecognized Downloads artifact")
if sha_file(PREVIOUS) != PREVIOUS_SHA or sha_file(CODEX2) != CODEX2_SHA:
    raise SystemExit("Previous pack hash mismatch; stopping without substitution")

consolidated = OUT / "P1_IR_FORMATION_LAWS_CONSOLIDATED_JUNIT_20261215.xml"
targeted = OUT / "P1_IR_FORMATION_LAWS_TARGETED_JUNIT_20261215.xml"
counts, target_counts = junit_counts(consolidated), junit_counts(targeted)
if counts != {"tests": 192, "errors": 0, "failures": 0, "skipped": 0}:
    raise SystemExit(f"Unexpected consolidated test counts: {counts}")
if target_counts != {"tests": 27, "errors": 0, "failures": 0, "skipped": 0}:
    raise SystemExit(f"Unexpected targeted test counts: {target_counts}")

binary_root = VALIDATION / "P1_IR_BINARY_MATH_LEARNING_20261215"
with zipfile.ZipFile(PREVIOUS) as old:
    old.testzip()
    old_names = set(old.namelist())
    old_entries = {n: old.read(n) for n in old_names if not n.endswith("/")}

checkpoint_path = ROOT / "P1_CONSOLIDATION" / "00_DIRECTION" / "CHECKPOINT_GLOBAL.json"
matrix_path = ROOT / "P1_CONSOLIDATION" / "02_ARCHITECTURE" / "PRODUCT_1_CAPABILITY_MATRIX.md"
manifest_path = ROOT / "P1_CONSOLIDATION" / "06_SOURCES_ET_DEPENDANCES" / "SOURCE_MANIFEST.json"
shutil.copyfile(checkpoint_path, OUT / "CHECKPOINT_GLOBAL_PRE_FORMATION_LAWS.json")
shutil.copyfile(matrix_path, OUT / "PRODUCT_1_CAPABILITY_MATRIX_PRE_FORMATION_LAWS.md")
shutil.copyfile(manifest_path, OUT / "SOURCE_MANIFEST_PRE_FORMATION_LAWS.json")

checkpoint_record = {
    "campaign": "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAW_EXTRACTION_CONVERGENCE_20261215",
    "as_of_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    "previous_pack_sha256": PREVIOUS_SHA,
    "codex2_archive_sha256_read_only": CODEX2_SHA,
    "codex2_worktree_modified": False,
    "qualification": {**counts, "junit": "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215/P1_IR_FORMATION_LAWS_CONSOLIDATED_JUNIT_20261215.xml"},
    "targeted": {**target_counts, "junit": "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215/P1_IR_FORMATION_LAWS_TARGETED_JUNIT_20261215.xml"},
    "binary": {"u8_roundtrips": 256, "i32_utf8_examples": 10, "float_profiles": 4,
               "integer_to_float_rounding_detected": True, "intermediate_and_target_losses_recorded": True},
    "composition": {"contradiction_refused": True, "unknown_predicate_remains_open": True,
                     "bounded_local_profile_replayed": True, "external_evidence_authenticity_proved": False},
    "industrial_metadata": {"com_type_libraries_registered": 435, "com_files_examined": 397,
                            "com_libraries_read": 391, "com_native_refusals": 6,
                            "com_types": 10147, "com_methods": 60095, "com_properties_fields": 27284,
                            "winmd_files_read": 20, "winrt_types": 6630, "winrt_methods": 30263,
                            "winrt_properties_events": 15856, "gi_namespaces": 21, "gi_types": 33,
                            "gi_callables": 560, "gi_properties_signals": 61,
                            "etw_providers_detected": 1224, "etw_manifests_read": 6,
                            "etw_event_descriptors": 2792, "etw_live_session_or_capture": False},
    "dbus_binary": {"positive_endian_profiles": 34, "negative_native_header_refusals": 2,
                    "bus_send": False, "service_method_invoked": False},
    "corpus_status": "native metadata re-read and grouped empirically; grouping recurrence is not a validity or universality proof",
    "lean": {"version": "4.36.0", "strict_compile": "PASS", "axioms": "see Lean bridge report; Python runtime conformance not proved"},
    "relation_algebra": {"control_successor_path_result": "CONTROL_REACHABILITY_CANDIDATE",
                         "not_emitted_as_observed_successor": True, "causality_inferred": False},
    "canonical_tokens_added": 0,
    "universal_sufficiency_or_minimality_proved": False,
    "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
    "commit_push_reset_stash": False,
}
write_json(OUT / "CHECKPOINT_FORMATION_LAWS_20261215.json", checkpoint_record)

# Append a unique top-level checkpoint key without normalizing the large legacy JSON.
raw_checkpoint = checkpoint_path.read_text(encoding="utf-8")
if '"latest_codex1_formation_law_extraction"' not in raw_checkpoint:
    marker = "\n}"
    pos = raw_checkpoint.rfind(marker)
    if pos < 0:
        raise SystemExit("Global checkpoint does not end as an object")
    global_entry = json.dumps({"latest_codex1_formation_law_extraction": checkpoint_record}, ensure_ascii=False, indent=2)
    checkpoint_path.write_text(raw_checkpoint[:pos] + ",\n" + global_entry[2:-2] + raw_checkpoint[pos:], encoding="utf-8")

matrix_section = f"""

## Formation-law extraction and binary representation convergence — 2026-12-15

Current relevant suites: **192 PASS, 0 failures, 0 errors, 0 skips**; targeted grammar and native-formation suites: **27/27 PASS**. The integer-to-float codec now records conversion rounding before target encoding, retains a source-value digest, and reports intermediate and target-width losses separately. Transformation composition refuses the reproduced contradictory seam; unsupported predicates remain OPEN, and PROFILE_TESTED is limited to locally replayed profiles. Two CONTROL_SUCCESSOR edges derive only a `CONTROL_REACHABILITY_CANDIDATE`, never an observed immediate successor.

Native metadata was re-read through COM, WinMD, GIRepository and an allowlisted set of ETW manifests; these are structural descriptor counts, not executable capability qualifications. Gio performed 34 typed D-Bus endian roundtrips and rejected two invalid header profiles; no D-Bus call was sent. Lean 4.36.0 strict compilation passed for the bounded bit-list/Fin bridge; this proves no Python runtime binding. Codex2 archive was hash-verified read-only. The canonical 12-token IR alphabet remains unchanged; universal sufficiency, minimality and autonomous learning are not claimed. KX108_ONLY; FREEZE=HOLD; RELEASE=HOLD.
"""
old_matrix = matrix_path.read_text(encoding="utf-8")
heading = "## Formation-law extraction and binary representation convergence — 2026-12-15"
if heading in old_matrix:
    old_matrix = old_matrix[:old_matrix.index(heading)].rstrip() + "\n"
matrix_path.write_text(old_matrix + matrix_section, encoding="utf-8", newline="\n")

report = {
    "schema": "P1_FORMATION_LAW_EXTRACTION_CAMPAIGN_REPORT_V1",
    "campaign": checkpoint_record["campaign"],
    "previous_pack_sha256": PREVIOUS_SHA,
    "codex2_archive_sha256": CODEX2_SHA,
    "codex2_access": "READ_ONLY; no worktree or source changes",
    "consolidated_tests": counts,
    "targeted_tests": target_counts,
    "native_reextraction": checkpoint_record["industrial_metadata"],
    "dbus_binary_profiles": checkpoint_record["dbus_binary"],
    "composition_limits": checkpoint_record["composition"],
    "float_loss_fix": "typed original value hashed before cast; conversion and target-width roundings reported independently",
    "lean": checkpoint_record["lean"],
    "relation_result": checkpoint_record["relation_algebra"],
    "limits": ["finite corpus recurrence is not a universal formation law", "metadata reading is not capability execution",
               "no general predicate satisfiability", "no independent evidence authenticity", "no Python Lean binding proof",
               "no universal IR sufficiency or minimality", "no autonomous inference", "no GTK accessible application qualification"],
    "invariants": {"canonical_tokens_added": 0, "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
                   "commit_push_reset_stash": False, "codex2_worktree_modified": False},
}
write_json(OUT / "FORMATION_LAW_CAMPAIGN_REPORT.json", report)

# Full scoped source delta against the audited predecessor ZIP.
source_relpaths = [
    "assembly/g1_g2_runtime_v1/obsidia_binary_representation_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_relation_algebra_candidate_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_representation_learning_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_native_formation_laws_v1.py",
    "assembly/g1_g2_runtime_v1/tools/application_model/dbus_binary_representation_profile_wsl.py",
    "assembly/g1_g2_runtime_v1/obsidia_native_formation_law_extraction_v1.py",
    "tools/application_model/run_native_formation_law_campaign_v1.py",
    "tools/application_model/build_formation_law_research_artifacts_v1.py",
    "tools/application_model/finalize_formation_law_campaign_v1.py",
]
with zipfile.ZipFile(PREVIOUS) as old:
    old_by_suffix = {name: name for name in old.namelist() if not name.endswith("/")}
    old_runtime_prefix = "assembly/g1_g2_runtime_v1/"
    old_root_prefix = "tools/application_model/"
    prior_text = {}
    for path in source_relpaths:
        candidate = path
        if candidate not in old_by_suffix:
            # Earlier packs store runtime-local files at archive root.
            candidate = path.removeprefix(old_runtime_prefix) if path.startswith(old_runtime_prefix) else path
        if candidate in old_by_suffix:
            try:
                prior_text[path] = old.read(candidate).decode("utf-8").splitlines(keepends=True)
            except UnicodeDecodeError:
                prior_text[path] = []
        else:
            prior_text[path] = []

diff_lines = []
delta_rows = []
for path in source_relpaths:
    current = (ROOT / path).read_bytes()
    candidate = path
    if candidate not in old_entries:
        candidate = path.removeprefix("assembly/g1_g2_runtime_v1/") if path.startswith("assembly/g1_g2_runtime_v1/") else path
    before_bytes = old_entries.get(candidate)
    kind = "added" if before_bytes is None else ("modified" if before_bytes != current else "unchanged")
    delta_rows.append({"path": path, "change": kind, "before_sha256": sha(before_bytes) if before_bytes is not None else None,
                       "after_sha256": sha(current)})
    if kind != "unchanged":
        try:
            after_lines = current.decode("utf-8").splitlines(keepends=True)
            before_lines = prior_text[path]
            diff_lines.extend(difflib.unified_diff(before_lines, after_lines,
                                                   fromfile=f"previous/{path}" if before_lines else "/dev/null",
                                                   tofile=f"current/{path}", n=3))
        except UnicodeDecodeError:
            pass
(OUT / "FORMATION_LAW_SOURCE_DELTA.json").write_text(json.dumps(delta_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
(OUT / "FORMATION_LAW_SCOPED_DIFF.patch").write_text("".join(diff_lines), encoding="utf-8")

source_paths = source_relpaths + [
    "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
    "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
]
manifest_rows = [{"path": p, "sha256": sha_file(ROOT / p), "bytes": (ROOT / p).stat().st_size} for p in source_paths]
write_json(OUT / "FORMATION_LAW_SOURCE_MANIFEST.json", {
    "schema": "P1_FORMATION_LAW_SOURCE_MANIFEST_V1", "entries": manifest_rows,
    "legacy_global_manifest": "preserved as pre-campaign snapshot; it contains duplicate JSON keys, so this pack uses its own strict manifest",
})

payload: dict[str, bytes] = {}
for path in source_paths:
    payload[path] = (ROOT / path).read_bytes()
for path in OUT.rglob("*"):
    if path.is_file():
        payload[(Path("P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215") / path.relative_to(OUT)).as_posix()] = path.read_bytes()
payload["references/P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215.zip"] = PREVIOUS.read_bytes()
payload["references/CODEX2_MATHEMATICAL_LAW_EXTRACTION_READ_ONLY_20261215.zip"] = CODEX2.read_bytes()

package_report = {
    **report,
    "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
    "branch": "repair/p1-governed-build-convergence",
    "head_read_only": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
    "entry_count_excludes_manifest_and_package_report": len(payload),
    "diff_scope": "all current campaign source files versus exact predecessor ZIP entries; historical unrelated WIP excluded",
}
payload["PACKAGE_REPORT.json"] = json.dumps(package_report, ensure_ascii=False, indent=2).encode("utf-8") + b"\n"
manifest = "".join(f"{sha(data)}  {name}\n" for name, data in sorted(payload.items())).encode("ascii")
payload["MANIFEST.sha256"] = manifest

with tempfile.NamedTemporaryFile(prefix="p1_formation_laws_", suffix=".zip", dir=VALIDATION, delete=False) as handle:
    temp_zip = Path(handle.name)
try:
    with zipfile.ZipFile(temp_zip, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for name, data in sorted(payload.items()):
            archive.writestr(name, data)
    with zipfile.ZipFile(temp_zip) as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"ZIP CRC failed: {bad}")
        lines = archive.read("MANIFEST.sha256").decode("ascii").splitlines()
        for line in lines:
            digest, name = line.split("  ", 1)
            if sha(archive.read(name)) != digest:
                raise SystemExit(f"Manifest failed for {name}")
    os.replace(temp_zip, DEST)
    shutil.copyfile(DEST, DOWNLOAD)
finally:
    if temp_zip.exists():
        temp_zip.unlink()

if sha_file(DOWNLOAD) != sha_file(DEST):
    raise SystemExit("Downloads copy hash mismatch")
digest = sha_file(DEST)
sidecar = f"{digest}  {DEST.name}\n"
DEST.with_suffix(DEST.suffix + ".sha256").write_text(sidecar, encoding="ascii")
DOWNLOAD.with_suffix(DOWNLOAD.suffix + ".sha256").write_text(sidecar, encoding="ascii")
print(json.dumps({"zip": str(DEST), "downloads_copy": str(DOWNLOAD), "sha256": digest,
                  "entries": len(zipfile.ZipFile(DEST).namelist()), "bytes": DEST.stat().st_size,
                  "tests": counts, "targeted": target_counts}, indent=2))
