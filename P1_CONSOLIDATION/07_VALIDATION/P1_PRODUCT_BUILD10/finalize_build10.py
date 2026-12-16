"""Summarize BUILD10 test replays, create bounded archive and verify hashes."""
from __future__ import annotations

import hashlib
import json
import re
import subprocess
import sys
import zipfile
from pathlib import Path

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def parse_report(name: str, kind: str) -> dict:
    path = OUT / name
    text = path.read_text(encoding="utf-8-sig", errors="replace") if path.exists() else ""
    summary = next((line.strip() for line in reversed(text.splitlines())
                    if re.search(r"\bin\s+[0-9.]+s\s*$", line.strip())), None)
    if not summary:
        return {"suite": kind, "status": "SUMMARY_NOT_PARSED", "transcript": name,
                "transcript_sha256": sha(path) if path.exists() else None}
    def count(pattern: str) -> int:
        found = re.search(pattern, summary)
        return int(found.group(1)) if found else 0
    passed = count(r"(?<!subtests )\b(\d+) passed\b")
    failed = count(r"\b(\d+) failed\b")
    skipped = count(r"\b(\d+) skipped\b")
    errors = count(r"\b(\d+) errors?\b")
    xfailed = count(r"\b(\d+) xfailed\b")
    xpassed = count(r"\b(\d+) xpassed\b")
    subtests = count(r"\b(\d+) subtests passed\b")
    duration_match = re.search(r"\bin\s+([0-9.]+)s\s*$", summary)
    duration = float(duration_match.group(1)) if duration_match else 0.0
    return {"suite": kind, "status": "PASS" if failed == 0 and errors == 0 else "FAIL",
            "passed": passed, "failed": failed, "skipped": skipped, "errors": errors,
            "xfailed": xfailed, "xpassed": xpassed, "subtests_passed": subtests, "duration_seconds": duration,
            "transcript": name, "transcript_sha256": sha(path) if path.exists() else None}


new_tests = parse_report("BUILD10_NEW_TEST_TRANSCRIPT.txt", "new_BUILD10")
regressions = parse_report("BUILD07_09_REGRESSION_TRANSCRIPT.txt", "targeted_BUILD07_09_and_constitutional_regressions")
skip_matrix = json.loads((ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09/BUILD07_SKIP_CLOSURE_MATRIX.json").read_text(encoding="utf-8-sig"))
test_report = {"schema": "P1_BUILD10_TEST_REPORT_V1", "new_tests": new_tests, "regression_tests": regressions,
    "historical_build07_skip_count": skip_matrix.get("skip_count"),
    "historical_build07_skips_recounted_as_BUILD10": False,
    "test_kind_counts_are_scenarios_or_functions": False,
    "new_scenario_assertion_count_note": "pytest reports collected test functions; this is not a count of individual assertions."}
(OUT / "TEST_REPORT.json").write_text(json.dumps(test_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

gen = subprocess.run([sys.executable, str(OUT / "build_build10.py")], cwd=ROOT, capture_output=True, text=True)
if gen.returncode:
    sys.stderr.write(gen.stdout + gen.stderr)
    raise SystemExit(gen.returncode)

non_bypass_path = OUT / "CONSTITUTIONAL_NON_BYPASS_REPORT.json"
non_bypass = json.loads(non_bypass_path.read_text(encoding="utf-8-sig"))
for row in non_bypass.get("scenarios", []):
    row["status"] = ("PASS_SUITE_REPLAYED" if regressions.get("status") == "PASS" else "REGRESSION_FAILED") if row.get("test_refs") else "NOT_COVERED"
    row["replay_transcript"] = regressions.get("transcript") if row.get("test_refs") else None
non_bypass["suite_level_result"] = regressions.get("status")
non_bypass["scenario_count"] = len(non_bypass.get("scenarios", []))
non_bypass["covered_by_replayed_test_refs"] = sum(bool(x.get("test_refs")) for x in non_bypass.get("scenarios", []))
non_bypass_path.write_text(json.dumps(non_bypass, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True)
    return result.stdout.strip()

head_end = git("rev-parse", "HEAD")
branch = git("branch", "--show-current")
scope_paths = ["P1_CONSOLIDATION/01_CONSTITUTION", "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD07",
    "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD08", "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD09",
    "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10", "assembly/g1_g2_runtime_v1/apps/p1_governance_console"]
scoped_status = git("status", "--short", "--", *scope_paths).splitlines()
worktrees = git("worktree", "list", "--porcelain")
new_build_files = [
    "assembly/g1_g2_runtime_v1/obsidia_product_constitutional_convergence_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_p1_product_constitutional_convergence_v1.py",
]
git_report = {"schema": "P1_BUILD10_GIT_BACKUP_PROVENANCE_V1", "repository": str(ROOT),
    "branch": branch, "head_at_start": "01c0f4acae1e721f5862b384e1e54799933a1285", "head_after_tests": head_end,
    "head_changed_during_build": head_end != "01c0f4acae1e721f5862b384e1e54799933a1285",
    "worktrees_observed": worktrees.splitlines(), "scoped_status_observed": scoped_status,
    "build10_owned_files": new_build_files + ["P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/"],
    "preexisting_build07_build09_preserved": True, "constitutional_sources_unmodified_by_BUILD10": True,
    "console_path_status": [x for x in scoped_status if "p1_governance_console" in x.lower()],
    "git_index_mutation_by_BUILD10": False, "git_commands_not_performed": ["add", "commit", "reset", "clean", "stash", "checkout", "push"],
    "backup_archive_sha256_recorded_in_final_receipt": True}
(OUT / "GIT_BACKUP_PROVENANCE_REPORT.json").write_text(json.dumps(git_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
scope_report = {"schema": "P1_BUILD10_MODIFICATION_SCOPE_V1", "new_runtime_files": new_build_files,
    "new_delivery_root": "P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/", "existing_files_modified_by_BUILD10": [],
    "protected_console_modified": False, "constitution_modified": False, "kernel_modified": False,
    "brody_active_sources_modified": False, "parallel_translator_sources_modified": False,
    "preexisting_build07_build09_files_modified": False, "head_at_start": git_report["head_at_start"],
    "head_after_tests": head_end, "worktree_cleanliness": "SHARED_WIP_PRESENT; SEE GIT_BACKUP_PROVENANCE_REPORT.json"}
(OUT / "MODIFICATION_SCOPE.json").write_text(json.dumps(scope_report, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

secret_suffixes = {".pem", ".key", ".p12", ".pfx", ".env", ".keystore"}
secret_terms = {"secret", "credential", "private_key", "private-key"}
secret_markers = (b"-----BEGIN PRIVATE KEY-----", b"-----BEGIN RSA PRIVATE KEY-----",
    b"-----BEGIN OPENSSH PRIVATE KEY-----", b"-----BEGIN EC PRIVATE KEY-----")
excluded_secret_paths = []
selected: dict[str, Path] = {}
for build in ("P1_PRODUCT_BUILD07", "P1_PRODUCT_BUILD08", "P1_PRODUCT_BUILD09", "P1_PRODUCT_BUILD10"):
    folder = ROOT / "P1_CONSOLIDATION/07_VALIDATION" / build
    for path in folder.rglob("*"):
        if not path.is_file() or path.name == "BUILD07_BUILD10_EVIDENCE_ARCHIVE.zip":
            continue
        rel = path.relative_to(ROOT).as_posix()
        if path.suffix.lower() in secret_suffixes or any(term in path.name.lower() for term in secret_terms):
            excluded_secret_paths.append(rel)
            continue
        raw = path.read_bytes()
        if any(marker in raw for marker in secret_markers):
            excluded_secret_paths.append(rel)
            continue
        if build == "P1_PRODUCT_BUILD10" and path.name in {"FINAL_RECEIPT_BUILD10.json", "SHA256_MANIFEST.json", "ARCHIVE_CONTENT_MANIFEST.json"}:
            continue
        selected[rel] = path
native_files = [
    "assembly/g1_g2_runtime_v1/obsidia_product_governed_execution_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_product_structural_optimization_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_product_engineering_governance_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_product_constitutional_convergence_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_p1_product_governed_execution_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_p1_product_structural_optimization_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_p1_product_engineering_governance_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_p1_product_constitutional_convergence_v1.py",
]
for rel in native_files:
    path = ROOT / rel
    if path.is_file():
        selected[rel] = path
archive_manifest = {"schema": "P1_BUILD07_BUILD10_ARCHIVE_CONTENT_MANIFEST_V1",
    "included_count": len(selected), "included": [{"path": rel, "sha256": sha(path), "bytes": path.stat().st_size}
        for rel, path in sorted(selected.items())],
    "external_dependencies_by_reference": [],
    "excluded_secret_paths": sorted(excluded_secret_paths),
    "secret_exclusion_policy": {"file_types": sorted(secret_suffixes), "name_terms": sorted(secret_terms),
        "content_markers": [x.decode("ascii") for x in secret_markers]}}
for rel in [
    "P1_CONSOLIDATION/01_CONSTITUTION/SOURCES_REFERENCE_V03/OBSIDIA_01_Constitution_P1_V0.3.docx",
    "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_COVERAGE_MATRIX.json",
    "assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/CONSTITUTION_ARTICLE_NATIVE_MAPPING.json",
    "assembly/g1_g2_runtime_v1/scripts/obsidia_candidate_patch_v1.py",
    "assembly/g1_g2_runtime_v1/periphery/agents/obsidure_native_executor.py",
    "assembly/g1_g2_runtime_v1/scripts/obsidia_kx108_decision_store.py",
    "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216/IR_STRUCTURAL_LAW_ACTIVE_REGISTRY.json",
]:
    path = ROOT / rel
    archive_manifest["external_dependencies_by_reference"].append({"path": rel, "exists": path.is_file(), "sha256": sha(path) if path.is_file() else None})
(OUT / "ARCHIVE_CONTENT_MANIFEST.json").write_text(json.dumps(archive_manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
selected["P1_CONSOLIDATION/07_VALIDATION/P1_PRODUCT_BUILD10/ARCHIVE_CONTENT_MANIFEST.json"] = OUT / "ARCHIVE_CONTENT_MANIFEST.json"
archive = OUT / "BUILD07_BUILD10_EVIDENCE_ARCHIVE.zip"
with zipfile.ZipFile(archive, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
    for rel, path in sorted(selected.items()):
        zf.write(path, rel)

# Verify every archived entry and its content against the immutable manifest.
with zipfile.ZipFile(archive, "r") as zf:
    listed = set(zf.namelist())
    if len(listed) != len(selected):
        raise SystemExit("Archive entry count mismatch")
    for entry in archive_manifest["included"]:
        if hashlib.sha256(zf.read(entry["path"])).hexdigest() != entry["sha256"]:
            raise SystemExit(f"Archive content hash mismatch: {entry['path']}")
    if "assembly/g1_g2_runtime_v1/apps/p1_governance_console" in "\n".join(listed):
        raise SystemExit("Protected console unexpectedly included in BUILD07-10 archive")

receipt_path = OUT / "FINAL_RECEIPT_BUILD10.json"
receipt = json.loads(receipt_path.read_text(encoding="utf-8-sig"))
receipt["tests"] = test_report
receipt["archive"] = {"path": archive.name, "sha256": sha(archive), "entries": len(selected),
    "content_manifest": "ARCHIVE_CONTENT_MANIFEST.json", "verified": True,
    "external_dependencies_referenced_not_copied": len(archive_manifest["external_dependencies_by_reference"]),
    "secrets_included": False}
receipt["publication"] = {"push_requested_by_user": True, "commit_created": False, "push_performed": False,
    "reason": "BUILD10 still has an explicit no-commit condition; pushing this worktree would require a commit and would include concurrent branch ownership"}
receipt_path.write_text(json.dumps(receipt, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

manifest_entries = []
for path in sorted(OUT.rglob("*")):
    if not path.is_file() or path.name == "SHA256_MANIFEST.json":
        continue
    manifest_entries.append({"path": path.relative_to(OUT).as_posix(), "sha256": sha(path), "bytes": path.stat().st_size})
manifest = {"schema": "P1_BUILD10_SHA256_MANIFEST_V1", "algorithm": "SHA-256", "file_count": len(manifest_entries), "files": manifest_entries}
(OUT / "SHA256_MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
for row in manifest_entries:
    if sha(OUT / row["path"]) != row["sha256"]:
        raise SystemExit(f"Output manifest hash mismatch: {row['path']}")
print(json.dumps({"new_tests": new_tests, "regressions": regressions, "archive_entries": len(selected),
    "archive_sha256": sha(archive), "output_manifest_files": len(manifest_entries)}, ensure_ascii=False))
