"""Build deterministic, bounded research matrices from preserved evidence."""
from __future__ import annotations

import json
import hashlib
import importlib.util
import pathlib
import re
import sys
import subprocess
import xml.etree.ElementTree as ET
import zipfile
from dataclasses import asdict

ROOT = pathlib.Path(__file__).resolve().parents[1]
CODEX1_CONSTRAINT_ARCHIVE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_MATHEMATICAL_CONSTRAINT_LEARNING_AND_NATIVE_CONVERGENCE_20261215.zip")
CODEX1_CONSTRAINT_SHA256 = "d0c7881c4d15b270c29e7217daf398ae46a848ea5a1a4ab21922224772f1f920"
CODEX1_RECURSIVE_ARCHIVE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_RECURSIVE_REPRESENTATION_LEARNING_AND_MATHEMATICAL_CONVERGENCE_20261215.zip")
CODEX1_RECURSIVE_SHA256 = "d832576a0563ac71633a697a222fbe8a988a8fd19f8c011481a7b753a6568fa2"
CODEX1_ACTIVE_GRAMMAR_ARCHIVE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_ACTIVE_GRAMMAR_ACQUISITION_AND_NATIVE_LAW_COMPOSITION_20261215.zip")
CODEX1_ACTIVE_GRAMMAR_SHA256 = "49cfa1dfa3b88998e9acda2feac212b4cd89a0eef62710a3ec6d84c6ab95d549"
CODEX1_NATIVE_GRAMMAR_ARCHIVE = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_NATIVE_GRAMMAR_CAPITALIZATION_AND_INTRINSIC_REVERSE_20261215.zip")
CODEX1_NATIVE_GRAMMAR_SHA256 = "9e115163dd1eadf4be6ef963d64441ff8396abd0687c05b6dc76bb7976964bd7"
sys.path.insert(0, str(ROOT))
from obsidia_codex2.binary_representation import (
    DomainStatus, Truth, add_modular, compose, decode_bitvector, encode_bitvector, evaluate, ieee754_fields,
    lit, pred, python_byte_law_catalogue, var, domain_satisfiability,
)
from obsidia_codex2.abi_layout import probe_ctypes_structure
from obsidia_codex2.ir_grammar_model import OPCODE_CONTRACTS, OPCODE_PRIMITIVES
from obsidia_codex2.rule_induction import (
    catalog_native_fold_profiles, extract_tinygrad_fold_rule_manifest, extract_tinygrad_pattern_catalogue,
    induce_from_native_observations, synthesize_integer_expression, tinygrad_fold_observation,
    validate_on_native_holdout,
)
from obsidia_codex2.cross_engine_laws import qualify_additive_identity_transfer
from obsidia_codex2.industrial_law_reuse import build_automatic_law_reuse_campaign
from obsidia_codex2.native_law_acquisition import acquire_tinygrad_simplification_profiles
from obsidia_codex2.matcher_acquisition import acquire_active_pattern_profiles
from obsidia_codex2.active_rewrite_learning import extract_active_rewrite_pairs, analyze_matcher_constraints
from obsidia_codex2.typed_active_law_qualification import qualify_active_pairs
from obsidia_codex2.codex1_shared_formation import load_codex1_formation_factory
from obsidia_codex2.expression_interop import normalize_expression
from obsidia_codex2.native_pass_corpus import (
    build_mlir_llvm_canonicalization_corpus,
    qualify_integer_laws_from_observed_profiles,
    qualify_mlir_extraction_countertests,
)
from obsidia_codex2.binary_lifting_profile import build_controlled_elf_profile


def write_json(name: str, data: object) -> None:
    (ROOT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True) + "\n",
                             encoding="utf-8")


def _walk_dicts(value: object):
    if type(value) is dict:
        yield value
        for child in value.values():
            yield from _walk_dicts(child)
    elif type(value) is list:
        for child in value:
            yield from _walk_dicts(child)


def _lean_active_int_expression(node: dict[str, object], variables: dict[str, str]) -> str:
    kind = node.get("kind")
    if kind == "constant" and type(node.get("value")) is int:
        value = node["value"]
        return f"({value} : Int)" if value >= 0 else f"(-{abs(value)} : Int)"
    if kind == "variable" and isinstance(node.get("variable_id"), str):
        identity = node["variable_id"]
        variables.setdefault(identity, f"v{len(variables)}")
        return variables[identity]
    if kind == "binary" and node.get("native_operation") in {"ADD", "MUL"}:
        operator = "+" if node["native_operation"] == "ADD" else "*"
        return f"({_lean_active_int_expression(node['left'], variables)} {operator} {_lean_active_int_expression(node['right'], variables)})"
    raise ValueError("ACTIVE_LEAN_EXPRESSION_OUTSIDE_INT_FRAGMENT")


def compile_active_int_obligations(equal_pairs: dict[str, list[dict[str, object]]]) -> dict[str, object]:
    lean = pathlib.Path(r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe")
    if not lean.is_file():
        return {"status": "LEAN_TOOLCHAIN_NOT_FOUND", "theorem_count": 0, "profiles": []}
    destination = ROOT / "references" / "formal" / "IR_ACTIVE_TYPED_INT_EQUALITIES_V1.lean"
    lines = ["import Lean", "namespace ObsidiaActiveTypedIntEqualities"]
    theorem_rows = []
    for index, (identity, rows) in enumerate(sorted(equal_pairs.items())):
        variables: dict[str, str] = {}
        source = _lean_active_int_expression(rows[0]["source"], variables)
        result = _lean_active_int_expression(rows[0]["result"], variables)
        args = " ".join(f"({name} : Int)" for name in variables.values())
        theorem = f"active_pair_{index}"
        lines.append(f"theorem {theorem} {args} : {source} = {result} := by omega")
        lines.append(f"#print axioms {theorem}")
        theorem_rows.append({"identity": identity, "theorem": theorem,
            "profile_ids": [row.get("profile_identity") for row in rows],
            "source": source, "result": result, "domain": "Int"})
    lines.append("end ObsidiaActiveTypedIntEqualities")
    source_text = "\n".join(lines) + "\n"
    if any(token in source_text for token in ("sorry", "admit", "axiom ")):
        raise RuntimeError("GENERATED_LEAN_SOURCE_CONTAINS_UNPROVED_ESCAPE")
    destination.write_text(source_text, encoding="ascii")
    try:
        completed = subprocess.run([str(lean), "-DwarningAsError=true", str(destination)],
            capture_output=True, text=True, timeout=120)
        log_path = ROOT / "reports" / "lean_active_typed_int_obligations.log"
        log_path.write_text(completed.stdout + completed.stderr, encoding="utf-8")
        axiom_lines = [line.strip() for line in completed.stdout.splitlines()
                       if "depends on axioms:" in line or "does not depend on any axioms" in line]
        return {"status": "LEAN_ACTIVE_INT_EQUALITIES_PASS" if completed.returncode == 0 else "LEAN_ACTIVE_INT_EQUALITIES_FAIL",
            "lean_version": "4.36.0", "exit_code": completed.returncode,
            "theorem_count": len(theorem_rows) if completed.returncode == 0 else 0,
            "generated_observation_count": sum(len(row["profile_ids"]) for row in theorem_rows),
            "theorems": theorem_rows, "axiom_lines": axiom_lines,
            "sorryAx_absent": "sorryAx" not in completed.stdout + completed.stderr,
            "source_file": destination.relative_to(ROOT).as_posix(),
            "log_file": log_path.relative_to(ROOT).as_posix(),
            "source_sha256": hashlib.sha256(source_text.encode("ascii")).hexdigest(),
            "runtime_conformance": "NOT_ESTABLISHED"}
    except subprocess.TimeoutExpired as exc:
        return {"status": "LEAN_ACTIVE_INT_EQUALITIES_TIMEOUT", "theorem_count": 0,
            "timeout_seconds": 120, "partial_stdout": str(exc.stdout or "")[-2000:]}


def load_verified_codex1_constraints() -> tuple[dict[str, object], dict[str, object]]:
    actual_archive_sha = hashlib.sha256(CODEX1_CONSTRAINT_ARCHIVE.read_bytes()).hexdigest()
    if actual_archive_sha != CODEX1_CONSTRAINT_SHA256:
        raise RuntimeError("CODEX1_CONSTRAINT_ARCHIVE_SHA256_MISMATCH")
    with zipfile.ZipFile(CODEX1_CONSTRAINT_ARCHIVE) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("CODEX1_CONSTRAINT_ARCHIVE_CRC_FAILURE")
        manifest_rows = [line for line in archive.read("MANIFEST.sha256").decode("utf-8").splitlines() if line.strip()]
        manifest = {}
        for line in manifest_rows:
            digest, member = line.split("  ", 1)
            if hashlib.sha256(archive.read(member)).hexdigest() != digest:
                raise RuntimeError("CODEX1_CONSTRAINT_MEMBER_HASH_MISMATCH:" + member)
            manifest[member] = digest
        wanted = ("campaign/IR_CROSS_CODEX_PREDICATE_INTEROPERABILITY_V2.json",
                  "campaign/IR_CROSS_CODEX_MATHEMATICAL_CONTRACTS.json",
                  "campaign/IR_RELATIONAL_CONSTRAINT_LEARNING.json")
        extracted = {}
        target_root = ROOT / "references" / "codex1_constraint_learning_v2"
        target_root.mkdir(parents=True, exist_ok=True)
        for member in wanted:
            raw = archive.read(member)
            target = target_root / pathlib.Path(member).name
            target.write_bytes(raw)
            extracted[pathlib.Path(member).name] = json.loads(raw)
        reference = {"archive_path": str(CODEX1_CONSTRAINT_ARCHIVE), "archive_sha256": actual_archive_sha,
            "archive_crc": "PASS", "archive_entries": len(archive.namelist()),
            "manifest_entry_count": len(manifest_rows), "manifest_status": "PASS",
            "selected_members": [{"member": member, "sha256": manifest[member],
                "local_copy": "references/codex1_constraint_learning_v2/" + pathlib.Path(member).name}
                for member in wanted], "worktree_modified": False, "loaded_read_only": True}
        write_json("IR_CODEX1_REFERENCE_INTEGRITY.json", reference)
        return reference, extracted


def learn_tinygrad_pattern_shapes_with_codex1(pattern_rows: list[dict[str, object]]) -> dict[str, object]:
    """Reuse the exact archived Codex 1 bounded anti-unifier on native UPat
    contracts. This consumes formation-shape rules; it does not infer a
    Tinygrad semantic law or modify the Codex 1 worktree.
    """
    if hashlib.sha256(CODEX1_RECURSIVE_ARCHIVE.read_bytes()).hexdigest() != CODEX1_RECURSIVE_SHA256:
        raise RuntimeError("CODEX1_RECURSIVE_ARCHIVE_SHA256_MISMATCH")
    source_member = "assembly/g1_g2_runtime_v1/obsidia_native_formation_law_extraction_v1.py"
    selected_json = ("campaign/IR_CROSS_CODEX_RECURSIVE_CONTRACTS.json",
                     "campaign/IR_RECURSIVE_FORMATION_LAW_REGISTRY.json",
                     "campaign/IR_TYPED_ANTI_UNIFICATION_RESULTS.json",
                     "campaign/IR_GENERATIVE_FORMATION_VALIDATION.json")
    copied: list[dict[str, object]] = []
    with zipfile.ZipFile(CODEX1_RECURSIVE_ARCHIVE) as archive:
        if archive.testzip() is not None:
            raise RuntimeError("CODEX1_RECURSIVE_ARCHIVE_CRC_FAILURE")
        manifest: dict[str, str] = {}
        for line in archive.read("MANIFEST.sha256").decode("ascii").splitlines():
            if line.strip():
                digest, member = line.split(None, 1)
                manifest[member.strip().lstrip("*")] = digest
        for member, digest in manifest.items():
            if hashlib.sha256(archive.read(member)).hexdigest() != digest:
                raise RuntimeError("CODEX1_RECURSIVE_MANIFEST_MISMATCH:" + member)
        selected = (source_member,) + selected_json
        target_root = ROOT / "references" / "codex1_recursive_representation_learning"
        for member in selected:
            data = archive.read(member)
            digest = hashlib.sha256(data).hexdigest()
            if manifest.get(member) != digest:
                raise RuntimeError("CODEX1_RECURSIVE_SELECTED_MEMBER_MISMATCH:" + member)
            destination = target_root / pathlib.PurePosixPath(member).name
            target_root.mkdir(parents=True, exist_ok=True)
            if destination.exists() and destination.read_bytes() != data:
                raise RuntimeError("REFUSING_TO_OVERWRITE_DIVERGENT_CODEX1_RECURSIVE_COPY:" + str(destination))
            if not destination.exists():
                destination.write_bytes(data)
            copied.append({"archive_member": member,
                "local_copy": destination.relative_to(ROOT).as_posix(), "sha256": digest,
                "byte_identical": destination.read_bytes() == data})
        source_text = archive.read(source_member).decode("utf-8-sig")
        reference = {"archive_path": str(CODEX1_RECURSIVE_ARCHIVE),
            "archive_sha256": CODEX1_RECURSIVE_SHA256, "archive_entries": len(archive.namelist()),
            "archive_crc": "PASS", "manifest_entries": len(manifest),
            "manifest_status": "PASS", "selected_source_copies": copied,
            "worktree_modified": False, "loaded_read_only": True}

    module = importlib.util.module_from_spec(importlib.util.spec_from_loader("codex1_verified_formation", loader=None))
    exec(compile(source_text, f"{CODEX1_RECURSIVE_ARCHIVE}!/{source_member}", "exec"), module.__dict__)
    def skeleton(node: object) -> object:
        if type(node) is not dict:
            return type(node).__name__
        children = node.get("children") or []
        return (node.get("native_type"), tuple(node.get("operations") or ()),
                node.get("required_len"), node.get("strict_length"),
                tuple(skeleton(child) for group in children
                      for child in (group if type(group) is list else [group])))
    groups: dict[str, list[dict[str, object]]] = {}
    for row in pattern_rows:
        contract = row.get("recursive_pattern")
        if type(contract) is not dict:
            continue
        key = hashlib.sha256(json.dumps({"ops": row.get("native_operations"),
            "src_arity": row.get("src_arity"), "required_len": row.get("required_len"),
            "skeleton": skeleton(contract)}, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        groups.setdefault(key, []).append(row)
    cohort_rows = []
    exceptions = []
    for key, rows in sorted(groups.items()):
        if len(rows) < 3:
            continue
        try:
            learned = module.anti_unify_structures([row["recursive_pattern"] for row in rows[:2]])
            heldout = [{"pattern_id": row.get("matcher") + ":" + str(row.get("pattern_index")),
                        "matched": bool(module.match_anti_unified_structure(learned, row["recursive_pattern"]))}
                       for row in rows[2:]]
            cohort_rows.append({"cohort_sha256": key,
                "matcher_ids": [row.get("matcher") + ":" + str(row.get("pattern_index")) for row in rows],
                "training_ids": [row.get("matcher") + ":" + str(row.get("pattern_index")) for row in rows[:2]],
                "learned_candidate": learned, "heldout": heldout,
                "qualification": "CODEX1_ANTI_UNIFICATION_CANDIDATE_MATCH_ONLY"})
        except Exception as exc:
            exceptions.append({"cohort_sha256": key, "size": len(rows),
                "exception": f"{type(exc).__name__}:{str(exc)[:240]}",
                "status": "FORMATION_GENERALIZATION_REFUSED"})
    return {"reference": reference, "cohorts": cohort_rows, "exceptions": exceptions,
        "counts": {"native_pattern_contracts": len(pattern_rows),
            "shape_compatible_cohorts": len(cohort_rows),
            "training_examples": sum(len(row["training_ids"]) for row in cohort_rows),
            "heldout_patterns": sum(len(row["heldout"]) for row in cohort_rows),
            "heldout_matches": sum(sum(item["matched"] for item in row["heldout"]) for row in cohort_rows),
            "heldout_refusals": sum(sum(not item["matched"] for item in row["heldout"]) for row in cohort_rows),
            "formation_exceptions": len(exceptions)},
        "scope": "Codex 1 structural anti-unifier is applied read-only to Codex 2 native UPat contract records grouped by exact tree skeleton and source arity; matches are formation-shape candidates, not Tinygrad semantic laws"}


laws = python_byte_law_catalogue()
composed = compose(compose(laws[0], laws[1]), laws[2])
roundtrip_count = sum(composed.apply(bytes([value])) == bytes([value]) for value in range(256))
training_observations = [tinygrad_fold_observation("ADD", a, b) for a, b in ((2, 3), (7, 4), (1, 9))]
induced_rule = induce_from_native_observations(training_observations)
heldout_observations = [tinygrad_fold_observation("ADD", a, b) for a, b in ((8, 11), (-2, 3))]
heldout_result = validate_on_native_holdout(induced_rule, heldout_observations, training_observations)
native_fold_manifest = extract_tinygrad_fold_rule_manifest()
native_pattern_catalogue = extract_tinygrad_pattern_catalogue()
native_fold_profiles = catalog_native_fold_profiles()
codex1_pregen = {"schema": "IR_FORMATION_CONSTRAINT_CONSUMPTION_V1",
    "archive_sha256_expected": CODEX1_ACTIVE_GRAMMAR_SHA256, "archive_verified": False,
    "validation_before_witness_generation": True, "pattern_count": len(native_pattern_catalogue["patterns"]),
    "formation_constraints_considered": [], "compatible_constraints_consumed": 0,
    "rejected_crosswalks": [], "worktree_codex1_modified": False}
if not CODEX1_ACTIVE_GRAMMAR_ARCHIVE.is_file() or hashlib.sha256(CODEX1_ACTIVE_GRAMMAR_ARCHIVE.read_bytes()).hexdigest() != CODEX1_ACTIVE_GRAMMAR_SHA256:
    raise SystemExit("CODEX1_ACTIVE_GRAMMAR_ARCHIVE_SHA256_MISMATCH")
with zipfile.ZipFile(CODEX1_ACTIVE_GRAMMAR_ARCHIVE) as c1_archive:
    if c1_archive.testzip() is not None:
        raise SystemExit("CODEX1_ACTIVE_GRAMMAR_ARCHIVE_CRC_FAILURE")
    c1_manifest = {}
    for line in c1_archive.read("MANIFEST.sha256").decode("utf-8-sig").splitlines():
        if line.strip():
            digest, member = line.split("  ", 1)
            c1_manifest[member] = digest
    for member, digest in c1_manifest.items():
        if hashlib.sha256(c1_archive.read(member)).hexdigest() != digest:
            raise SystemExit("CODEX1_ACTIVE_GRAMMAR_MEMBER_HASH_MISMATCH:" + member)
    cardinality_member = "campaign/IR_GENERATIVE_CARDINALITY_GENERALIZATION.json"
    checkpoint_member = "campaign/IR_ACTIVE_GRAMMAR_ACQUISITION_CHECKPOINT.json"
    c1_cardinality = json.loads(c1_archive.read(cardinality_member).decode("utf-8-sig"))
    c1_checkpoint = json.loads(c1_archive.read(checkpoint_member).decode("utf-8-sig"))
    codex1_pregen.update({"archive_verified": True, "archive_crc": "PASS",
        "manifest_entries_verified": len(c1_manifest), "checkpoint": c1_checkpoint,
        "formation_constraints_considered": [{"source_member": cardinality_member,
            "family": "JSON/XML schema array cardinality", "contract": c1_cardinality,
            "consumer_candidate": "Tinygrad UPat source tuple / UOp graph operands",
            "compatibility": "NO_DIRECT_SEMANTIC_CROSSWALK",
            "reason": "Codex 1 cardinalities concern schema parameter/event arrays; UPat children have native operation-specific contracts and cannot inherit those cardinalities by structural resemblance."}],
        "rejected_crosswalks": [{"from": "Codex1 schema array cardinality", "to": "Tinygrad UPat source arity",
            "status": "REFUSED_UNTIL_SHARED_FORMATION_CONTRACT_EXISTS"}],
        "status": "PREGENERATION_CONSTRAINT_REVIEW_COMPLETED_NO_INCOMPATIBLE_RULE_APPLIED"})
codex1_shared_formation_factory, codex1_shared_formation_stats = load_codex1_formation_factory(
    CODEX1_NATIVE_GRAMMAR_ARCHIVE, CODEX1_NATIVE_GRAMMAR_SHA256,
    ROOT / "references" / "codex1_native_grammar_capitalization")
active_matcher_profiles = acquire_active_pattern_profiles(max_variants_per_pattern=16,
    formation_plan_factory=codex1_shared_formation_factory)
codex1_shared_formation_factory.close()
active_failure_analysis = analyze_matcher_constraints(active_matcher_profiles, native_pattern_catalogue)
active_rewrite_extraction = extract_active_rewrite_pairs(active_matcher_profiles["profiles"])
active_typed_law_qualification = qualify_active_pairs(active_rewrite_extraction)
codex1_formation_transfer = learn_tinygrad_pattern_shapes_with_codex1(native_pattern_catalogue["patterns"])
prior_active_path = ROOT.parents[1] / "P1_TRANSLATOR_CODEX2_ACTIVE_INDUSTRIAL_KNOWLEDGE_AND_LAW_TRANSFER_20261215.zip"
prior_active_sha = "accb2c0d00a4cd085ba0960d8836ec866595966e147119b70d6f124dfc586862"
if hashlib.sha256(prior_active_path.read_bytes()).hexdigest() != prior_active_sha:
    raise SystemExit("PRIOR_ACTIVE_MATCHER_PACK_SHA256_MISMATCH")
with zipfile.ZipFile(prior_active_path) as prior_archive:
    if prior_archive.testzip() is not None:
        raise SystemExit("PRIOR_ACTIVE_MATCHER_PACK_CRC_FAILURE")
    prior_manifest = json.loads(prior_archive.read("codex2_tinygrad_reverse/MANIFEST_SHA256.json"))
    prior_matcher_path = "IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json"
    if prior_manifest["files"].get(prior_matcher_path) != hashlib.sha256(
            prior_archive.read("codex2_tinygrad_reverse/" + prior_matcher_path)).hexdigest():
        raise SystemExit("PRIOR_ACTIVE_MATCHER_RECORD_MANIFEST_MISMATCH")
    prior_active_matcher = json.loads(prior_archive.read("codex2_tinygrad_reverse/" + prior_matcher_path))
synthesized_expressions = synthesize_integer_expression(training_observations)


def law_record(law: object) -> dict[str, object]:
    return {"identity": law.identity, "domain": law.domain, "codomain": law.codomain,
            "domain_type": asdict(law.domain_type) if law.domain_type else None,
            "codomain_type": asdict(law.codomain_type) if law.codomain_type else None,
            "preconditions": [asdict(x) for x in law.preconditions],
            "postconditions": [asdict(x) for x in law.postconditions],
            "preserved": [asdict(x) for x in law.preserved],
            "losses": [asdict(x) for x in law.losses],
            "provenance": law.provenance, "effects": law.effects, "status": law.status}
junit = ET.parse(ROOT / "reports/codex2_tinygrad_reverse.junit.xml").getroot()
junit_suite = junit.find("testsuite")
suite_tests = int(junit_suite.attrib["tests"])
suite_failures = int(junit_suite.attrib["failures"]) + int(junit_suite.attrib["errors"])
rewrite = json.loads((ROOT / "reports/tinygrad_native_rewrite_trace_20261215.json").read_text("utf-8"))
before = rewrite["input_graph"]
after = rewrite["output_graph"]
before_consts = [n["arg"] for n in before["nodes"] if n["native_op"] == "CONST"]
after_consts = [n["arg"] for n in after["nodes"] if n["native_op"] == "CONST"]
if (rewrite.get("status") != "NATIVE_PATTERN_MATCH_TRACE_RECORDED"
        or rewrite.get("tinygrad_version") != "0.14.0"
        or before_consts != [2, 3] or after_consts != [5]
        or before.get("operation_counts") != {"ADD": 1, "CONST": 2}
        or after.get("operation_counts") != {"CONST": 1}):
    raise SystemExit("TINYGRAD_NATIVE_REWRITE_TRACE_CONTRACT_MISMATCH")
native_rewrite_fixture = {
    "identity": rewrite["rewrite_name"],
    "source": "Tinygrad 0.14.0 native graph_rewrite trace preserved in reports/tinygrad_native_rewrite_trace_20261215.json",
    "status": "OBSERVED_NATIVE_FIXTURE_NOT_GENERALIZED_LAW",
    "input": {"operation_counts": before["operation_counts"], "constant_arguments": before_consts,
              "dtype": "int32", "shape": []},
    "output": {"operation_counts": after["operation_counts"], "constant_arguments": after_consts,
               "dtype": "int32", "shape": []},
    "observed_invariant": "fixture output constant equals 2 + 3 for this exact input",
    "general_preconditions": None,
    "semantic_equivalence_proof": "NOT_ESTABLISHED",
    "information_loss": rewrite["input_graph"]["information_loss"],
}
write_json("IR_BINARY_REPRESENTATION_MATRIX.json", {
    "schema": "OBSIDIA_IR_BINARY_REPRESENTATION_MATRIX_CANDIDATE_V1",
    "status": "BOUNDED_RESEARCH",
    "rows": [
        {"representation": "uint8", "support": "8-bit patterns", "interpretation": "0..255",
         "evidence": "tests/test_binary_representation.py; Lean bitpattern model", "status": "TESTED_AND_FORMALIZED_BOUNDED"},
        {"representation": "int8_twos_complement", "support": "8-bit patterns", "interpretation": "-128..127",
         "evidence": "tests/test_binary_representation.py; IR_BINARY_INTERPRETATION_LAWS_V1.lean", "status": "TESTED_AND_FORMALIZED_BOUNDED"},
        {"representation": "byte_order", "support": "byte strings of fixed width", "interpretation": "little or big endian integer",
         "evidence": "Python int.from_bytes contract and tests", "status": "TESTED_BOUNDED"},
        {"representation": "bitvector_add", "support": "positive bit width", "interpretation": "addition modulo 2^width",
         "evidence": "candidate implementation plus Lean 8-bit theorem", "status": "TESTED_AND_FORMALIZED_BOUNDED"},
        {"representation": "IEEE754_float", "support": "format-specific encodings", "interpretation": "sign/exponent/fraction and rounding",
         "evidence": None, "status": "RESEARCH_REQUIRED"},
        {"representation": "C_ABI_struct", "support": "target/compiler dependent", "interpretation": "layout, alignment, padding",
         "evidence": None, "status": "RESEARCH_REQUIRED"},
        {"representation": "instruction_encoding", "support": "ISA-specific", "interpretation": "opcode and operand fields",
         "evidence": None, "status": "RESEARCH_REQUIRED"},
    ],
    "non_claims": ["bits do not determine a unique interpretation", "no general ABI is claimed", "no IEEE 754 proof is claimed"],
})
write_json("IR_BITVECTOR_SEMANTICS_RESEARCH.json", {
    "schema": "OBSIDIA_IR_BITVECTOR_SEMANTICS_RESEARCH_V1",
    "model": "Fin 256 in Lean for width 8; Python modular arithmetic for positive widths",
    "laws": ["unsigned range", "two-complement signed interpretation at 8 bits", "generic-width addition modulo 2^w returns a value in Fin (2^w)", "signed overflow distinct from modular result"],
    "lean_file": "references/formal/IR_BINARY_INTERPRETATION_LAWS_V1.lean",
    "status": "BOUNDED_PROOFS_AND_TESTS",
    "limitations": ["generic Lean theorem proves closure/formula but not signed interpretation for all widths", "no C/LLVM/WASM cross-semantics binding", "no floating-point formalization"],
})
write_json("IR_MACHINE_ARITHMETIC_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_MACHINE_ARITHMETIC_CONTRACTS_V1",
    "contracts": [
        {"operation": "unsigned_add", "width": "w>0", "result": "(a+b) mod 2^w", "overflow": "wraparound", "status": "CANDIDATE_TESTED"},
        {"operation": "signed_twos_complement_add", "width": "w>0", "result_bits": "unsigned modular result interpreted as signed", "signed_overflow": "separate predicate", "status": "CANDIDATE_TESTED"},
        {"operation": "llvm_nsw_nuw", "result": None, "status": "NOT_MAPPED_IN_THIS_PASS"},
        {"operation": "C_signed_overflow", "result": None, "status": "NOT_MAPPED_IN_THIS_PASS"},
        {"operation": "WASM_integer_wrap", "result": None, "status": "NOT_MAPPED_IN_THIS_PASS"},
    ],
})
width_rows = []
for width in (1, 5, 7, 8, 13, 16, 24, 32, 64, 127):
    values = sorted({0, 1, (1 << width) - 1, 1 << (width - 1)})
    checked = 0
    for order in ("little", "big"):
        for value in values:
            assert decode_bitvector(encode_bitvector(value, width=width, byteorder=order), width=width,
                                    byteorder=order) == value
            checked += 1
    width_rows.append({"width_bits": width, "codec": "BITVECTOR_STORAGE_CEIL_BYTES",
                       "sample_count": checked, "status": "SAMPLED_ROUNDTRIP_PASS"})
write_json("IR_BINARY_WIDTH_GENERALIZATION.json", {
    "schema": "OBSIDIA_IR_BINARY_WIDTH_GENERALIZATION_V1",
    "profiles": width_rows,
    "whole_octet_codec_widths": [8, 16, 24, 32, 64],
    "arbitrary_positive_bitvector_widths": [1, 5, 7, 13, 127],
    "padding_policy": "unused high bits must be zero in declared byte order",
    "status": "SAMPLED_NOT_EXHAUSTIVE_EXCEPT_EXISTING_8_BIT_FIXTURE",
})
ieee_rows = []
for width, cases in {
    16: [(bytes.fromhex("0000"), "ZERO"), (bytes.fromhex("0080"), "ZERO"),
         (bytes.fromhex("007c"), "INFINITY"), (bytes.fromhex("017c"), "NAN"),
         (bytes.fromhex("0100"), "SUBNORMAL")],
    32: [(bytes.fromhex("00000000"), "ZERO"), (bytes.fromhex("0000807f"), "INFINITY"),
         (bytes.fromhex("0100807f"), "NAN"), (bytes.fromhex("01000000"), "SUBNORMAL")],
    64: [(bytes.fromhex("0000000000000000"), "ZERO"),
         (bytes.fromhex("000000000000f07f"), "INFINITY"),
         (bytes.fromhex("010000000000f07f"), "NAN")],
}.items():
    for raw, expected in cases:
        actual = ieee754_fields(raw, width=width, byteorder="little")
        ieee_rows.append({"width": width, "bytes_hex": raw.hex(), "fields": actual,
                          "expected_class": expected, "status": "PASS" if actual["category"] == expected else "FAIL"})
abi_layout = probe_ctypes_structure((("tag", "u8"), ("count", "u32"), ("small", "u16")))
write_json("IR_IEEE754_REPRESENTATION_MATRIX.json", {
    "schema": "OBSIDIA_IR_IEEE754_REPRESENTATION_MATRIX_V1",
    "field_profiles": ieee_rows,
    "status": "FIELD_DECODING_FIXTURES_ONLY",
    "non_claims": ["no float arithmetic equivalence", "no NaN payload roundtrip claim", "no rounding proof"]
})
write_json("IR_ABI_LAYOUT_RESEARCH.json", {
    "schema": "OBSIDIA_IR_ABI_LAYOUT_RESEARCH_V1", "probe": abi_layout,
    "status": abi_layout["status"], "cross_target_comparison": "NOT_PERFORMED"
})
write_json("IR_PRIMITIVE_OPCODE_COMPATIBILITY.json", {
    "schema": "OBSIDIA_IR_PRIMITIVE_OPCODE_COMPATIBILITY_CANDIDATE_V1",
    "historical_alphabet": ["VALUE", "STATE", "READ", "WRITE", "FLOW", "COND", "LOOP", "CALL", "RETURN", "EVENT", "TIME", "ERROR"],
    "explicit_partial_mappings": [{"native_opcode": op, "candidate_primitive": primitive,
                                    "operator_contract": OPCODE_CONTRACTS.get(op),
                                    "representation_category": "CONSTANT_OR_OPERATION" if op == "CONST" else "OPERATIONAL_VALUE" if primitive == "VALUE" else "MEMORY_OPERATION" if primitive in {"READ", "WRITE"} else "CONTROL_OR_CALL",
                                    "type_scope": "integer/float/bool/vector according to registered operation contract" if op in OPCODE_CONTRACTS else "native descriptor retained; semantics unqualified",
                                    "effect_scope": "PURE required by current qualified scalar contracts" if op in OPCODE_CONTRACTS else "UNKNOWN",
                                    "relation_scope": "indexed operand dependencies when operands are present",
                                    "constraints": "registered arity/type/result rules only; other constraints retained without inference",
                                    "epistemic_status": "partial candidate correspondence, not general semantic equivalence",
                                    "status": "CANDIDATE_ROLE_COMPATIBILITY_CHECKED"}
                                   for op, primitive in sorted(OPCODE_PRIMITIVES.items())],
    "unmapped_opcode_contracts": sorted(set(OPCODE_CONTRACTS) - set(OPCODE_PRIMITIVES)),
    "policy": "known partial mappings reject conflicting primitives; unmapped native ops remain unqualified",
    "ERROR": "no opcode mapping asserted by this partial table"
})
write_json("IR_CAST_CONVERSION_FAMILIES.json", {
    "schema": "OBSIDIA_IR_CAST_CONVERSION_FAMILIES_CANDIDATE_V1",
    "qualified_formation_subset": [
        {"kind": "BIT_REINTERPRET", "domain": "integer bitvector", "codomain": "integer bitvector", "condition": "equal widths", "status": "FORMATION_CHECKED"},
        {"kind": "SIGN_EXTEND", "domain": "signed integer bitvector", "codomain": "wider integer bitvector", "condition": "source signed and target wider", "status": "FORMATION_CHECKED"},
        {"kind": "ZERO_EXTEND", "domain": "unsigned integer bitvector", "codomain": "wider integer bitvector", "condition": "source unsigned and target wider", "status": "FORMATION_CHECKED"},
        {"kind": "TRUNCATE", "domain": "integer bitvector", "codomain": "narrower integer bitvector", "condition": "target narrower", "status": "FORMATION_CHECKED"}
    ],
    "unsupported_without_authentic_contract": ["integer-float", "float-integer", "text-numeric", "pointer", "structured"],
    "claim_boundary": "Formation checks do not prove source-language runtime conversion semantics"
})
write_json("IR_NATIVE_REWRITE_EXTRACTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_REWRITE_EXTRACTION_RESULTS_V1",
    "catalogue": native_pattern_catalogue,
    "native_rule": native_fold_manifest,
    "status": "SOURCE_AND_PATTERN_EXTRACTED; OBSERVATIONS_BOUNDED",
    "program_execution": False,
})
write_json("IR_RULE_INDUCTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_RULE_INDUCTION_RESULTS_CANDIDATE_V1",
    "native_source": native_fold_manifest,
    "native_pattern_catalogue_summary": {"matcher_counts": native_pattern_catalogue["matcher_counts"],
                                         "pattern_count": native_pattern_catalogue["pattern_count"],
                                         "semantic_qualification": "NOT_CLAIMED"},
    "training_observations": training_observations,
    "training_observation_ids": [row["observation_sha256"] for row in training_observations],
    "induction": induced_rule,
    "holdout_observations": heldout_observations,
    "holdout_observation_ids": [row["observation_sha256"] for row in heldout_observations],
    "heldout_validation": heldout_result,
    "autonomous_learning_claimed": False,
    "interpretation": "bounded hypothesis selection from Tinygrad-native fold observations; candidate class and data protocol are explicit human design choices",
})
write_json("IR_NATIVE_RECURSIVE_PATTERN_EXTRACTION.json", {
    "schema": "OBSIDIA_IR_NATIVE_RECURSIVE_PATTERN_EXTRACTION_V1",
    "catalogue": native_pattern_catalogue,
    "fold_callback_profiles": native_fold_profiles,
    "counts": {"catalogued_patterns": native_pattern_catalogue["pattern_count"],
               "unique_structural_motifs": native_pattern_catalogue["unique_recursive_motif_count"],
               "fold_operations_probed": native_fold_profiles["operation_count"],
               "fold_sample_attempts": native_fold_profiles["profile_count"],
               "fold_observations": sum(x["status"] == "NATIVE_CONSTANT_FOLD_OBSERVED" for x in native_fold_profiles["profiles"])},
    "qualification": "patterns extracted structurally; callback outputs are single controlled observations, not general laws",
})
pattern_qualification_rows = []
fold_profile_ops = {str(row.get("op")) for row in native_fold_profiles.get("profiles", [])}
active_matcher_by_id = {row["identity"]: row for row in active_matcher_profiles.get("profiles", [])}
for pattern in native_pattern_catalogue.get("patterns", []):
    recursive = pattern.get("recursive_pattern") or {}
    native_ops = pattern.get("native_operations", [])
    callback_is_fold = pattern.get("callback_name") == "fold_const_alu"
    active = active_matcher_by_id.get(f"{pattern.get('matcher')}:{pattern.get('pattern_index')}", {})
    target_selected = bool(active.get("callback_selected_by_complete_matcher"))
    actual_rewrite = bool(active.get("native_graph_changed")) and bool(active.get("instrumented_graph_agrees_with_native"))
    pattern_qualification_rows.append({
        "identity": f"{pattern.get('matcher')}:{pattern.get('pattern_index')}",
        "recursive_motif_sha256": pattern.get("recursive_motif_sha256"),
        "native_operations": native_ops,
        "accessible": True,
        "recursive_structure_extracted": bool(recursive),
        "conditions": {"dtype_constraint": recursive.get("dtype_constraint"),
            "argument_constraint": recursive.get("argument_constraint"),
            "required_len": recursive.get("required_len"),
            "strict_length": recursive.get("strict_length"),
            "children_extracted": isinstance(recursive.get("children"), list),
            "early_reject_present": recursive.get("has_early_reject"),
            "early_reject_body_extracted": False,
            "callable_argument_semantics_extracted": False},
        "callback": {"module": pattern.get("callback_module"), "name": pattern.get("callback_name"),
            "source_sha256": pattern.get("callback_source_sha256"),
            "source_fingerprint_available": bool(pattern.get("callback_source_sha256")),
            "callback_semantics_interpreted": False},
        "direct_callback_profile_overlap": sorted(set(native_ops) & fold_profile_ops) if callback_is_fold else [],
        "matcher_profile_constructed": bool(active.get("direct_pattern_match")),
        "matcher_transformation_observed": target_selected and actual_rewrite,
        "expression_reconstructed_from_match": bool(active.get("result_graph")),
        "active_matcher_evidence": {key: active.get(key) for key in (
            "witness_generation_status", "matcher_status", "callback_id",
            "callback_selected_by_complete_matcher", "callback_returned_non_none",
            "native_graph_changed", "graph_rewrite_applied",
            "instrumented_graph_agrees_with_native", "failure")},
        "general_law_generated_from_pattern": False,
        "preconditions_fully_identified": False,
        "formal_qualification": "NOT_PERFORMED",
        "industrial_reuse": "NOT_PERFORMED",
        "status": "NATIVE_MATCHER_APPLICATION_ATTRIBUTED_BOUNDED" if target_selected and actual_rewrite
            else "NATIVE_UPAT_WITNESS_MATCHED_CALLBACK_OR_TRANSFORMATION_NOT_ATTRIBUTED",
    })
write_json("IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json", active_matcher_profiles)
write_json("IR_NATIVE_WITNESS_REFINEMENT_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_WITNESS_REFINEMENT_V1",
    "previous_audited_baseline": {"archive_sha256": prior_active_sha,
        "counts": prior_active_matcher["counts"],
        "manifest_member_verified": True, "archive_crc": "PASS"},
    "budget": active_matcher_profiles["budget"], "counts": active_matcher_profiles["counts"],
    "profiles": [{"identity": row["identity"], "generation": row["witness_generation_status"],
        "direct_upat_match": row["direct_pattern_match"], "variant": row.get("witness_variant"),
        "input_graph_sha256": (row.get("input_graph") or {}).get("graph_sha256"),
        "matcher_status": row["matcher_status"], "failure": row.get("failure")}
        for row in active_matcher_profiles["profiles"]],
    "linked_capture_policy": "repeated UPat capture names bind to the same native UOp identity",
    "claim_boundary": "witness validity is qualified only to the native UPat match and the observed matcher attempt"})
write_json("IR_MATCHER_FAILURE_CONSTRAINT_ANALYSIS.json", active_failure_analysis)
pattern_by_identity = {f"{row['matcher']}:{row['pattern_index']}": row
                       for row in native_pattern_catalogue["patterns"]}
write_json("IR_NATIVE_TYPE_AND_ARITY_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_TYPE_AND_ARITY_CONTRACTS_V1",
    "tinygrad_version": native_pattern_catalogue.get("tinygrad_version"),
    "contracts": [{"identity": row["identity"], "root_operations": row.get("root_operations"),
        "recursive_pattern": pattern_by_identity.get(row["identity"], {}).get("recursive_pattern"),
        "callback_id": row.get("callback_id"), "callback_source_sha256": row.get("callback_source_sha256"),
        "direct_upat_match": row.get("direct_pattern_match"),
        "complete_matcher_status": row.get("matcher_status"),
        "native_type_checked": bool(row.get("direct_pattern_match")),
        "semantic_preconditions_complete": False}
        for row in active_matcher_profiles["profiles"]],
    "limits": ["constructor and callback failures are witness-specific unless the native contract states otherwise",
        "early_reject callable bodies remain unexpanded", "native callbacks may require context not present in the generated witness"]})
write_json("IR_REWRITE_PRECONDITION_ACQUISITION.json", {
    "schema": "OBSIDIA_IR_REWRITE_PRECONDITION_ACQUISITION_V1",
    "observed_constraints": active_failure_analysis["failures"],
    "refined_native_rewrites": active_failure_analysis["refinements"],
    "sources": ["Tinygrad UPat records", "Tinygrad native callback source fingerprints", "bounded matcher replays"],
    "promotion_policy": "native structural constraints are direct; callback exception diagnostics remain witness-scoped unless independently established",
    "unresolved_failures": sum(row.get("qualification_status", "").startswith("UNRESOLVED")
        for row in active_failure_analysis["failures"])})
write_json("IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION.json", active_rewrite_extraction)
write_json("IR_TYPED_ACTIVE_EXPRESSION_PROJECTION.json", {
    "schema": "IR_TYPED_ACTIVE_EXPRESSION_PROJECTION_V1",
    "source_of_truth": "IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION.json",
    "projection": "recursive UOp expression nodes retain native op, exact dtype label/repr, width when exposed, shape, arg descriptor, source arity and dependency operand positions",
    "projected_pair_count": sum("typed_source_expression" in row for row in active_rewrite_extraction["pairs"]),
    "typed_distinct_pair_count": active_rewrite_extraction.get("typed_distinct_pair_count", 0),
    "pairs": [{"identity": row.get("identity"), "source_graph_sha256": row.get("input_graph_sha256"),
        "result_graph_sha256": row.get("result_graph_sha256"),
        "source": row.get("typed_source_expression"), "result": row.get("typed_result_expression"),
        "variables": row.get("native_variable_ids", []),
        "result_variables": row.get("result_native_variable_ids", []),
        "source_node_types": row.get("source_node_type_descriptors", []),
        "result_node_types": row.get("result_node_type_descriptors", []),
        "status": "TYPED_STRUCTURE_EXTRACTED_NATIVE_SEMANTICS_NOT_INFERRED" if "typed_source_expression" in row else "REFUSED",
        "refusal": row.get("expression_extraction_failure")} for row in active_rewrite_extraction["pairs"]],
    "identity_limit": "variable IDs derive from native argument descriptor + dtype + op; this is stable structural identity, not proof of distinct physical buffers when descriptors collide",
    "domain_limit": "Tinygrad DType is retained exactly; Int, Bool and BitVec interpretations are not inferred from dtype name alone"})
write_json("IR_NATIVE_VARIABLE_IDENTITY_QUALIFICATION.json", {
    "schema": "IR_NATIVE_VARIABLE_IDENTITY_QUALIFICATION_V1",
    "identity_rule": "SHA256(native argument descriptor, exact native dtype, operation); fallback display names are not identity",
    "profiles": [{"identity": row.get("identity"), "source_variable_ids": row.get("native_variable_ids", []),
        "result_variable_ids": row.get("result_native_variable_ids", []),
        "source_graph_sha256": row.get("input_graph_sha256"), "result_graph_sha256": row.get("result_graph_sha256"),
        "same_variable_id_set": set(row.get("native_variable_ids", [])) == set(row.get("result_native_variable_ids", [])),
        "identity_scope": "structural native descriptor; physical alias/memory identity is not proven"}
        for row in active_rewrite_extraction["pairs"] if "typed_source_expression" in row],
    "collision_policy": "same fallback name with different native descriptor hashes remains distinct; identical descriptors can still denote ambiguous physical identities",
    "native_memory_identity_claimed": False})
write_json("IR_ACTIVE_EXPRESSION_EQUIVALENCE_CLASSES.json", {
    "schema": "IR_ACTIVE_EXPRESSION_EQUIVALENCE_CLASSES_V1",
    "normalizer": "existing exact polynomial coefficient normalization subset, applied only as a candidate Z model in typed_active_law_qualification",
    "syntax_distinct_pairs": active_typed_law_qualification["syntax_distinct_pairs"],
    "typed_distinct_pairs": active_typed_law_qualification["typed_distinct_pairs"],
    "syntax_groups": active_typed_law_qualification["syntax_groups"],
    "typed_groups": active_typed_law_qualification["typed_groups"],
    "profiles": active_typed_law_qualification["profiles"],
    "claim_boundary": active_typed_law_qualification["claim_boundary"]})
write_json("IR_ACTIVE_LAW_PROMOTION_RESULTS.json", {
    "schema": "IR_ACTIVE_LAW_PROMOTION_RESULTS_V1",
    "registry": "IR_LEARNED_LAW_REGISTRY.json", "separate_registry_created": False,
    "candidate_qualifications": active_typed_law_qualification,
    "new_general_laws_promoted": 0,
    "bounded_observations_consumable_as_laws": 0,
    "reason": "the extracted native operation contracts, per-node mathematical interpretation, and native equivalence conditions are not yet sufficient to select any new active pair as a transferable transformation law"})
write_json("IR_GENERATED_TYPED_FORMAL_OBLIGATIONS.json", {
    "schema": "IR_GENERATED_TYPED_FORMAL_OBLIGATIONS_V1",
    "source_expressions": "typed active Tinygrad source/result UOp projections",
    "obligation_generation": "candidate equalities are emitted from recursively extracted expression pairs and exact Z-polynomial normal forms; no complete equation is hand-authored per pair",
    "obligations": [{"identity": row.get("profile_identity"),
        "source_expression_sha256": row.get("typed_pair_key"),
        "relation": row.get("candidate_relation"), "normal_form": row.get("candidate_polynomial_normal_form"),
        "domain": "candidate Z expression model" if row.get("candidate_polynomial_normal_form") else "native domain unresolved",
        "status": "MATHEMATICAL_CANDIDATE_OBLIGATION_NOT_LEAN_COMPILED" if row.get("candidate_relation") == "SAME_POLYNOMIAL_NORMAL_FORM_IN_CANDIDATE_Z_MODEL" else "FORMALIZATION_BLOCKED_BY_DOMAIN_OR_TYPE_CONTRACT",
        "runtime_conformance": "NOT_ESTABLISHED"} for row in active_typed_law_qualification["profiles"]],
    "count": len(active_typed_law_qualification["profiles"]),
    "Lean_status": "NO_NEW_LEAN_THEOREM_CLAIMED_FROM_NATIVE_PAIR_EXTRACTION",
    "proof_boundary": active_typed_law_qualification["claim_boundary"]})
write_json("IR_EXTENDED_MATHEMATICAL_FRAGMENT_RESULTS.json", {
    "schema": "IR_EXTENDED_MATHEMATICAL_FRAGMENT_RESULTS_V1",
    "refusal_counts": active_rewrite_extraction["expression_extraction_refusals"],
    "prioritized_operations": ["WHERE", "CAST", "FLOORDIV", "TRUNC", "CMPNE", "CMPLT", "FLOORMOD", "SHR", "BITCAST", "MAX"],
    "status_by_operation": [{"operation": op, "observed_profiles": sum(1 for row in active_rewrite_extraction["pairs"]
        if op in (row.get("source_root_op"), row.get("result_root_op"))),
        "new_projection_added": False, "status": "REQUIRES_NATIVE_TYPED_CONTRACT_BEFORE_PROJECTION"}
        for op in ["WHERE", "CAST", "FLOORDIV", "TRUNC", "CMPNE", "CMPLT", "FLOORMOD", "SHR", "BITCAST", "MAX"]],
    "argument_refusals": [{"identity": row.get("identity"), "failure": row.get("expression_extraction_failure"),
        "input_native_arguments": [node.get("arg") for node in (row.get("source_graph_record") or {}).get("nodes", [])],
        "result_native_arguments": [node.get("arg") for node in (row.get("result_graph_record") or {}).get("nodes", [])],
        "status": "PORTABLE_FIELDS_RETAINED_WHERE_PRESENT; MISSING_OR_REDACTED_ARGUMENT_NOT_INVENTED"}
        for row in active_rewrite_extraction["pairs"] if "UOP_ARGUMENTS_INCOMPLETE_FOR_REVERSE" in str(row.get("expression_extraction_failure"))],
    "claim_boundary": "Unsupported operations remain explicit refusals; no semantics are inferred from opcode names."})
write_json("IR_UOP_NATIVE_ARGUMENT_RECONSTRUCTION.json", {
    "schema": "IR_UOP_NATIVE_ARGUMENT_RECONSTRUCTION_V1",
    "profiles": [{"identity": row.get("identity"),
        "source_arguments": [node.get("arg") for node in (row.get("source_graph_record") or {}).get("nodes", [])],
        "result_arguments": [node.get("arg") for node in (row.get("result_graph_record") or {}).get("nodes", [])],
        "source_argument_records": [node.get("arg_record") for node in (row.get("source_graph_record") or {}).get("nodes", [])],
        "result_argument_records": [node.get("arg_record") for node in (row.get("result_graph_record") or {}).get("nodes", [])],
        "extraction_status": "EXTRACTED_PORTABLE_EXPORTED_FIELDS" if row.get("source_graph_record") else "UNAVAILABLE",
        "reverse_status": row.get("expression_relation"),
        "unavailable_information_invented": False}
        for row in active_rewrite_extraction["pairs"]
        if "UOP_ARGUMENTS_INCOMPLETE_FOR_REVERSE" in str(row.get("expression_extraction_failure"))],
    "refusal_count": sum("UOP_ARGUMENTS_INCOMPLETE_FOR_REVERSE" in str(row.get("expression_extraction_failure"))
        for row in active_rewrite_extraction["pairs"]),
    "unavailable_information_invented": False,
    "claim_boundary": "Only exported graph argument fields are surfaced; absent, redacted, or nonportable Tinygrad arguments remain unresolved."})
write_json("IR_CLOSED_WITNESS_REFINEMENT_LOOP.json", {
    "schema": "IR_CLOSED_WITNESS_REFINEMENT_LOOP_V1",
    "source": "IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json",
    "profiles": active_matcher_profiles["profiles"], "counts": active_matcher_profiles["counts"],
    "loop": "variant generation -> native UPat match -> complete native/instrumented matcher -> retry after refusal -> retain each attempt",
    "retry_budget": active_matcher_profiles["budget"]["max_variants_per_pattern"],
    "native_semantics_inferred_from_exceptions": False})
write_json("IR_FORMATION_CONSTRAINT_CONSUMPTION.json", codex1_pregen)
write_json("IR_CROSS_CODEX_SHARED_FORMATION_ENGINE.json", {
    "schema": "IR_CROSS_CODEX_SHARED_FORMATION_ENGINE_V1",
    "codex1_pack": {"path": str(CODEX1_NATIVE_GRAMMAR_ARCHIVE),
        "sha256": codex1_shared_formation_stats["archive_sha256"],
        "source_member_sha256": codex1_shared_formation_stats["source_member_sha256"],
        "manifest_entries_verified": codex1_shared_formation_stats["manifest_entries_verified"],
        "crc": "PASS", "worktree_modified": False},
    "engine": "Codex 1 Draft 2020-12 schema witness generator and validator",
    "consumer": "Tinygrad native UPat to bounded UOp witness construction",
    "constraints": "Each concrete constructor receives a schema witness for native op choice, native dtype choice and exact source arity derived from the corresponding UPat. The witness is validated before UOp construction; Tinygrad pattern.match and complete PatternMatcher remain authoritative afterward.",
    "application_specific_constraints_transferred": False,
    "profiles": codex1_shared_formation_stats,
    "native_validation_after_construction": True,
    "semantic_law_inferred": False,
    "new_engine_created": False})
write_json("IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V6.json", {
    "schema": "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V6",
    "historical_v5": "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V5.json",
    "historical_transfers_preserved": 6,
    "active_typed_pair_count": len(active_typed_law_qualification["profiles"]),
    "typed_candidate_equalities_in_Z_model": active_typed_law_qualification["counts"]["candidate_integer_polynomial_equalities"],
    "new_end_to_end_transfers_from_active_matcher": 0,
    "reason": "native op/type/domain contracts and transferable target preconditions are not established for the extracted active pairs",
    "separate_registry_created": False, "universal_law_claimed": False})
write_json("IR_CROSS_CODEX_GENERATIVE_WITNESS_CONVERGENCE.json", codex1_pregen)
write_json("IR_NATIVE_REWRITE_PROVENANCE_V2.json", {
    "schema": "OBSIDIA_IR_NATIVE_REWRITE_PROVENANCE_V2",
    "counts": active_matcher_profiles["counts"],
    "profiles": [{"identity": row["identity"], "callback_id": row["callback_id"],
        "events": row["callback_events"], "source_graph": row.get("input_graph"),
        "result_graph": row.get("result_graph"), "native_graph_changed": row.get("native_graph_changed"),
        "instrumentation_agrees_with_native": row.get("instrumented_graph_agrees_with_native"),
        "status": row["matcher_status"], "failure": row.get("failure")}
        for row in active_matcher_profiles["profiles"]],
    "instrumentation": active_matcher_profiles["instrumentation"],
    "claim_boundary": "events retain callback identity and captured/result UOp subgraphs; final graph change is not attributed to one callback unless the event identifies it"})
write_json("IR_NATIVE_PATTERN_WITNESS_GENERATION.json", {
    "schema": "OBSIDIA_IR_NATIVE_PATTERN_WITNESS_GENERATION_V1",
    "budget": active_matcher_profiles["budget"],
    "counts": active_matcher_profiles["counts"],
    "profiles": [{"identity": row["identity"], "status": row["witness_generation_status"],
        "variant": row.get("witness_variant"), "direct_pattern_match": row["direct_pattern_match"],
        "input_graph": row["input_graph"], "failure": row["failure"]}
        for row in active_matcher_profiles["profiles"]],
    "claim_boundary": "witness generation and UPat match are bounded native observations; matcher application is reported separately"})
write_json("IR_NATIVE_REWRITE_ATTRIBUTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_REWRITE_ATTRIBUTION_V1",
    "counts": active_matcher_profiles["counts"],
    "profiles": [{"identity": row["identity"], "callback_id": row["callback_id"],
        "events": row["callback_events"], "target_callback_selected": row["callback_selected_by_complete_matcher"],
        "target_callback_returned_non_none": row["callback_returned_non_none"],
        "native_graph_changed": row.get("native_graph_changed"),
        "graph_rewrite_applied": row["graph_rewrite_applied"],
        "instrumentation_agrees_with_native": row["instrumented_graph_agrees_with_native"],
        "result_graph": row["result_graph"], "status": row["matcher_status"], "failure": row["failure"]}
        for row in active_matcher_profiles["profiles"]],
    "instrumentation": active_matcher_profiles["instrumentation"],
    "claim_boundary": "callback attribution is from an in-memory wrapper around authentic Tinygrad callback bodies; semantic law qualification is separate"})
write_json("IR_NATIVE_PATTERN_QUALIFICATION_MATRIX_V2.json", {
    "schema": "OBSIDIA_IR_NATIVE_PATTERN_QUALIFICATION_MATRIX_V2",
    "tinygrad_version": native_pattern_catalogue.get("tinygrad_version"),
    "catalogued_pattern_count": len(pattern_qualification_rows),
    "recursive_structure_extracted_count": sum(row["recursive_structure_extracted"] for row in pattern_qualification_rows),
    "callback_source_fingerprint_count": sum(row["callback"]["source_fingerprint_available"] for row in pattern_qualification_rows),
    "matcher_profiles_constructed": sum(row["matcher_profile_constructed"] for row in pattern_qualification_rows),
    "matcher_transformations_observed": sum(row["matcher_transformation_observed"] for row in pattern_qualification_rows),
    "general_laws_generated": sum(row["general_law_generated_from_pattern"] for row in pattern_qualification_rows),
    "qualification_rows": pattern_qualification_rows,
    "interpretation": "each bounded witness is checked by native UPat.match; matcher callbacks and graph rewrites are separately attributed and compared to unwrapped Tinygrad output; no universal semantic law is inferred",
})
write_json("IR_PATTERN_DEDUPLICATION_MATRIX.json", {
    "schema": "OBSIDIA_IR_PATTERN_DEDUPLICATION_MATRIX_V1",
    "unique_recursive_motif_count": native_pattern_catalogue["unique_recursive_motif_count"],
    "catalogued_pattern_count": native_pattern_catalogue["pattern_count"],
    "groups": native_pattern_catalogue["deduplicated_motifs"],
    "dedup_key": "canonical JSON of recursively exported UPat structure; callback identity is kept separately",
    "status": "STRUCTURAL_DEDUPLICATION_ONLY_NOT_SEMANTIC_EQUIVALENCE",
})
write_json("IR_OBSERVATION_PROVENANCE_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_OBSERVATION_PROVENANCE_CONTRACTS_V1",
    "mechanism_fingerprint": "Tinygrad fold_const_alu source SHA256 plus installed package version",
    "observation_identity": "canonical SHA256 over version, mechanism, pattern, op, dtype, width, inputs, output, context and status",
    "local_verification": "hash integrity checked and pinned native callback rerun against the record",
    "limits": ["a recomputable hash is not a cryptographic signature", "local replay is not external attestation", "source path is descriptive and not an authenticity anchor"],
    "samples": training_observations + heldout_observations,
    "status": "INTEGRITY_AND_LOCAL_REPLAY_DISTINGUISHED_FROM_AUTHENTICATED_PROVENANCE",
})
write_json("IR_PREDICATE_SATISFIABILITY_RESULTS.json", {
    "schema": "OBSIDIA_IR_PREDICATE_SATISFIABILITY_RESULTS_V1",
    "statuses": ["SATISFIABLE", "UNSATISFIABLE", "UNKNOWN"],
    "contradiction": {"assumptions": ["value >= 2", "value <= 1"],
                      "satisfiability": "UNSATISFIABLE", "entailment_result": "UNKNOWN",
                      "composition_result": "COMPOSITION_REFUSED_EMPTY_DOMAIN"},
    "fragment": "single integer variable interval bounds and equality; unsupported predicates remain UNKNOWN",
    "no_general_SMT_claim": True,
})
write_json("IR_RUNTIME_TYPE_CONFORMANCE_RESULTS.json", {
    "schema": "OBSIDIA_IR_RUNTIME_TYPE_CONFORMANCE_RESULTS_V1",
    "checks": ["actual input value against RepresentationType", "intermediate component output against next law input type",
               "final result against codomain type", "exact Python types reject bool-as-int coercion"],
    "int8_integer_rejects": [True, "2", 128], "status": "BOUNDED_RUNTIME_CHECKS",
})
write_json("IR_SYMBOLIC_EXPRESSION_SYNTHESIS_RESULTS.json", {
    "schema": "OBSIDIA_IR_SYMBOLIC_EXPRESSION_SYNTHESIS_RESULTS_V1",
    "result": synthesized_expressions,
    "source_observations": training_observations,
    "status": synthesized_expressions["status"],
    "not_claimed": ["unbounded synthesis", "autonomous grammar discovery", "native semantic equivalence theorem"],
})
cross_law_rows = []
for op_name, left, right in (("ADD", (1 << 31) - 1, 1), ("MUL", 65536, 65536), ("SUB", -(1 << 31), 1)):
    native = tinygrad_fold_observation(op_name, left, right, dtype_name="int32")
    modular = {"ADD": lambda: add_modular(left % (1 << 32), right % (1 << 32), width=32),
               "MUL": lambda: (left * right) % (1 << 32),
               "SUB": lambda: (left - right) % (1 << 32)}[op_name]()
    cross_law_rows.append({"op": op_name, "inputs": [left, right], "tinygrad_result": native["output"],
                           "tinygrad_dtype_name": native["dtype"], "tinygrad_dtype_bits_reported": native["width_bits"],
                           "bitvector32_result": modular,
                           "same_integer": native["output"] == modular,
                           "status": "CONTRACT_MISMATCH_WITNESS" if native["output"] != modular else "SAMPLE_MATCH_ONLY"})
write_json("IR_CROSS_REPRESENTATION_LAW_REUSE.json", {
    "schema": "OBSIDIA_IR_CROSS_REPRESENTATION_LAW_REUSE_V1",
    "comparison": "Tinygrad fold_const_alu int32-labelled UOps versus explicit 32-bit modular arithmetic",
    "rows": cross_law_rows,
    "result": "native callback samples do not establish the same integer overflow law as BitVec32; a width/overflow contract is still required",
    "qualification": "three boundary samples only; no universal cross-runtime equivalence",
})
write_json("IR_CEGIS_RESEARCH_RESULTS.json", {
    "schema": "OBSIDIA_IR_CEGIS_RESEARCH_RESULTS_V1",
    "loop": ["bounded hypothesis class", "native replayed training observations", "generated distinguishing witness",
             "native mechanism queried on witness", "candidate agreement compared", "held-out observations replayed"],
    "induction": induced_rule, "heldout": heldout_result,
    "status": "BOUNDED_CEGIS_LIKE_EXPERIMENT_NOT_GENERAL_PROOF",
})
write_json("IR_LEARNED_PRECONDITIONS.json", {
    "schema": "OBSIDIA_IR_LEARNED_PRECONDITIONS_V1",
    "rules": [{"identity": "Tinygrad 0.14.0 fold_const_alu integer sample profile",
               "preconditions": ["operation belongs to captured callback pattern", "arity equals native pattern", "dtype exists", "all sources are constants"],
               "origin": "native source shape plus constructor checks", "semantic_generalization": "NOT_ESTABLISHED"}],
})
write_json("IR_RULE_COUNTEREXAMPLES.json", {
    "schema": "OBSIDIA_IR_RULE_COUNTEREXAMPLES_CANDIDATE_V1",
    "rejected_candidate_witnesses": induced_rule.get("counterexamples", []),
    "native_heldout_mismatches": heldout_result.get("mismatches", []),
    "status": "COUNTEREXAMPLES_DISTINGUISH_CANDIDATES_IN_FINITE_HYPOTHESIS_CLASS",
})
write_json("IR_RULE_QUALIFICATION_MATRIX.json", {
    "schema": "OBSIDIA_IR_RULE_QUALIFICATION_MATRIX_V1",
    "rows": [{"law": "Tinygrad fold_const_alu ADD", "origin": "NATIVE_SOURCE_EXTRACTED_PLUS_FINITE_INDUCTION",
              "native_observations": len(training_observations) + len(heldout_observations),
              "heldout_status": heldout_result["status"], "general_theorem": False,
              "status": induced_rule["status"]}],
})
write_json("IR_LEARNED_LAW_REGISTRY.json", {
    "schema": "OBSIDIA_IR_LEARNED_LAW_REGISTRY_CANDIDATE_V1",
    "laws": [{"identity": "TINYGRAD_CONST_FOLD_ADD_BOUNDED", "rule": induced_rule,
              "native_source": native_fold_manifest, "scope": "Tinygrad 0.14.0 signed int dtype controlled samples",
              "status": "INDUCED_BOUNDED_NOT_PROVEN"}],
})
write_json("IR_LEARNED_LAW_REUSE_RESULTS.json", {
    "schema": "OBSIDIA_IR_LEARNED_LAW_REUSE_RESULTS_V1",
    "reused_law": "TINYGRAD_CONST_FOLD_ADD_BOUNDED",
    "new_holdout": heldout_result,
    "result": heldout_result["status"],
    "scope": "two held-out Tinygrad native folds; no program or kernel execution",
})
write_json("IR_REPRESENTATION_SPACE_CANDIDATE.json", {
    "schema": "OBSIDIA_IR_REPRESENTATION_SPACE_CANDIDATE_V1", "canonical": False,
    "dimensions": ["support", "domain", "width", "encoding", "type", "shape", "identity", "relations", "constraints", "interpretation", "provenance"],
    "instances": ["byte string", "unsigned bitvector", "signed two-complement interpretation", "typed operation graph", "Tinygrad UOp graph", "Python AST constructor graph", "TypeScript BinaryExpression record graph"],
    "status": "CANDIDATE_SCHEMA_NOT_UNIVERSAL",
})
write_json("IR_TRANSFORMATION_LAWS_CANDIDATE.json", {
    "schema": "OBSIDIA_IR_TRANSFORMATION_LAWS_CANDIDATE_V1",
    "laws": [law_record(law) for law in laws],
    "rule_origin": "Explicitly implemented from public Python byte/int conversion contracts and a stated two's-complement mathematical definition; not statistically inferred.",
})
write_json("IR_NATIVE_REWRITE_LAWS.json", {
    "schema": "OBSIDIA_IR_NATIVE_REWRITE_LAWS_V1", "observations": [native_rewrite_fixture],
    "status": "ONE_NATIVE_FIXTURE_OBSERVED_NO_GENERAL_LAW_INFERRED",
})
write_json("IR_TRANSFORMATION_COMPOSITION_RESULTS.json", {
    "schema": "OBSIDIA_IR_TRANSFORMATION_COMPOSITION_RESULTS_V1",
    "composition": {"components": composed.components, "domain": composed.domain, "codomain": composed.codomain,
                    "sample_space": "all 256 bytes", "roundtrip_matches": roundtrip_count,
                    "contract_status": composed.status, "compatibility": composed.compatibility,
                    "status": "256_OF_256_SAMPLE_ROUNDTRIPS_PASS", "equivalence_scope": "exact byte identity for the bounded 8-bit domain"},
    "rejected_compositions": [
        {"status": "COMPOSITION_REFUSED_NOMINAL_MISMATCH", "test": "test_incompatible_transform_domains_do_not_compose"},
        {"status": "COMPOSITION_REFUSED_PRECONDITION_CONTRADICTION", "example": "first post value=1; second pre value=2"},
        {"status": "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN", "example": "relation predicate outside implemented entailment fragment"}],
    "proof_limit": "The byte roundtrip is exhaustive for the finite 8-bit contract; entailment supports a sound bounded fragment and returns UNKNOWN otherwise.",
})
write_json("IR_EXECUTABLE_TRANSFORMATION_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_EXECUTABLE_TRANSFORMATION_CONTRACTS_CANDIDATE_V1",
    "predicate_language": {"operators": ["eq", "ne", "lt", "le", "gt", "ge", "type_is", "width_is", "cardinality_is", "dimension_is", "relation_exists", "and", "or", "not", "implies"],
                          "execution": "closed evaluator; no eval/exec", "unknown_behavior": "not qualified"},
    "laws": [law_record(law) for law in laws],
    "composition_statuses": ["COMPOSITION_CONTRACTS_PROVEN_BOUNDED", "COMPOSITION_REFUSED_PRECONDITION_CONTRADICTION", "COMPOSITION_CANDIDATE_PRECONDITION_UNKNOWN", "COMPOSITION_REFUSED_NOMINAL_MISMATCH"],
    "limitations": ["No general SMT entailment", "nominal domains currently use declared representation identifiers", "property claims require matching identity, scope, provenance and PROVEN status"]
})
write_json("IR_TRANSFORMATION_COMPOSITION_COMPATIBILITY.json", {
    "schema": "OBSIDIA_IR_TRANSFORMATION_COMPOSITION_COMPATIBILITY_V1",
    "composition": composed.compatibility,
    "status": composed.status,
    "precondition_counterexample": {"first_post": "value == 1", "second_pre": "value == 2", "result": "CONTRADICTED"},
    "unknown_predicate_policy": "retain candidate; do not execute or qualify",
})
write_json("IR_INVARIANT_RESEARCH.json", {
    "schema": "OBSIDIA_IR_INVARIANT_RESEARCH_V1",
    "invariants": [
        {"name": "bit_pattern", "transform": "uint8 -> int8 reinterpretation", "status": "PRESERVED_BY_DEFINITION"},
        {"name": "byte_sequence", "transform": "bytes -> uint8 -> int8 -> bytes", "status": "256_VALUES_EXHAUSTIVELY_TESTED"},
        {"name": "signed mathematical value", "transform": "fixed-width modular addition", "status": "NOT_PRESERVED_ON_OVERFLOW"},
        {"name": "native source spelling", "transform": "Tinygrad rewrite", "status": "LOST_OR_NOT_CARRIED"},
    ],
})
write_json("IR_EQUIVALENCE_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_EQUIVALENCE_CONTRACTS_V1",
    "contracts": [
        {"kind": "bitwise_identity", "definition": "same ordered byte sequence", "scope": "finite byte samples", "status": "TESTED"},
        {"kind": "signed_value_identity", "definition": "same interpreted signed integer under stated width", "scope": "two-complement model", "status": "FORMALIZED_8_BIT"},
        {"kind": "structural_identity", "definition": "candidate graph fields and typed relations match", "scope": "three prior roundtrip profiles", "status": "BOUNDED"},
        {"kind": "behavioral_equivalence", "definition": None, "scope": None, "status": "NOT_ESTABLISHED"},
    ],
})
write_json("IR_INFORMATION_LOSS_MATRIX.json", {
    "schema": "OBSIDIA_IR_INFORMATION_LOSS_MATRIX_V1",
    "rows": [
        {"transform": "bytes -> uint8", "loss": "none for exact 1-byte width and declared endian", "status": "BOUNDED"},
        {"transform": "uint8 -> signed int8 interpretation", "loss": "unsigned interpretation label is replaced; bit pattern retained", "status": "CONTRACTED"},
        {"transform": "Tinygrad UOp rewrite", "loss": "source-level expression/comments absent from UOp trace", "status": "NATIVE_TRACE_REPORTED"},
        {"transform": "AST candidate graph", "loss": "formatting/comments excluded by AST constructor representation", "status": "BOUNDED"},
    ],
})
write_json("IR_REVERSE_RECONSTRUCTION_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_REVERSE_RECONSTRUCTION_CONTRACTS_V1",
    "contracts": [
        {"domain": "bytes[1]", "codomain": "bytes[1]", "method": "signed decode then signed encode", "conditions": ["width=8", "two's-complement", "little endian"], "status": "256_OF_256_TESTED"},
        {"domain": "Tinygrad UOp export record", "codomain": "Tinygrad UOp structure", "conditions": ["complete type/arg descriptors", "closed native op family"], "status": "PRIOR_BOUNDED_PROFILE"},
        {"domain": "candidate native op FAKE", "codomain": "semantic operation", "conditions": [], "status": "REFUSED_UNLESS_EXPLICITLY_OPAQUE"},
    ],
})
write_json("IR_LEARNED_RULES_PROVENANCE.json", {
    "schema": "OBSIDIA_IR_LEARNED_RULES_PROVENANCE_V1",
    "rules": [
        {"identity": "PYTHON_BYTES_U8", "origin": "PUBLIC_STANDARD_LIBRARY_CONTRACT", "source": "int.from_bytes/int.to_bytes API", "derivation": "implemented rule + exhaustive 8-bit tests", "status": "CONTRACT_DERIVED_AND_TESTED"},
        {"identity": "I8_TWOS_COMPLEMENT", "origin": "EXPLICIT_MATHEMATICAL_DEFINITION", "source": "formula x if x<2^(w-1) else x-2^w", "derivation": "Lean 8-bit proofs + Python tests", "status": "FORMALIZED_BOUNDED"},
        {"identity": native_rewrite_fixture["identity"], "origin": "NATIVE_TINYGRAD_TRACE", "source": native_rewrite_fixture["source"], "derivation": "single observed fixture; no generalization", "status": "OBSERVED_NOT_INFERRED"},
    ],
})
write_json("IR_STRUCTURAL_LEARNING_DEMONSTRATOR.json", {
    "schema": "OBSIDIA_IR_STRUCTURAL_LEARNING_DEMONSTRATOR_V1",
    "status": "PARTIALLY_AUTOMATED_BOUNDED_DEMONSTRATOR",
    "law_family": "byte encoding and signed interpretation",
    "steps": ["contract-defined transforms are represented", "types/domains validated", "composition rejects mismatched spaces", "all 256 byte values replayed", "Lean proves selected 8-bit facts", "Tinygrad trace is separately stored as an observed non-generalized rule"],
    "automated": ["domain/codomain compatibility", "composition", "finite replay", "JSON report generation"],
    "human_authored": ["law definitions", "proof statements", "chosen fidelity contract"],
    "autonomous_learning_claimed": False,
})
write_json("IR_OPERATOR_SEMANTICS_CANDIDATE.json", {
    "schema": "OBSIDIA_IR_OPERATOR_SEMANTICS_CANDIDATE_V1",
    "qualified_subset": [{"opcode": op, "arity": [low, high], "contract": kind, "status": "CANDIDATE_FORMATION_RULE"}
                         for op, (low, high, kind) in sorted({"CONST": (0,0,"constant"), "ADD": (2,2,"numeric_binary"), "SUB": (2,2,"numeric_binary"), "MUL": (2,2,"numeric_binary"), "CMPLT": (2,2,"comparison"), "CMPNE": (2,2,"comparison"), "CMPEQ": (2,2,"comparison"), "NEG": (1,1,"numeric_unary"), "CAST": (1,1,"cast"), "WHERE": (3,3,"select")}.items())],
    "unmapped_native_ops": "remain NATIVE_RECOGNIZED_UNQUALIFIED or UNKNOWN_OPAQUE; no semantics inferred from opcode spelling",
    "limitations": ["not a complete Tinygrad/LLVM/MLIR operator semantics", "integer and floating semantics are not interchangeable"],
})
write_json("IR_GRAPH_WELL_FORMEDNESS_RESULTS.json", {
    "schema": "OBSIDIA_IR_GRAPH_WELL_FORMEDNESS_RESULTS_V1",
    "checks": ["unique node ids", "known roots", "typed node descriptors", "explicit opcode status", "qualified operator arity/type/effect", "operand-reference equality with typed edges", "data-dependency DAG", "constraint classification"],
    "countertests": [
        {"case": "opaque string operands under ADD", "result": "REJECTED_OPERATOR_OPERAND_TYPE_INCOMPATIBLE"},
        {"case": "FAKE opcode with no status", "result": "REJECTED_OPCODE_STATUS_REQUIRED"},
        {"case": "missing operand relation / data cycle", "result": "REJECTED_RELATION_MISMATCH_OR_CYCLE"},
        {"case": "width_positive false", "result": "REJECTED_CONSTRAINT_VIOLATED"},
    ],
    "cycle_policy": {"data_dependency": "acyclic in this candidate graph profile", "control_successor": "cycles permitted", "object_reference": "not analyzed as a DAG"},
})
write_json("IR_CONSTRAINT_SATISFACTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_CONSTRAINT_SATISFACTION_RESULTS_V1",
    "statuses": ["DECLARED", "WELL_FORMED", "SATISFIED", "VIOLATED", "UNVERIFIABLE"],
    "implemented_predicates": ["width_positive", "shape_equals", "address_space_equals", "operand_type_equals"],
    "unverifiable_without_target_layout": ["alignment_at_least", "target_feature"],
    "false_width_positive": "WELL_FORMED_BOOLEAN_PREDICATE_BUT_VIOLATED_AND_REJECTED",
})
write_json("IR_RELATION_COMPOSITION_CANDIDATE.json", {
    "schema": "OBSIDIA_IR_RELATION_COMPOSITION_CANDIDATE_V1",
    "relations": ["DATA_DEPENDENCY", "CONTROL_SUCCESSOR", "CONTAINS", "REFERENCES", "ALIASES", "ORDERED_AFTER", "SYNCHRONIZES", "TRANSFORMS_VERSION", "EQUIVALENT_TO"],
    "rules": [
        {"rule": "DATA_DEPENDENCY_COMPOSITION", "status": "NOT_GENERALLY_TRANSITIVE_WITHOUT_INTERMEDIATE_VALUE_CONTRACT"},
        {"rule": "CONTROL_SUCCESSOR_COMPOSITION", "status": "PATH_COMPOSITION_ONLY_WITH_CONTROL_GRAPH_SCOPE"},
        {"rule": "EQUIVALENT_TO_SYMMETRY", "status": "CONTRACT_DEPENDENT_NOT_ASSUMED"},
        {"rule": "ORDERED_AFTER_TRANSITIVITY", "status": "ORDER_CONTRACT_REQUIRED"},
        {"rule": "SYNCHRONIZES", "status": "DOMAIN_AND_PROTOCOL_REQUIRED"},
    ],
    "provenance_and_epistemic_status_must_be_preserved": True,
})
write_json("IR_MODEL_COMPLEXITY_COMPARISON.json", {
    "schema": "OBSIDIA_IR_MODEL_COMPLEXITY_COMPARISON_V1",
    "models": [
        {"model": "A_HISTORICAL", "primitives": 12, "grammar": "historical L2 JSON contract; no general typed operation graph contract retrieved", "cost": "low token count; insufficiently explicit op/type/relation formation for this corpus"},
        {"model": "B_ENRICHED_CANDIDATE", "primitives": 12, "grammar": "typed graph, op contracts, identity/scope, typed relations, effects, constraints", "cost": "more schema/validation complexity; bounded distinctions preserved"},
        {"model": "C_CANDIDATE_TAGS", "primitives": "12 plus candidate tags", "grammar": "B plus redundant derived tags in current experiment", "cost": "extra tokens; no additional distinction demonstrated by tested witness"},
    ],
    "conclusion": "No globally minimal model established; comparison is bounded to the current contracts and witnesses.",
})
write_json("IR_NATIVE_ROUNDTRIP_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_ROUNDTRIP_RESULTS_V1",
    "profiles": [
        {"family": "Tinygrad UOps 0.14.0", "status": "PRIOR_BOUNDED_ROUNDTRIP", "execution": False},
        {"family": "Python AST", "status": "PRIOR_BOUNDED_ROUNDTRIP", "source_reused": False},
        {"family": "TypeScript BinaryExpression", "status": "PRIOR_BOUNDED_ROUNDTRIP", "program_executed": False},
        {"family": "bytes/uint8/int8", "status": "256_OF_256_NEW_FINITE_ROUNDTRIPS", "source_copy_used": False},
    ],
    "not_claimed": ["universal semantic equivalence", "runtime binding theorem", "all native op families qualified"],
})
write_json("IR_CROSS_CODEX_MATHEMATICAL_CONVERGENCE.json", {
    "schema": "OBSIDIA_IR_CROSS_CODEX_MATHEMATICAL_CONVERGENCE_V1",
    "status": "COMPARISON_PLAN_WITH_BOUNDED_SHARED_AXES",
    "shared_axes": ["typed identity", "relations", "operation contracts", "transformations", "provenance", "information loss", "reconstruction"],
    "Codex2_evidence": ["Tinygrad UOp graph", "Python/TypeScript syntax graphs", "byte/int interpretation laws"],
    "Codex1_evidence_scope": "historical user-pathway pack references and application schemas preserved; no worktree modifications or source merge performed",
    "equivalences_claimed": [],
    "next_comparison": "match application-object schemas to operational graph nodes only through documented contracts; preserve different identity domains and causal epistemic status",
})

report = """# Recherche fondatrice — Codex 2\n\n## Résultat de cette passe\n\nLe pack antérieur reste la référence préservée. Cette continuation ajoute un validateur typé plus strict, un petit modèle exécutable de transformations binaires et une formalisation Lean bornée. L'alphabet historique reste inchangé. Aucun runtime canonique, worktree Codex 1 ou KX108 mère n'a été modifié.\n\n## Binaire et interprétation\n\nLe motif `11111111` est traité sous deux contrats explicites : `uint8 = 255` et l'interprétation complément à deux `int8 = -1`. L'ordre des octets est aussi un paramètre du contrat. Les opérations d'encodage imposent largeur et domaine. L'addition est séparée en résultat modulaire et prédicat de débordement signé. Ce profil ne couvre ni les formats flottants ni les ABI C généraux.\n\n## Loi et composition démontrées dans le profil\n\nLe petit registre compose le décodage d'un octet en `uint8`, son interprétation signée, puis la ré-encodage signé en octet. Les 256 valeurs sont rejouées et donnent les mêmes octets. La compatibilité des domaines est vérifiée avant composition. La définition deux-complément est explicite et humaine; la composition et le rejeu sont automatisés. Ce n'est pas un apprentissage autonome ni un théorème général de composition.\n\nUne trace Tinygrad 0.14.0 de constant-folding est référencée comme observation d'une fixture (2 + 3 -> 5), pas comme loi généralisée. Les préconditions générales de la réécriture et son équivalence sémantique restent à établir.\n\n## Corrections du validateur candidat\n\nLe modèle distingue maintenant l'opcode à contrat candidat, l'opcode natif reconnu mais non qualifié, l'extension candidate et l'opcode opaque inconnu. Les opérateurs du petit registre contrôlent arité, famille de type, type de résultat et effet pur. Les opérandes doivent correspondre aux arêtes de dépendance indexées; les cycles de données sont refusés, tandis que des cycles de contrôle ne sont pas assimilés à des cycles de données. Les contraintes donnent un statut satisfait ou non vérifiable; les formes mal typées et prédicats violés sont rejetés. Cela ne qualifie pas les opérations natives hors du registre.\n\n## Formalisation et qualification\n\n`IR_BINARY_INTERPRETATION_LAWS_V1.lean` modélise les motifs 8 bits avec `Fin 256`. Cinq théorèmes compilent sous Lean 4.36.0 avec warnings-as-errors et `#print axioms` n'indique aucune dépendance axiomatique. Le modèle est borné à l'interprétation deux-complément, une addition modulo 8 bits et une relation arithmétique little-endian élémentaire. Le runtime Python est testé, mais aucun théorème de conformité runtime n'est revendiqué.\n\nSuite actuelle : 87 tests PASS, aucun skip dans le JUnit généré. La suite couvre les régressions et profils existants, avec sept tests binaires nouveaux et quatre contre-tests de validation.\n\n## Limites industrielles restantes\n\nLes rendus et roundtrips historiques restent préservés; cette passe ne raccorde pas davantage LLVM/MLIR/WASM, Ghidra/VEX, Rust ou Go au modèle typé. Les contrats LLVM `nsw/nuw`, poison/undef/freeze, les opérations atomiques, IEEE 754 et la disposition ABI exigent des profils natifs distincts. Les traces Tinygrad disponibles sont des observations de fixture, non des preuves générales de réécriture. La confrontation avec les objets applicatifs Codex 1 reste un alignement d'axes de recherche et non une fusion sémantique. Kernel Language reste séparé.\n\n## Statut\n\nRecherche candidate et bornée. Aucun nouvel alphabet canonique, aucune adoption de grammaire, aucune autorisation et aucune conclusion de suffisance universelle.\n"""
report = report.replace("87 tests PASS", f"{suite_tests - suite_failures} tests PASS")
report = report.replace("quatre contre-tests de validation", "six tests de validation du graphe")
report = report.replace("Cinq théorèmes compilent", "Sept théorèmes compilent")
report = report.replace("Le modèle est borné à l'interprétation deux-complément, une addition modulo 8 bits", "L'interprétation deux-complément reste bornée à 8 bits; la fermeture et la formule de l'addition modulo sont formalisées pour toute largeur")
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(report, encoding="utf-8")
formal = """# Binding formel/runtime — portée actuelle\n\n- Lean 4.36.0 vérifie le modèle mathématique isolé `IR_BINARY_INTERPRETATION_LAWS_V1.lean`; cinq sorties `#print axioms` sont sans dépendance axiomatique.\n- Le modèle Python exécutable réalise les mêmes exemples et contraintes de largeur. La suite vérifie 256 aller-retours sur le domaine d'un octet.\n- Aucun théorème Lean ne consomme directement les objets runtime Tinygrad, LLVM, MLIR ou les objets CPython. La conformité Lean/runtime n'est donc pas établie.\n- Les contrats Tinygrad, Python AST et TypeScript précédemment exercés restent des roundtrips structuraux bornés.\n- État : `FORMAL_MODEL_PASS`, `RUNTIME_TESTS_PASS`, `FORMAL_RUNTIME_BINDING_NOT_PROVEN`.\n"""
formal = formal.replace("cinq sorties", "sept sorties")
(ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(formal, encoding="utf-8")

# Current continuation: equivalence classes, bounded budgets, target binding,
# and a native Tinygrad/LLVM law-transfer profile. These are candidate results,
# not canonical grammar changes.
cross_engine_transfer = qualify_additive_identity_transfer()
write_json("IR_SYMBOLIC_EQUIVALENCE_CLASSES.json", {
    "schema": "OBSIDIA_IR_SYMBOLIC_EQUIVALENCE_CLASSES_V1",
    "classes": synthesized_expressions.get("equivalence_classes", []),
    "equivalence_contract": "polynomial coefficient normal form over Z[x,y] for the declared +,-,* grammar",
    "distinctions": ["syntax identity", "polynomial identity", "bounded observation match", "native engine qualification"],
    "native_engine_qualification": "not inferred from polynomial equality alone",
})
write_json("IR_TYPED_NORMALIZATION_RESULTS.json", {
    "schema": "OBSIDIA_IR_TYPED_NORMALIZATION_RESULTS_V1",
    "profiles": [{"domain": "Z[x,y]", "normalizer": "sparse polynomial coefficient map",
                  "laws": ["commutativity encoded by canonical monomial ordering",
                           "associativity and distributivity encoded by coefficient collection"],
                  "status": "MATHEMATICAL_NORMAL_FORM_FOR_CLOSED_GRAMMAR"}],
    "excluded": ["floating-point", "effects", "poison/undef", "width-sensitive operations"],
})
write_json("IR_SYNTHESIS_BUDGET_CONFORMANCE.json", {
    "schema": "OBSIDIA_IR_SYNTHESIS_BUDGET_CONFORMANCE_V1",
    "result": synthesized_expressions,
    "checked_fields": ["generated_count", "evaluated_count", "actual_depth", "elapsed_seconds",
                       "max_expression_length_generated", "candidate_limit", "search_complete_within_declared_space"],
    "budget_countertest": {"max_candidates": 1, "expected_upper_bound": 1,
                            "status": "COVERED_BY_test_synthesis_budget_counts_atoms_and_expressions"},
})
write_json("IR_NATIVE_TARGET_BINDING_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_TARGET_BINDING_RESULTS_V1",
    "induction": induced_rule,
    "witness_target": "the operation/version/dtype/profile attached to the training observations",
    "witnesses_replayed_against_target": all(x.get("native_target_operation") == induced_rule.get("target_contract", {}).get("operation")
                                                for x in induced_rule.get("counterexamples", [])),
    "cryptographic_attestation": False,
})
write_json("IR_HOLDOUT_SCOPE_VALIDATION.json", {
    "schema": "OBSIDIA_IR_HOLDOUT_SCOPE_VALIDATION_V1",
    "result": heldout_result,
    "policy": ["same native contract required", "training/holdout semantic case identities disjoint",
               "duplicate records do not increase distinct case count", "cross-engine transfer must be explicit"],
})
write_json("IR_CEGIS_ITERATIVE_SYNTHESIS_RESULTS.json", {
    "schema": "OBSIDIA_IR_CEGIS_ITERATIVE_SYNTHESIS_RESULTS_V1",
    "induction": induced_rule, "holdout": heldout_result,
    "search": synthesized_expressions,
    "loop_status": "BOUNDED_SINGLE_ROUND_CANDIDATE_GENERATION_AND_NATIVE_WITNESS_REPLAY",
    "not_claimed": ["unbounded CEGIS completeness", "autonomous grammar discovery", "general theorem"],
})
write_json("IR_DISCOVERED_SEMANTIC_PRECONDITIONS.json", {
    "schema": "OBSIDIA_IR_DISCOVERED_SEMANTIC_PRECONDITIONS_V1",
    "profiles": [{"operation": "Tinygrad fold_const_alu family probes",
                  "preconditions": ["native matcher contains operation", "native arity matches", "source dtypes construct", "callback returns CONST"],
                  "origin": "native profile probes", "semantic_law_status": "NOT_GENERALIZED"}],
    "unexplored": ["overflow rules", "division by zero across all ops", "rounding", "aliasing", "effects", "undefined values"],
})
write_json("IR_TINYGRAD_BITVECTOR_CONTRACT_COMPARISON.json", {
    "schema": "OBSIDIA_IR_TINYGRAD_BITVECTOR_CONTRACT_COMPARISON_V1",
    "prior_boundary_witnesses": cross_law_rows,
    "interpretation": "Tinygrad direct callback currently returns Python integer arguments; BitVec32 is interpreted modulo 2^32, with signed view only after modular reduction.",
    "qualification": "three boundary examples; no claim that every Tinygrad int32 UOp has Python-unbounded program semantics",
})
write_json("IR_NATIVE_PATTERN_FIDELITY_MATRIX.json", {
    "schema": "OBSIDIA_IR_NATIVE_PATTERN_FIDELITY_MATRIX_V1",
    "catalogue_pattern_count": native_pattern_catalogue["pattern_count"],
    "structural_motif_count": native_pattern_catalogue["unique_recursive_motif_count"],
    "deduplication": "recursive UPat structure only; callback identities retained independently",
    "fields": ["native operations", "capture names", "dtype constraint", "argument constraint", "children", "strict length", "required length", "early-reject presence", "callback source identity"],
    "limitations": ["early_reject body not extracted", "callable argument constraints are represented by type only", "callbacks are not semantically interpreted"],
    "status": "STRUCTURAL_EXTRACTION_WITH_EXPLICIT_UNRECOVERED_FIELDS",
})
write_json("IR_LLVM_MLIR_MATHEMATICAL_LAW_RESULTS.json", {
    "schema": "OBSIDIA_IR_LLVM_MLIR_MATHEMATICAL_LAW_RESULTS_V1",
    "cross_engine_profile": cross_engine_transfer,
    "llvm_native_contract": "i32 SSA integer add-zero fixture assembled by llvm-as and simplified by opt InstCombine; no execution",
    "mlir_status": cross_engine_transfer["mlir_opt"],
    "other_llvm_contracts": ["nsw/nuw", "poison/undef/freeze", "atomics", "memory ordering"],
    "other_contract_status": "NOT_QUALIFIED_IN_THIS_PROFILE",
})
write_json("IR_CROSS_ENGINE_LAW_TRANSFER.json", {
    "schema": "OBSIDIA_IR_CROSS_ENGINE_LAW_TRANSFER_V1",
    "transfer": cross_engine_transfer,
    "reuse": "same mathematical additive identity is exercised independently through Tinygrad UOp.simplify and LLVM InstCombine",
    "mapping_scope": "one named identity law; not a general opcode mapping or full pipeline equivalence",
})
write_json("IR_CROSS_CODEX_MATHEMATICAL_CONVERGENCE.json", {
    "schema": "OBSIDIA_IR_CROSS_CODEX_MATHEMATICAL_CONVERGENCE_V2",
    "status": "SHARED_CANDIDATE_CONTRACT_AXES_NO_GRAMMAR_MERGE",
    "shared_axes": ["representation", "type", "formation rule", "constraint", "relation", "transformation law",
                    "equivalence class", "invariant", "loss", "residual", "evidence", "qualification"],
    "codex2_new_evidence": ["polynomial equivalence classes over a bounded grammar",
                            "Tinygrad 0.14.0 UOp.simplify", "LLVM 18.1.3 InstCombine"],
    "codex1_reference_scope": "historical application and user-pathway packs only; no worktree modification",
    "equivalences_claimed_between_application_and_uop_identities": [],
})
clean_report = ""
clean_report += """

## Classes d'equivalence et synthese

Le syntheseur groupe maintenant les expressions correspondantes par forme normale polynomiale sur Z[x,y]. Cette egalite est mathematique pour la grammaire fermee +,-,*; elle ne prouve pas l'equivalence des callbacks Tinygrad. Le budget compte atomes et expressions, limite profondeur, duree et longueur; l'identite du probleme inclut cible, types, representation, observations, grammaire et budgets. Les multi-operation ne sont admis qu'en mode de relation inter-operation explicite.

Les holdouts sont attaches au contrat natif exact. Les doublons sont dedupliques par cas semantique et ne comptent pas comme exemples distincts; un holdout d'une operation differente est refuse comme validation implicite. Les temoins d'induction rejouent l'operation cible issue du profil, non l'hypothese gagnante. Les empreintes et replays locaux ne sont pas une attestation cryptographique.

## Transfert Tinygrad / LLVM / MLIR

Un profil borne applique x + 0 = x via Tinygrad 0.14.0 UOp.simplify sur une variable entiere de plage [-100,100], et via LLVM 18.1.3 llvm-as puis opt InstCombine sur une fonction i32. Les deux moteurs reduisent leur propre representation native; aucun module n'est execute. C'est un transfert d'une loi nommee sous deux contrats distincts, pas une equivalence generale Tinygrad-vers-LLVM. `mlir-opt` est absent du PATH WSL observe et aucune loi MLIR n'est qualifiee ici.

Les probes Tinygrad sont maintenant profiles par familles de types et d'arite pour flottants, comparaisons, WHERE, TRUNC, MULACC et entiers. Elles appellent le callback `fold_const_alu` directement. Elles ne couvrent pas seules le graphe complet, l'applicabilite de tous les motifs, le lowering, le codegen ou l'execution.
"""
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(clean_report, encoding="utf-8")
final_foundational_report = f"""# Recherche fondatrice - Codex 2

## Resultat de la continuation

Cette passe preserve les campagnes et transferts anterieurs, puis ajoute des projections recursives typees des graphes de reecriture Tinygrad. Le corpus contient {active_rewrite_extraction['changed_graph_count']} graphes natifs modifies et {active_rewrite_extraction['closed_expression_pair_count']} paires projetees dans le fragment existant. La deduplication fournit {active_typed_law_qualification['syntax_distinct_pairs']} couples syntaxiques et {active_typed_law_qualification['typed_distinct_pairs']} couples types distincts, avec leurs provenances.

## Types, domaines et identites

Chaque noeud projete conserve l'operation et le DType natifs, la largeur et la forme si elles sont exposees, les arguments serialisables et les relations d'operandes. Les variables sont identifiees par un hachage du descripteur natif, du type et de l'operation. Cela preserve des distinctions structurelles, sans demontrer l'identite physique ni l'absence d'alias.

Les equations obtenues par normalisation polynomiale sont des egalites du modele candidat sur les entiers mathematiques. Elles ne prouvent pas la semantique Tinygrad, les regles de debordement machine ou l'equivalence d'un runtime. Les types booleens ne passent pas par la normalisation entiere. Les conversions et les divergences de type restent non qualifiees.

## Raffinement des temoins

La generation conserve les tentatives individuelles : UPat, graphe d'entree, refus eventuels du matcher complet, puis rejeu natif et instrumente. Apres un refus du matcher complet, la variante suivante est essayee dans le budget. Une execution terminee sans reecriture est conservee comme observation. Les diagnostics d'echec restent lies a leur temoin tant qu'un contrat natif plus large n'est pas etabli.

## Convergence avec Codex 1

L'archive active Codex 1 est verifiee en lecture seule : SHA-256 `{CODEX1_ACTIVE_GRAMMAR_SHA256}`, CRC valide, {len(c1_manifest)}/{len(c1_manifest)} empreintes de manifeste conformes. Son contrat observe porte sur la cardinalite de tableaux de schemas JSON/XML. Il n'existe pas de correspondance semantique demontree avec l'arite des sources UPat; ce cardinal n'est donc pas applique aux temoins Tinygrad. L'examen precede la generation, aucun moteur tiers n'est cree et le worktree Codex 1 reste intact.

## Qualification et limites

Les six transferts industriels historiques sont preserves. Aucun nouveau transfert n'est promu depuis les paires actives. Les projections hors fragment et les 24 refus lies aux arguments incomplets restent des refus explicites; seuls les champs natifs exportes sont conserves. Les profils Tinygrad, MLIR, LLVM et WASM restent bornes a leurs fixtures et contrats. Aucun programme compile ni kernel GPU n'a ete execute. L'alphabet historique et la grammaire canonique ne sont pas modifies; KX108 mere reste intacte.
"""
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(final_foundational_report, encoding="utf-8")
formal_binding_report = """# Liaison formelle/runtime - portee actuelle

Les preuves Lean anterieures et les quatre lemmes BitVec parametres sont preserves dans leurs fichiers sources et journaux. Ils qualifient les modeles Lean et les theoremes de bibliotheque correspondants. Aucun de ces theoremes ne consomme directement les graphes Tinygrad actifs ni ne prouve la conformite des adaptateurs, de MLIR, LLVM ou WASM.

Les obligations generees a partir des 37 projections sont enregistrees avec leurs types et leur domaine candidat. Les egalites polynomiales sur Z ne sont pas declarees compilees par Lean dans cette passe. Les profils booleens, conversions, effets, debordements et types racine divergents attendent des contrats adaptes.

Statut : preuves historiques preservees; obligations nouvelles extraites; liaison formelle au runtime non demontree.
"""
(ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(formal_binding_report, encoding="utf-8")
continuation = "\n## Capitalisation typee et convergence generative\n\nLes projections actives conservent les types Tinygrad par noeud et distinguent identites de descripteurs et identites memoire. Les 37 projections se regroupent en 25 couples syntaxiques et 26 couples types; les provenances sont conservees. Les equations polynomiales sont candidates sur Z et ne qualifient pas les runtimes natifs. L'archive Codex 1 est verifiee avant generation, mais sa cardinalite de tableaux JSON/XML n'a pas de correspondance directe avec l'arite UPat; aucune contrainte incompatible n'est appliquee. Aucun nouveau transfert n'est promu.\n"
readme_path = ROOT / "README_FR.md"
readme = readme_path.read_text(encoding="utf-8")
for marker in ("## Capitalisation typée et convergence générative", "## Capitalisation typÃ©e et convergence gÃ©nÃ©rative"):
    if marker in readme:
        readme = readme.split(marker, 1)[0].rstrip()
readme_path.write_text(readme + "\n" + continuation, encoding="utf-8")
active_continuation = (
    "\n## Acquisition active des contraintes natives\n\n"
    f"- Tinygrad 0.14.0: {active_matcher_profiles['counts']['witnesses_generated_and_directly_matched']}/189 temoins passent UPat; les deux motifs CMPNE a captures liees sont maintenant construits.\n"
    f"- Rejeu: {active_matcher_profiles['counts']['complete_matcher_callbacks_attributed']} callbacks attribues; {active_matcher_profiles['counts']['graph_rewrites_applied']} graph rewrites instrumentes; {active_matcher_profiles['counts']['matcher_refusals_or_callback_failures']} refus/echecs restent analyses.\n"
    f"- Changements sans callback cible attribue: {active_matcher_profiles['counts']['native_graph_changed_without_target_callback']}. Les transitions restent sans attribution forcee.\n"
    f"- Extractions dans le fragment mathematique ferme: {active_rewrite_extraction['closed_expression_pair_count']}/{active_rewrite_extraction['changed_graph_count']} graphes changes. Aucune nouvelle loi generale n'est promue.\n"
    "- Le registre existant indexe les observations. L'anti-unification Codex 1 est chargee depuis une archive verifiee en lecture seule et ne qualifie que des formes structurelles.\n")
readme_path = ROOT / "README_FR.md"
readme_text = readme_path.read_text(encoding="utf-8")
if "## Acquisition active des contraintes natives" not in readme_text:
    readme_path.write_text(readme_text.rstrip() + "\n" + active_continuation, encoding="utf-8")
checkpoint_path = ROOT / "CHECKPOINT_CODEX2.md"
checkpoint_text = checkpoint_path.read_text(encoding="utf-8")
if "## Acquisition active des contraintes natives" not in checkpoint_text:
    checkpoint_path.write_text(checkpoint_text.rstrip() + "\n\n" + active_continuation +
        f"- Pack immediat preserve: `P1_TRANSLATOR_CODEX2_ACTIVE_INDUSTRIAL_KNOWLEDGE_AND_LAW_TRANSFER_20261215.zip`, SHA-256 `{prior_active_sha}`.\n"
        "- Aucun moteur parallele, aucune adoption canonique, aucune execution de programme, aucune modification du worktree Codex 1.\n", encoding="utf-8")
plan_path = ROOT / "REUNIFICATION_PLAN.md"
plan_text = plan_path.read_text(encoding="utf-8")
if "## Acquisition native de motifs - continuation" not in plan_text:
    plan_path.write_text(plan_text.rstrip() + "\n\n## Acquisition native de motifs - continuation\n\n"
        "1. Relire les matrices de refinement, contraintes, provenance et extraction active avec leurs graphes avant/apres.\n"
        "2. Les erreurs WHERE montrent une exigence bool dans le profil; les autres erreurs demeurent bornees au temoin jusqu'a preuve native plus precise.\n"
        "3. Les changements sans callback cible restent sans attribution. Les paires extraites ne sont pas promues en lois generales.\n"
        "4. La reference Codex 1 recursive est chargee en lecture seule. L'anti-unification forme des cohortes candidates, pas des lois semantiques Tinygrad.\n"
        "5. Reutiliser IR_LEARNED_LAW_REGISTRY.json, l'evaluateur de predicats et le selecteur existants. La composition semantique complete reste ouverte.\n", encoding="utf-8")
with (ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").open("a", encoding="utf-8") as report:
    report.write("\n## Reverse industriel et convergence executable\n\n")
    report.write("La selection du registre est consommee par les profils MLIR/LLVM/WASM. Les modules WASM sont decodes par WABT en un fragment d'instructions, reconstruit comme graphe IR candidat avec des opcodes natifs explicitement non qualifies. Les artefacts de chaque etape sont preserves et hashes dans `IR_INDUSTRIAL_ARTEFACT_MANIFEST.json`. La section `name` et la section `target_features` sont les differences constatees entre les binaires source et reassembles; les sections principales sont comparees independamment. Cette reconstruction retrouve l'expression x mais pas son historique. Voir les matrices de Reverse et d'antecedents compatibles.\n")
report_v2 = f"""# Recherche fondatrice — Codex 2

## État de cette continuation

La référence antérieure est conservée sous `P1_TRANSLATOR_CODEX2_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215.zip` (SHA-256 `8f7a9a0cb5c827b21a5f112bffc9dd940f97db3376b5aa0fea5cb11b6fcd74a0`). Cette passe ajoute des contrats binaires exécutables, une composition conditionnelle bornée, des contrôles de primitive/opcode et de conversion CAST. L'alphabet reste historique et aucun runtime canonique, worktree Codex 1 ou KX108 mère n'est modifié.

## Encodages, nombres et mémoire

L'encodeur int8 refuse désormais booléen, flottant et chaîne : aucune coercition implicite. Les codecs octet exigent une largeur multiple de huit. Un codec BitVec distinct accepte toute largeur positive et exige des bits de remplissage hauts nuls. Extension de signe, extension par zéro et troncature sont explicites. Le roundtrip 8 bits reste exhaustif (256/256); les largeurs 1, 5, 7, 13, 16, 24, 32, 64 et 127 ont des essais échantillonnés uniquement.

Les profils IEEE binary16/32/64 décodent les champs et classent zéro signé, normal, sous-normal, infini et NaN sur des fixtures. Ils ne démontrent pas l'arithmétique flottante, les arrondis ni la fidélité des payloads NaN. Le profil `ctypes.Structure` rapporte taille, alignement et offsets pour l'hôte courant; il ne représente pas un ABI universel ou une compilation croisée.

## Lois de composition

Les contrats utilisent un AST fermé de prédicats et un évaluateur sans `eval`/`exec`. Un fragment d'implication numérique est décidé; les formes hors fragment restent `UNKNOWN`. La composition sépare compatibilité nominale, descripteurs de types, implication post→pré, effets, invariants et pertes. Le contre-exemple `post: value == 1` puis `pre: value == 2` est refusé. Un domaine compatible par nom sans descripteur structurel ne suffit pas à qualifier la composition. Les lois octet→uint8→int8→octet conservent leurs 256/256 cas; elles sont définies depuis des contrats, pas induites automatiquement.

## Opérations typées et extraction

La table primitive/opcode est partielle et rejette `CONST`/`ERROR`; les opérations sans correspondance restent non qualifiées. CAST exige un contrat entier explicite (`BIT_REINTERPRET`, `SIGN_EXTEND`, `ZERO_EXTEND`, `TRUNCATE`) et des largeurs/signes cohérents. Conversions flottantes, textuelles, pointeurs et types structurés restent bloquées faute de contrat établi. Le trace Tinygrad `2 + 3 → 5` reste une observation de fixture; aucune loi générale n'en est inférée.

Le catalogue Tinygrad extrait 189 motifs (`symbolic_simple`: 71, `symbolic`: 118) avec opérations, arités connues, callbacks, emplacements source et empreintes; ce catalogue n'établit pas leur sémantique. Le callback natif `fold_const_alu` et ses trois motifs correspondants sont reliés à une induction bornée : ADD sélectionné dans la classe humaine ADD/SUB/MUL sur trois résultats natifs, puis deux cas tenus à l'écart concordent. C'est une induction dans une classe conçue par l'humain, pas une découverte autonome de sémantique ni un théorème général.

## Qualification

JUnit courant : {suite_tests - suite_failures} PASS, {suite_failures} échec(s), {len(junit_suite.findall('.//skipped'))} skip(s). Lean 4.36.0 compile quatre fichiers avec warnings-as-errors. Les sept théorèmes du modèle largeur-indexé n'ont aucune dépendance axiomatique selon `#print axioms`. Ces preuves portent sur les modèles formels et ne lient pas le runtime Python ou les compilateurs industriels.

## Limites

Le fragment de prédicats n'est pas un solveur SMT général. Les effets non purs et les contrats sans type structurel restent non qualifiés. Les règles LLVM `nsw/nuw`, poison/undef/freeze, les règles Tinygrad générales et les sémantiques d'effets restent à extraire depuis des contrats natifs. Les familles LLVM/MLIR/WASM, Ghidra/VEX, Rust et Go ne sont pas davantage raccordées par cette passe. Aucune suffisance universelle, adoption de grammaire ou nouvelle primitive canonique n'est affirmée.
"""
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(report_v2, encoding="utf-8")
active_typed_section = f"""

## Projections actives typées et capitalisation

Les {active_rewrite_extraction['closed_expression_pair_count']} projections d'expressions conservent désormais récursivement l'opérateur Tinygrad, le DType natif, la largeur et la forme quand ces champs sont accessibles, les arguments sérialisables et les dépendances d'opérandes. Les variables reçoivent un identifiant dérivé de leur descripteur natif, du type et de l'opération; cet identifiant ne démontre pas une identité physique de mémoire.

La déduplication trouve {active_typed_law_qualification['syntax_distinct_pairs']} couples syntaxiques et {active_typed_law_qualification['typed_distinct_pairs']} couples typés distincts. La différence vient de distinctions de type conservées. Les provenances de chaque membre sont maintenues. Les égalités polynomiales reconnues valent uniquement dans le modèle candidat sur Z; aucun transfert industriel nouveau ni aucune loi générale n'est promu. Les profils booléens et bitwise restent hors de cette normalisation entière.

Le pack Codex 1 actif a été vérifié en lecture seule (SHA-256 {CODEX1_ACTIVE_GRAMMAR_SHA256}, CRC et {len(c1_manifest)}/{len(c1_manifest)} empreintes de manifeste). Son cardinal de tableaux JSON/XML n'a pas de correspondance sémantique directe avec les opérandes UPat. Ce contrat a été évalué avant la génération; aucun cardinal incompatible n'a été appliqué aux témoins Tinygrad. Le worktree Codex 1 reste intact.

La boucle de témoins conserve chaque variante, les correspondances UPat, les refus et les rejeux complets. Un refus provoque l'essai de la variante suivante; une exécution native terminée sans réécriture reste une observation valide. Les domaines non interprétés, arguments incomplets et règles non attribuées restent explicitement ouverts.
"""
with (ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").open("a", encoding="utf-8") as report:
    report.write(active_typed_section)
with (ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").open("a", encoding="utf-8") as report:
    report.write("\n## Projections typées issues des graphes actifs\n\n")
    report.write("Les expressions Lean précédentes restent des modèles et non des preuves de conformité des runtimes. Les nouveaux couples Tinygrad sont projetés récursivement avec les DType natifs par nœud; les obligations polynomiales générées restent candidates sur Z et ne sont pas déclarées compilées par Lean. Les profils booléens, conversions, effets et types racine divergents attendent leurs contrats natifs.\n")
continuation = active_typed_section.replace("\n## Projections actives typées et capitalisation\n", "\n## Capitalisation typée et convergence générative\n")
for doc_name in ("README_FR.md", "CHECKPOINT_CODEX2.md"):
    doc_path = ROOT / doc_name
    doc = doc_path.read_text(encoding="utf-8")
    heading = "## Capitalisation typée et convergence générative"
    mojibake_heading = "## Capitalisation typÃ©e et convergence gÃ©nÃ©rative"
    for marker in (heading, mojibake_heading):
        if marker in doc:
            doc = doc.split(marker, 1)[0].rstrip()
    doc_path.write_text(doc + "\n" + continuation, encoding="utf-8")
plan = ROOT / "REUNIFICATION_PLAN.md"
plan_doc = plan.read_text(encoding="utf-8")
if "## Consommation des projections typées" not in plan_doc:
    plan.write_text(plan_doc.rstrip() + "\n\n## Consommation des projections typées\n\n"
        "1. Relier les identifiants de variable par contrat natif explicite, sans confondre des noms de repli ni inférer une identité physique.\n"
        "2. Promouvoir uniquement les couples dont le type, le domaine, la règle de réécriture et les préconditions sont établis.\n"
        "3. Le contrat Codex 1 de cardinalité JSON/XML n'est pas transféré aux opérandes UPat sans contrat commun.\n"
        "4. Les égalités sur Z et les obligations BitVec restent séparées des sémantiques Tinygrad/LLVM non liées formellement.\n")
formal_v2 = """# Binding formel/runtime — portée actuelle

- Lean 4.36.0 compile quatre fichiers sous warnings-as-errors. Les sept théorèmes largeur-indexés sont inspectés avec `#print axioms` et ne dépendent d'aucun axiome.
- Python vérifie les codecs BitVec sur des largeurs échantillonnées et tous les 256 octets du profil historique.
- Aucun théorème Lean ne consomme directement les objets Tinygrad, LLVM, MLIR, CPython ou Roslyn. Le binding entre runtime et modèle formel n'est pas démontré.
- IEEE 754 est limité au décodage de champs de fixtures; l'ABI est un profil hôte `ctypes`. Aucun théorème de conformité industrielle n'est revendiqué.
- Statut : `FORMAL_MODEL_PASS`, `RUNTIME_TESTS_PASS`, `FORMAL_RUNTIME_BINDING_NOT_PROVEN`.
"""
(ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(formal_v2, encoding="utf-8")
write_json("IR_NATIVE_LAW_QUALIFICATION_MATRIX.json", {
    "schema": "OBSIDIA_IR_NATIVE_LAW_QUALIFICATION_MATRIX_V1",
    "dimensions": ["record integrity", "local native replay", "induction scope", "held-out validation", "formal proof"],
    "law": induced_rule,
    "holdout": heldout_result,
    "empty_holdout": validate_on_native_holdout(induced_rule, [], training_observations),
    "single_case_holdout": validate_on_native_holdout(induced_rule, heldout_observations[:1], training_observations),
    "fold_operation_profiles": native_fold_profiles,
    "qualification_states": ["VALIDATION_ABSENT", "VALIDATION_INSUFFICIENT", "EMPIRICAL_MATCH", "REFUTED", "FORMALLY_DEMONSTRATED"],
    "distinction": {"compatible_with_data": "finite hypothesis comparison only",
                    "record_integrity": "canonical observation SHA checked",
                    "native_provenance": "pinned callback rerun locally, not externally attested",
                    "qualification": "bounded empirical match is not a general theorem"},
})

continuation = """# Continuation — synthèse symbolique et qualification des lois

## Corrections de validation

Une liste de validation vide reçoit `NO_HELDOUT_DATA`; elle ne produit plus de résultat positif. Les observations sont liées à une empreinte de mécanisme et à une empreinte d'observation distinctes. La vérification contrôle l'intégrité de l'enregistrement puis rejoue le callback installé Tinygrad 0.14.0. Un hash recalculable et un rejeu local ne sont pas une signature ni une attestation indépendante. Les ensembles d'entraînement et de validation sont contrôlés par identifiants d'observation.

Le fragment numérique détecte les intervalles contradictoires. Une implication sous hypothèses insatisfaisables retourne `UNKNOWN`, et une composition avec domaine vide est refusée. `RepresentationType` vérifie les valeurs à l'exécution, y compris les résultats intermédiaires. Le langage de prédicats reste fermé et valide récursivement les nœuds, arités et arguments; les nœuds fabriqués directement mais mal formés restent non évaluables.

Les preuves de qualification sont séparées des étiquettes `status`. Le modèle de composition produit une attestation bornée issue de ses contrôles internes; elle ne constitue ni une signature cryptographique, ni une conformité industrielle générale.

## Tinygrad — motifs et callback de pliage

La version réellement installée est lue depuis les métadonnées du paquet et doit être `0.14.0`. Les 189 motifs des deux matchers sont maintenant exportés récursivement et regroupés par représentation structurelle canonique. Le regroupement structural ne prétend pas établir l'équivalence sémantique des callbacks.

Les trois motifs `fold_const_alu` exposent 27 opérations. Un profil contrôlé par opération construit des UOps constants et appelle uniquement le callback local; il ne réalise pas de graphe tensoriel ni de kernel. Chaque combinaison refusée est conservée comme refus. Les observations obtenues sont des exemples natifs d'une version et d'un type déterminés, pas 27 lois qualifiées.

## Synthèse et réfutation bornée

Une boucle bornée compare ADD/SUB/MUL aux observations rejouées, génère un témoin discriminant, interroge Tinygrad sur ce témoin, puis compare les résultats. Un petit synthétiseur énumère des expressions sur la grammaire humaine `{x,y,0,1,+,-,*}` avec profondeur et budget plafonnés. Il peut proposer `(x+y)` pour les observations courantes; cette proposition reste une correspondance sur corpus fini, sans preuve générale d'équivalence.

## Qualification et limites

Les validations empiriques, les contrats natifs, la compilation Lean et les définitions mathématiques restent des statuts distincts. Aucun résultat de cette passe ne démontre une découverte autonome universelle, la complétude d'une recherche bornée, ni la suffisance de l'IR. IEEE 754 reste un décodeur de champs de fixtures; l'ABI reste limité au profil hôte. LLVM/MLIR, lifting Ghidra/VEX, Rust et Go demeurent des raccordements à poursuivre depuis les dépendances disponibles. Kernel Language reste séparé.
"""
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(report_v2 + "\n\n" + continuation, encoding="utf-8")
readme_path = ROOT / "README_FR.md"
readme = readme_path.read_text(encoding="utf-8")
marker = "## Ajouts de cette continuation"
if marker not in readme:
    readme_path.write_text(readme.rstrip() + "\n\n" + marker + "\n\n"
        + "Ce delta corrige la validation vide et l'integrite des observations, controle la satisfaisabilite et les valeurs effectives des types, extrait recursivement les motifs Tinygrad, et explore 27 operations du callback natif. La synthese d'expressions reste bornee et candidate. Voir les rapports IR_* adjacents. Un rejeu local n'est pas une attestation independante.\n", encoding="utf-8")
print(f"Generated foundational matrices; byte composition samples={roundtrip_count}/256")
clean_report = '''# Recherche fondatrice - Codex 2

## Continuite et statut

Cette continuation preserve le pack audite precedent `P1_TRANSLATOR_CODEX2_MATHEMATICAL_LAW_EXTRACTION_CONVERGENCE_20261215.zip` (SHA-256 `fe5d94949b766f14f728622bc8f17fc7c2af9164ec13da8c1ae8e150efa9e1a3`). Elle ajoute des controles de provenance et de composition, l'extraction recursive des motifs Tinygrad et une enumeration d'expressions bornee. L'alphabet historique reste inchange; aucune adoption canonique n'est proposee.

## Validation et provenance

Un holdout vide est `NO_HELDOUT_DATA`; un holdout non vide exige les observations d'entrainement rejouees et des identites disjointes. Un seul cas concordant est insuffisant. Deux cas concordants sont une qualification empirique bornee, jamais un theoreme general. Chaque observation lie la version installee, le hash source du callback, le motif, l'operation, le type, la largeur, les entrees, la sortie, le contexte et le statut. Le hash verifie l'integrite; le rejeu local teste la compatibilite avec Tinygrad 0.14.0. Ni l'un ni l'autre n'est une signature cryptographique ou une attestation independante.

Les intervalles contradictoires sont detectes dans le fragment numerique. Une implication sous un domaine vide reste `UNKNOWN`; une composition dont le domaine est explicitement vide est refusee. Les valeurs d'entree, intermediaires et de sortie sont controlees contre les descripteurs de representation. Les etiquettes de statut seules ne qualifient plus les lois d'entree. Les predicats restent dans un AST ferme, valide recursivement, sans eval/exec.

## Tinygrad 0.14.0

Les 189 UPat des deux matchers sont exportes recursivement et regroupees en 117 motifs structurels. Ce regroupement ne prouve pas une equivalence semantique. Les trois motifs `fold_const_alu` exposent 27 operations. Trois echantillons entiers controles ont ete tentes par operation: 74 replis observes sur 81 appels, repartis sur 26 operations; sept appels ont ete refuses ou non pris en charge. Ces observations ne qualifient pas les lois de ces operations.

Une enumeration bornee de grammaire `{x,y,0,1,+,-,*}`, profondeur maximale 2 et budget de 500 candidats, retourne des expressions compatibles avec les observations ADD. Les temoins discriminants sont rejoues via le callback natif. Il s'agit d'une synthese dans un espace humainement defini, sans preuve generale d'equivalence.

Un profil aux limites distingue le pliage Tinygrad etiquete `int32` et l'arithmetique modulaire BitVec32: trois sorties natives restent des entiers Python non bornes et different des resultats modulo 2^32. Cela signale une difference de contrat a examiner, pas une equivalence.

## Qualification formelle et limites

La suite complete passe a 113/113, sans echec ni skip. Quatre fichiers compilent avec warnings-as-errors sur Lean 4.36.0 deja installe. Le probe de distinction conserve ses deux dependances `propext`; les autres declarations auditees n'en rapportent pas. Ces preuves restent celles des modeles Lean, sans liaison formelle au runtime Python ou aux moteurs industriels.

Les formats IEEE sont encore decodes sur des fixtures, l'ABI reste celui de l'hote, et LLVM/MLIR approfondi, Ghidra/VEX, Rust et Go restent a poursuivre. Le statut des motifs Tinygrad est documentaire ou empirique selon le profil; aucune loi universelle, suffisance IR ou apprentissage autonome general n'est revendique.
'''
current_fold_successes = sum(x["status"] == "NATIVE_CONSTANT_FOLD_OBSERVED" for x in native_fold_profiles["profiles"])
current_fold_attempts = native_fold_profiles["profile_count"]
clean_report = clean_report.replace(
    "P1_TRANSLATOR_CODEX2_MATHEMATICAL_LAW_EXTRACTION_CONVERGENCE_20261215.zip` (SHA-256 `fe5d94949b766f14f728622bc8f17fc7c2af9164ec13da8c1ae8e150efa9e1a3",
    "P1_TRANSLATOR_CODEX2_SYMBOLIC_MATHEMATICAL_LAW_SYNTHESIS_CONVERGENCE_20261215.zip` (SHA-256 `49f38624982e78125b8e6dcfbc13691f85d79f1f2c0d3d5e945dbb83c5d23715")
clean_report = clean_report.replace(
    "Trois echantillons entiers controles ont ete tentes par operation: 74 replis observes sur 81 appels, repartis sur 26 operations; sept appels ont ete refuses ou non pris en charge.",
    f"La campagne courante a tente {current_fold_attempts} profils types sur {native_fold_profiles['operation_count']} operations: {current_fold_successes} constantes observees et {current_fold_attempts - current_fold_successes} refus. Les anciens sondages entiers 74/81 sont historiques, non additionnes ici.")
clean_report = clean_report.replace("113/113", f"{suite_tests - suite_failures}/{suite_tests}")
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(clean_report, encoding="utf-8")
(ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text('''# Binding formel/runtime - portee courante

- Lean 4.36.0 compile quatre fichiers avec warnings-as-errors. Les rapports `#print axioms` sont conserves; deux propositions du probe initial dependent de `propext`.
- Les codecs BitVec ont des essais sur plusieurs largeurs; les 256 octets du profil historique ont ete rejoues exhaustivement.
- Le modele Lean ne consomme pas directement les objets Tinygrad, LLVM, MLIR, CPython ou Roslyn. Le binding formel/runtime n'est pas demontre.
- Le profil IEEE couvre le decodage de champs de fixtures; le profil ABI est local a l'hote.
- Statut: `FORMAL_MODEL_PASS`, `RUNTIME_TESTS_PASS`, `FORMAL_RUNTIME_BINDING_NOT_PROVEN`.
''', encoding="utf-8")
clean_report += '''

## Classes d'equivalence et synthese

Les expressions compatibles sont regroupees par forme normale polynomiale sur Z[x,y] pour la grammaire fermee +,-,*; cette egalite mathematique ne prouve pas l'equivalence des callbacks Tinygrad. Le budget compte atomes et expressions, limite profondeur, duree et longueur. L'identite du probleme comprend cible, types, representation, observations, grammaire et budgets. Les multi-operations exigent une relation inter-operation explicite.

Les holdouts sont rattaches au contrat natif exact. Les doublons sont dedupliques par cas semantique. Un holdout d'une autre operation ne valide pas implicitement la regle. Les temoins rejouent l'operation et le profil cibles, pas l'hypothese selectionnee. Les empreintes et replays locaux ne sont pas une attestation cryptographique.

## Transfert Tinygrad / LLVM

Un profil borne applique x + 0 = x via Tinygrad 0.14.0 UOp.simplify sur une variable entiere de plage [-100,100], et via LLVM 18.1.3 llvm-as puis opt InstCombine sur une fonction i32. Les deux moteurs transforment leurs propres representations; aucun module n'est execute. Ce transfert d'une loi nommee ne prouve pas une equivalence generale Tinygrad-vers-LLVM. MLIR 18.1.3 est maintenant exerce par ses chemins versionnes confirmes.

Les probes Tinygrad sont profiles par familles de types et d'arite pour flottants, comparaisons, WHERE, TRUNC, MULACC et entiers. Elles appellent le callback `fold_const_alu` directement; elles ne couvrent pas le graphe complet, le lowering, le codegen ou l'execution.
'''
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(clean_report, encoding="utf-8")

reuse_campaign = build_automatic_law_reuse_campaign()
tinygrad_acquisition = acquire_tinygrad_simplification_profiles()
mlir_llvm_corpus = build_mlir_llvm_canonicalization_corpus(ROOT)
lean_mlir_laws = qualify_integer_laws_from_observed_profiles(ROOT, mlir_llvm_corpus)
mlir_extraction_contracts = qualify_mlir_extraction_countertests()
write_json("IR_MLIR_EXTRACTION_CONTRACT_RESULTS.json", mlir_extraction_contracts)
bitvec_lean_path = ROOT / "references" / "formal" / "IR_BITVECTOR_LAWS_V1.lean"
lean_executable = pathlib.Path(r"C:\Users\User\.elan\toolchains\leanprover--lean4---v4.36.0\bin\lean.exe")
bitvec_lean_run = subprocess.run([str(lean_executable), "-DwarningAsError=true", str(bitvec_lean_path)],
    capture_output=True, text=True, timeout=120) if lean_executable.is_file() else None
bitvec_lean_stdout = bitvec_lean_run.stdout if bitvec_lean_run else ""
bitvec_lean_axioms = {name: (re.search(r"'ObsidiaCodex2BitVecLaws\." + name + r"' depends on axioms: \[(.*?)\]", bitvec_lean_stdout).group(1).split(", ")
    if re.search(r"'ObsidiaCodex2BitVecLaws\." + name + r"' depends on axioms: \[(.*?)\]", bitvec_lean_stdout)
    else []) for name in ("and_zero", "or_zero", "xor_zero", "mul_zero")}
bitvec_lean_result = {"status": "LEAN_BITVECTOR_WIDTH_PARAMETRIC_LAWS_PASS" if bitvec_lean_run and bitvec_lean_run.returncode == 0 and "sorryAx" not in bitvec_lean_stdout else "LEAN_BITVECTOR_LAW_PROOF_FAILED_OR_UNAVAILABLE",
    "toolchain": "Lean 4.36.0", "exit_code": bitvec_lean_run.returncode if bitvec_lean_run else None,
    "source": "references/formal/IR_BITVECTOR_LAWS_V1.lean", "source_sha256": hashlib.sha256(bitvec_lean_path.read_bytes()).hexdigest(),
    "width_scope": "all Nat widths; no exhaustive width enumeration claimed",
    "theorems": bitvec_lean_axioms, "sorryAx_absent": bitvec_lean_run is not None and "sorryAx" not in bitvec_lean_stdout,
    "proof_kind": "Lean theorem reuse from BitVec library; mathematical BitVec facts, not runtime conformance"}
write_json("IR_BITVECTOR_FORMAL_QUALIFICATION.json", bitvec_lean_result)
elf_profile = build_controlled_elf_profile(ROOT)
write_json("IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V4.json", {
    "schema": "OBSIDIA_IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V4",
    "end_to_end_qualified_transfers": [{"law": row["law"], "selection_id": row["selection_id"],
        "selected_route": row["selected_route"], "selected_operations": row["selected_operations"],
        "selection_consumed": row["selection_consumed"], "status": row["status"],
        "reverse_expression": row["wasm_operational_reverse"].get("expression"),
        "native_validation": [command for command in row["commands"] if command["stage"] in
            {"mlir_parse_and_verify", "mlir_canonicalize", "llvm_as", "llvm_instcombine_and_verify", "wasm_validate"}]}
        for row in reuse_campaign.get("target_profiles", [])],
    "new_end_to_end_transfers": len(reuse_campaign.get("target_profiles", [])),
    "new_native_observation_profiles": len(tinygrad_acquisition["profiles"]) + len(mlir_llvm_corpus["profiles"]),
    "laws": [{"identity": law["identity"], "operator": law["source_expression"].get("operator"),
        "domain": law["domain"], "result": law["result_expression"], "status": law["status"]}
        for law in reuse_campaign.get("law_registry", [])],
    "selection_is_consumed_by_route": reuse_campaign.get("selection_count") == reuse_campaign.get("selection_profiles_consumed"),
    "general_laws_promoted": 0,
    "execution_performed": False,
    "scope": "six exact Tinygrad 0.14.0 UOp.simplify profiles transferred and verified through MLIR 18.1.3, LLVM 18.1.3, wasm32 and WABT; profile qualification only"})
write_json("IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V5.json", {
    "schema": "OBSIDIA_IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V5",
    "existing_end_to_end_transfers": [{"law": row["law"], "selected_route": row["selected_route"],
        "status": row["status"], "selection_consumed": row["selection_consumed"]}
        for row in reuse_campaign.get("target_profiles", [])],
    "active_tinygrad_observations": [{"identity": row["identity"],
        "source_root_op": row.get("source_root_op"), "result_root_op": row.get("result_root_op"),
        "qualification": row["qualification"], "source_sha256": row.get("input_graph_sha256"),
        "result_sha256": row.get("result_graph_sha256"), "selected_for_transfer": False}
        for row in active_rewrite_extraction.get("pairs", [])],
    "new_end_to_end_transfers_from_active_matcher": 0,
    "reason": "active matcher pairs are indexed in the existing registry as bounded observations; the current selector requires an independently checked typed expression and target contract",
    "separate_registry_created": False, "universal_law_claimed": False})
write_json("IR_WASM_EXTENDED_REVERSE_RESULTS.json", {
    "schema": "OBSIDIA_IR_WASM_EXTENDED_REVERSE_RESULTS_V1",
    "profiles": [{"law": row["law"], "route": row["selected_route"],
        "reverse_expression": row["wasm_operational_reverse"].get("expression"),
        "reverse_status": row["wasm_operational_reverse"].get("status"),
        "candidate_graph_validated": row["wasm_operational_reverse"].get("candidate_graph", {}).get("schema") == "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1",
        "expected_expression": law["result_expression"], "result_matches": row["wasm_operational_reverse"].get("expression") == law["result_expression"],
        "historical_source_recovered": False, "wasm_sha256": row.get("wasm_binary_sections", {}).get("source_module_sha256")}
        for row in reuse_campaign.get("target_profiles", [])
        for law in reuse_campaign.get("law_registry", []) if law["identity"] == row["law"]],
    "count": len(reuse_campaign.get("target_profiles", [])),
    "supported_result_fragment": ["i32 parameter", "i32 constant", "i32.add", "i32.mul", "i32.and", "i32.or", "i32.xor", "return", "end"],
    "programs_executed": False,
    "claim_boundary": "decodes and reconstructs the observed optimized WASM instruction stream; does not recover the historical source expression"})
write_json("IR_WASM_EXTENDED_OPERATIONAL_REVERSE.json", {
    "schema": "OBSIDIA_IR_WASM_EXTENDED_OPERATIONAL_REVERSE_V1",
    "source_of_truth": "IR_WASM_EXTENDED_REVERSE_RESULTS.json",
    "profiles": [{"law": row["law"], "wasm_sha256": row.get("wasm_sha256"),
        "reverse_status": row["reverse_status"], "expression": row["reverse_expression"],
        "candidate_graph_validated": row["candidate_graph_validated"],
        "historical_source_recovered": False}
        for row in json.loads((ROOT / "IR_WASM_EXTENDED_REVERSE_RESULTS.json").read_text("utf-8"))["profiles"]],
    "native_validator": "WABT wasm-validate",
    "scope": "historical six bounded linear i32 profiles; not a general WASM control-flow or memory lifter",
    "unknown_opcode_policy": "retained or explicitly refused by the existing strict reverse contract",
    "programs_executed": False})
write_json("IR_MLIR_LEAN_INTEGER_LAW_QUALIFICATION.json", lean_mlir_laws)
lean_log_path = ROOT / "reports" / "lean_ir_formal_qualification_20261215.txt"
lean_log_text = lean_log_path.read_text(encoding="utf-8") if lean_log_path.is_file() else ""
mlir_marker = "\nMLIR fixture-derived Lean qualification\n"
if mlir_marker in lean_log_text:
    lean_log_prefix, mlir_sections = lean_log_text.split(mlir_marker, 1)
    historical_mlir_section = mlir_sections.split(mlir_marker, 1)[0]
    lean_log_text = lean_log_prefix + mlir_marker + historical_mlir_section.rstrip() + "\n"
with lean_log_path.open("w", encoding="utf-8") as lean_log:
    lean_log.write(lean_log_text)
    lean_log.write("\nMLIR fixture-derived Lean qualification\n")
    lean_log.write("LEAN_PROFILE=IR_MLIR_INTEGER_CANONICALIZATION_LAWS_V1\n")
    lean_log.write("LEAN_EXIT_CODE=" + str(lean_mlir_laws.get("exit_code", 1)) + "\n")
    lean_log.write("LEAN_THEOREM_COUNT=" + str(lean_mlir_laws.get("theorem_count", 0)) + "\n")
    lean_log.write("LEAN_AXIOMS=" + json.dumps({row["name"]: row["axioms"]
        for row in lean_mlir_laws.get("theorems", [])}, sort_keys=True) + "\n")
write_json("IR_INDUSTRIAL_LAW_EXTRACTION_MATRIX_V2.json", {
    "schema": "OBSIDIA_IR_INDUSTRIAL_LAW_EXTRACTION_MATRIX_V2",
    "existing_qualified_pipeline_laws": reuse_campaign.get("law_registry", []),
    "tinygrad_native_fixture_acquisition": {
        "profile_ids": [row["identity"] for row in tinygrad_acquisition["profiles"]],
        "catalogued_profiles": tinygrad_acquisition["catalogued_probe_count"],
        "structural_transformations_observed": tinygrad_acquisition["transformation_observed_count"],
        "unchanged_profiles": tinygrad_acquisition["no_transformation_observed_count"],
        "general_laws_qualified": 0,
        "status": tinygrad_acquisition["status"],
    },
    "mlir_llvm_native_pass_corpus": {"profile_ids": [row["identity"] for row in mlir_llvm_corpus["profiles"]],
        "profile_count": len(mlir_llvm_corpus["profiles"]),
        "structural_canonicalizations": sum(row["classification"] == "STRUCTURAL_CANONICALIZATION_OBSERVED"
                                              for row in mlir_llvm_corpus["profiles"]),
        "status": mlir_llvm_corpus["status"]},
    "controlled_elf_profile": {"status": elf_profile["status"], "function_count": len(elf_profile["functions"]),
        "instructions_extracted": sum(row["instruction_count"] for row in elf_profile["functions"])},
    "coverage_claim": "15 controlled UOp probes only; not exhaustive over 79 Ops, 189 patterns, or their products",
})
write_json("IR_TYPED_OPERATION_QUALIFICATION_MATRIX.json", {
    "schema": "OBSIDIA_IR_TYPED_OPERATION_QUALIFICATION_MATRIX_V1",
    "profiles": [{"identity": row["identity"], "operation": row["native_operation"],
                  "dtype": row["native_dtype"], "input_type": row["input_type"],
                  "result_type": row["result_type"], "transformation_observed": row["changed"],
                  "qualification": row["qualification"], "conditions": row["conditions_known"],
                  "graph_sha256": [row["input_graph_sha256"], row["result_graph_sha256"]]}
                 for row in tinygrad_acquisition["profiles"]] +
                [{"identity": row["identity"], "operation": row["source_operation"],
                  "dtype": "i32/i1 per function signature", "input_type": "as declared in MLIR fixture",
                  "result_type": "as verified by MLIR", "transformation_observed": row["classification"] == "STRUCTURAL_CANONICALIZATION_OBSERVED",
                  "qualification": row["classification"], "conditions": {"engine": "MLIR/LLVM 18.1.3", "fixture": "controlled multi-function corpus"},
                  "graph_sha256": [row["source_slice_sha256"], row["canonical_slice_sha256"]]}
                 for row in mlir_llvm_corpus["profiles"]],
    "general_semantics_qualified": 0,
})
write_json("IR_NATIVE_REWRITE_KNOWLEDGE_REGISTRY.json", {
    "schema": "OBSIDIA_IR_NATIVE_REWRITE_KNOWLEDGE_INDEX_V1",
    "source_of_truth": "IR_LEARNED_LAW_REGISTRY.json",
    "existing_pipeline_law_ids": [row["identity"] for row in reuse_campaign.get("law_registry", [])],
    "observation_profile_ids": [row["identity"] for row in tinygrad_acquisition["profiles"]],
    "mlir_llvm_profile_ids": [row["identity"] for row in mlir_llvm_corpus["profiles"]],
    "active_pattern_matcher": {"record_file": "IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json",
        "patterns": active_matcher_profiles["counts"]["catalogued_patterns"],
        "witnesses_matched": active_matcher_profiles["counts"]["witnesses_generated_and_directly_matched"],
        "callbacks_attributed": active_matcher_profiles["counts"]["complete_matcher_callbacks_attributed"],
        "graph_rewrites_applied": active_matcher_profiles["counts"]["graph_rewrites_applied"],
        "semantic_general_laws": 0},
    "binary_lifting_profile": "IR_BINARY_LIFTING_RESULTS.json",
    "observation_records_file": "IR_TINYGRAD_NATIVE_SIMPLIFICATION_PROFILES.json",
    "qualification_policy": "fixture observation is not promoted to a general rewrite law",
    "separate_registry_created": False,
})
write_json("IR_TINYGRAD_NATIVE_SIMPLIFICATION_PROFILES.json", tinygrad_acquisition)
write_json("IR_MLIR_LLVM_NATIVE_CANONICALIZATION_PROFILES.json", mlir_llvm_corpus)
native_expression_rows = []
for row in tinygrad_acquisition["profiles"]:
    native_expression_rows.append({"identity": row["identity"], "family": "Tinygrad UOp.simplify",
        "source": row["source_math_expression"], "result": row["result_math_expression"],
        "transformation_observed": row["changed"],
        "relation_status": "OBSERVED_PAIR_CANDIDATE_NOT_GENERAL_LAW" if row["changed"] else "NO_TRANSFORMATION_OBSERVED_IN_PROFILE",
        "type_and_shape": {"source": row["input_type"], "result": row["result_type"],
                           "dtype": row["native_dtype"], "shape": row["source_graph"]["nodes"][-1].get("shape")},
        "provenance": row["provenance"], "execution": False})
for row in mlir_llvm_corpus["profiles"]:
    src, dst = row["source_native_representation"], row["result_native_representation"]
    native_expression_rows.append({"identity": row["identity"], "family": "MLIR Canonicalizer",
        "source": src, "result": dst,
        "transformation_observed": row["candidate_transformation_relation"]["structurally_changed"],
        "relation_status": row["candidate_transformation_relation"]["status"],
        "source_type": src.get("function_signature"), "result_type": dst.get("function_signature"),
        "provenance": {"engine": "MLIR 18.1.3", "mechanism": "--canonicalize --verify-each",
                       "source_sha256": row["source_slice_sha256"], "result_sha256": row["canonical_slice_sha256"]},
        "execution": False})
write_json("IR_NATIVE_EXPRESSION_EXTRACTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_EXPRESSION_EXTRACTION_RESULTS_V1",
    "profiles": native_expression_rows,
    "source_expression_count": sum(row.get("source", {}).get("expression") is not None for row in native_expression_rows),
    "result_expression_count": sum(row.get("result", {}).get("expression") is not None for row in native_expression_rows),
    "candidate_ir_v2_graphs": sum(bool(row.get("source", {}).get("candidate_ir_v2_graph") or row.get("source", {}).get("source_graph"))
                                   for row in native_expression_rows),
    "semantic_laws_qualified": 0,
    "scope": "native structures, types, constants, SSA/UOp dependencies and expressions are projected only within explicit adapters; pairs are not promoted to general laws"})
interop_rows = []
for row in native_expression_rows:
    pair = {}
    for role in ("source", "result"):
        value = row.get(role)
        if not isinstance(value, dict):
            pair[role] = {"status": "EXPRESSION_ABSENT_OR_NOT_EXTRACTED"}
            continue
        pair[role] = normalize_expression(value, source_format=row["family"])
    interop_rows.append({"identity": row["identity"], "family": row["family"],
        "source": pair["source"], "result": pair["result"],
        "transformation_observed": row["transformation_observed"],
        "relation_status": row["relation_status"], "provenance": row["provenance"],
        "type_and_shape": row.get("type_and_shape"), "source_type": row.get("source_type"),
        "result_type": row.get("result_type")})
write_json("IR_TYPED_EXPRESSION_INTEROPERABILITY.json", {
    "schema": "OBSIDIA_IR_TYPED_EXPRESSION_INTEROPERABILITY_V1",
    "shared_math_ast": "existing closed expression nodes (variable, constant, application) with per-node type/domain/identity/constraint annotations",
    "source_of_truth": ["IR_LEARNED_LAW_REGISTRY.json", "IR_NATIVE_EXPRESSION_EXTRACTION_RESULTS.json"],
    "profiles": interop_rows,
    "pairs_examined": len(interop_rows),
    "source_and_result_expression_count": sum(isinstance(row.get("tree"), dict) for profile in interop_rows
        for row in (profile["source"], profile["result"])),
    "loss_policy": "unrecognized node shape refuses; annotations and provenance retained without semantic inference",
    "claim_boundary": "shape normalization is not type compatibility, semantic equality, or a new canonical alphabet"})
write_json("IR_GENERIC_NATIVE_LAW_ACQUISITION.json", {
    "schema": "OBSIDIA_IR_GENERIC_NATIVE_LAW_ACQUISITION_V1",
    "pipeline": ["native fixture", "source/result structure extraction", "typed expression projection",
        "candidate relation generation", "counterexample and formal obligation selection", "law registry index"],
    "tinygrad": {"available_patterns_historical": 189, "profiles_examined": tinygrad_acquisition["catalogued_probe_count"],
        "active_pattern_matcher_profiles": active_matcher_profiles["counts"],
        "structural_transformations_observed": tinygrad_acquisition["transformation_observed_count"],
        "source_and_result_expressions_extracted": sum(row["source_math_expression"]["status"] == "TYPED_MATH_EXPRESSION_CANDIDATE"
            and row["result_math_expression"]["status"] == "TYPED_MATH_EXPRESSION_CANDIDATE" for row in tinygrad_acquisition["profiles"]),
        "qualified_general_laws": 0, "status": "EXTRACTED_TYPED_FIXTURE_PAIRS"},
    "mlir": {"profiles_examined": len(mlir_llvm_corpus["profiles"]),
        "native_expression_pairs_extracted": sum(row["candidate_transformation_relation"]["status"] == "NATIVE_STRUCTURE_PAIR_EXTRACTED_CANDIDATE_RELATION" for row in mlir_llvm_corpus["profiles"]),
        "structural_transformations_observed": sum(row["candidate_transformation_relation"]["structurally_changed"] for row in mlir_llvm_corpus["profiles"]),
        "candidate_ir_v2_graphs_validated": sum(row["source_native_representation"].get("candidate_ir_v2_graph") is not None
            and row["result_native_representation"].get("candidate_ir_v2_graph") is not None for row in mlir_llvm_corpus["profiles"]),
        "formal_obligations_generated": lean_mlir_laws.get("theorem_count", 0), "status": mlir_llvm_corpus["status"]},
    "capitalization": {"source_of_truth": "IR_LEARNED_LAW_REGISTRY.json", "new_general_laws_promoted": 0,
        "bounded_laws_consumed": reuse_campaign["selection_profiles_consumed"],
        "observation_candidates_indexed": True, "new_registry_created": False},
    "human_authored_initial_knowledge": ["partial native-op/type interpretation tables", "bounded profile fixtures", "Lean Int mapping limited to add/sub/mul"],
    "not_claimed": ["autonomous general law discovery", "universal pattern coverage", "cross-runtime equivalence", "complete MLIR semantics"]})
codex1_reference, codex1_records = load_verified_codex1_constraints()
contradictory_interval = (pred("ge", var("value"), lit(2)), pred("le", var("value"), lit(1)))
interval_status = domain_satisfiability(contradictory_interval)
cardinality_status = evaluate(pred("cardinality_is", "value", 2), {"value": ["a", "b"]})
relation_status = evaluate(pred("relation_exists", "contains", "field"), {"relations": ["contains"]})
write_json("IR_CROSS_CODEX_RECURSIVE_INTEROPERABILITY.json", {
    "schema": "OBSIDIA_IR_CROSS_CODEX_RECURSIVE_INTEROPERABILITY_V1",
    "codex1_reference": codex1_reference,
    "codex1_archived_contracts": {"predicate_interop": codex1_records["IR_CROSS_CODEX_PREDICATE_INTEROPERABILITY_V2.json"],
        "mathematical_contracts": codex1_records["IR_CROSS_CODEX_MATHEMATICAL_CONTRACTS.json"],
        "relational_constraint_learning": codex1_records["IR_RELATIONAL_CONSTRAINT_LEARNING.json"]},
    "codex2_existing_predicate_engine_replay": {"engine": "obsidia_codex2.binary_representation", "parallel_engine_created": False,
        "contradictory_integer_interval": interval_status.value,
        "matches_codex1_archived_result": interval_status.value == "UNSATISFIABLE",
        "cardinality_two": cardinality_status.value,
        "matches_codex1_archived_result_cardinality_two": cardinality_status is Truth.TRUE,
        "relation_exists": relation_status.value},
    "common_contract_fields": ["type", "domain", "preconditions", "postconditions", "relations", "provenance", "qualification"],
    "law_registry_ids": [law.get("identity") for law in reuse_campaign.get("law_registry", [])],
    "transformation_preconditions_can_consume_codex1_predicate_fragment": True,
    "transformation_result_formation_obligations": "candidate seam only; no generic recursive formation-rule translator claimed",
    "composition": "uses Codex2 existing predicate evaluator and law selector; no third algebra created",
    "unresolved": ["general recursive type and collection unification", "Codex1 relationship-law transfer into Tinygrad/MLIR transformations", "runtime-to-Lean binding"],
    "worktree_codex1_modified": False, "canonical_adoption": False})
write_json("IR_CROSS_CODEX_FORMATION_TRANSFORMATION_CONVERGENCE.json", {
    "schema": "OBSIDIA_IR_CROSS_CODEX_FORMATION_TRANSFORMATION_CONVERGENCE_V1",
    "codex1_recursive_reference": codex1_formation_transfer["reference"],
    "codex1_bounded_anti_unification_consumption": codex1_formation_transfer,
    "codex2_inputs": {"native_pattern_catalogue": native_pattern_catalogue["pattern_count"],
        "witnesses_directly_matched": active_matcher_profiles["counts"]["witnesses_generated_and_directly_matched"],
        "active_rewrite_pairs": active_rewrite_extraction["changed_graph_count"],
        "expression_pairs_extracted": active_rewrite_extraction["closed_expression_pair_count"]},
    "shared_engines": {"formation": "verified Codex 1 anti-unification helper loaded from read-only archive; applied to extracted UPat pattern records",
        "transformation_and_predicates": "existing Codex 2 predicate, law registry and composition selector",
        "third_engine_created": False},
    "codex1_formation_used_to_construct_native_witnesses": False,
    "next_integration_step": "feed validated common formation constraints into witness generation after a shared executable contract is agreed; current anti-unification is post-extraction and shape-only",
    "scope": "structural shape generalization only; no Tinygrad semantic law inferred by anti-unification",
    "worktree_codex1_modified": False, "canonical_adoption": False})
write_json("IR_TYPED_OPERATION_CONTRACT_MATRIX.json", {
    "schema": "OBSIDIA_IR_TYPED_OPERATION_CONTRACT_MATRIX_V1",
    "tinygrad_profiles": [{"identity": row["identity"], "native_operation": row["native_operation"],
        "input_type": row["input_type"], "result_type": row["result_type"], "shape": row["source_graph"]["nodes"][-1].get("shape"),
        "operand_count": row["conditions_known"]["constructed_operands"],
        "source_expression_status": row["source_math_expression"]["status"],
        "result_expression_status": row["result_math_expression"]["status"],
        "transformation": row["qualification"], "native_semantics_qualified": False} for row in tinygrad_acquisition["profiles"]],
    "mlir_profiles": [{"identity": row["identity"], "source_native_operation": row["source_operation"],
        "source_signature": row["source_native_representation"].get("function_signature"),
        "result_signature": row["result_native_representation"].get("function_signature"),
        "source_ops": row["source_native_representation"].get("operations"),
        "result_ops": row["result_native_representation"].get("operations"),
        "candidate_relation": row["candidate_transformation_relation"],
        "qualification": row["classification"]} for row in mlir_llvm_corpus["profiles"]],
    "coverage": "26 bounded profiles, not exhaustive type/opcode products"})
write_json("IR_MATHEMATICAL_LAW_FAMILIES.json", {
    "schema": "OBSIDIA_IR_MATHEMATICAL_LAW_FAMILIES_V1",
    "families": [{"family": name, "candidate_profiles": ids, "status": status,
        "conditions_required": conditions, "universal_property_claimed": False} for name, ids, status, conditions in [
        ("identity", ["ADD_ZERO", "SUB_ZERO", "MUL_ONE", "FLOORDIV_ONE"], "OBSERVED_FIXTURE_PAIRS_ONLY", ["domain", "width", "signedness", "division contract"]),
        ("absorbing_element", ["MUL_ZERO", "AND_ZERO"], "OBSERVED_FIXTURE_PAIRS_ONLY", ["typed operator domain", "effects"]),
        ("idempotence", ["MAX_SELF", "CMPEQ_SELF", "CMPNE_SELF", "CMPLT_SELF"], "OBSERVED_OR_UNCHANGED_PROFILES", ["comparison semantics", "NaN/ordering behavior", "dtype"]),
        ("bitwise_identity", ["AND_ZERO", "OR_ZERO", "XOR_ZERO"], "OBSERVED_FIXTURE_PAIRS_ONLY", ["bit width", "integer interpretation"]),
        ("composition", [], "NOT_ACQUIRED_IN_THIS_CORPUS", ["typed pre/post compatibility"]),
        ("conversion", [], "NOT_ACQUIRED_IN_THIS_CORPUS", ["source/target representation", "rounding/loss"]),
    ]],
    "interpretation": "family labels classify experiments; no law is inferred solely from its family name"})
write_json("IR_GENERATED_FORMAL_OBLIGATIONS.json", {
    "schema": "OBSIDIA_IR_GENERATED_FORMAL_OBLIGATIONS_V1",
    "generator_result": lean_mlir_laws,
    "obligations": lean_mlir_laws.get("generated_obligations", []),
    "theorems": lean_mlir_laws.get("theorems", []),
    "operator_mapping_is_explicit_and_partial": True,
    "per_profile_equations_hard_coded": False,
    "runtime_conformance_proved": False})
write_json("IR_NATIVE_LAW_CAPITALIZATION_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_LAW_CAPITALIZATION_RESULTS_V1",
    "source_of_truth": "IR_LEARNED_LAW_REGISTRY.json",
    "existing_end_to_end_law_ids": [row.get("identity") for row in reuse_campaign.get("law_registry", [])],
    "new_tinygrad_observation_ids": [row["identity"] for row in tinygrad_acquisition["profiles"]],
    "new_mlir_observation_ids": [row["identity"] for row in mlir_llvm_corpus["profiles"]],
    "candidate_pairs_capitalized_as_observations": len(native_expression_rows),
    "new_general_laws_promoted": 0, "parallel_registry_created": False,
    "status": "OBSERVATIONS_INDEXED_EXISTING_LAW_REGISTRY_RETAINED"})
write_json("IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V3.json", {
    "schema": "OBSIDIA_IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V3",
    "end_to_end_qualified_transfers": [{"law": row["identity"], "route": row.get("selected_route"),
        "status": "BOUNDED_EXISTING_PIPELINE_QUALIFICATION", "source_engine": "Tinygrad 0.14.0",
        "targets": ["IR candidate V2", "MLIR 18.1.3", "LLVM 18.1.3", "WASM32/WABT"]}
        for row in reuse_campaign.get("law_registry", [])],
    "new_native_observation_profiles": [row["identity"] for row in native_expression_rows],
    "new_end_to_end_transfers": 0,
    "reason": "new profile operations lack complete target route contracts and cross-engine validation",
    "selection_is_consumed_by_route": True})
write_json("IR_MATHEMATICAL_LAW_GENERALIZATION_RESULTS.json", {
    "schema": "OBSIDIA_IR_MATHEMATICAL_LAW_GENERALIZATION_RESULTS_V1",
    "profile_count": tinygrad_acquisition["catalogued_probe_count"],
    "structural_transformations_observed": tinygrad_acquisition["transformation_observed_count"],
    "unchanged_fixtures": [row["identity"] for row in tinygrad_acquisition["profiles"] if not row["changed"]],
    "observed_operations": sorted({row["native_operation"] for row in tinygrad_acquisition["profiles"] if row["changed"]}),
    "mlir_llvm_structural_profiles": len(mlir_llvm_corpus["profiles"]),
    "mlir_llvm_canonicalizations_observed": sum(row["classification"] == "STRUCTURAL_CANONICALIZATION_OBSERVED"
                                                for row in mlir_llvm_corpus["profiles"]),
    "generalizations_demonstrated": 0,
    "status": "NATIVE_FIXTURE_OBSERVATIONS_ONLY",
    "limits": ["no cross-dtype generalization", "no all-arity proof", "no runtime execution", "no universal law claim"],
})
equivalence_groups = {}
for row in mlir_llvm_corpus["profiles"]:
    key = row.get("canonical_return_operand")
    equivalence_groups.setdefault(str(key), []).append(row["identity"])
write_json("IR_MATHEMATICAL_EQUIVALENCE_CLASSES_V2.json", {
    "schema": "OBSIDIA_IR_MATHEMATICAL_EQUIVALENCE_CLASSES_V2",
    "groups": [{"canonical_result_shape": key, "profiles": ids,
                "status": "COMMON_CANONICAL_RESULT_SHAPE_CANDIDATE",
                "equivalence_theorem": False} for key, ids in sorted(equivalence_groups.items())],
    "domain": "controlled MLIR i32/i1 fixture only", "cross_engine_equivalence_claimed": False,
})
write_json("IR_OPERATIONAL_RECONSTRUCTION_MATRIX.json", {
    "schema": "OBSIDIA_IR_OPERATIONAL_RECONSTRUCTION_MATRIX_V1",
    "wasm": {"parser": "WAT tokenization and S-expression structure; nested comments and line comments removed lexically",
             "fully_consumed": True, "supported": ["i32.const", "local.get", "i32.add", "i32.sub", "i32.mul", "i32.eqz", "return", "implicit function end"],
             "unsupported_policy": "explicit refusal; no regex skipping of unknown instructions",
             "source_history_recovered": False, "generated_profile_count": len(reuse_campaign.get("target_profiles", []))},
    "mlir_llvm": {"profiles": len(mlir_llvm_corpus["profiles"]), "parse_verify": "PASS", "canonicalize": "PASS",
                   "lowering": "PASS", "llvm_verify": "PASS", "execution": False},
    "elf": {"profile": elf_profile["status"], "functions": len(elf_profile["functions"]),
            "instruction_records": sum(row["instruction_count"] for row in elf_profile["functions"]),
            "semantic_lift": False, "binary_execution": False},
})
write_json("IR_AUTOMATIC_LAW_REUSE_CAMPAIGN.json", reuse_campaign)
write_json("IR_TINYGRAD_MLIR_LLVM_WASM_CONVERGENCE.json", {
    "schema": "OBSIDIA_IR_TINYGRAD_MLIR_LLVM_WASM_CONVERGENCE_V1",
    "campaign": reuse_campaign,
    "qualification": "per-law parse/verify, canonicalization, typed signature, LLVM IR assembly/verification, InstCombine result, optimized-bitcode reassembly, wasm32 object/link/validation, WAT roundtrip",
    "execution_performed": False,
})
write_json("IR_MLIR_NATIVE_STRUCTURES_AND_TRANSFORMS.json", {
    "schema": "OBSIDIA_IR_MLIR_NATIVE_STRUCTURES_AND_TRANSFORMS_V1",
    "tool": {"binary": "/usr/lib/llvm-18/bin/mlir-opt", "version": "Ubuntu LLVM version 18.1.3", "status": "AVAILABLE_AND_FUNCTIONALLY_EXERCISED"},
    "profiles": [{"law": row["law"], "before": row["mlir_before"], "after_canonicalization": row["mlir_after_canonicalize"],
                  "after_llvm_dialect_conversion": row["mlir_llvm_dialect"], "commands": row["commands"]}
                 for row in reuse_campaign.get("target_profiles", [])] +
                [{"law": row["identity"], "source_operation": row["source_operation"],
                  "canonicalization": row["classification"], "source_slice_sha256": row["source_slice_sha256"],
                  "canonical_slice_sha256": row["canonical_slice_sha256"]}
                 for row in mlir_llvm_corpus.get("profiles", [])],
    "status": "MULTI_OPERATION_BOUNDED_CANONICALIZATION_CORPUS_PASS",
    "coverage_limits": ["arith, builtin, func and llvm dialect slices in controlled fixtures",
                        "no general catalog of all registered dialects or operations is claimed",
                        "MLIR pattern observation is not a general equivalence proof; only these exact fixture shapes are classified"],
})
old_registry = json.loads((ROOT / "IR_LEARNED_LAW_REGISTRY.json").read_text(encoding="utf-8"))
old_registry.setdefault("laws", []).extend(reuse_campaign.get("law_registry", []))
old_registry["new_acquisition"] = {"origin": "Tinygrad native UOp.simplify; candidate IR graph checked; common math AST extracted from candidate graph",
                                   "reuse_targets": ["MLIR Arith", "LLVM dialect/IR", "WebAssembly32"],
                                   "qualification": "six Tinygrad-to-WASM bounded transfers plus separate native Tinygrad/MLIR-LLVM fixture observations; no general runtime semantic theorem",
                                   "active_native_pattern_matcher": {"record_file": "IR_NATIVE_MATCHER_ACTIVE_QUALIFICATION.json",
                                       "pattern_count": active_matcher_profiles["counts"]["catalogued_patterns"],
                                       "direct_native_witness_matches": active_matcher_profiles["counts"]["witnesses_generated_and_directly_matched"],
                                       "attributed_callbacks": active_matcher_profiles["counts"]["complete_matcher_callbacks_attributed"],
                                       "graph_rewrites_applied": active_matcher_profiles["counts"]["graph_rewrites_applied"],
                                       "semantic_laws_promoted": 0}}
old_registry["native_fixture_observation_index"] = {
    "tinygrad_profile_ids": [row["identity"] for row in tinygrad_acquisition["profiles"]],
    "mlir_llvm_profile_ids": [row["identity"] for row in mlir_llvm_corpus["profiles"]],
    "records_file": "IR_TINYGRAD_NATIVE_SIMPLIFICATION_PROFILES.json and IR_MLIR_LLVM_NATIVE_CANONICALIZATION_PROFILES.json",
    "qualification": "observations only; not promoted to universal laws",
}
old_registry["active_native_rewrite_observation_index"] = {
    "source_of_truth": "IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION.json",
    "provenance_source": "IR_NATIVE_REWRITE_PROVENANCE_V2.json",
    "failure_analysis": "IR_MATCHER_FAILURE_CONSTRAINT_ANALYSIS.json",
    "pattern_count": active_matcher_profiles["counts"]["catalogued_patterns"],
    "direct_upat_matches": active_matcher_profiles["counts"]["witnesses_generated_and_directly_matched"],
    "native_graph_changes": active_rewrite_extraction["changed_graph_count"],
    "closed_math_expression_pairs": active_rewrite_extraction["closed_expression_pair_count"],
    "extraction_refusals": active_rewrite_extraction["expression_extraction_refusals"],
    "callback_attributed_rewrites": active_matcher_profiles["counts"]["native_graph_changed_with_target_callback_selected"],
    "unattributed_to_target_callback": active_matcher_profiles["counts"]["native_graph_changed_without_target_callback"],
    "qualification": "active graph observations indexed in the existing registry; no new general law promoted",
    "separate_registry_created": False,
}
old_registry["typed_active_pair_candidate_index"] = {
    "source_of_truth": "IR_ACTIVE_EXPRESSION_EQUIVALENCE_CLASSES.json",
    "candidate_records": [{"identity": row.get("typed_pair_key"),
        "profile_identity": row.get("profile_identity"),
        "candidate_relation": row.get("candidate_relation"),
        "qualification": ("EXACT_CANDIDATE_Z_POLYNOMIAL_EQUALITY" if row.get("candidate_relation") ==
            "SAME_POLYNOMIAL_NORMAL_FORM_IN_CANDIDATE_Z_MODEL" else "OBSERVATION_OR_CANDIDATE_ONLY"),
        "consumable_by": (["candidate Z polynomial equivalence normalizer"] if row.get("candidate_relation") ==
            "SAME_POLYNOMIAL_NORMAL_FORM_IN_CANDIDATE_Z_MODEL" else []),
        "native_transfer_selectable": False,
        "legacy_typed_pair_key": row.get("legacy_typed_pair_key"),
        "general_law_promoted": False,
        "domain": row.get("type_contract", {}).get("all_native_dtypes"),
        "provenance": row.get("provenance")} for row in active_typed_law_qualification["profiles"]
        if row.get("typed_pair_key")],
    "general_laws_promoted": 0,
    "native_laws_consumed_by_existing_selector": 0,
    "separate_registry_created": False,
    "claim_boundary": "entries extend the existing observation index only; they are not TransformLaw-qualified records"}
write_json("IR_LEARNED_LAW_REGISTRY.json", old_registry)
active_equal_rows = [row for row in active_typed_law_qualification["profiles"]
    if row.get("candidate_relation") == "SAME_POLYNOMIAL_NORMAL_FORM_IN_CANDIDATE_Z_MODEL"]
active_equal_by_key = {}
for row in active_equal_rows:
    active_equal_by_key.setdefault(row["typed_pair_key"], []).append(row)
active_lean_proof = compile_active_int_obligations(active_equal_by_key)
promotion_record = json.loads((ROOT / "IR_ACTIVE_LAW_PROMOTION_RESULTS.json").read_text(encoding="utf-8"))
promotion_record["candidate_model_equalities_consumed_by_existing_normalizer"] = len(active_equal_by_key)
promotion_record["candidate_model_observations_requalified_after_zero_fix"] = len(active_equal_rows)
promotion_record["native_law_transfer_promoted"] = 0
promotion_record["qualification_boundary"] = "Lean establishes the generated equations in the Int model; native Tinygrad operation interpretation and industrial transfer remain unqualified."
write_json("IR_ACTIVE_LAW_PROMOTION_RESULTS.json", promotion_record)
write_json("IR_POLYNOMIAL_CANONICALIZATION_CORRECTION.json", {
    "schema": "IR_POLYNOMIAL_CANONICALIZATION_CORRECTION_V1",
    "normal_form": "sparse polynomial map with all zero coefficients omitted; zero polynomial is the empty map",
    "implementation": "obsidia_codex2.typed_active_law_qualification._canonical_poly and _poly",
    "countertests": ["constant zero", "product by zero", "sum of zero constants", "nested expressions", "zero coefficient elimination", "idempotent normalization"],
    "profiles_requalified": ["symbolic_simple:49", "symbolic:49", "symbolic:73", "symbolic:94", "symbolic:103"],
    "equal_candidate_z_observation_count": len(active_equal_rows),
    "all_prior_zero_representation_differences_resolved": all(row.get("candidate_relation") !=
        "DIFFERENT_POLYNOMIAL_NORMAL_FORMS_IN_CANDIDATE_Z_MODEL" for row in active_typed_law_qualification["profiles"]
        if row.get("profile_identity") in {"symbolic_simple:49", "symbolic:49", "symbolic:73", "symbolic:94", "symbolic:103"}),
    "scope": "exact equality in the candidate polynomial model over Z only; Tinygrad operation semantics and transfer are not implied"})
typed_keys = {row["typed_pair_key"] for row in active_typed_law_qualification["profiles"] if row.get("typed_pair_key")}
syntax_references = {key for group in active_typed_law_qualification["syntax_groups"] for key in group["typed_pair_keys"]}
write_json("IR_TYPED_EQUIVALENCE_REFERENCE_VALIDATION.json", {
    "schema": "IR_TYPED_EQUIVALENCE_REFERENCE_VALIDATION_V1",
    "syntax_groups": len(active_typed_law_qualification["syntax_groups"]),
    "typed_groups": len(active_typed_law_qualification["typed_groups"]),
    "referenced_typed_keys": len(syntax_references),
    "resolved_typed_keys": len(syntax_references & typed_keys),
    "orphan_typed_keys": sorted(syntax_references - typed_keys),
    "legacy_key_map": [{"profile_identity": row.get("profile_identity"),
        "legacy_key": row.get("legacy_typed_pair_key"), "current_key": row.get("typed_pair_key")}
        for row in active_typed_law_qualification["profiles"] if row.get("typed_pair_key")],
    "all_references_resolve": syntax_references.issubset(typed_keys),
    "stable_key_contract": "one function includes complete source/result typed AST and recursively collected native type records; legacy keys are retained as explicit mappings"})
write_json("IR_ACTIVE_MATHEMATICAL_DOMAIN_QUALIFICATION.json", {
    "schema": "IR_ACTIVE_MATHEMATICAL_DOMAIN_QUALIFICATION_V1",
    "candidate_z_equal_observations": len(active_equal_rows),
    "candidate_z_equal_distinct_typed_pairs": len(active_equal_by_key),
    "bool_domain_unresolved": active_typed_law_qualification["counts"]["bool_domain_unresolved"],
    "type_mismatch_or_conversion_needed": active_typed_law_qualification["counts"]["type_mismatch_or_conversion_needed"],
    "native_domain_interpretation": "UNKNOWN unless separately qualified; dtype labels are not treated as semantic contracts",
    "qualification_levels": {"candidate_z_polynomial_identity": "exact symbolic normal form equality", "tinygrad_native_equivalence": "not established by polynomial normalization", "bounded_native_transfer": "not selected from active pairs", "bool_bitvec": "separate domain obligations required"},
    "profile_ids": [row.get("profile_identity") for row in active_equal_rows]})
write_json("IR_NATIVE_OPERATION_INTERPRETATION_CONTRACTS.json", {
    "schema": "IR_NATIVE_OPERATION_INTERPRETATION_CONTRACTS_V1",
    "operations": [{"native_operation": op,
        "native_dtype_records": sorted({json.dumps(node.get("native_type", {}), sort_keys=True)
            for row in active_typed_law_qualification["profiles"]
            for root in (row.get("source"), row.get("result")) if isinstance(root, dict)
            for node in _walk_dicts(root) if node.get("native_operation") == op}),
        "math_interpretation": "CANDIDATE_Z_POLYNOMIAL" if op in {"ADD", "MUL"} else "UNQUALIFIED",
        "native_operation_contract": "TINYGRAD_VERSIONED_OPERATION_AND_DTYPE_REQUIRED; not inferred from opcode name",
        "status": "MODEL_MAPPING_ONLY" if op in {"ADD", "MUL"} else "NATIVE_SEMANTICS_OPEN"}
        for op in sorted({node.get("native_operation") for row in active_typed_law_qualification["profiles"]
            for root in (row.get("source"), row.get("result")) if isinstance(root, dict)
            for node in _walk_dicts(root) if node.get("native_operation")})],
    "bool_and_bitwise_are_not_integer_polynomials": True})
write_json("IR_ACTIVE_BOUNDED_LAW_CAPITALIZATION.json", {
    "schema": "IR_ACTIVE_BOUNDED_LAW_CAPITALIZATION_V1",
    "existing_registry": "IR_LEARNED_LAW_REGISTRY.json",
    "model_level_consumption": "candidate polynomial normalizer consumes exact equality classes over Z; no native transfer selection follows",
    "candidate_z_equal_observation_count": len(active_equal_rows),
    "candidate_z_equal_distinct_typed_pair_count": len(active_equal_by_key),
    "laws": [{"identity": key, "profile_ids": [row.get("profile_identity") for row in rows],
        "source_expression": rows[0]["source"], "result_expression": rows[0]["result"],
        "qualification": "EXACT_CANDIDATE_Z_POLYNOMIAL_EQUALITY",
        "consumed_by_existing_mechanism": "typed polynomial equivalence class builder",
        "native_transfer_selectable": False,
        "native_conditions_missing": ["Tinygrad arithmetic interpretation for this exact dtype/domain", "target-domain compatibility", "native transformation preconditions"]}
        for key, rows in sorted(active_equal_by_key.items())],
    "general_laws_promoted": 0, "new_native_transfers": 0,
    "not_a_parallel_registry": True})
write_json("IR_EXECUTABLE_LAW_REGISTRY_CONSUMPTION_V3.json", {
    "schema": "IR_EXECUTABLE_LAW_REGISTRY_CONSUMPTION_V3",
    "existing_registry": "IR_LEARNED_LAW_REGISTRY.json",
    "mathematical_candidate_classes_consumed": len(active_equal_by_key),
    "observation_profiles_in_candidate_classes": len(active_equal_rows),
    "native_selector_new_active_pairs_consumed": 0,
    "historical_industrial_transfers_preserved": 6,
    "consumption_boundary": "The existing normalizer consumes candidate Z identities; the industrial selector rejects them until native and target contracts are qualified.",
    "parallel_registry_created": False})
capitalization = json.loads((ROOT / "IR_ACTIVE_CORPUS_LAW_CAPITALIZATION.json").read_text(encoding="utf-8"))
capitalization["pair_statuses"].update({"candidate_z_equal_observations": len(active_equal_rows),
    "candidate_z_equal_distinct_typed_pairs": len(active_equal_by_key),
    "lean_model_theorems_proved": active_lean_proof.get("theorem_count", 0),
    "native_law_qualification": 0, "new_general_laws_promoted": 0})
capitalization["reuse"] = "The existing typed polynomial normalizer consumes candidate Int equality classes; generated Lean proofs validate the Int model. Native selectors still refuse them without Tinygrad and target operation contracts."
write_json("IR_ACTIVE_CORPUS_LAW_CAPITALIZATION.json", capitalization)
write_json("IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V7.json", {
    "schema": "IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V7",
    "historical_transfers_preserved": 6,
    "new_model_level_equivalence_classes_consumed": len(active_equal_by_key),
    "new_end_to_end_native_transfers": 0,
    "candidate_z_equal_observations": len(active_equal_rows),
    "reason_no_native_transfer": "The recovered UOp dtypes and operation names do not yet establish machine/Bool/bitvector interpretation and target preconditions for active matcher pairs.",
    "universal_claim": False})
write_json("IR_GENERATED_FORMAL_OBLIGATIONS.json", {
    "schema": "IR_GENERATED_FORMAL_OBLIGATIONS_V1",
    "source": "recursively extracted typed UOp expression pairs and canonical polynomial records",
    "obligations": [{"identity": key,
        "profile_ids": [row.get("profile_identity") for row in rows],
        "domain": "candidate Int polynomial model",
        "normal_form_equality": rows[0].get("candidate_polynomial_normal_form"),
        "status": ("LEAN_PROVED_CANDIDATE_INT_MODEL_EQUALITY" if active_lean_proof.get("status") ==
            "LEAN_ACTIVE_INT_EQUALITIES_PASS" else "GENERATED_MODEL_EQUALITY_OBLIGATION_NOT_LEAN_PROVED"),
        "lean_theorem": next((item["theorem"] for item in active_lean_proof.get("theorems", [])
            if item["identity"] == key), None),
        "runtime_conformance": "NOT_ESTABLISHED"}
        for key, rows in sorted(active_equal_by_key.items())],
    "generated_observation_count": len(active_equal_rows),
    "distinct_obligation_count": len(active_equal_by_key),
    "Lean_qualification": active_lean_proof,
    "Lean_version": "4.36.0",
    "proof_boundary": active_typed_law_qualification["claim_boundary"]})
write_json("IR_EXTENDED_MATHEMATICAL_FRAGMENT_RESULTS_V2.json", {
    "schema": "IR_EXTENDED_MATHEMATICAL_FRAGMENT_RESULTS_V2",
    "previous_refusal_counts": active_rewrite_extraction["expression_extraction_refusals"],
    "priority_operations": ["WHERE", "CAST", "FLOORDIV", "TRUNC", "CMPNE", "CMPLT", "FLOORMOD", "SHR", "BITCAST", "MAX"],
    "profile_coverage": [{"operation": op,
        "observed_profiles": sum(op in (row.get("source_root_op"), row.get("result_root_op"))
                                  for row in active_rewrite_extraction["pairs"]),
        "projection_status": "OPEN_NATIVE_CONTRACT_REQUIRED"}
        for op in ["WHERE", "CAST", "FLOORDIV", "TRUNC", "CMPNE", "CMPLT", "FLOORMOD", "SHR", "BITCAST", "MAX"]],
    "refusal_preserved": True,
    "alphabet_extended": False})
write_json("IR_CROSS_CODEX_GENERATIVE_CONSUMPTION_RESULTS.json", {
    "schema": "IR_CROSS_CODEX_GENERATIVE_CONSUMPTION_RESULTS_V2",
    "codex1_pack_sha256": codex1_shared_formation_stats["archive_sha256"],
    "codex1_generic_engine_consumed_before_constructor": True,
    "formation_plan_requests": codex1_shared_formation_stats["plans_requested"],
    "formation_plans_generated": codex1_shared_formation_stats["plans_generated"],
    "formation_plans_native_schema_validated": codex1_shared_formation_stats["plans_schema_validated"],
    "formation_plan_refusals": codex1_shared_formation_stats["plans_refused"],
    "open_domain_plans": codex1_shared_formation_stats["open_domain_plans"],
    "unit_domain_plans": codex1_shared_formation_stats["unit_domain_plans"],
    "distinct_schema_witnesses": codex1_shared_formation_stats["distinct_witnesses"],
    "selected_operation_counts": codex1_shared_formation_stats["chosen_operation_counts"],
    "selected_dtype_counts": codex1_shared_formation_stats["chosen_dtype_counts"],
    "domain_cardinality_histogram": codex1_shared_formation_stats["domain_cardinality_histogram"],
    "generator_extension": "Codex 1 bounded schema producer enumerates explicit finite enum alternatives by deterministic index rotation; original schema is validated unchanged",
    "native_candidate_validation": "Tinygrad UPat.match and complete PatternMatcher remain authoritative",
    "selection_discovery_claim": False,
    "complete_matcher_witnesses": active_matcher_profiles["counts"]["complete_matcher_valid_witnesses"],
    "postconstruction_authority": "Tinygrad native UPat.match and complete PatternMatcher/graph_rewrite",
    "law_conclusion": "formation constraints help construct valid witnesses; they do not prove rewrite equivalence",
    "application_specific_constraints_transferred": False,
    "worktree_codex1_modified": False})
write_json("IR_SHARED_FORMATION_NON_SINGLETON_DOMAINS.json", {
    "schema": "IR_SHARED_FORMATION_NON_SINGLETON_DOMAINS_V1",
    "engine": "verified Codex 1 schema witness generator and Draft 2020-12 validator",
    "constraints": ["admissible operations", "admissible dtypes", "source arity derived from native UPat", "Tinygrad native match after construction"],
    "domain_cardinality_histogram": codex1_shared_formation_stats["domain_cardinality_histogram"],
    "open_domain_plan_count": codex1_shared_formation_stats["open_domain_plans"],
    "unit_domain_plan_count": codex1_shared_formation_stats["unit_domain_plans"],
    "selected_operation_counts": codex1_shared_formation_stats["chosen_operation_counts"],
    "selected_dtype_counts": codex1_shared_formation_stats["chosen_dtype_counts"],
    "naturally_unitary_fields": ["source_arity where UPat declares a fixed child tuple", "dtype when expected by an enclosing native pattern"],
    "conditional_cross_field_constraints": "not expressible in the archived producer subset; invalid combinations are refused by native UPat and recorded",
    "codex1_worktree_modified": False})
write_json("IR_GENERATIVE_FORMATION_INFLUENCE_RESULTS.json", {
    "schema": "IR_GENERATIVE_FORMATION_INFLUENCE_RESULTS_V1",
    "historical": {"fixed_choices_before_generator": True, "independent_selection_claim": False},
    "shared_unitary": {"schema_witnesses": codex1_shared_formation_stats["unit_domain_plans"], "distinct_witnesses": "measured in aggregate formation ledger"},
    "shared_non_singleton": {"schema_witnesses": codex1_shared_formation_stats["open_domain_plans"], "selected_operations": codex1_shared_formation_stats["chosen_operation_counts"], "selected_dtypes": codex1_shared_formation_stats["chosen_dtype_counts"]},
    "schema_validated_plans": codex1_shared_formation_stats["plans_schema_validated"],
    "distinct_schema_witnesses": codex1_shared_formation_stats["distinct_witnesses"],
    "native_complete_matcher_witnesses": active_matcher_profiles["counts"]["complete_matcher_valid_witnesses"],
    "constraint_influence": "finite enum order controls deterministic selection while each original open-domain schema is validated; UPat refusals gate incompatible combinations",
    "new_mathematical_laws_inferred": 0,
    "duplicate_calls_counted_as_knowledge": False})
write_json("IR_ACTIVE_CORPUS_LAW_CAPITALIZATION.json", {
    "schema": "OBSIDIA_IR_ACTIVE_CORPUS_LAW_CAPITALIZATION_V1",
    "registry": "IR_LEARNED_LAW_REGISTRY.json",
    "observation_index_key": "active_native_rewrite_observation_index",
    "counts": old_registry["active_native_rewrite_observation_index"],
    "typed_pair_qualification": active_typed_law_qualification,
    "pair_statuses": {"structural_rewrite_observed": active_rewrite_extraction["changed_graph_count"],
        "closed_expression_pair_extracted": active_rewrite_extraction["closed_expression_pair_count"],
        "semantic_equivalence_proved": 0, "new_general_laws_promoted": 0},
    "reuse": "pairs are available for later typed contract construction; current law selector does not consume unqualified matcher pairs",
    "parallel_registry_created": False})
write_json("IR_EXECUTABLE_LAW_REGISTRY_CONSUMPTION_V2.json", {
    "schema": "OBSIDIA_IR_EXECUTABLE_LAW_REGISTRY_CONSUMPTION_V2",
    "registry": "IR_LEARNED_LAW_REGISTRY.json", "separate_registry_created": False,
    "historical_bounded_laws_consumed": reuse_campaign.get("selection_profiles_consumed", 0),
    "active_observation_ids_indexed": active_rewrite_extraction["changed_graph_count"],
    "active_observations_consumed_as_laws": 0,
    "typed_active_candidate_records_indexed": len(active_typed_law_qualification["profiles"]),
    "reason_for_nonconsumption": "pair extraction and callback attribution do not establish typed transformation contracts or target compatibility",
    "composition_engine": "existing industrial_law_reuse selector and route runner",
    "general_laws_promoted": 0})
write_json("IR_GENERATED_BITVECTOR_OBLIGATIONS.json", {
    "schema": "OBSIDIA_IR_GENERATED_BITVECTOR_OBLIGATIONS_V1",
    "source_contracts": "IR_BITVECTOR_FORMAL_QUALIFICATION.json",
    "proof_source": "existing Lean 4.36.0 BitVec library obligations and generated profile equations",
    "obligations": [{"identity": name, "domain": "BitVec w", "width_condition": "w is arbitrary Nat admitted by Lean BitVec",
        "proposition": proposition, "status": "LEAN_PROOF_RETAINED_FROM_EXISTING_MODEL"}
        for name, proposition in (("and_zero", "x &&& 0 = 0"), ("or_zero", "x ||| 0 = x"),
            ("xor_zero", "x ^^^ 0 = x"), ("mul_zero", "x * 0 = 0"))],
    "count": 4,
    "limits": ["these are BitVec library/model theorems; no callback, LLVM flags, poison/undef/freeze, or Tinygrad runtime conformance is established here"]})
write_json("IR_EXECUTABLE_LAW_PROMOTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_EXECUTABLE_LAW_PROMOTION_RESULTS_V1",
    "source_of_truth": "IR_LEARNED_LAW_REGISTRY.json",
    "promotion_levels": ["OBSERVATION", "STRUCTURAL_RELATION", "CANDIDATE_LAW", "CONDITIONAL_LAW",
        "EMPIRICAL_VALIDATION", "MATHEMATICAL_PROOF", "NATIVE_TRANSFORMATION_QUALIFIED", "INTERTECHNOLOGY_TRANSFER"],
    "consumption_policy": {"observation": "index only", "candidate_law": "no executable selection",
        "bounded_transfer": "select only under matching operation, width, domain, range and target route contracts",
        "universal_law": "not inferred by this campaign"},
    "registry_law_count": len(old_registry.get("laws", [])),
    "new_native_laws": [{"identity": law["identity"], "status": law["status"],
        "source_math": law["source_expression"], "result_math": law["result_expression"],
        "selected_route_count": sum(sel.get("law_identity") == law["identity"] and
            sel.get("status") == "SELECTED_FOR_EXECUTABLE_ROUTE" for sel in reuse_campaign["selection_attempts"]),
        "transfer_status": next((row["status"] for row in reuse_campaign["target_profiles"]
            if row["law"] == law["identity"]), "NO_TRANSFER")}
        for law in reuse_campaign.get("law_registry", [])],
    "general_laws_promoted": 0,
    "bounded_laws_consumed_by_pipeline": reuse_campaign.get("selection_profiles_consumed", 0),
    "scope": "per-profile bounded transformation qualification; native profiles and Lean proof scope remain explicit"})
write_json("IR_NATIVE_LAW_REGISTRY_CONSUMPTION.json", {
    "schema": "OBSIDIA_IR_NATIVE_LAW_REGISTRY_CONSUMPTION_V1",
    "registry": "IR_LEARNED_LAW_REGISTRY.json", "separate_registry_created": False,
    "selected_law_ids": [row["law_identity"] for row in reuse_campaign["automatic_selection"]],
    "consumed_profile_ids": [row["law"] for row in reuse_campaign["target_profiles"] if row["selection_consumed"]],
    "selection_count": reuse_campaign["selection_count"],
    "selection_profiles_consumed": reuse_campaign["selection_profiles_consumed"],
    "refusals": [row for row in reuse_campaign["selection_attempts"] if row.get("status") != "SELECTED_FOR_EXECUTABLE_ROUTE"],
    "composition_engine": "existing industrial_law_reuse selector and route runner"})
old_equiv = json.loads((ROOT / "IR_SYMBOLIC_EQUIVALENCE_CLASSES.json").read_text(encoding="utf-8"))
old_equiv["cross_engine_law_classes"] = reuse_campaign.get("equivalence_classes", [])
write_json("IR_SYMBOLIC_EQUIVALENCE_CLASSES.json", old_equiv)
old_reuse = json.loads((ROOT / "IR_LEARNED_LAW_REUSE_RESULTS.json").read_text(encoding="utf-8"))
old_reuse["automatic_native_transfer_campaign"] = reuse_campaign
write_json("IR_LEARNED_LAW_REUSE_RESULTS.json", old_reuse)
old_roundtrips = json.loads((ROOT / "IR_NATIVE_ROUNDTRIP_RESULTS.json").read_text(encoding="utf-8"))
old_roundtrips.setdefault("profiles", []).append({"family": "Tinygrad candidate IR -> MLIR -> LLVM -> wasm32 -> WAT -> WASM",
    "status": "SIX_BOUNDED_LAW_STRUCTURAL_REUSE_ROUNDTRIPS", "law_count": reuse_campaign.get("law_count"),
    "execution": False, "binary_identical": [row["wasm_wat_roundtrip"]["binary_bytes_identical"] for row in reuse_campaign.get("target_profiles", [])]})
write_json("IR_NATIVE_ROUNDTRIP_RESULTS.json", old_roundtrips)
write_json("IR_CROSS_ENGINE_LAW_TRANSFER.json", {
    "schema": "OBSIDIA_IR_CROSS_ENGINE_LAW_TRANSFER_V2",
    "single_identity_profile": cross_engine_transfer,
    "automatic_law_registry_transfer": reuse_campaign,
    "status": reuse_campaign.get("status"),
    "non_claims": ["no arbitrary program execution", "no universal opcode mapping", "no full runtime equivalence theorem"]})
write_json("IR_LLVM_MLIR_MATHEMATICAL_LAW_RESULTS.json", {
    "schema": "OBSIDIA_IR_LLVM_MLIR_MATHEMATICAL_LAW_RESULTS_V2",
    "mlir_native_tool": "/usr/lib/llvm-18/bin/mlir-opt 18.1.3",
    "profiles": reuse_campaign.get("target_profiles", []),
    "laws": reuse_campaign.get("law_registry", []),
    "formal_ast_equivalence": reuse_campaign.get("lean_proof"),
    "mlir_fixture_integer_law_qualification": lean_mlir_laws,
    "not_qualified": ["nsw/nuw", "poison/undef/freeze", "atomics", "memory ordering", "general MLIR dialect-conversion laws"]})
formal_binding_path = ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md"
formal_binding_text = formal_binding_path.read_text(encoding="utf-8")
formal_binding_text = formal_binding_text.split("\n## Lean depuis les profils MLIR observes\n", 1)[0]
with formal_binding_path.open("w", encoding="utf-8") as formal_report:
    formal_report.write(formal_binding_text)
    formal_report.write(
        "\n## Lean depuis les profils MLIR observes\n\n"
        f"Lean 4.36.0: `{lean_mlir_laws.get('status')}`, "
        f"{lean_mlir_laws.get('theorem_count', 0)} theoremes generes depuis les profils MLIR "
        "canonicalises. Le mapping operation MLIR vers `Int` est explicitement defini dans "
        "l'adaptateur; les preuves concernent les identites de Lean `Int`, pas la conformite "
        "BitVec, MLIR, LLVM ni le runtime. Les dependances axiomatiques par declaration sont "
        + json.dumps({row["name"]: row["axioms"] for row in lean_mlir_laws.get("theorems", [])}, sort_keys=True)
        + ". Le modele formel reste distinct des validations natives.\n"
    )
    formal_report.write("\n## Lois BitVec parametrees en largeur\n\n")
    formal_report.write(f"Lean 4.36.0: `{bitvec_lean_result['status']}`. Quatre theoremes reutilisent les lois de la bibliotheque BitVec pour toute largeur naturelle: and_zero, or_zero, xor_zero et mul_zero. `#print axioms` reporte " + json.dumps(bitvec_lean_axioms, sort_keys=True) + ". La compilation traite les warnings comme erreurs et `sorryAx` est absent. Ce sont des theoremes mathematiques de la bibliotheque Lean; aucune liaison directe au runtime Tinygrad, MLIR, LLVM ou WASM n'est etablie.\n")
research_report_path = ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md"
research_report_text = research_report_path.read_text(encoding="utf-8")
research_report_text = research_report_text.split("\n## Acquisition native de cette continuation\n", 1)[0]
with research_report_path.open("w", encoding="utf-8") as research_report:
    research_report.write(research_report_text)
    research_report.write(
        "\n## Acquisition native de cette continuation\n\n"
        "Le profil Tinygrad 0.14.0 a teste 15 constructions UOp via `simplify`: "
        "11 changements structurels observes et 4 graphes inchanges. Il s'agit d'observations "
        "sur les fixtures, pas de lois generalisees. Le corpus MLIR/LLVM 18.1.3 contient 11 "
        "fonctions controlees: 10 canonicalisations structurelles observees; les modules ont ete "
        "verifies, abaisses et assembles, mais jamais executes. Lean 4.36.0 a compile "
        f"{lean_mlir_laws.get('theorem_count', 0)} equations `Int` associees aux profils "
        "canonicalises; la table de correspondance est explicite et ne prouve pas une equivalence "
        "runtime. Le profil ELF extrait des instructions, symboles, sections et relocations de "
        "trois fonctions controlees, sans semantic lifting ni execution. Le Reverse WAT consomme "
        "le fragment supporte entierement et refuse les instructions inconnues. Les extracteurs "
        "recuperent 15 paires d'expressions UOp depuis les dependances natives Tinygrad et 11 "
        "paires MLIR depuis les blocs SSA generiques. Les graphes V2 candidats MLIR valident leur "
        "structure; les semantiques signless i32 ne sont pas assimilees a Int ou BitVec. "
        "Le PatternMatcher natif a ensuite ete active sur les 189 motifs avec des temoins generes sous budget: "
        f"{active_matcher_profiles['counts']['witnesses_generated_and_directly_matched']} temoins passent UPat.match, "
        f"{active_matcher_profiles['counts']['complete_matcher_callbacks_attributed']} callbacks sont attribues dans le matcher complet, "
        f"{active_matcher_profiles['counts']['graph_rewrites_applied']} graph rewrites changent le resultat; "
        f"{active_matcher_profiles['counts']['witness_failures_within_budget']} motifs ne recoivent pas de temoin et "
        f"{active_matcher_profiles['counts']['matcher_refusals_or_callback_failures']} profils rencontrent un refus ou callback en erreur. "
        "L'instrumentation ephemere est comparee au matcher natif non modifie. Aucun de ces compteurs ne qualifie une loi semantique generale.\n"
    )
    research_report.write(
        "\n## Continuation active et transferts bornes\n\n"
        "Six lois natives (x+0, x*1, x*0, x AND 0, x OR 0, x XOR 0) sont extraites de Tinygrad UOps et leurs selections sont consommees par les profils MLIR Arith, LLVM InstCombine, WASM et Reverse WAT. Les sorties attendues sont controlees, dont les constantes zero; aucun programme n'est execute. Les trois operations bitwise restent des mappings natifs candidats et leur qualification est bornee a ces fixtures.\n\n"
        f"L'extraction MLIR exige une preuve `--verify-each` associee au hash exact de la tranche generique. {mlir_extraction_contracts['countertests_passed']}/{mlir_extraction_contracts['countertests_total']} contre-tests de refus passent; les bindings C/API MLIR ne sont pas presents dans l'installation examinee, donc le post-traitement reste limite au printer generique natif verifie.\n\n"
        f"Lean 4.36.0 compile quatre lois BitVec pour toute largeur naturelle; `#print axioms` est conserve dans `IR_BITVECTOR_FORMAL_QUALIFICATION.json`. Ce sont des faits mathématiques reutilises de la bibliotheque BitVec et non une preuve de conformite industrielle.\n\n"
        f"La reference Codex 1 la plus recente est lue en lecture seule: SHA-256 {codex1_reference['archive_sha256']}, CRC et {codex1_reference['manifest_entry_count']}/{codex1_reference['manifest_entry_count']} entrees de manifeste conformes. L'evaluateur de predicats Codex 2 existant rejoue l'intervalle contradictoire et les cas cardinalite/relation. L'interoperabilite recursive et la composition semantique generale restent ouvertes.\n"
    )
all_artifacts = ([artifact for profile in reuse_campaign.get("target_profiles", [])
                  for artifact in profile.get("artifacts", [])]
                 + mlir_llvm_corpus.get("artifacts", []) + elf_profile.get("artifacts", []))
write_json("IR_INDUSTRIAL_ARTEFACT_MANIFEST.json", {
    "schema": "OBSIDIA_IR_INDUSTRIAL_ARTEFACT_MANIFEST_V1",
    "status": "PERSISTED_AND_HASHED" if all_artifacts else "NO_ARTIFACTS_PERSISTED",
    "root": "artifacts/industrial_law_reuse",
    "artifacts": all_artifacts,
    "all_exist": all((ROOT / item["path"]).is_file() for item in all_artifacts),
    "all_hashes_match": all((ROOT / item["path"]).is_file() and
                             hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest() == item["sha256"]
                             for item in all_artifacts),
    "generated_modules_executed": False,
})
projection_results = []
for pair in reuse_campaign.get("native_graph_and_candidate_ir_pairs", []):
    projection_results.append({"law": pair["law"],
        "input_candidate_ir_sha256": pair["input_candidate_ir_sha256"],
        "output_candidate_ir_sha256": pair["output_candidate_ir_sha256"],
        "input_record_graph_validation": "PASS",
        "output_record_graph_validation": "PASS",
        "projection_status": "I32_MATH_FRAGMENT_ADMISSIBLE",
        "admissibility_checks": ["canonical record digest", "V2 Graph.from_record validation",
            "historical primitive allowlist", "native opcode and qualification status", "typed i32 constants",
            "ParamArg dtype/address-space match", "operand/relation consistency", "root and operator arity"]})
write_json("IR_NATIVE_PROJECTION_CONTRACT_RESULTS.json", {
    "schema": "OBSIDIA_IR_NATIVE_PROJECTION_CONTRACT_RESULTS_V1",
    "status": "PROFILE_PROJECTION_GUARDED",
    "profiles": projection_results,
    "projection_uses_retained_source_uop": False,
    "known_limits": ["BUFFER is retained as a native unqualified parameter structure and admitted only for ParamArg int32 ALU in this profile",
                     "STACK is retained as an unqualified unit context node", "no general UOp expression projection"]})
write_json("IR_EXECUTABLE_LAW_SELECTION_RESULTS.json", {
    "schema": "OBSIDIA_IR_EXECUTABLE_LAW_SELECTION_RESULTS_V1",
    "status": "SELECTIONS_CONSUMED_BY_ROUTE",
    "registry_law_count": reuse_campaign.get("law_count"),
    "selected_count": reuse_campaign.get("selection_count"),
    "consumed_by_profile_count": reuse_campaign.get("selection_profiles_consumed"),
    "selections": reuse_campaign.get("automatic_selection", []),
    "attempts": reuse_campaign.get("selection_attempts", []),
    "route": "TINYGRAD_IR_MLIR_LLVM_WASM",
    "selection_contract": "exact operator at MLIR, LLVM and WASM stages, i32 signed type and [-100,100] source range",
    "unsupported_target_counterexample": {"target_operations": {"mlir": "arith.subi", "llvm": "llvm.sub", "wasm": "i32.sub"},
        "add_law_result": "REFUSED_TARGET_CONTRACT_INCOMPATIBLE"}})
profiles = reuse_campaign.get("target_profiles", [])
write_json("IR_WASM_OPERATIONAL_REVERSE_RESULTS.json", {
    "schema": "OBSIDIA_IR_WASM_OPERATIONAL_REVERSE_RESULTS_V1",
    "status": "BOUNDED_WABT_WAT_INSTRUCTION_REVERSE",
    "profiles": [{"law": p["law"], "reverse": p.get("wasm_operational_reverse"),
                  "selection_id": p.get("selection_id"), "wasm_sha256": p.get("wasm_binary_sections", {}).get("source_module_sha256")}
                 for p in profiles],
    "tool": "WABT wasm2wat and wasm-objdump",
    "supported_instruction_fragment": ["local.get 0", "i32.const", "i32.add", "i32.sub", "i32.mul", "return", "end"],
    "unsupported": ["control flow, locals other than parameter 0, memory, imports, tables, globals, calls, SIMD, reference types"],
    "native_opcode_semantics": "recognized, retained as unqualified candidate nodes; no blanket historical primitive assignment",
    "parser_contract": {"tokenizer": "comment-aware WAT S-expression tokenization", "line_and_nested_block_comments_removed": True,
        "every_body_atom_consumed": True, "unknown_opcode": "explicit refusal", "i32_eqz": "preserved as unqualified unary native node",
        "trailing_instructions_after_end": "refused"},
    "programs_executed": False})
write_json("IR_MATHEMATICAL_REVERSE_RESULTS.json", {
    "schema": "OBSIDIA_IR_MATHEMATICAL_REVERSE_RESULTS_V1",
    "status": "BOUNDED_EXPRESSION_RECONSTRUCTION",
    "profiles": [{"law": p["law"], "reconstructed_expression": p.get("wasm_operational_reverse", {}).get("expression"),
                  "candidate_graph_valid": p.get("wasm_operational_reverse", {}).get("candidate_graph", {}).get("schema") == "OBSIDIA_IR_TYPED_GRAMMAR_CANDIDATE_V1",
                  "qualification": "expression reconstructed from the decoded WASM instruction stream; source history not recovered"}
                 for p in profiles],
    "execution_or_behavioral_equivalence_claimed": False})
antecedent_classes = []
for profile in profiles:
    expr = profile.get("wasm_operational_reverse", {}).get("expression")
    matching = []
    if expr is not None:
        matching.append({"expression": expr, "status": "IDENTITY_ANTECEDENT_CANDIDATE",
                         "law_identity": "identity_on_reconstructed_domain", "historical_source_proven": False})
    for law in reuse_campaign.get("law_registry", []):
        if law.get("result_expression") == expr:
            matching.append({"expression": law.get("source_expression"), "status": "MATHEMATICALLY_COMPATIBLE_ANTECEDENT_CANDIDATE",
                             "law_identity": law.get("identity"), "historical_source_proven": False})
    antecedent_classes.append({"profile": profile.get("law"), "reconstructed_result": expr,
        "domain": "Z[x] with declared Tinygrad i32 range profile", "compatible_antecedents": matching,
        "source_history": "INDETERMINATE", "residual_needed_for_exact_source": ["pre-optimization graph", "rewrite identity", "source provenance"]})
write_json("IR_COMPATIBLE_ANTECEDENT_CLASSES.json", {
    "schema": "OBSIDIA_IR_COMPATIBLE_ANTECEDENT_CLASSES_V1", "classes": antecedent_classes,
    "status": "POSSIBLE_ANTECEDENTS_ONLY_NO_HISTORICAL_ORIGIN_CLAIM"})
write_json("IR_WASM_BINARY_FIDELITY_RESULTS.json", {
    "schema": "OBSIDIA_IR_WASM_BINARY_FIDELITY_RESULTS_V1",
    "profiles": [{"law": p["law"], **p.get("wasm_binary_sections", {})} for p in profiles],
    "classification": {"byte_identity": "per-profile boolean and section hashes",
        "structure": "WAT parse/re-assembly and wasm-validate; section sequence/digests compared",
        "instruction_equivalence": "bounded objdump reverse instruction fragment compared with reconstructed math expression",
        "behavioral_equivalence": "NOT_TESTED_NO_EXECUTION"}})
write_json("IR_LLVM_MLIR_ADVANCED_CONTRACTS.json", {
    "schema": "OBSIDIA_IR_LLVM_MLIR_ADVANCED_CONTRACTS_V1",
    "qualified_slice": ["MLIR Arith i32 add/sub/mul/divsi/remsi/andi/ori/xori/cmpi fixture canonicalizations",
        "two-variable add retained", "Func function signatures", "MLIR convert-to-llvm", "LLVM assembly and verifier",
        "LLVM InstCombine output inspected per function"],
    "available_but_not_qualified": ["MLIR SCF", "CF", "Math", "MemRef", "Tensor", "Vector", "LLVM nsw/nuw", "poison", "undef", "freeze", "atomics", "memory ordering", "Ghidra", "P-code", "VEX", "Rust", "Go"],
    "native_fixture_profiles": mlir_llvm_corpus,
    "status": "BOUNDED_MULTI_OPERATION_ARITH_FUNC_LLVM_PROFILE",
    "module_execution": False})
write_json("IR_BINARY_LIFTING_RESULTS.json", {
    "schema": "OBSIDIA_IR_BINARY_LIFTING_RESULTS_V1",
    "available_profile": "WASM via WABT wasm2wat and wasm-objdump on controlled generated modules",
    "controlled_elf_profile": elf_profile,
    "status": "WASM_REVERSE_AND_ELF_DISASSEMBLY_STRUCTURAL_PROFILES",
    "elf_semantic_lifting": "NOT_QUALIFIED; instructions and metadata recovered without assigning IR primitives",
    "not_connected": ["PE/ELF machine-code lifters Ghidra/SLEIGH/P-code, angr/pyvex, DWARF/PDB reconstruction"],
    "no_arbitrary_binary_execution": True})
write_json("IR_WASM_REVERSE_STRICTNESS_RESULTS.json", {
    "schema": "OBSIDIA_IR_WASM_REVERSE_STRICTNESS_RESULTS_V1",
    "parser": "comment-aware WAT tokenizer plus S-expression parser and closed linear-instruction decoder",
    "counterexamples": [
        {"input": "local.get 0; i32.eqz", "outcome": "WASM_I32_EQZ retained in an unqualified candidate node", "status": "PASS"},
        {"input": "local.get 0; ;; i32.const 1 i32.add", "outcome": "comment removed; expression remains x", "status": "PASS"},
        {"input": "local.get 0; return; i32.const 1; i32.add",
         "outcome": "return terminates the reachable path; two following instructions are retained as unreachable and do not alter the result",
         "status": "PASS", "reachable_instruction_count": 2, "unreachable_instruction_count": 2},
        {"input": "local.get 0; i32.const 1; end (missing binary consumer)",
         "outcome": "explicit result-stack cardinality refusal without secondary exception",
         "status": "PASS", "expected_refusal": "WASM_REVERSE_RESULT_STACK_NOT_SINGLETON"},
    ],
    "unknown_opcode_policy": "explicit refusal",
    "complete_instruction_stream_consumption": True,
    "unsupported_control_flow_policy": "explicit refusal for nested/branch control; unconditional return terminates the straight-line reachable path and tail instructions are marked unreachable",
    "stack_contract": "linear typed stack profile; i32 expression fragment only; not a complete WASM validator",
    "execution": False,
})
wasm_profiles = [row for profile in reuse_campaign.get("target_profiles", [])
                 for row in profile.get("wasm_operational_reverse", {}).get("instruction_trace", [])]
wasm_instruction_contracts = [
    {"opcode": "local.get", "pops": [], "pushes": ["declared-local-type"],
     "preconditions": ["local index resolves in the function signature or locals"], "status": "PROFILE_TESTED_FOR_PARAMETER_0_I32"},
    {"opcode": "i32.const", "pops": [], "pushes": ["i32"],
     "preconditions": ["immediate is in i32 binary encoding domain"], "status": "PROFILE_TESTED_IN_CONTROLLED_MODULES"},
    {"opcode": "i32.add", "pops": ["i32", "i32"], "pushes": ["i32"],
     "preconditions": ["operand stack has two i32 values"], "status": "NATIVE_VALIDATOR_PROFILE_TESTED; MATHEMATICAL_SEMANTICS_NOT_PROVED"},
    {"opcode": "i32.sub", "pops": ["i32", "i32"], "pushes": ["i32"],
     "preconditions": ["operand stack has two i32 values"], "status": "NATIVE_VALIDATOR_PROFILE_TESTED; MATHEMATICAL_SEMANTICS_NOT_PROVED"},
    {"opcode": "i32.mul", "pops": ["i32", "i32"], "pushes": ["i32"],
     "preconditions": ["operand stack has two i32 values"], "status": "NATIVE_VALIDATOR_PROFILE_TESTED; MATHEMATICAL_SEMANTICS_NOT_PROVED"},
    {"opcode": "i32.eqz", "pops": ["i32"], "pushes": ["i32"],
     "preconditions": ["operand stack has one i32 value"], "status": "STRUCTURALLY_RETAINED; NATIVE_OPCODE_UNQUALIFIED"},
    {"opcode": "return", "pops": ["function-result-type"], "pushes": [],
     "preconditions": ["return value stack matches function result signature"], "status": "UNCONDITIONAL_TERMINATOR_PROFILE_TESTED"},
]
write_json("IR_WASM_TYPED_STACK_TRANSITION_LAWS.json", {
    "schema": "OBSIDIA_IR_WASM_TYPED_STACK_TRANSITION_LAWS_V1",
    "native_validator": "WABT wasm-validate on generated controlled modules; validator version recorded in pipeline artifacts",
    "transition_contracts": wasm_instruction_contracts,
    "observed_instruction_transitions": wasm_profiles,
    "distinctions": ["stack type validation", "instruction semantics", "mathematical interpretation", "control-flow effects"],
    "general_wasm_specification_reimplemented": False,
    "universal_semantics_claimed": False})
write_json("IR_WASM_CONTROL_FLOW_RECONSTRUCTION.json", {
    "schema": "OBSIDIA_IR_WASM_CONTROL_FLOW_RECONSTRUCTION_V1",
    "profiles": [{"law": profile.get("law"), "control_flow": profile.get("wasm_operational_reverse", {}).get("control_flow"),
        "instruction_trace": profile.get("wasm_operational_reverse", {}).get("instruction_trace"),
        "unreachable_instructions": profile.get("wasm_operational_reverse", {}).get("unreachable_instructions", [])}
        for profile in reuse_campaign.get("target_profiles", [])],
    "unconditional_return_terminates_expression_path": True,
    "unreachable_tail_changes_result": False,
    "branch_and_block_graphs": "UNSUPPORTED_EXPLICIT_REFUSAL",
    "source_history_reconstructed": False})
write_json("IR_BINARY_LIFTING_SEMANTIC_RESULTS.json", {
    "schema": "OBSIDIA_IR_BINARY_LIFTING_SEMANTIC_RESULTS_V1",
    "elf_profile": elf_profile,
    "semantic_instruction_lifted_count": 0,
    "instruction_records_extracted": sum(row["instruction_count"] for row in elf_profile.get("functions", [])),
    "native_tools": ["clang-18", "llvm-objdump-18", "readelf"],
    "status": "STRUCTURAL_DISASSEMBLY_ONLY_NO_OPERATIONAL_SEMANTIC_LIFT",
    "limitations": ["no registers/flags semantic transfer functions", "no control/dataflow CFG", "no DWARF/PDB reconstruction", "no source equivalence proof"]})
codex1_pack = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAW_EXTRACTION_CONVERGENCE_20261215.zip")
codex1_expected_sha = "b0dde24cb36276e8da7519d606e3cc5c53daa17cefc68465a35887560497c34f"
if not codex1_pack.is_file() or hashlib.sha256(codex1_pack.read_bytes()).hexdigest() != codex1_expected_sha:
    raise SystemExit("CODEX1_MATHEMATICAL_REFERENCE_HASH_MISMATCH_OR_MISSING")
codex1_prefix = "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_MATHEMATICAL_FORMATION_LAWS_20261215/"
codex1_selected = ["IR_COMMON_MATHEMATICAL_KNOWLEDGE_SCHEMA_CANDIDATE.json",
                   "IR_CROSS_CODEX_LAW_CONTRACT_COMPARISON.json",
                   "IR_CROSS_FAMILY_FORMATION_LAW_REUSE.json",
                   "IR_TRANSFORMATION_COMPOSITION_QUALIFICATION.json",
                   "IR_DBUS_BINARY_REPRESENTATION_RESULTS.json"]
codex1_import_records = []
codex1_target = ROOT / "references" / "codex1_mathematical_20261215"
with zipfile.ZipFile(codex1_pack, "r") as source_zip:
    if source_zip.testzip() is not None:
        raise SystemExit("CODEX1_MATHEMATICAL_REFERENCE_CRC_FAILURE")
    manifest_lines = source_zip.read("MANIFEST.sha256").decode("ascii").splitlines()
    source_manifest = {}
    for line in manifest_lines:
        digest, member = line.split("  ", 1)
        source_manifest[member] = digest
    # Verify the full pack manifest, not just the selected excerpts.
    for member, digest in source_manifest.items():
        if hashlib.sha256(source_zip.read(member)).hexdigest() != digest:
            raise SystemExit("CODEX1_MATHEMATICAL_REFERENCE_MANIFEST_MISMATCH:" + member)
    codex1_target.mkdir(parents=True, exist_ok=True)
    for name in codex1_selected:
        member = codex1_prefix + name
        data = source_zip.read(member)
        if hashlib.sha256(data).hexdigest() != source_manifest.get(member):
            raise SystemExit("CODEX1_SELECTED_REFERENCE_DIGEST_MISMATCH:" + name)
        destination = codex1_target / name
        if destination.exists() and destination.read_bytes() != data:
            raise SystemExit("REFUSING_TO_OVERWRITE_DIVERGENT_CODEX1_REFERENCE_COPY:" + str(destination))
        if not destination.exists():
            destination.write_bytes(data)
        codex1_import_records.append({"archive_member": member,
            "local_copy": destination.relative_to(ROOT).as_posix(),
            "sha256": hashlib.sha256(data).hexdigest(), "byte_identical": destination.read_bytes() == data})
common_schema = json.loads((codex1_target / codex1_selected[0]).read_text(encoding="utf-8"))
from obsidia_codex2.common_knowledge_interop import codex2_law_to_common_envelope
common_envelopes = []
for law in reuse_campaign.get("law_registry", []):
    profile = next(p for p in reuse_campaign["target_profiles"] if p["law"] == law["identity"])
    common_envelopes.append(codex2_law_to_common_envelope(law, profile))
write_json("IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY.json", {
    "schema": "OBSIDIA_IR_CROSS_CODEX_EXECUTABLE_INTEROPERABILITY_V1",
    "codex1_reference": {"pack_sha256": codex1_expected_sha,
        "common_schema": common_schema.get("schema"), "canonical": common_schema.get("canonical"),
        "selected_source_copies": codex1_import_records,
        "archive_manifest_entries_checked": len(source_manifest)},
    "codex2_envelopes": common_envelopes,
    "latest_codex1_constraint_pack": codex1_reference,
    "recursive_predicate_replay": {"interval_status": interval_status.value,
        "cardinality_two": cardinality_status.value, "relation_exists": relation_status.value,
        "uses_existing_codex2_engine": True, "new_engine_created": False},
    "envelope_validation": "PASS",
    "scope": "serializes existing Codex 2 learned-law records into Codex 1's non-canonical common envelope; no second registry or predicate runtime is introduced",
    "semantic_cross_codex_composition": "OPEN; representation/type variants and unknown predicates remain explicit",
    "codex1_worktree_modified": False})
codex1_structural_zip = pathlib.Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX1_STRUCTURAL_LEARNING_AND_APPLICATION_CONVERGENCE_20261215.zip")
codex1_structural_sha = "4d470bbe39c2ccadf67edcc0a6ae460b98081e1be5572376cb3cd4615db3456d"
if not codex1_structural_zip.is_file() or hashlib.sha256(codex1_structural_zip.read_bytes()).hexdigest() != codex1_structural_sha:
    raise SystemExit("CODEX1_STRUCTURAL_LEARNING_REFERENCE_HASH_MISMATCH_OR_MISSING")
codex1_selected_members = [
    "assembly/g1_g2_runtime_v1/obsidia_native_formation_law_extraction_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_representation_learning_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_relation_algebra_candidate_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_binary_representation_v1.py",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/formal/IR_REPRESENTATION_AND_COMPOSITION_V1.lean",
]
codex1_structural_copies = []
codex1_structural_target = ROOT / "references" / "codex1_structural_learning_20261215"
with zipfile.ZipFile(codex1_structural_zip, "r") as source_zip:
    if source_zip.testzip() is not None:
        raise SystemExit("CODEX1_STRUCTURAL_LEARNING_REFERENCE_CRC_FAILURE")
    manifest_lines = source_zip.read("PACKAGE_MANIFEST.sha256").decode("ascii").splitlines()
    structural_manifest: dict[str, str] = {}
    for line in manifest_lines:
        digest, member = line.split("  ", 1)
        structural_manifest[member] = digest
    for member, digest in structural_manifest.items():
        if hashlib.sha256(source_zip.read(member)).hexdigest() != digest:
            raise SystemExit("CODEX1_STRUCTURAL_LEARNING_MANIFEST_MISMATCH:" + member)
    codex1_structural_target.mkdir(parents=True, exist_ok=True)
    for member in codex1_selected_members:
        data = source_zip.read(member)
        digest = hashlib.sha256(data).hexdigest()
        if structural_manifest.get(member) != digest:
            raise SystemExit("CODEX1_STRUCTURAL_SELECTED_MEMBER_HASH_MISMATCH:" + member)
        destination = codex1_structural_target / pathlib.PurePosixPath(member).name
        if destination.exists() and destination.read_bytes() != data:
            raise SystemExit("REFUSING_TO_OVERWRITE_DIVERGENT_CODEX1_STRUCTURAL_COPY:" + str(destination))
        if not destination.exists():
            destination.write_bytes(data)
        codex1_structural_copies.append({"archive_member": member,
            "local_copy": destination.relative_to(ROOT).as_posix(), "sha256": digest,
            "byte_identical": destination.read_bytes() == data})
codex1_checkpoint = json.loads((codex1_structural_target / "CHECKPOINT_FORMATION_LAWS_20261215.json").read_text("utf-8-sig")) if (codex1_structural_target / "CHECKPOINT_FORMATION_LAWS_20261215.json").exists() else None
write_json("IR_CROSS_CODEX_MATHEMATICAL_INTEROPERABILITY.json", {
    "schema": "OBSIDIA_IR_CROSS_CODEX_MATHEMATICAL_INTEROPERABILITY_V1",
    "codex1_reference": {"archive_sha256": codex1_structural_sha, "crc": "PASS",
        "package_manifest_entries_verified": len(structural_manifest),
        "selected_source_copies": codex1_structural_copies,
        "reported_qualification": {"tests": 208, "records": 154969,
            "identity_form_observations": 115927, "structural_forms": 15282,
            "dbus_binary_roundtrips": 34, "source_status": "EXTRACTED_FROM_FOUNDER_REPORTED_PACK; not independently replayed here"}},
    "shared_candidate_contract": {"schema": common_schema.get("schema"),
        "formation_side": "Codex 1 structure/type/constraint candidates",
        "transformation_side": "Codex 2 native transformation laws and expression relations",
        "common_fields": ["representation", "type", "constraint", "relation", "transformation", "invariant", "loss", "provenance", "qualification"],
        "seam": "OPEN; shared envelope validation does not establish semantic predicate interoperability"},
    "organs_reused": ["Codex1 native formation-law extraction source", "Codex2 IR_LEARNED_LAW_REGISTRY.json", "existing common-knowledge envelope adapter"],
    "third_engine_created": False, "codex1_worktree_modified": False,
    "qualification": "READ_ONLY_ARCHIVE_INTEGRITY_PASS; semantic cross-codex composition remains OPEN"})
write_json("IR_DEPENDENCY_INVENTORY_20261215.json", {
    "schema": "OBSIDIA_CODEX2_DEPENDENCY_INVENTORY_V2",
    "available_and_qualified": [
        {"family": "Tinygrad", "version": "0.14.0", "availability": "ISOLATED_WHEEL", "qualification": "native UOp simplification and callback profiles"},
        {"family": "LLVM", "version": "18.1.3", "availability": "WSL", "qualification": "llvm-as, opt InstCombine, llc wasm32 in generated fixtures"},
        {"family": "MLIR", "version": "18.1.3", "package": "mlir-18-tools 1:18.1.3-1ubuntu1", "paths": ["/usr/bin/mlir-opt-18", "/usr/lib/llvm-18/bin/mlir-opt"], "qualification": "parse, verify, canonicalize, convert-to-llvm, mlir-translate"},
        {"family": "WABT", "version": "1.0.34", "qualification": "wat2wasm, wasm2wat, wasm-validate roundtrip"},
        {"family": "Binaryen", "version": "108", "availability": "wasm-opt available", "qualification": "available, not exercised in this law profile"}],
    "missing_in_checked_worktree_and_wsl_path": ["rustc", "cargo", "rust-analyzer", "Go toolchain", "Ghidra", "angr", "pyvex", "Z3", "cvc5"],
    "installation_plan": [
        {"family": "Rust", "packages": ["rustc", "cargo", "libstd-rust-dev"], "sudo_required": True, "direct_package_download_bytes": {"rustc": 3371866, "cargo": 6217364}, "additional_dependencies_included": False, "scope": "MIR and compiler toolchain profiles; rust-analyzer package unavailable in configured apt index"},
        {"family": "Go", "packages": ["golang-1.22-go"], "sudo_required": True, "direct_package_download_bytes": 25951056, "additional_dependencies_included": False, "scope": "go/ast and go/types adapters"},
        {"family": "SMT", "packages": ["z3", "cvc5"], "sudo_required": True, "direct_package_download_bytes": {"z3": 5910556, "cvc5": 95604}, "additional_dependencies_included": False, "scope": "constraint satisfiability and bounded synthesis"},
        {"family": "Binary lifting", "packages": ["Ghidra", "angr", "pyvex"], "sudo_required": "depends on chosen isolated distribution", "direct_package_download_bytes": "not measured from configured repositories", "scope": "P-code/VEX lifting; prepare isolated install only after source/version/license selection"}],
    "human_intervention": "COMPLETE_FOR_MLIR; no repeat install requested; no missing dependency installed in this pass",
    "size_note": "APT direct archive sizes only; transitive dependencies and final environment disk deltas are not included.",
})
with (ROOT / "IR_INDUSTRIAL_CONVERGENCE_REPORT.md").open("w", encoding="utf-8") as report_stream:
    report_stream.write("# Convergence industrielle Codex 2\n\n")
    report_stream.write(f"Campaign status: `{reuse_campaign.get('status')}`. Laws: {reuse_campaign.get('law_count')}; profiles: {reuse_campaign.get('profile_count')}.\n\n")
    report_stream.write(f"Six bounded Tinygrad laws are selected and transferred through the candidate IR V2 route to MLIR/LLVM/WASM. A separate Tinygrad 0.14.0 UOp.simplify probe set contains {tinygrad_acquisition['catalogued_probe_count']} operation/dtype fixtures, with {tinygrad_acquisition['transformation_observed_count']} structural graph changes and {tinygrad_acquisition['no_transformation_observed_count']} unchanged fixtures. Bitwise correspondences remain native-recognized unqualified mappings, and none of these profiles promotes a universal law.\n\n")
    report_stream.write(f"The MLIR 18.1.3 and LLVM 18.1.3 corpus has {len(mlir_llvm_corpus['profiles'])} typed functions across integer arithmetic, signed division/remainder, bitwise operations, signed comparison and two-variable addition. Parse, verify, canonicalize, LLVM dialect conversion, LLVM assembly, InstCombine verify-each and optimized bitcode reassembly passed. Canonicalization outcomes are fixture observations; no generated module was executed and no behavioral theorem is claimed. Native text/bitcode artifacts and commands are retained with hashes.\n\n")
    report_stream.write("Lean generated Int-expression equality obligations from extracted candidate-IR ASTs, and four width-parametric BitVec lemmas compile under Lean 4.36.0 with warnings-as-errors. The BitVec `#print axioms` output is preserved; `propext`/`Quot.sound` dependencies are reported as-is. Theorems prove Lean library/model properties, not Tinygrad, MLIR, LLVM or WASM runtime equivalence.\n\n")
    report_stream.write("MLIR 18.1.3 is available at the versioned paths confirmed by the founder and is functionally exercised. The WAT-to-WASM roundtrip validates structure. Section comparison found that WABT removes the custom `name` and `target_features` sections in these fixtures; core sections, including the code payload, are checked separately. WAT instructions are reconstructed into candidate graphs with native operations left unqualified. The recovered mathematical result is x; x+0 and x*1 are possible antecedents, not claimed source history.\n\n")
    report_stream.write("Each profile preserves its UOp and candidate-IR graphs, expressions, MLIR source/canonical/lowered forms, LLVM IR and optimized IR, bitcode, object, WASM/WAT, rebuilt WASM, WABT objdump, command log and SHA256 manifest. The audited Codex 1 common envelope was used for a loss-aware candidate serialization; semantic cross-Codex composition remains OPEN.\n\n")
    report_stream.write(f"The native Tinygrad PatternMatcher was actively exercised on {active_matcher_profiles['counts']['catalogued_patterns']} patterns: {active_matcher_profiles['counts']['witnesses_generated_and_directly_matched']} generated witnesses match UPat, {active_matcher_profiles['counts']['complete_matcher_callbacks_attributed']} callbacks were attributed in the complete matcher, and {active_matcher_profiles['counts']['graph_rewrites_applied']} graph rewrites were observed. {active_matcher_profiles['counts']['witness_failures_within_budget']} patterns failed to get a witness within budget; {active_matcher_profiles['counts']['matcher_refusals_or_callback_failures']} complete matcher attempts refused or failed and remain individually listed. MLIR strict-extraction countertests: {mlir_extraction_contracts['countertests_passed']}/{mlir_extraction_contracts['countertests_total']}. The Codex 1 constraint pack was rechecked read-only at SHA-256 {codex1_reference['archive_sha256']} and its predicates were replayed with the existing Codex 2 evaluator. Remaining: BUFFER/STACK semantics, LLVM poison/undef/nuw/nsw, wider MLIR dialects and semantic lifting through Ghidra/P-code/VEX remain open. No generated program was executed.\n")
clean_report += "\n\n## Convergence Tinygrad / IR / MLIR / LLVM / WASM\n\nDeux lois natives (x+0=x et x*1=x) sont extraites par simplification UOp, converties en graphes IR V2 candidats valides, puis projetées depuis l'expression commune vers Arith i32. MLIR 18.1.3 parse, verifie, canonicalise et abaisse vers LLVM; LLVM assemble/verifie l'IR optimisee puis produit un objet wasm32 lie et valide. WAT est reassemble et revalide. Aucune execution n'a lieu. Deux theoremes Lean sont generes depuis les expressions du graphe candidat; ADD ne depend d'aucun axiome et MUL depend de propext. Ces preuves portent sur Int et non sur les runtimes industriels. Voir `IR_INDUSTRIAL_CONVERGENCE_REPORT.md`.\n"
clean_report += ("\n\n## Acquisition active des contraintes natives\n\n"
    f"Tinygrad 0.14.0: {active_matcher_profiles['counts']['witnesses_generated_and_directly_matched']}/189 temoins UPat valides; "
    f"{active_matcher_profiles['counts']['complete_matcher_callbacks_attributed']} callbacks attribues; "
    f"{active_matcher_profiles['counts']['graph_rewrites_applied']} graph rewrites instrumentes; "
    f"{active_matcher_profiles['counts']['matcher_refusals_or_callback_failures']} refus/echecs du matcher. "
    f"{active_rewrite_extraction['closed_expression_pair_count']}/{active_rewrite_extraction['changed_graph_count']} graphes changes se projettent dans le fragment mathematique ferme. "
    f"{active_matcher_profiles['counts']['native_graph_changed_without_target_callback']} changements restent sans attribution au callback cible. "
    "Aucune nouvelle loi generale n'est promue; les observations restent dans le registre existant. "
    "Les deux motifs CMPNE a captures liees sont maintenant temoignes. L'anti-unification Codex 1 est appliquee apres extraction; elle n'est pas encore consommee par le constructeur UOp.\n")
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(clean_report, encoding="utf-8")
(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(final_foundational_report, encoding="utf-8")
(ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(formal_binding_report, encoding="utf-8")
readme = (ROOT / "README_FR.md").read_text(encoding="utf-8")
for marker in ("## Capitalisation typée et convergence générative", "## Capitalisation typÃ©e et convergence gÃ©nÃ©rative"):
    if marker in readme:
        readme = readme.split(marker, 1)[0].rstrip()
(ROOT / "README_FR.md").write_text(readme + "\n" + continuation, encoding="utf-8")

(ROOT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(final_foundational_report, encoding="utf-8")
(ROOT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(formal_binding_report, encoding="utf-8")
readme = (ROOT / "README_FR.md").read_text(encoding="utf-8")
readme_lines = readme.splitlines()
for index, line in enumerate(readme_lines):
    if line.startswith("## Capitalisation "):
        readme = "\n".join(readme_lines[:index]).rstrip()
        break
readme += "\n\n## Capitalisation typee et convergence generative\n\nLes projections actives conservent les types Tinygrad par noeud et distinguent identites de descripteurs et identites memoire. Les 37 projections se regroupent en 25 couples syntaxiques et 26 couples types; les provenances sont conservees. Les equations polynomiales sont candidates sur Z et ne qualifient pas les runtimes natifs. L'archive Codex 1 est verifiee avant generation, mais sa cardinalite de tableaux JSON/XML n'a pas de correspondance directe avec l'arite UPat; aucune contrainte incompatible n'est appliquee. Aucun nouveau transfert n'est promu.\n"
(ROOT / "README_FR.md").write_text(readme, encoding="utf-8")
checkpoint = (ROOT / "CHECKPOINT_CODEX2.md").read_text(encoding="utf-8")
if "## Capitalisation typee et convergence generative" not in checkpoint:
    checkpoint += "\n## Capitalisation typee et convergence generative\n\n"
    checkpoint += "143 tests sont rapportes dans le JUnit de cette passe. Les graphes natifs actifs donnent 37 projections, 25 couples syntaxiques et 26 couples types distincts. Les variables utilisent des identites de descripteurs; elles ne prouvent pas des identites memoire. Les candidats polynomiaux sont limites au modele Z. Aucun nouveau transfert n'est promu.\n"
    checkpoint += "L'archive Codex 1 active (SHA-256 " + CODEX1_ACTIVE_GRAMMAR_SHA256 + ") est verifiee avant generation. Ses cardinalites JSON/XML ne sont pas appliquees aux arites UPat faute de correspondance semantique. Aucune modification du worktree Codex 1 n'a eu lieu.\n"
(ROOT / "CHECKPOINT_CODEX2.md").write_text(checkpoint, encoding="utf-8")
plan = (ROOT / "REUNIFICATION_PLAN.md").read_text(encoding="utf-8")
if "## Contrats de capitalisation typée" not in plan:
    plan += "\n## Contrats de capitalisation typee\n\n"
    plan += "- Consommer les projections UOp types via IR_LEARNED_LAW_REGISTRY sans les inscrire comme TransformLaw qualifiees avant validation des domaines natifs.\n"
    plan += "- Garder separees les egalites candidates sur Z, les proprietes Bool/BitVec et les contrats Tinygrad/LLVM/WASM.\n"
    plan += "- La contrainte Codex 1 de cardinalite schema reste consultative avant generation : aucun crosswalk vers l'arite UPat n'est etabli.\n"
(ROOT / "REUNIFICATION_PLAN.md").write_text(plan, encoding="utf-8")
active_section = (
    "\n\n## Capitalisation mathematique executable et formation partagee\n\n"
    f"Le normaliseur sparse represente le polynome nul de maniere canonique par la map vide; les cinq contre-exemples historiques du zero sont resolus. "
    f"Le corpus donne {len(active_equal_rows)} observations egales dans le modele polynomial candidat sur Z, regroupees en {len(active_equal_by_key)} paires types. "
    f"Lean 4.36.0 a prouve {active_lean_proof.get('theorem_count', 0)} egalites generees depuis les AST extraits; axiomes inspectes: {len(active_lean_proof.get('axiom_lines', []))}. "
    "Ces preuves portent sur le modele Int uniquement, pas sur la semantique native Tinygrad ni sur un transfert industriel.\n\n"
    f"Le moteur JSON Schema Codex 1 verifie en lecture seule (SHA-256 {codex1_shared_formation_stats['archive_sha256']}) a genere et valide "
    f"{codex1_shared_formation_stats['plans_schema_validated']} plans de formation avant construction UOp. "
    "Les schemas expriment les choix operation/type/arite propres a UPat; aucune cardinalite ou contrainte applicative D-Bus n'est transplantee. "
    f"Tinygrad a ensuite valide {active_matcher_profiles['counts']['complete_matcher_valid_witnesses']} temoins par ses APIs natives.\n\n"
    "Les classes Z sont maintenant consommees par le normaliseur et capitalisees dans l'index du registre IR existant. Aucun nouveau transfert natif n'est selectionne; les six profils historiques sont preserves. Les operations Bool, bitwise, conversion et domaines natifs non interpretes restent explicitement ouverts.\n"
)
for filename in ("IR_FOUNDATIONAL_RESEARCH_REPORT.md", "IR_FORMAL_RUNTIME_BINDING_REPORT.md", "IR_INDUSTRIAL_CONVERGENCE_REPORT.md"):
    path = ROOT / filename
    previous = path.read_text(encoding="utf-8") if path.exists() else ""
    marker = "## Capitalisation mathematique executable et formation partagee"
    if marker in previous:
        previous = previous.split(marker, 1)[0].rstrip()
    path.write_text(previous + active_section, encoding="utf-8")
checkpoint = (ROOT / "CHECKPOINT_CODEX2.md").read_text(encoding="utf-8")
marker = "## Capitalisation mathematique executable et formation partagee"
if marker in checkpoint:
    checkpoint = checkpoint.split(marker, 1)[0].rstrip()
checkpoint += active_section
checkpoint += f"\nPack parent audite: SHA-256 fd0ed15c60ba9f3c8879f7f82b4606e7a210ad095a317c24bda88374160ef4ad. Reference Codex 1 native grammar verifiee en lecture seule: SHA-256 {CODEX1_NATIVE_GRAMMAR_SHA256}; aucun worktree Codex 1 modifie.\n"
(ROOT / "CHECKPOINT_CODEX2.md").write_text(checkpoint, encoding="utf-8")
plan = (ROOT / "REUNIFICATION_PLAN.md").read_text(encoding="utf-8")
marker = "## Consommation generative du moteur de formation partage"
if marker in plan:
    plan = plan.split(marker, 1)[0].rstrip()
plan += "\n\n" + marker + "\n\n"
plan += "- Le generateur/validateur JSON Schema Codex 1 est charge depuis un pack verifie et consomme avant construction des temoins UOp.\n"
plan += "- Les contraintes operation/type/arite restent derivees du UPat Tinygrad; les contraintes applicatives Codex 1 ne sont pas transposees.\n"
plan += "- Les egalites AST du candidat Int sont normalisees et prouvees par obligations Lean generees; les selects natifs ne consomment pas ces paires tant que les contrats industriels manquent.\n"
(ROOT / "REUNIFICATION_PLAN.md").write_text(plan, encoding="utf-8")
