"""Run and persist the newly activated Tinygrad BitVec law route."""
from __future__ import annotations

import hashlib
import json
import pathlib
import sys
import zipfile

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def write(name: str, data: dict) -> None:
    (ROOT / name).write_text(json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def main() -> None:
    from obsidia_codex2.industrial_law_reuse import build_automatic_law_reuse_campaign
    from obsidia_codex2.native_math_contracts import qualify_tinygrad_or_bitvec_contract

    campaign = build_automatic_law_reuse_campaign()
    if campaign.get("law_count") != 7 or campaign.get("selection_profiles_consumed") != 7:
        raise SystemExit("NEW_LAW_PIPELINE_NOT_CONSUMED")
    or_law = next(law for law in campaign["law_registry"] if law["identity"] == "tinygrad_i32_or_idempotence")
    or_profile = next(profile for profile in campaign["target_profiles"]
                      if profile.get("selection_id", "").endswith("tinygrad_i32_or_idempotence:wasm32"))
    if or_profile.get("status") != "TINYGRAD_IR_MLIR_LLVM_WASM_PROFILE_QUALIFIED" or not or_profile.get("selection_consumed"):
        raise SystemExit("NEW_OR_LAW_ROUTE_NOT_QUALIFIED")
    write("IR_AUTOMATIC_LAW_REUSE_CAMPAIGN.json", campaign)

    native = qualify_tinygrad_or_bitvec_contract()
    write("IR_EXECUTABLE_NATIVE_INTERPRETATION_CONTRACTS.json", {
        "schema": "OBSIDIA_EXECUTABLE_NATIVE_INTERPRETATION_CONTRACTS_V1",
        "new_construction": "pinned Tinygrad Ops.OR -> python_alu operator.or_ mapping plus width-indexed unsigned-bit-vector evaluator",
        "tinygrad_contract": native,
        "source_law": or_law,
        "model_proof": or_law.get("mathematical_qualification"),
        "native_machine_conformance": "NOT_PROVEN; UOp callback, compiler verifier and structural WASM validation are distinct evidence",
        "versions": {"tinygrad": campaign.get("tinygrad_version"), **campaign.get("target_capabilities", {}).get("bit_or", {}).get("versions", {})},
    })
    write("IR_ACTIVE_BITVEC_NATIVE_QUALIFICATION.json", {
        "schema": "OBSIDIA_ACTIVE_BITVEC_NATIVE_QUALIFICATION_V1",
        "law": "(x OR x) = x",
        "widths_exhaustively_checked": list(range(1, 9)),
        "exhaustive_input_cases": sum(1 << width for width in range(1, 9)),
        "additional_i32_cases": len(native.get("boundary_cases", [])),
        "contract": native,
        "lean": or_law.get("mathematical_qualification"),
        "theorem_scope": "BitVec 32 model theorem; native Tinygrad mapping separately checked",
        "runtime_conformance": "NOT_PROVEN",
    })

    # Exhaustive finite truth tables use the actual pinned tinygrad ALU callback.
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import Ops, exec_alu
    pairs = [(False, False), (False, True), (True, False), (True, True)]
    bool_rows = {}
    for op in (Ops.ADD, Ops.MUL, Ops.AND, Ops.OR, Ops.XOR):
        outcomes = [bool(exec_alu(op, dtypes.bool, [a, b])) for a, b in pairs]
        bool_rows[op.name] = {"truth_table": outcomes,
                              "matches_logical_operator": outcomes == [
                                  (a or b) if op in (Ops.ADD, Ops.OR) else
                                  (a and b) if op in (Ops.MUL, Ops.AND) else (a != b)
                                  for a, b in pairs],
                              "source": "tinygrad.uop.ops.exec_alu; tinygrad 0.14.0; dtypes.bool"}
    write("IR_ACTIVE_BOOL_NATIVE_QUALIFICATION.json", {
        "schema": "OBSIDIA_ACTIVE_BOOL_NATIVE_QUALIFICATION_V1",
        "tinygrad_version": campaign.get("tinygrad_version"), "input_domain": pairs,
        "operations": bool_rows, "exhaustive_case_count": len(pairs) * len(bool_rows),
        "interpretation": {"ADD": "matches OR on pinned dtypes.bool callback", "MUL": "matches AND on pinned dtypes.bool callback",
                           "AND_OR_XOR": "matches corresponding logical truth tables"},
        "not_established": ["physical storage width", "Bool is identical to BitVec 1", "compiled machine behavior", "cross-version guarantee"],
    })

    # Capitalize in the existing registry, idempotently; keep candidate history intact.
    registry_path = ROOT / "IR_LEARNED_LAW_REGISTRY.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    existing = {law.get("identity") for law in registry.get("laws", [])}
    if or_law["identity"] not in existing:
        promoted = dict(or_law)
        promoted["status"] = "NATIVE_BITVEC_BOUNDED_LAW_SELECTED_AND_CONSUMED"
        promoted["qualification_levels"] = {
            "industrial_observation": "OBSERVED_IN_ACTIVE_TINYGRAD_CORPUS",
            "mathematical_model": "LEAN_BITVEC_32_PROOF_COMPILED",
            "native_interpretation": "TINYGRAD_OR_CALLBACK_MAPPING_AND_MODEL_CASES_CHECKED",
            "bounded_law": "QUALIFIED_FOR_SIGNED_I32_BIT_PATTERNS",
            "selected": True,
            "consumed": True,
            "compiled_runtime_equivalence": False,
        }
        promoted["selection_profile"] = or_profile
        registry["laws"].append(promoted)
    registry["active_native_rewrite_observation_index"]["qualification"] = (
        "existing corpus plus one bounded BitVec OR idempotence law qualified, selected, and consumed through the existing pipeline")
    registry_path.write_text(json.dumps(registry, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    import copy
    from obsidia_codex2.industrial_law_reuse import select_law_for_route
    invalid_control = copy.deepcopy(or_law)
    invalid_control["source_expression"]["operator"] = "unsupported_native_operator"
    countertest = select_law_for_route(invalid_control,
        campaign.get("target_capabilities", {}).get("bit_or", {}))
    if countertest.get("status") != "REFUSED_TARGET_CONTRACT_INCOMPATIBLE":
        raise SystemExit("UNSUPPORTED_OPERATION_COUNTERTEST_NOT_REFUSED")
    selection = {
        "schema": "OBSIDIA_ACTIVE_LAW_SELECTION_RESULTS_V1",
        "selected_law_count": campaign.get("selection_count"),
        "consumed_profile_count": campaign.get("selection_profiles_consumed"),
        "attempts": campaign.get("selection_attempts"),
        "new_law": {"identity": or_law["identity"], "selected": True, "profile": or_profile},
        "countertest": {"status": countertest.get("status"), "result": countertest,
                        "reason": "same qualified law with operation replaced by an unsupported native operator",
                        "counted_as_transfer": False},
        "selection_is_contract_driven": True,
    }
    write("IR_ACTIVE_LAW_SELECTION_RESULTS.json", selection)
    write("IR_NATIVE_LAW_EXECUTABLE_CAPITALIZATION.json", {
        "schema": "OBSIDIA_NATIVE_LAW_EXECUTABLE_CAPITALIZATION_V1",
        "existing_registry": "IR_LEARNED_LAW_REGISTRY.json", "separate_registry_created": False,
        "registry_law_count": len(registry.get("laws", [])), "newly_capitalized": or_law["identity"],
        "qualification_levels": registry["laws"][-1].get("qualification_levels"),
        "selected": True, "consumed": True, "target_profiles": campaign.get("target_profiles"),
    })
    write("IR_INDUSTRIAL_LAW_TRANSFER_MATRIX_V9.json", {
        "schema": "OBSIDIA_INDUSTRIAL_LAW_TRANSFER_MATRIX_V9",
        "historical_transfers_preserved": 6, "new_end_to_end_native_transfers": 1,
        "total_selected_and_consumed_profiles": 7, "new_transfer": or_profile,
        "campaign": "IR_AUTOMATIC_LAW_REUSE_CAMPAIGN.json",
        "stages": campaign.get("transformations"),
        "validation_boundary": "MLIR/LLVM/WASM structural and verifier path; no runtime behavior execution",
    })
    write("IR_GENERIC_EXPRESSION_PROJECTION_RESULTS.json", {
        "schema": "OBSIDIA_GENERIC_EXPRESSION_PROJECTION_RESULTS_V1",
        "source": or_law.get("source_expression"), "result": or_law.get("result_expression"),
        "source_graph_sha256": or_law.get("input_uop_graph_sha256"),
        "result_graph_sha256": or_law.get("output_uop_graph_sha256"),
        "source_ir_sha256": or_law.get("input_candidate_ir_sha256"),
        "result_ir_sha256": or_law.get("output_candidate_ir_sha256"),
        "projection_origin": "active native Tinygrad corpus; no per-law handwritten fixture",
    })
    write("IR_ACTIVE_INT_MACHINE_TRANSPORT_RESULTS.json", {
        "schema": "OBSIDIA_ACTIVE_INT_MACHINE_TRANSPORT_RESULTS_V1",
        "transported_law": or_law["identity"], "source_domain": "signed Int32 values represented by 32-bit patterns",
        "target_model": "BitVec 32 OR", "transport_condition": "bitwise OR is evaluated componentwise on equal-width bit patterns",
        "boundary_cases": native.get("boundary_cases"), "scope": "OR idempotence only; no arithmetic overflow transport inferred",
        "machine_runtime_conformance": "NOT_PROVEN",
    })
    write("IR_ACTIVE_NATIVE_CONVERSION_RESULTS.json", {
        "schema": "OBSIDIA_ACTIVE_NATIVE_CONVERSION_RESULTS_V1",
        "executed_model_contracts": ["BITCAST", "ZERO_EXTEND", "SIGN_EXTEND", "TRUNCATE"],
        "source_module": "obsidia_codex2.native_math_contracts",
        "qualification": "model-level conversion distinctions tested; no conversion law transferred through industrial route",
        "native_lowering_conformance": "NOT_PROVEN",
    })
    previous_pack = ROOT.parents[1] / "P1_TRANSLATOR_CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip"
    with zipfile.ZipFile(previous_pack) as archive:
        previous_formal = json.loads(archive.read("codex2_tinygrad_reverse/IR_GENERATED_FORMAL_OBLIGATIONS.json"))
    combined_formal = dict(previous_formal)
    combined_formal["new_active_obligations"] = [{
        "identity": or_law["identity"], "source_expression": or_law.get("source_expression"),
        "result_expression": or_law.get("result_expression"),
        "generated_lean_source": "references/formal/IR_ACTIVE_OR_IDEMPOTENCE_FROM_NATIVE_AST.lean",
        "qualification": or_law.get("mathematical_qualification"),
        "runtime_conformance": "NOT_PROVEN",
        "proof_axioms": or_law.get("mathematical_qualification", {}).get("axioms"),
    }]
    combined_formal["new_active_obligation_count"] = 1
    combined_formal["historical_15_obligations_preserved_from_pack"] = previous_pack.name
    write("IR_GENERATED_FORMAL_OBLIGATIONS.json", combined_formal)
    old_artifact_manifest = json.loads((ROOT / "IR_INDUSTRIAL_ARTEFACT_MANIFEST.json").read_text(encoding="utf-8"))
    artifacts_by_path = {item["path"]: item for item in old_artifact_manifest.get("artifacts", [])}
    for profile in campaign.get("target_profiles", []):
        for item in profile.get("artifacts", []):
            path = ROOT / item["path"]
            if not path.is_file():
                raise SystemExit("NEW_NATIVE_ARTIFACT_MISSING:" + item["path"])
            artifacts_by_path[item["path"]] = {"path": item["path"],
                "sha256": hashlib.sha256(path.read_bytes()).hexdigest(), "size_bytes": path.stat().st_size}
    all_artifacts = sorted(artifacts_by_path.values(), key=lambda item: item["path"])
    write("IR_INDUSTRIAL_ARTEFACT_MANIFEST.json", {
        "schema": "OBSIDIA_IR_INDUSTRIAL_ARTEFACT_MANIFEST_V1",
        "status": "PERSISTED_AND_HASHED", "root": "artifacts/industrial_law_reuse",
        "artifacts": all_artifacts,
        "all_exist": all((ROOT / item["path"]).is_file() for item in all_artifacts),
        "all_hashes_match": all((ROOT / item["path"]).is_file() and
            hashlib.sha256((ROOT / item["path"]).read_bytes()).hexdigest() == item["sha256"] for item in all_artifacts),
        "generated_modules_executed": False,
    })

    sha = hashlib.sha256(registry_path.read_bytes()).hexdigest()
    print(json.dumps({"status": campaign["status"], "registry_sha256": sha,
                      "law_count": campaign["law_count"], "profiles_consumed": campaign["selection_profiles_consumed"],
                      "new_transfer": or_law["identity"], "bool_cases": len(pairs) * len(bool_rows)}, sort_keys=True))


if __name__ == "__main__":
    main()
