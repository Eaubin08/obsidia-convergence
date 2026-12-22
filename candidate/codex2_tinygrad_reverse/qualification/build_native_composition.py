"""Select and execute a bounded composition from the qualified law contract."""
from __future__ import annotations

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> None:
    from obsidia_codex2.binary_representation import (
        QualificationEvidence, RepresentationType, TransformLaw, compose,
    )
    campaign = json.loads((ROOT / "IR_AUTOMATIC_LAW_REUSE_CAMPAIGN.json").read_text(encoding="utf-8"))
    law = next(item for item in campaign["law_registry"] if item["identity"] == "tinygrad_i32_or_idempotence")
    proof = law["mathematical_qualification"]
    if proof.get("status") != "BITVEC_MODEL_PROOF_AND_TINYGRAD_MAPPING_PASS":
        raise SystemExit("COMPOSITION_INPUT_LAW_NOT_QUALIFIED")
    evidence = QualificationEvidence("MATHEMATICAL_DEFINITION", "BitVec 32 OR self idempotence",
                                     "references/formal/IR_ACTIVE_OR_IDEMPOTENCE_FROM_NATIVE_AST.lean",
                                     6, "Lean 4.36.0 BitVec 32", "FORMAL_MODEL_COMPILED")
    bitvec32 = RepresentationType("bitvector", "BitVec32", 32, False, "modulo-2^32")
    first = TransformLaw("TINYGRAD_OR_SELF_STAGE_1", "BitVec32", "BitVec32", (), (), (), (),
                         "Tinygrad active corpus OR-self projection", "BOUNDED_QUALIFIED",
                         lambda bits: bits | bits, domain_type=bitvec32, codomain_type=bitvec32,
                         qualification_evidence=(evidence,))
    second = TransformLaw("TINYGRAD_OR_SELF_STAGE_2", "BitVec32", "BitVec32", (), (), (), (),
                          "same selected bounded OR-self contract, composed after stage 1", "BOUNDED_QUALIFIED",
                          lambda bits: bits | bits, domain_type=bitvec32, codomain_type=bitvec32,
                          qualification_evidence=(evidence,))
    composed = compose(first, second)
    if composed.status != "COMPOSITION_CONTRACTS_PROVEN_BOUNDED":
        raise SystemExit("QUALIFIED_LAW_COMPOSITION_NOT_SELECTED")
    boundary_inputs = [0, 1, (1 << 31), (1 << 32) - 1]
    results = [{"input_bits": value, "output_bits": composed.apply(value),
                "invariant_preserved": composed.apply(value) == value} for value in boundary_inputs]
    if not all(row["invariant_preserved"] for row in results):
        raise SystemExit("COMPOSED_LAW_BOUNDARY_REPLAY_FAILED")
    # A same-width but different representation family is a negative selector control.
    incompatible = TransformLaw("WRONG_DOMAIN", "Int32", "Int32", (), (), (), (), "negative control",
                                "CANDIDATE", lambda value: value,
                                domain_type=RepresentationType("integer", "Int32", 32, True),
                                codomain_type=RepresentationType("integer", "Int32", 32, True),
                                qualification_evidence=(evidence,))
    refused = compose(first, incompatible)
    result = {
        "schema": "OBSIDIA_NATIVE_MATHEMATICAL_COMPOSITION_RESULTS_V1",
        "selection_source": "existing TransformLaw/RepresentationType/compose contracts",
        "component_law": law["identity"], "composition_status": composed.status,
        "components_in_order": list(composed.components), "compatibility": composed.compatibility,
        "boundary_replay": results,
        "negative_control": {"status": refused.status, "reason": refused.compatibility},
        "composition_count": 1,
        "semantic_scope": "bounded BitVec32 OR-self composition; mapping/model contract only",
        "native_runtime_execution": False,
        "source_proof": proof,
    }
    (ROOT / "IR_NATIVE_MATHEMATICAL_COMPOSITION_RESULTS.json").write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps({"status": composed.status, "negative": refused.status,
                      "checks": len(results), "all_preserved": all(row["invariant_preserved"] for row in results)}, sort_keys=True))


if __name__ == "__main__":
    main()
