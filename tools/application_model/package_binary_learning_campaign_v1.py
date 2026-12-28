from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
VALIDATION = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION"
OUT = VALIDATION / "P1_IR_BINARY_MATH_LEARNING_20261215"
PREVIOUS_ZIP = VALIDATION / "P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215.zip"
CODEX2_ZIP = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_IR_SUFFICIENCY_INDUSTRIAL_REVERSE_CONVERGENCE_20261215.zip")
DEST = VALIDATION / "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215.zip"
DOWNLOAD = Path(r"C:\Users\User\Downloads") / DEST.name
PREVIOUS_SHA = "c342928801b51502f6bb602ec5ff84e0ad3bee597704b6740106e1b5bc5ce04c"
CODEX2_SHA = "92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0"


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha_file(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def require_hash(path: Path, expected: str) -> None:
    if not path.is_file() or sha_file(path) != expected:
        raise SystemExit(f"Reference hash mismatch: {path}")


if DEST.exists() or DOWNLOAD.exists():
    raise SystemExit("Refusing to overwrite an existing final archive or Downloads copy.")
require_hash(PREVIOUS_ZIP, PREVIOUS_SHA)
require_hash(CODEX2_ZIP, CODEX2_SHA)

qualification = json.loads((OUT / "P1_IR_BINARY_MATH_QUALIFICATION_20261215.json").read_text(encoding="utf-8"))
if qualification["current_tests"] != {"tests": 185, "errors": 0, "failures": 0, "skipped": 0}:
    raise SystemExit("Final JUnit results do not match the qualifying threshold.")

payload_paths = [
    "assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_binary_representation_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_relation_algebra_candidate_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_representation_learning_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_model_comparison_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_dbus_native_validate_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_dbus_lab_service_v1.py",
    "assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
    "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json",
    "assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_l2_structural_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_operation_graph_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_structural_reverse_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_trace_and_os3_binding_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_sufficiency_research_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_translation_composition_v1.py",
    "tools/application_model/build_binary_learning_campaign_v1.py",
    "tools/application_model/finalize_binary_learning_campaign_v1.py",
    "tools/application_model/package_binary_learning_campaign_v1.py",
    "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
    "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
    "P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json",
]
payload_paths += ["P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/" + p.relative_to(OUT).as_posix()
                  for p in OUT.rglob("*") if p.is_file()]

with tempfile.TemporaryDirectory(prefix="p1_binary_math_pack_") as temp_name:
    stage = Path(temp_name) / "P1_IR_BINARY_MATH_LEARNING_20261215"
    stage.mkdir()
    for rel in sorted(set(payload_paths)):
        source = ROOT / rel
        if not source.is_file():
            raise SystemExit(f"Required deliverable missing: {rel}")
        target = stage / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)

    references = stage / "references"
    references.mkdir()
    shutil.copyfile(PREVIOUS_ZIP, references / "P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215.zip")
    shutil.copyfile(CODEX2_ZIP, references / "CODEX2_IR_SUFFICIENCY_READ_ONLY_20261215.zip")

    report = {
        "schema": "P1_IR_BINARY_MATH_LEARNING_PACKAGE_REPORT_V1",
        "created_utc": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "branch": "repair/p1-governed-build-convergence",
        "head_read_only": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "historical_codex1_archive_sha256": PREVIOUS_SHA,
        "codex2_archive_sha256": CODEX2_SHA,
        "codex2_access": "READ_ONLY_ARCHIVE; no worktree or source changes",
        "python": sys.version,
        "qualification": qualification,
        "lean": {"toolchain": "4.36.0", "strict_compile": "PASS", "axioms": "reported in package"},
        "token_coverage": "12/12 candidate term-sort productions; canonical alphabet unchanged",
        "binary_profiles": {"u8": "256/256 exhaustive bit/octet comparison", "signed_i32": "bounded vector/boundary tests",
                            "strict_utf8": "finite valid and invalid samples", "ieee_binary32": "rounding sample with loss report"},
        "limits": ["not universal representation sufficiency", "not minimality or irreducibility", "no Python runtime proof from Lean",
                   "no raw COM/WinRT/ETW/D-Bus wire layout qualification", "no controlled GTK/AT-SPI application qualification",
                   "model C unimplemented and not scored"],
        "protections": {"canonical_tokens_added": 0, "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
                        "Codex2_worktree_modified": False, "commit_push_reset_stash": False},
        "payload_files": len(set(payload_paths)) + 2,
    }
    (stage / "PACKAGE_REPORT.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    files = sorted(path for path in stage.rglob("*") if path.is_file())
    manifest = "".join(f"{sha_file(path)}  {path.relative_to(stage).as_posix()}\n" for path in files)
    (stage / "MANIFEST.sha256").write_text(manifest, encoding="ascii")
    temp_zip = DEST.with_suffix(".tmp.zip")
    with zipfile.ZipFile(temp_zip, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
        for path in sorted(stage.rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(stage).as_posix())
    with zipfile.ZipFile(temp_zip, "r") as archive:
        bad = archive.testzip()
        if bad:
            raise SystemExit(f"ZIP CRC error: {bad}")
        lines = archive.read("MANIFEST.sha256").decode("ascii").splitlines()
        for line in lines:
            digest, rel = line.split("  ", 1)
            if sha_bytes(archive.read(rel)) != digest:
                raise SystemExit(f"Manifest digest mismatch: {rel}")
        if sha_bytes(archive.read("references/P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215.zip")) != PREVIOUS_SHA:
            raise SystemExit("Historical Codex1 archive integrity failure")
        if sha_bytes(archive.read("references/CODEX2_IR_SUFFICIENCY_READ_ONLY_20261215.zip")) != CODEX2_SHA:
            raise SystemExit("Codex2 reference archive integrity failure")
        entry_count = len(archive.namelist())
    os.replace(temp_zip, DEST)
    shutil.copyfile(DEST, DOWNLOAD)

digest = sha_file(DEST)
if sha_file(DOWNLOAD) != digest:
    raise SystemExit("Downloads copy hash mismatch")
sidecar = f"{digest}  {DEST.name}\n"
DEST.with_suffix(DEST.suffix + ".sha256").write_text(sidecar, encoding="ascii")
DOWNLOAD.with_suffix(DOWNLOAD.suffix + ".sha256").write_text(sidecar, encoding="ascii")
print(json.dumps({"zip": str(DEST), "downloads_copy": str(DOWNLOAD), "sha256": digest,
                  "entries": entry_count, "bytes": DEST.stat().st_size}, indent=2))
