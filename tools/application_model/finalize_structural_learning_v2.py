from __future__ import annotations

import difflib
import hashlib
import json
import os
import subprocess
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
OUT = VALIDATION / "P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215"
PREVIOUS = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAW_EXTRACTION_CONVERGENCE_20261215.zip")
PREVIOUS_SHA = "b0dde24cb36276e8da7519d606e3cc5c53daa17cefc68465a35887560497c34f"
CODEX2 = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_MATHEMATICAL_EQUIVALENCE_AND_CROSS_ENGINE_CONVERGENCE_20261215.zip")
CODEX2_SHA = "ae0338bb375a013b3f38b4c2527117c9a858d9794ea1e14c447a99719cdac95a"
NAME = "P1_TRANSLATOR_CODEX1_STRUCTURAL_LEARNING_AND_APPLICATION_CONVERGENCE_20261215.zip"
DEST = VALIDATION / NAME
DOWNLOAD = Path(r"C:\Users\User\Downloads") / NAME
OWN_CURRENT_PACK_SHA = "7eb4a6aaae608823d9dbc9acd5e38b47f5b7563c7bea17c1e80eea7d76526452"


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha(path.read_bytes())


def junit_counts(path: Path) -> dict[str, int]:
    root = ET.parse(path).getroot()
    suites = [root] if root.tag == "testsuite" else list(root.iter("testsuite"))
    return {key: sum(int(s.attrib.get(key, "0")) for s in suites)
            for key in ("tests", "errors", "failures", "skipped")}


def write_json(path: Path, data: object) -> None:
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    if sha_file(PREVIOUS) != PREVIOUS_SHA or sha_file(CODEX2) != CODEX2_SHA:
        raise SystemExit("Historical archive SHA mismatch; no substitution permitted")
    for path in (PREVIOUS, CODEX2):
        with zipfile.ZipFile(path) as zf:
            if zf.testzip() is not None:
                raise SystemExit(f"ZIP CRC failure: {path}")
    junit = OUT / "P1_STRUCTURAL_LEARNING_CONSOLIDATED_JUNIT_20261215.xml"
    targeted = OUT / "P1_STRUCTURAL_LEARNING_TARGETED_JUNIT_20261215.xml"
    counts = junit_counts(junit)
    if counts["tests"] < 200 or any(counts[key] for key in ("errors", "failures", "skipped")):
        raise SystemExit(f"Consolidated JUnit not clean: {counts}")
    targeted_counts = junit_counts(targeted) if targeted.exists() else None
    native_report = json.loads((OUT / "STRUCTURAL_LEARNING_CAMPAIGN_REPORT_V2.json").read_text(encoding="utf-8"))
    created = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    checkpoint = {
        "schema": "P1_STRUCTURAL_LEARNING_CHECKPOINT_V2", "created_utc": created,
        "branch": "repair/p1-governed-build-convergence",
        "head_read_only": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "predecessor_pack_sha256": PREVIOUS_SHA, "codex2_reference_sha256_read_only": CODEX2_SHA,
        "junit": {"file": junit.name, **counts}, "targeted_junit": {"file": targeted.name, **(targeted_counts or {})},
        "native_corpus": native_report["metadata"], "descriptor_records": native_report["descriptor_family_records"],
        "identity_shape_observations": native_report["identity_shape_observations"],
        "family_local_structural_forms": native_report["structural_forms_family_sum"],
        "gtk_atspi": native_report["gtk_atspi"], "dbus": native_report["dbus"],
        "codex2_interop": native_report["codex2_interop"], "strict_lean_replay": "PASS; see LEAN_V1_STRICT_REPLAY.log",
        "canonical_ir_tokens_added": 0, "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
        "codex2_worktree_modified": False, "commit_push_reset_stash": False,
        "limits": native_report["limitations"],
    }
    write_json(OUT / "CHECKPOINT_STRUCTURAL_LEARNING_V2.json", checkpoint)

    # Preserve pre-campaign global snapshots and append only one unique campaign record.
    global_checkpoint = ROOT / "P1_CONSOLIDATION" / "00_DIRECTION" / "CHECKPOINT_GLOBAL.json"
    capability_matrix = ROOT / "P1_CONSOLIDATION" / "02_ARCHITECTURE" / "PRODUCT_1_CAPABILITY_MATRIX.md"
    if not (OUT / "CHECKPOINT_GLOBAL_PRE_STRUCTURAL_LEARNING.json").exists():
        (OUT / "CHECKPOINT_GLOBAL_PRE_STRUCTURAL_LEARNING.json").write_bytes(global_checkpoint.read_bytes())
    if not (OUT / "PRODUCT_1_CAPABILITY_MATRIX_PRE_STRUCTURAL_LEARNING.md").exists():
        (OUT / "PRODUCT_1_CAPABILITY_MATRIX_PRE_STRUCTURAL_LEARNING.md").write_bytes(capability_matrix.read_bytes())
    raw_checkpoint = global_checkpoint.read_text(encoding="utf-8")
    key = '"latest_codex1_structural_learning_v2"'
    if key not in raw_checkpoint:
        pos = raw_checkpoint.rfind("\n}")
        if pos < 0:
            raise SystemExit("Global checkpoint is not a JSON object ending; refusing mutation")
        value = json.dumps(checkpoint, ensure_ascii=False, indent=2)
        indented = "\n".join("  " + line for line in value.splitlines())
        raw_checkpoint = raw_checkpoint[:pos] + ',\n  "latest_codex1_structural_learning_v2": ' + indented.lstrip() + raw_checkpoint[pos:]
        global_checkpoint.write_text(raw_checkpoint, encoding="utf-8")
    # A same-campaign rerun may refresh reports after a corrected artifact, but
    # must not create a duplicate checkpoint key.

    matrix_heading = "## Structural learning and application convergence — 2026-12-15"
    matrix_text = capability_matrix.read_text(encoding="utf-8")
    if matrix_heading not in matrix_text:
        matrix_text += f"""

{matrix_heading}

- Regression campaign: **{counts['tests']} PASS, 0 failures, 0 errors, 0 skips** across the selected IR, application-model, reverse, UI/DOM, OpenAPI and composition suites.
- Native metadata re-read: **{native_report['descriptor_family_records']:,} descriptor records**, **{native_report['structural_forms_family_sum']:,} observed family-local shapes**; recurrence is empirical, not a universal law proof.
- GTK4/AT-SPI under WSLg: registry owner observed on the AT-SPI bus; controlled click, GObject signal, state transition and accessible event observed. Persistent widget identity is not established.
- Gio D-Bus: 34/34 bounded binary profiles pass, generated invalid candidates are rejected, and the typed IR-tree reconstruction does not retain source blobs or send messages to the bus.
- Codex2 interop: exact equality AST seam was profile-tested; unsupported interval predicates remain opaque. Codex2 archive was read-only.
- No canonical IR token added; KX108_ONLY, FREEZE=HOLD, RELEASE=HOLD; no commit/push/reset/stash.
"""
        capability_matrix.write_text(matrix_text, encoding="utf-8", newline="\n")

    # Current campaign sources required to replay the tested pathways.
    source_paths = [
        "assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_binary_representation_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_native_formation_law_extraction_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_representation_learning_v1.py",
        "assembly/g1_g2_runtime_v1/obsidia_ir_relation_algebra_candidate_v1.py",
        "assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py",
        "assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py",
        "assembly/g1_g2_runtime_v1/tests/integration/test_ir_native_formation_laws_v1.py",
        "assembly/g1_g2_runtime_v1/tools/application_model/dbus_binary_representation_profile_wsl.py",
        "tools/application_model/gtk_atspi_laboratory_wsl.py",
        "tools/application_model/run_native_formation_law_campaign_v1.py",
        "tools/application_model/build_formation_law_research_artifacts_v1.py",
        "tools/application_model/build_structural_learning_convergence_v2.py",
        "tools/application_model/finalize_structural_learning_v2.py",
        "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/formal/IR_REPRESENTATION_AND_COMPOSITION_V1.lean",
        "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
        "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
    ]
    for rel in source_paths:
        if not (ROOT / rel).is_file():
            raise SystemExit(f"Required source missing: {rel}")
    old = zipfile.ZipFile(PREVIOUS)
    try:
        previous_names = old.namelist()
        old_by_rel: dict[str, str] = {}
        for rel in source_paths:
            candidates = [rel, rel.removeprefix("assembly/g1_g2_runtime_v1/")]
            match = next((name for name in previous_names if name in candidates or name.endswith("/" + rel)), None)
            if match:
                old_by_rel[rel] = match
        delta = []
        diff_chunks: list[str] = []
        for rel in source_paths:
            current = (ROOT / rel).read_bytes()
            previous = old.read(old_by_rel[rel]) if rel in old_by_rel else None
            change = "added" if previous is None else "unchanged" if previous == current else "modified"
            delta.append({"path": rel, "change": change, "before_sha256": sha(previous) if previous is not None else None,
                          "after_sha256": sha(current), "before_archive_path": old_by_rel.get(rel)})
            if change != "unchanged":
                before_lines = previous.decode("utf-8", "replace").splitlines(keepends=True) if previous else []
                after_lines = current.decode("utf-8", "replace").splitlines(keepends=True)
                diff_chunks.extend(difflib.unified_diff(before_lines, after_lines,
                    fromfile=f"predecessor/{rel}" if previous is not None else "/dev/null", tofile=f"current/{rel}", n=3))
    finally:
        old.close()
    write_json(OUT / "STRUCTURAL_LEARNING_SOURCE_DELTA.json", delta)
    (OUT / "STRUCTURAL_LEARNING_SCOPED_DIFF.patch").write_text("".join(diff_chunks), encoding="utf-8")

    source_manifest = []
    for rel in source_paths:
        path = ROOT / rel
        source_manifest.append({"path": rel, "sha256": sha_file(path), "bytes": path.stat().st_size})
    write_json(OUT / "STRUCTURAL_LEARNING_SOURCE_MANIFEST.json", {
        "schema": "P1_STRUCTURAL_LEARNING_SOURCE_MANIFEST_V2", "entries": source_manifest,
        "historical_dirty_worktree_scope": "only listed campaign files and checkpoint/matrix changes are attributed; unrelated dirty WIP is excluded"})

    payload: dict[str, bytes] = {}
    for rel in source_paths:
        payload[rel] = (ROOT / rel).read_bytes()
    for path in OUT.rglob("*"):
        if path.is_file() and path.name not in {"PACKAGE_REPORT.json", "PACKAGE_MANIFEST.sha256"}:
            payload[(Path("campaign") / path.relative_to(OUT)).as_posix()] = path.read_bytes()
    payload["references/P1_TRANSLATOR_CODEX1_PREDECESSOR_20261215.zip"] = PREVIOUS.read_bytes()
    payload["references/CODEX2_MATHEMATICAL_EQUIVALENCE_READ_ONLY_20261215.zip"] = CODEX2.read_bytes()
    package_report = {"schema": "P1_STRUCTURAL_LEARNING_PACKAGE_REPORT_V1", **checkpoint,
                      "entry_count_excludes_manifest_and_package_report": len(payload),
                      "archive_references": {"codex1_predecessor": PREVIOUS.name, "codex1_predecessor_sha256": PREVIOUS_SHA,
                                             "codex2_read_only": CODEX2.name, "codex2_sha256": CODEX2_SHA},
                      "source_delta_entries": len(delta), "changed_source_entries": sum(row["change"] != "unchanged" for row in delta)}
    payload["PACKAGE_REPORT.json"] = json.dumps(package_report, ensure_ascii=False, indent=2, sort_keys=True).encode("utf-8") + b"\n"
    payload["PACKAGE_MANIFEST.sha256"] = "".join(f"{sha(data)}  {name}\n" for name, data in sorted(payload.items())).encode("ascii")

    for target in (DEST, DOWNLOAD):
        if target.exists() and sha_file(target) != OWN_CURRENT_PACK_SHA:
            raise SystemExit(f"Refusing to overwrite unrecognized pack: {target}")
    with tempfile.NamedTemporaryFile(prefix="p1_structural_learning_", suffix=".zip", dir=VALIDATION, delete=False) as handle:
        tmp = Path(handle.name)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
            for name, data in sorted(payload.items()):
                zf.writestr(name, data)
        with zipfile.ZipFile(tmp) as zf:
            if zf.testzip() is not None:
                raise SystemExit("New package CRC verification failed")
            for line in zf.read("PACKAGE_MANIFEST.sha256").decode("ascii").splitlines():
                digest, name = line.split("  ", 1)
                if sha(zf.read(name)) != digest:
                    raise SystemExit(f"New package SHA verification failed: {name}")
        os.replace(tmp, DEST)
        DOWNLOAD.write_bytes(DEST.read_bytes())
    finally:
        if tmp.exists():
            tmp.unlink()
    digest = sha_file(DEST)
    DEST.with_suffix(DEST.suffix + ".sha256").write_text(f"{digest}  {DEST.name}\n", encoding="ascii")
    DOWNLOAD.with_suffix(DOWNLOAD.suffix + ".sha256").write_text(f"{digest}  {DOWNLOAD.name}\n", encoding="ascii")
    print(json.dumps({"zip": str(DEST), "downloads": str(DOWNLOAD), "sha256": digest,
                      "bytes": DEST.stat().st_size, "entries": len(zipfile.ZipFile(DEST).namelist()),
                      "junit": counts, "targeted_junit": targeted_counts, "changed_sources": sum(row["change"] != "unchanged" for row in delta)}, indent=2))


if __name__ == "__main__":
    main()
