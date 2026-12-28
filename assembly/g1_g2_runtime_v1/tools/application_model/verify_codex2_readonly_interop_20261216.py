"""Verify latest Codex 2 package and the archived common-envelope seam read-only."""
from __future__ import annotations
import hashlib, importlib.util, json, zipfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[4]
CAMPAIGN = REPO / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
ARCHIVE = Path.home() / "Downloads/P1_TRANSLATOR_CODEX2_ACTIVE_NATIVE_LAW_CAPITALIZATION_AND_MASSIVE_INDUSTRIAL_TRANSFER_20261216.zip"
EXPECTED = "c6ff18f33603589af86ad939edb7b81eebb55e581e53451a90df24c0b8bea457"

def sha(b: bytes) -> str: return hashlib.sha256(b).hexdigest()

def main() -> None:
    raw = ARCHIVE.read_bytes()
    if sha(raw) != EXPECTED: raise SystemExit("CODEX2_ARCHIVE_SHA_MISMATCH")
    with zipfile.ZipFile(ARCHIVE) as z:
        if z.testzip() is not None: raise SystemExit("CODEX2_ARCHIVE_CRC_FAILURE")
        manifest_path = "codex2_tinygrad_reverse/MANIFEST_SHA256.json"
        manifest = json.loads(z.read(manifest_path))['files']
        verified = 0
        for name, expected in manifest.items():
            member = "codex2_tinygrad_reverse/" + name
            if member not in z.namelist() or sha(z.read(member)) != expected:
                raise SystemExit("CODEX2_MANIFEST_HASH_MISMATCH:" + name)
            verified += 1
        source = z.read("codex2_tinygrad_reverse/obsidia_codex2/common_knowledge_interop.py").decode("utf-8")
        temp = CAMPAIGN / ".readonly_common_knowledge_interop.py"
        temp.write_text(source, encoding="utf-8")
        try:
            spec = importlib.util.spec_from_file_location("archived_codex2_common_knowledge", temp)
            module = importlib.util.module_from_spec(spec); spec.loader.exec_module(module)
        finally:
            temp.unlink(missing_ok=True)
        registry = json.loads((CAMPAIGN / "IR_PERSISTENT_STRUCTURAL_KNOWLEDGE_REGISTRY.json").read_text(encoding="utf-8"))
        active = [r for r in registry["constraints"] if r.get("qualification", {}).get("active")]
        envelopes = []
        for rule in active:
            digest = rule["predicate_sha256"]
            predicate = rule["predicate"]
            record = {"schema": module.SCHEMA, "canonical": False,
                "identity": {"source_system":"Codex1", "source_specific_id":rule["constraint_id"], "record_sha256":digest},
                "source_representation":{"native_id":rule["constraint_id"],"family":"D-Bus structural derivation","type_descriptor":{"predicate":predicate},"scope":json.dumps(rule["scope"],sort_keys=True)},
                "target_representation":{"native_id":rule["constraint_id"],"family":"Codex1 structural precondition","type_descriptor":{"predicate":predicate},"scope":json.dumps(rule["scope"],sort_keys=True)},
                "preconditions":[{"variant":"codex1_exact_atom","value":predicate}],
                "postconditions":[{"variant":"opaque_extension","value":{"outcome":rule["qualification"]["target_outcome"]}}],
                "invariants":[{"property":"bounded domain retained","status":"PROFILE_TESTED"}],
                "losses":[], "provenance":{"origin":rule["origin"],"training_source_sha256":rule["training_source_sha256"]},
                "qualification":{"state":"PROFILE_TESTED","scope":rule["scope"],"evidence_digest":digest,"evidence_digest_is_authenticity":False},
                "composition":{"seam":"OPEN","note":"schema compatibility only; no Codex2 runtime consumer exercised"}}
            module.validate_common_envelope(record)
            envelopes.append({"constraint_id":rule["constraint_id"],"predicate_sha256":digest,"common_schema_validation":"PASS"})
    report={"schema":"IR_CROSS_CODEX_PERSISTENT_KNOWLEDGE_CONVERGENCE_V1","archive":ARCHIVE.name,"sha256":sha(raw),"entries":713,"crc":"PASS","manifest_entries":len(manifest),"manifest_verified":verified,"read_only":True,"codex2_worktree_modified":False,"archived_common_envelope_schema":"IR_COMMON_MATHEMATICAL_KNOWLEDGE_SCHEMA_CANDIDATE_V1","active_codex1_rules_validated":envelopes,"runtime_consumption_by_codex2":False,"qualification":"READ_ONLY_SCHEMA_COMPATIBILITY; domain-specific rules remain Codex1-scoped; no claim that Tinygrad consumed them"}
    (CAMPAIGN/"IR_CROSS_CODEX_PERSISTENT_KNOWLEDGE_CONVERGENCE.json").write_text(json.dumps(report,indent=2,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"entries":713,"manifest_verified":verified,"active_rules":len(envelopes),"schema_compatibility":"PASS","runtime_consumption":False}))

if __name__ == "__main__": main()
