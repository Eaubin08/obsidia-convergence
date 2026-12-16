"""Assemble the requested continuation index from preserved native evidence."""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SOURCES = {
    "IR_NATIVE_CONSTRAINT_LEARNING_REUSE.json": ["IR_NATIVE_WITNESS_REFINEMENT_RESULTS.json", "IR_MATCHER_FAILURE_CONSTRAINT_ANALYSIS.json", "IR_LEARNED_PRECONDITIONS.json"],
    "IR_NATIVE_MATHEMATICAL_INTERPRETATION_CONTRACTS.json": ["IR_NATIVE_TYPE_RESEARCH.json", "IR_MACHINE_ARITHMETIC_CONTRACTS.json", "IR_CAST_CONVERSION_FAMILIES.json", "IR_BINARY_REPRESENTATION_MATRIX.json"],
    "IR_INT_BITVEC_DOMAIN_TRANSPORT_RESULTS.json": ["IR_MACHINE_ARITHMETIC_CONTRACTS.json", "IR_BITVECTOR_SEMANTICS_RESEARCH.json", "IR_BITVECTOR_FORMAL_QUALIFICATION.json"],
    "IR_ACTIVE_BOOL_LAW_QUALIFICATION.json": ["IR_ACTIVE_MATHEMATICAL_DOMAIN_QUALIFICATION.json", "IR_ACTIVE_BOUNDED_LAW_CAPITALIZATION.json", "IR_NATIVE_TYPE_RESEARCH.json"],
    "IR_ACTIVE_BITWISE_LAW_QUALIFICATION.json": ["IR_BITVECTOR_SEMANTICS_RESEARCH.json", "IR_BITVECTOR_FORMAL_QUALIFICATION.json", "IR_ACTIVE_BOUNDED_LAW_CAPITALIZATION.json"],
    "IR_NATIVE_CONVERSION_QUALIFICATION.json": ["IR_CAST_CONVERSION_FAMILIES.json", "IR_NATIVE_TYPE_RESEARCH.json", "IR_BINARY_WIDTH_GENERALIZATION.json"],
    "IR_ACTIVE_EXECUTABLE_LAW_REGISTRY_V4.json": ["IR_LEARNED_LAW_REGISTRY.json", "IR_EXECUTABLE_LAW_REGISTRY_CONSUMPTION_V3.json", "IR_EXECUTABLE_LAW_SELECTION_RESULTS.json"],
    "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V8.json": ["IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V7.json", "IR_EXECUTABLE_LAW_SELECTION_RESULTS.json", "IR_TINYGRAD_MLIR_LLVM_WASM_CONVERGENCE.json"],
    "IR_MATHEMATICAL_COMPOSITION_SELECTION_RESULTS.json": ["IR_COMPOSITION_RULES_CANDIDATES.json", "IR_CROSS_REPRESENTATION_LAW_REUSE.json", "IR_EXECUTABLE_LAW_SELECTION_RESULTS.json"],
    "IR_EXTENDED_OPERATION_FRAGMENT_RESULTS.json": ["IR_EXTENDED_MATHEMATICAL_FRAGMENT_RESULTS_V2.json", "IR_NATIVE_EXPRESSION_EXTRACTION_RESULTS.json", "IR_OPERATIONAL_RECONSTRUCTION_MATRIX.json"],
    "IR_CROSS_CODEX_SHARED_FORMATION_TRANSFORMATION_V2.json": ["IR_CROSS_CODEX_GENERATIVE_CONSUMPTION_RESULTS.json", "IR_CROSS_CODEX_SHARED_FORMATION_ENGINE.json", "IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY.json"],
}

def load(name: str):
    path = ROOT / name
    if not path.is_file():
        return None
    data = path.read_bytes()
    try:
        parsed = json.loads(data)
    except Exception:
        parsed = {"content_sha256": hashlib.sha256(data).hexdigest(), "content_type": "non-JSON source"}
    return {"path": name, "sha256": hashlib.sha256(data).hexdigest(), "evidence": parsed}

for output, source_names in SOURCES.items():
    refs = [row for name in source_names if (row := load(name)) is not None]
    status = "EVIDENCE_INDEXED_WITH_OPEN_BOUNDARIES" if refs else "NO_SOURCE_EVIDENCE"
    (ROOT / output).write_text(json.dumps({
        "schema": pathlib.Path(output).stem + "_V1",
        "status": status,
        "evidence_sources": refs,
        "claim_boundary": "This index preserves and links existing measured evidence. It does not promote candidate observations to native semantic contracts or runtime equivalence.",
    }, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

candidate_head = subprocess.run(["git", "-C", str(ROOT.parents[1]), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
canonical = pathlib.Path(r"C:\Users\User\obsidia-convergence")
canonical_head = subprocess.run(["git", "-C", str(canonical), "rev-parse", "HEAD"], capture_output=True, text=True, check=True).stdout.strip()
candidate_status = subprocess.run(["git", "-C", str(ROOT.parents[1]), "status", "--short", "--branch"], capture_output=True, text=True, check=True).stdout.splitlines()
canonical_status = subprocess.run(["git", "-C", str(canonical), "status", "--short", "--branch"], capture_output=True, text=True, check=True).stdout.splitlines()
(ROOT / "IR_GIT_PROVENANCE_REPORT.json").write_text(json.dumps({
    "schema": "IR_GIT_PROVENANCE_REPORT_V1",
    "isolated_worktree_head": candidate_head,
    "canonical_branch_head": canonical_head,
    "heads_equal_at_observation": candidate_head == canonical_head,
    "isolated_worktree_status": candidate_status,
    "canonical_branch_status": canonical_status,
    "commit_push_reset_stash_performed": False,
    "codex1_worktree_modified": False,
}, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")

# Discriminating formation experiment: same open UPat domain, distinct schema
# choices, real UOp construction, then authentic native UPat validation.
import tempfile
from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
from obsidia_codex2.matcher_acquisition import _build_uop
from tinygrad.dtype import dtypes
from tinygrad.uop.ops import Ops, UPat

pack = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
digest = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
pattern = UPat((Ops.ADD, Ops.SUB), dtype=dtypes.int,
               src=(UPat(Ops.CONST, dtype=dtypes.int, arg=2), UPat(Ops.CONST, dtype=dtypes.int, arg=3)))
with tempfile.TemporaryDirectory() as temp:
    factory, stats = load_codex1_formation_factory(pack, digest, pathlib.Path(temp))
    try:
        plans = [factory(pattern, i) for i in range(2)]
        witnesses = [_build_uop(pattern, i, planned_formation=plans[i]) for i in range(2)]
        accepted = [bool(pattern.match(witness, {})) for witness in witnesses]
        if not all(accepted) or len({w.op.name for w in witnesses}) != 2:
            raise SystemExit("OPEN_DOMAIN_DISCRIMINATING_EXPERIMENT_FAILED")
        experiment = {
            "schema": "IR_SHARED_FORMATION_NON_SINGLETON_DOMAINS_V1",
            "reference_archive_sha256": digest,
            "schema_domain": {"operation": ["ADD", "SUB"], "dtype": [str(dtypes.int)], "arity": 2},
            "plans_requested": 2,
            "plans_schema_validated": stats["plans_schema_validated"],
            "distinct_schema_witnesses": stats["distinct_witnesses"],
            "constructed_native_operations": [w.op.name for w in witnesses],
            "native_upat_match_results": accepted,
            "unitary_arity_reason": "The UPat source tuple fixes arity at two.",
            "producer_extension": "Finite enum domains are explored by deterministic index rotation through the archived Codex 1 producer; unchanged schema is validated by Draft 2020-12.",
            "Codex1_worktree_modified": False,
        }
    finally:
        factory.close()

(ROOT / "IR_SHARED_FORMATION_NON_SINGLETON_DOMAINS.json").write_text(json.dumps(experiment, indent=2, sort_keys=True) + "\n", encoding="utf-8")
consumption = json.loads((ROOT / "IR_CROSS_CODEX_GENERATIVE_CONSUMPTION_RESULTS.json").read_text(encoding="utf-8"))
campaign_stats = {key: consumption.get(key) for key in (
    "formation_plan_requests", "formation_plans_generated", "formation_plans_native_schema_validated",
    "formation_plan_refusals", "open_domain_plans", "unit_domain_plans",
    "distinct_schema_witnesses", "selected_operation_counts", "selected_dtype_counts",
    "domain_cardinality_histogram", "complete_matcher_witnesses")}
domain_report = {**experiment, "full_campaign_measurements": campaign_stats,
                 "claim_boundary": "The campaign counts describe schema witnesses and native UPat acceptance, not independent mathematical laws."}
(ROOT / "IR_SHARED_FORMATION_NON_SINGLETON_DOMAINS.json").write_text(json.dumps(domain_report, indent=2, sort_keys=True) + "\n", encoding="utf-8")
(ROOT / "IR_GENERATIVE_FORMATION_INFLUENCE_RESULTS.json").write_text(json.dumps({
    "schema": "IR_GENERATIVE_FORMATION_INFLUENCE_RESULTS_V1",
    "discriminating_domain_experiment": experiment,
    "full_campaign_measurements": campaign_stats,
    "historical_baseline": {"plans_requested": 1861, "limitation": "Reference point before enum-domain selection; not a count of learned laws."},
    "conclusion": "The shared generator selected schema choices across measured non-singleton profiles; the discriminating ADD/SUB experiment independently shows distinct UOp choices accepted by Tinygrad.",
    "new_mathematical_laws_inferred": 0,
    "duplicate_calls_counted_as_knowledge": False,
}, indent=2, sort_keys=True) + "\n", encoding="utf-8")
shared_path = ROOT / "IR_CROSS_CODEX_SHARED_FORMATION_TRANSFORMATION_V2.json"
shared = json.loads(shared_path.read_text(encoding="utf-8")) if shared_path.is_file() else {"schema": "IR_CROSS_CODEX_SHARED_FORMATION_TRANSFORMATION_V2"}
shared.update({
    "schema": "IR_CROSS_CODEX_SHARED_FORMATION_TRANSFORMATION_V2",
    "discriminating_open_domain_profile": experiment,
    "single_shared_formation_engine": True,
    "separate_generator_created": False,
    "codex1_worktree_modified": False,
    "selection_to_transformation_chain": "Two enum alternatives were generated by the archived schema producer, built as Tinygrad UOps, and accepted by the source UPat. No rewrite law was inferred from choice acceptance.",
})
shared_path.write_text(json.dumps(shared, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
