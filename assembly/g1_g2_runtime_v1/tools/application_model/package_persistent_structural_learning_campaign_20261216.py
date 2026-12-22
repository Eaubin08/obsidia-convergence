"""Build and verify the auditable 2026-12-16 Codex1 campaign package."""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
CAMPAIGN = REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
VALIDATION = CAMPAIGN.parent
NAME = "P1_TRANSLATOR_CODEX1_PERSISTENT_STRUCTURAL_LEARNING_AND_INDUSTRIAL_CONVERGENCE_20261216.zip"
OUTPUT = VALIDATION / NAME
DOWNLOADS = Path.home() / "Downloads" / NAME
CURRENT_CODEX2 = Path.home() / "Downloads/P1_TRANSLATOR_CODEX2_ACTIVE_NATIVE_LAW_CAPITALIZATION_AND_MASSIVE_INDUSTRIAL_TRANSFER_20261216.zip"
EXPECTED_CODEX2 = "c6ff18f33603589af86ad939edb7b81eebb55e581e53451a90df24c0b8bea457"
PROFILES = [
    "P1_APPLICATION_MODEL_FAMILY_PROFILE_20261215.json",
    "P1_WINMD_FAMILY_PROFILE_20261215.json",
    "P1_GOBJECT_FAMILY_PROFILE_20261215.json",
    "P1_ETW_PROVIDER_FAMILY_PROFILE_20261215.json",
]
PINNED_CAMPAIGN_REFERENCES = {
    "P1_TRANSLATOR_CODEX1_STRUCTURAL_LAW_CAPITALIZATION_AND_MATHEMATICAL_COMPOSITION_20261215.zip": "74ab61cf5de030d09647a997c76ef91144a5e2abdc6229cf462921cd6ddadb91",
    "P1_TRANSLATOR_CODEX2_TYPED_LAW_CAPITALIZATION_AND_GENERATIVE_CONVERGENCE_20261215.zip": "fd0ed15c60ba9f3c8879f7f82b4606e7a210ad095a317c24bda88374160ef4ad",
}


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def main() -> None:
    checkpoint = json.loads((CAMPAIGN / "CAMPAIGN_CHECKPOINT.json").read_text(encoding="utf-8-sig"))
    if checkpoint.get("status") != "CONSTRUCTION_IN_PROGRESS" or checkpoint.get("boundaries", {}).get("campaign_complete") is not False:
        raise RuntimeError("CAMPAIGN_STATUS_MUST_REMAIN_EXPLICITLY_INCOMPLETE")
    if not CURRENT_CODEX2.is_file() or sha(CURRENT_CODEX2.read_bytes()) != EXPECTED_CODEX2:
        raise RuntimeError("CURRENT_CODEX2_REFERENCE_MISSING_OR_SHA_MISMATCH")

    source_scope = json.loads((CAMPAIGN / "CAMPAIGN_SOURCE_DELTA_SCOPE_20261216.json").read_text(encoding="utf-8"))
    payload: dict[str, tuple[bytes, int]] = {}
    for path in CAMPAIGN.rglob("*"):
        if not path.is_file() or path.name == NAME or path.name == NAME + ".sha256":
            continue
        rel = path.relative_to(CAMPAIGN).as_posix()
        payload[f"campaign/{rel}"] = (path.read_bytes(), zipfile.ZIP_STORED if path.suffix.lower() == ".zip" else zipfile.ZIP_DEFLATED)
    for ref_name, expected in PINNED_CAMPAIGN_REFERENCES.items():
        ref = CAMPAIGN / "references" / ref_name
        if not ref.is_file() or sha(ref.read_bytes()) != expected:
            raise RuntimeError(f"PINNED_CAMPAIGN_REFERENCE_MISSING_OR_SHA_MISMATCH:{ref_name}")

    source_entries = []
    for item in source_scope.get("files", []):
        if not isinstance(item, dict):
            continue
        rel = item["path"]
        source = REPO / Path(rel)
        if not source.is_file():
            raise RuntimeError(f"SCOPED_SOURCE_MISSING:{rel}")
        raw = source.read_bytes()
        source_entries.append({"path": rel, "sha256": sha(raw), "session_start_status": item.get("session_start_status"),
                               "baseline_delta": item.get("baseline_delta"), "included_as": "complete_current_source"})
        payload[f"sources/{rel}"] = (raw, zipfile.ZIP_DEFLATED)

    profile_entries = []
    for name in PROFILES:
        path = VALIDATION / name
        if not path.is_file():
            raise RuntimeError(f"INDUSTRIAL_PROFILE_MISSING:{name}")
        raw = path.read_bytes()
        profile_entries.append({"path": name, "sha256": sha(raw)})
        payload[f"references/industrial_profiles/{name}"] = (raw, zipfile.ZIP_DEFLATED)
    codex2_raw = CURRENT_CODEX2.read_bytes()
    payload[f"references/{CURRENT_CODEX2.name}"] = (codex2_raw, zipfile.ZIP_STORED)

    junit = ET.parse(CAMPAIGN / "CONSOLIDATED_CAMPAIGN_JUNIT.xml").getroot()
    junit_suites = list(junit.iter("testsuite"))
    junit_summary = {key: sum(int(suite.get(key, "0")) for suite in junit_suites)
                     for key in ("tests", "failures", "errors", "skipped")}
    report = {
        "schema": "OBSIDIA_PERSISTENT_STRUCTURAL_LEARNING_CAMPAIGN_PACKAGE_V1",
        "campaign": "P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216",
        "checkpoint_status": checkpoint.get("status"),
        "campaign_complete": False,
        "continuation_of_existing_campaign": True,
        "source_scope": "campaign/CAMPAIGN_SOURCE_DELTA_SCOPE_20261216.json",
        "source_entries": source_entries,
        "preexisting_wip_count": len(source_scope.get("preexisting_untracked_sources", [])),
        "source_delta_boundary": source_scope.get("baseline_delta_limit"),
        "industrial_profiles": profile_entries,
        "codex2_current_reference": {"name": CURRENT_CODEX2.name, "sha256": sha(codex2_raw), "expected_sha256": EXPECTED_CODEX2,
                                     "read_only": True, "worktree_modified": False},
        "selected_current_windows_junit": junit_summary,
        "new_build_evidence": {
            "generic_constraint_hypotheses": 46, "minimal_induced_active_constraints": 2,
            "cross_session_reload_and_consumption": True, "holdout_candidates": 1492,
            "industrial_declarations_normalized": 154945, "historical_difference": 24,
            "stratified_projection_attempts": 744, "stratified_projection_pass": 744,
            "etw_local_provider_metadata": {"providers": 6, "events": 3137, "typed_events": 1356, "typed_fields": 4446},
            "latest_codex2_readonly_schema_compatibility": "PASS; no Codex2 runtime consumption claimed",
            "dynamic_edge_context_exclusion": "exact edge identity retry; fully value-scoped exclusion remains open"
        },
        "historical_windows_baseline": {"pass": 201, "fail": 1, "skip": 6, "not_rewritten": True},
        "invariants": {"commit": False, "push": False, "reset": False, "stash": False,
                       "codex2_worktree_modified": False, "campaign_product_p1_mixed_in": False},
        "internal_payload_paths": sorted(payload),
    }
    payload["INTERNAL_REFERENCE_REPORT.json"] = (json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2).encode("utf-8") + b"\n", zipfile.ZIP_DEFLATED)
    manifest = "\n".join(f"{sha(raw)}  {name}" for name, (raw, _) in sorted(payload.items())) + "\n"
    payload["MANIFEST.sha256"] = (manifest.encode("ascii"), zipfile.ZIP_DEFLATED)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.parent.mkdir(parents=True, exist_ok=True)
    temp = OUTPUT.with_suffix(".zip.tmp")
    with zipfile.ZipFile(temp, "w", allowZip64=True) as archive:
        for name, (raw, compression) in sorted(payload.items()):
            archive.writestr(name, raw, compress_type=compression, compresslevel=5 if compression == zipfile.ZIP_DEFLATED else None)
    os.replace(temp, OUTPUT)

    with zipfile.ZipFile(OUTPUT, "r") as archive:
        if archive.testzip() is not None:
            raise RuntimeError("PACKAGE_CRC_FAILURE")
        names = archive.namelist()
        lines = archive.read("MANIFEST.sha256").decode("ascii").splitlines()
        if len(lines) != len(names) - 1:
            raise RuntimeError("PACKAGE_MANIFEST_COUNT_MISMATCH")
        for line in lines:
            expected, member = line.split("  ", 1)
            if sha(archive.read(member)) != expected:
                raise RuntimeError(f"PACKAGE_MANIFEST_HASH_MISMATCH:{member}")
        required = [
            "campaign/CAMPAIGN_CHECKPOINT.json",
            "campaign/IR_LEARNED_STRUCTURAL_CONSTRAINT_CONSUMPTION_20261216.json",
            "campaign/IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_20261216.json",
            "campaign/IR_DYNAMIC_COMPOSITION_EXECUTION_RESULTS_20261216.json",
            "campaign/IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json",
            "campaign/IR_CROSS_CODEX_LEARNED_CONSTRAINT_REUSE_20261216.json",
            "campaign/IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json",
            "campaign/IR_GENERIC_STRUCTURAL_CONSTRAINT_INDUCTION.json",
            "campaign/IR_PERSISTENT_STRUCTURAL_KNOWLEDGE_REGISTRY.json",
            "campaign/IR_CROSS_SESSION_STRUCTURAL_CONSTRAINT_REUSE.json",
            "campaign/IR_EXTENDED_STRUCTURAL_HOLDOUT_VALIDATION.json",
            "campaign/IR_DBUS_EMPTY_BODY_FIDELITY_CONTRACTS.json",
            "campaign/IR_NATIVE_DECLARATION_PROJECTION_FIDELITY.json",
            "campaign/IR_NORMALIZED_DECLARATION_INDEPENDENT_REVERSE.json",
            "campaign/IR_COMPLEX_INDUSTRIAL_CONTRACT_CAMPAIGN.json",
            "campaign/IR_ETW_AUTHENTIC_FIELD_SCHEMA_ACQUISITION.json",
            "campaign/IR_CROSS_FAMILY_ACTIVE_TRANSFORMATION_MATRIX.json",
            "campaign/IR_CROSS_CODEX_PERSISTENT_KNOWLEDGE_CONVERGENCE.json",
            "campaign/IR_NORMALIZED_INDUSTRIAL_DECLARATIONS_20261216.jsonl",
            "campaign/structural_knowledge_v1.sqlite3",
            "campaign/CONSOLIDATED_CAMPAIGN_JUNIT.xml",
            "references/" + CURRENT_CODEX2.name,
            "MANIFEST.sha256",
        ]
        missing = sorted(set(required) - set(names))
        if missing:
            raise RuntimeError("PACKAGE_INTERNAL_REFERENCE_MISSING:" + ",".join(missing))
        internal = json.loads(archive.read("INTERNAL_REFERENCE_REPORT.json"))
        if internal["campaign_complete"] is not False or internal["codex2_current_reference"]["sha256"] != EXPECTED_CODEX2:
            raise RuntimeError("PACKAGE_INTERNAL_REFERENCE_REPORT_MISMATCH")

    shutil.copy2(OUTPUT, DOWNLOADS)
    digest = sha(OUTPUT.read_bytes())
    if sha(DOWNLOADS.read_bytes()) != digest:
        raise RuntimeError("PACKAGE_COPY_IDENTITY_FAILURE")
    digest_text = f"{digest}  {NAME}\n"
    OUTPUT.with_suffix(OUTPUT.suffix + ".sha256").write_text(digest_text, encoding="ascii")
    DOWNLOADS.with_suffix(DOWNLOADS.suffix + ".sha256").write_text(digest_text, encoding="ascii")
    print(json.dumps({"validation": str(OUTPUT), "downloads": str(DOWNLOADS), "sha256": digest,
                      "bytes": OUTPUT.stat().st_size, "entries": len(zipfile.ZipFile(OUTPUT).namelist()),
                      "crc": "PASS", "manifest": "PASS", "internal_references": "PASS",
                      "copies_identical": True, "campaign_complete": False, "junit": junit_summary}, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
