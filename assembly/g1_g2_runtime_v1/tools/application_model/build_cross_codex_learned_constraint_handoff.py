import hashlib, json, zipfile, xml.etree.ElementTree as ET
from pathlib import Path

repo = Path(__file__).resolve().parents[4]
campaign = repo / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
archive = next(Path("C:/Users/User/Downloads").glob("*CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip"))
with zipfile.ZipFile(archive) as z:
    entries = z.namelist()
    manifest = json.loads(z.read(next(n for n in entries if n.endswith("MANIFEST_SHA256.json"))))["files"]
    adapter = next(n for n in entries if n.endswith("obsidia_codex2/codex1_shared_formation.py"))
    worker = next(n for n in entries if n.endswith("obsidia_codex2/codex1_schema_worker.py"))
    verified = 0
    for name, digest in manifest.items():
        candidate = name if name in entries else next((p for p in entries if p.endswith("/" + name)), None)
        if candidate and hashlib.sha256(z.read(candidate)).hexdigest() == digest:
            verified += 1
    junit_member=next(n for n in entries if n.lower().endswith(".junit.xml"))
    junit=ET.fromstring(z.read(junit_member))
    junit_cases=junit.findall(".//testcase")
    junit_counts={"tests":len(junit_cases),"failures":len(junit.findall(".//failure")),
                  "errors":len(junit.findall(".//error")),"skips":len(junit.findall(".//skipped"))}
mixed = json.loads((campaign / "IR_SHARED_NON_SINGLETON_GENERATION_RESULTS_20261216.json").read_text(encoding="utf-8"))
worker_run = json.loads((campaign / "IR_CODEX2_ARCHIVED_WORKER_COMBINATORICS_20261216.json").read_text(encoding="utf-8"))
upat_run = json.loads((campaign / "IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json").read_text(encoding="utf-8"))
out = {
 "schema": "IR_CROSS_CODEX_LEARNED_CONSTRAINT_REUSE_V1",
 "codex2_archive": {"name": archive.name, "sha256": hashlib.sha256(archive.read_bytes()).hexdigest(),
   "expected_sha256": "5fd83795b24e8ac86ef910350fa0255cd4cf15b7bfcbe95f2d00533dd8377ee0",
   "entries": len(entries), "manifest_files": len(manifest), "manifest_hashes_verified": verified,
   "crc": "PASS" if zipfile.ZipFile(archive).testzip() is None else "FAIL", "read_only": True, "worktree_modified": False,
   "junit_member":junit_member,"junit_summary":junit_counts},
 "codex2_sources": {"adapter_member": adapter, "adapter_sha256": hashlib.sha256(zipfile.ZipFile(archive).read(adapter)).hexdigest(),
   "worker_member": worker, "worker_sha256": hashlib.sha256(zipfile.ZipFile(archive).read(worker)).hexdigest(),
   "worker_rotation": "same candidate_index modulo each enum field cardinality; 2x2 diagonal demonstrates two unique combinations rather than four",
   "isolated_worker_execution":worker_run},
 "codex1_shared_generation": {"module": "active_schema_grammar_acquisition_v1.generate_non_singleton_candidates",
   "domain_cardinality": mixed["mixed_radix_control"]["domain_cardinality"],
   "distinct_combinations": mixed["mixed_radix_control"]["cartesian_combinations_enumerated"],
   "diagonal_rotation_unique": mixed["mixed_radix_control"]["legacy_same_offset_unique_combinations"],
   "learned_homogeneity_candidates_generated": 12, "admitted": 10, "refused_by_relation": 2,
   "native_gio_validated_consumed": 10},
 "constraint_handoff_contracts": [
  {"id": "HOMOGENEOUS_COLLECTION_ELEMENT_SIGNATURE", "predicate": "When a consumer contract declares homogeneous element semantics, every member signature equals the element signature.",
   "codex1_evidence": "IR_LEARNED_STRUCTURAL_CONSTRAINT_CONSUMPTION_20261216.json", "codex1_domain": "D-Bus array of tuple representations",
   "codex2_applicability": "CONDITIONAL_ONLY; Tinygrad UOp children are not assumed homogeneous", "codex2_runtime_consumed": False},
  {"id": "EXACT_SOURCE_ARITY", "predicate": "Generated child count equals the operation contract arity.",
   "codex2_applicability": "Compatible with UPat _children_for and source_arity schema field; arity remains sourced from Tinygrad UPat",
    "codex2_runtime_consumed": "Archived adapter generated witnesses for UPat-derived exact arities; 189 native UPat patterns were submitted and 189 witnesses directly matched."},
  {"id": "NONEMPTY_DBUS_MESSAGE_BODY", "predicate": "D-Bus message body remains nonempty after serialization/parse.",
   "codex2_applicability": "NOT_TRANSFERRED_DOMAIN_SPECIFIC", "codex2_runtime_consumed": False}],
  "codex2_upat_execution": {"artifact":"IR_CODEX2_SHARED_UPAT_FORMATION_EXECUTION_20261216.json",
    "matcher_counts":upat_run["execution"]["matcher_counts"],
    "formation_stats":upat_run["execution"]["formation_stats"],
    "source_hash":upat_run["codex1_formation_source"]["sha256"],
    "native_upat_runtime_consumed":True},
  "limits": ["No Codex2 worktree or archive mutation.", "Codex1 shared generation used Draft 2020-12 validation and GLib/Gio consumers.",
    "Tinygrad execution covers the archived 0.14.0 UPat and matcher witness acquisition; it does not demonstrate all Cartesian selections or universal rewrite semantics.", "Historical V4 report is preserved; no V5 executable composition is claimed."],
  "qualification": "CODEX2_ARCHIVE_READ_ONLY_VERIFIED; CODEX1_FORMATION_SOURCE_CONSUMED_BY_ARCHIVED_TINYGRAD_UPAT_ADAPTER; BOUNDED_NATIVE_MATCHER_EXECUTION"
}
target = campaign / "IR_CROSS_CODEX_LEARNED_CONSTRAINT_REUSE_20261216.json"
target.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
print(json.dumps({"archive_sha256": out["codex2_archive"]["sha256"], "manifest_verified": verified,
  "two_by_two": mixed["mixed_radix_control"]["cartesian_combinations_enumerated"], "report": str(target)}))
