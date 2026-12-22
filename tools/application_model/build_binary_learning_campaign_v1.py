from __future__ import annotations

import json
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
OUT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_IR_BINARY_MATH_LEARNING_20261215"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RUNTIME))

import obsidia_ir_candidate_grammar_v1 as grammar
import obsidia_ir_relation_algebra_candidate_v1 as relation_algebra
from obsidia_ir_model_comparison_v1 import run_model_comparison
from obsidia_representation_learning_v1 import run_learning_demonstrator
from obsidia_binary_representation_v1 import (decode_unsigned_bits, encode_float, encode_integer,
                                             encode_text, encode_unsigned_bits, pack_lsb_bits_to_octets)


def dump(name: str, obj: object) -> None:
    (OUT / name).write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


learning = run_learning_demonstrator()
coverage = grammar.historical_token_grammar_coverage()
float32 = encode_float(0.1, 32, byteorder="little")
int32 = encode_integer(-1, 32, signed=True, byteorder="little")
utf8 = encode_text("Obsidia λ🙂")
u8_exact = all(decode_unsigned_bits(encode_unsigned_bits(value, 8)) == value
               and pack_lsb_bits_to_octets(encode_unsigned_bits(value, 8)) == value.to_bytes(1, "little")
               for value in range(256))

dump("IR_BINARY_REPRESENTATION_MATRIX.json", {
    "schema": "P1_IR_BINARY_REPRESENTATION_MATRIX_V1", "status": "BOUNDED_PROFILES_ONLY",
    "levels": [
        {"id": "B0", "space": "finite bit sequences", "mathematical_carrier": "{0,1}^n",
         "current_evidence": "IR candidate serializers use bytes for canonical JSON; no universal bit parser claimed",
         "status": "DEFINED_NOT_UNIVERSALLY_QUALIFIED"},
        {"id": "B1", "space": "octets", "mathematical_carrier": "{0,...,255}^n",
         "current_evidence": "little-endian bit packing compared with Python bytes for all 256 u8 values",
         "status": "EXHAUSTIVE_U8_PROFILE_PASS", "u8_values_checked": 256, "u8_law": u8_exact},
        {"id": "B2", "space": "numeric and symbolic encodings", "status": "PROFILED",
         "profiles": [
             {"family": "signed integer", "profile": "i32 little-endian two's complement", "status": "BOUNDARY_AND_VECTOR_TESTED",
              "sample_hex_for_minus_one": int32.encoded_hex, "laws": ["range -2^31 <= x < 2^31", "decode(encode(x))=x in profile"]},
             {"family": "IEEE floating point", "profile": "binary32 little-endian finite", "status": "SAMPLE_TESTED_WITH_ROUNDING_ACCOUNTED",
              "sample_hex_for_0.1": float32.encoded_hex, "law": "value may round when encoded at target width"},
             {"family": "Unicode text", "profile": "strict UTF-8 without normalization", "status": "MULTI_VECTOR_TESTED",
              "sample_hex": utf8.encoded_hex, "law": "decode(encode(s))=s for accepted scalar sequences"},
             {"family": "boolean", "profile": "native-tree scalar typing", "status": "STRUCTURE_TYPED_ONLY",
              "binary_encoding": "not asserted without a named wire contract"}
         ]},
        {"id": "B3", "space": "types and values", "status": "CANDIDATE_TYPED_GRAMMAR",
         "evidence": "strict scalar native_value/type consistency; candidate recursive TypeExpr"},
        {"id": "B4", "space": "structures and relations", "status": "FINITE_JSON_TREE_ROUNDTRIP_TESTED",
         "evidence": "explicit record/array/scalar terms, scoped member identities and CONTAINS relations"},
        {"id": "B5", "space": "objects and operations", "status": "CANDIDATE_RULES_AND_COUNTERTESTS",
         "evidence": "typed operator descriptors; declared versus observed epistemic phases remain separate"},
        {"id": "B6", "space": "compositions and transformations", "status": "TWO_CODEC_COMPOSITIONS_EXECUTED",
         "evidence": "signed-i32 encode/decode and strict UTF-8 encode/decode; seam and losses tested"},
        {"id": "B7", "space": "application representations", "status": "HISTORICAL_CORPUS_REFERENCED_NOT_REQUALIFIED",
         "evidence": "COM, WinRT, GObject/GI, ETW and D-Bus descriptions retained with source-specific limits"}
    ],
    "interpretation_warning": "Bits alone do not determine the type, ABI, encoding, address space or meaning.",
    "counts_from_historical_corpus": {"raw_descriptors_reported": 137804, "grouped_forms_reported": 10745,
                                      "these_are_not_unique_qualified_capabilities": True}
})

dump("IR_REPRESENTATION_SPACE_CANDIDATE.json", {
    "schema": "P1_IR_REPRESENTATION_SPACE_CANDIDATE_V1", "status": "CANDIDATE_NOT_CANONICAL",
    "space_definition": {"support": "finite bits or native typed structures", "interpretation_parameters":
        ["type", "encoding", "architecture", "format", "context", "contract", "constraints", "address space"],
        "not_every_space_uses_every_dimension": True},
    "spaces": ["BIT_SEQUENCE", "OCTET_SEQUENCE", "TYPED_SCALAR", "TYPED_COMPOSITE", "SYNTAX_TREE",
               "RELATIONAL_GRAPH", "OPERATIONAL_GRAPH", "APPLICATION_CONTRACT", "OBSERVED_TRACE"],
    "cross_space_identity": "requires named fidelity contract; equal bytes or labels are insufficient"
})

dump("IR_REPRESENTATION_FORMATION_RULES.json", {
    "schema": "P1_IR_REPRESENTATION_FORMATION_RULES_V1", "status": "CANDIDATE_RULES",
    "rules": [
        {"id": "FORM-SCOPED-IDENTITY", "domain": "identity", "rule": "scope and local_id are nonempty strings; uniqueness is within scope", "status": "IMPLEMENTED_TESTED"},
        {"id": "FORM-RECURSIVE-TYPE", "domain": "TypeExpr", "rule": "constructor arity, dimensions and cardinalities obey type-kind constraints", "status": "IMPLEMENTED_TESTED"},
        {"id": "FORM-ATOM-TYPING", "domain": "native scalar", "rule": "native atom kind must agree with scalar type", "status": "IMPLEMENTED_TESTED"},
        {"id": "FORM-OPERATOR-ARGS", "domain": "operator", "rule": "positions are contiguous and profile-specific arity/modes apply", "status": "PARTIAL_PROFILE_RULES"},
        {"id": "FORM-ARITHMETIC-ADD-SUB", "domain": "operator", "rule": "exactly two IN operands; arbitrary precision integer only; explicit matching result type; effects restricted", "status": "CANDIDATE_PROFILE_TESTED; bounded integer overflow and floating point unqualified"},
        {"id": "FORM-RELATION-DOMAIN", "domain": "relation", "rule": "relation endpoints satisfy relation-specific source and target sorts", "status": "IMPLEMENTED_TESTED"},
        {"id": "FORM-UTF8-STRICT", "domain": "text codec", "rule": "reject invalid Unicode scalar input and invalid byte sequences; no normalization", "status": "PROFILE_QUALIFIED_FOR_TEST_VECTORS"},
        {"id": "FORM-I32", "domain": "integer codec", "rule": "width, signedness and byte order determine range and encoding", "status": "BOUNDARY_AND_VECTOR_TESTED"}
    ], "invalid_forms_are_rejected_not_repaired": True
})

dump("IR_TRANSFORMATION_LAWS_CANDIDATE.json", {
    "schema": "P1_IR_TRANSFORMATION_LAWS_CANDIDATE_V1", "status": "CONTRACT_EXTRACTED_BOUNDED_PROFILES",
    "laws": [
        {"id": "python-i32le-encode", "source": "VALUE:SIGNED_I32", "target": "BINARY:OCTETS_4_LE", "inverse": "python-i32le-decode", "evidence": "Python int.to_bytes", "losses": []},
        {"id": "python-i32le-decode", "source": "BINARY:OCTETS_4_LE", "target": "VALUE:SIGNED_I32", "inverse": "python-i32le-encode", "evidence": "Python int.from_bytes", "losses": []},
        {"id": "python-utf8-encode-strict", "source": "VALUE:UNICODE_SCALAR_SEQUENCE", "target": "BINARY:UTF8_OCTETS", "inverse": "python-utf8-decode-strict", "evidence": "Python str.encode strict", "losses": []},
        {"id": "ieee-binary32", "source": "VALUE:PYTHON_FLOAT", "target": "BINARY:IEEE754_BINARY32", "inverse": "decode_float", "evidence": "Python struct native codec", "losses": ["precision rounding may occur"]}
    ],
    "rule_origin_distinctions": ["NATIVE_CONTRACT", "SOURCE_CODE", "EMPIRICAL_PROFILE", "DERIVED_COMPOSITION", "HYPOTHESIS"]
})

dump("IR_TRANSFORMATION_COMPOSITION_RESULTS.json", {
    "schema": "P1_IR_TRANSFORMATION_COMPOSITION_RESULTS_V1", "results": learning["reused_compositions"],
    "positive_and_negative_profiles": learning["counterexamples"],
    "composition_seam_check": "exact source/target space match required",
    "preconditions": "downstream preconditions are retained as seam obligations; not silently discharged",
    "losses": "ordered deduplicated union; a loss is never canceled without an explicit inverse proof",
    "universal_composition_claimed": False
})

dump("IR_INVARIANT_RESEARCH.json", {
    "schema": "P1_IR_INVARIANT_RESEARCH_V1", "status": "BOUNDED",
    "invariants": [
        {"profile": "u8 bit/octet map", "invariant": "decode(encode(x))=x and packed octet equals Python little-endian byte", "status": "all 256 values exhaustively tested"},
        {"profile": "i32 encode/decode", "invariant": "integer value and four octets", "status": "finite-boundary-and-vector-tests"},
        {"profile": "strict UTF-8", "invariant": "Unicode scalar sequence and exact octets on accepted inputs", "status": "finite-vectors"},
        {"profile": "binary32", "invariant": "encoded bytes decode to rounded binary32 value", "status": "single-rounded-sample-plus-struct-profile"},
        {"profile": "relation algebra", "invariant": "derivation preserves edge kinds via explicit rule; never promotes order to cause", "status": "candidate-countertest"}
    ],
    "not_claimed": ["all COM/WinRT fields", "all protocol encodings", "all floating point payloads", "behavioral equivalence"]
})

dump("IR_EQUIVALENCE_CONTRACTS.json", {
    "schema": "P1_IR_EQUIVALENCE_CONTRACTS_V1", "status": "SCOPED_CANDIDATE",
    "classes": [
        {"name": "BINARY_IDENTITY", "criterion": "exact byte sequence equality"},
        {"name": "VALUE_ROUNDTRIP", "criterion": "decode(encode(x)) equals x under named profile and accepted domain"},
        {"name": "STRUCTURAL", "criterion": "same typed constructors, identities and typed relations"},
        {"name": "RELATIONAL", "criterion": "same relation graph under declared identity mapping"},
        {"name": "OPERATIONAL", "criterion": "same operations and signatures under a named contract"},
        {"name": "BEHAVIORAL", "criterion": "not established by current binary/grammar tests"}
    ], "equivalence_is_never_inferred_from_matching_labels_alone": True
})

dump("IR_INFORMATION_LOSS_MATRIX.json", {
    "schema": "P1_IR_INFORMATION_LOSS_MATRIX_V1", "profiles": [
        {"profile": "signed i32 bytes", "losses": [], "conditions": ["exact width", "signedness", "endianness known"]},
        {"profile": "float to IEEE binary32", "losses": ["source precision rounding"], "conditions": ["finite values tested", "NaN payload behavior excluded"]},
        {"profile": "strict UTF-8", "losses": [], "conditions": ["no Unicode normalization", "strict codec"]},
        {"profile": "historical graph projection", "losses": ["native runtime behavior", "unmapped native extensions"], "conditions": ["candidate grammar only"]},
        {"profile": "D-Bus introspection reconstruction", "losses": ["XML lexical details may differ"], "conditions": ["profile-specific contract reconstruction; native parse acceptance previously tested"]}
    ], "source_copy_is_not_counted_as_intrinsic_inverse": True
})

dump("IR_REVERSE_RECONSTRUCTION_CONTRACTS.json", {
    "schema": "P1_IR_REVERSE_RECONSTRUCTION_CONTRACTS_V1", "classes": [
        {"class": "EXACT_BINARY_INVERSE", "profile": "i32 fixed-width bytes", "requires": ["width", "signedness", "endianness"], "status": "bounded"},
        {"class": "VALUE_INVERSE", "profile": "strict UTF-8", "requires": ["valid UTF-8", "strict decoding"], "status": "bounded"},
        {"class": "ROUNDED_VALUE_RECONSTRUCTION", "profile": "binary32", "requires": ["target bytes"], "status": "not inverse to arbitrary Python float"},
        {"class": "STRUCTURAL_RECONSTRUCTION", "profile": "native JSON-compatible tree graph", "requires": ["typed terms and CONTAINS edges"], "status": "previous finite fixture tests"},
        {"class": "SOURCE_RESTORATION", "profile": "none", "requires": ["preserved source"], "status": "not counted as inverse"}
    ]
})

dump("IR_LEARNED_RULES_PROVENANCE.json", {"schema": "P1_IR_LEARNED_RULES_PROVENANCE_V1", **learning,
     "rule_origins_are_not_inferred": True, "learning_autonomy_claimed": False})
dump("IR_STRUCTURAL_LEARNING_DEMONSTRATOR.json", learning)
dump("IR_HISTORICAL_TOKEN_GRAMMAR_COVERAGE.json", coverage)
dump("IR_OPERATOR_SEMANTICS_CANDIDATE.json", {
    "schema": "P1_IR_OPERATOR_SEMANTICS_CANDIDATE_V1", "status": "NARROW_PROFILES_ONLY",
    "operators": [
        {"operator": "ADD", "token": "VALUE", "profile": "arbitrary-precision integer only; bounded integer overflow and floating-point rules remain unresolved", "arity": 2, "modes": ["IN", "IN"], "result": "exact same TypeExpr", "effects": ["none", "MAY_RAISE"], "status": "candidate formation rule"},
        {"operator": "SUB", "token": "VALUE", "profile": "arbitrary-precision integer only; bounded integer overflow and floating-point rules remain unresolved", "arity": 2, "modes": ["IN", "IN"], "result": "exact same TypeExpr", "effects": ["none", "MAY_RAISE"], "status": "candidate formation rule"},
        {"operator": "PROPERTY_READ", "token": "READ", "status": "signature/profile incomplete"},
        {"operator": "PROPERTY_WRITE", "token": "WRITE", "status": "target-value type equality candidate, setter effect semantics open"},
        {"operator": "ALLOCATION/DESTRUCTION", "token": "STATE", "status": "lifecycle/effects model partial"},
        {"operator": "ASYNC_START/COMPLETION", "token": "CALL/RETURN/EVENT", "status": "completion link candidate; runtime profile open"},
        {"operator": "DOCUMENT_TRANSFORM", "token": "VALUE/WRITE", "status": "transformation contracts required"}
    ], "name_alone_does_not_determine_semantics": True, "not_every_operation_is_a_call": True
})
dump("IR_RELATION_COMPOSITION_CANDIDATE.json", {
    "schema": "P1_IR_RELATION_COMPOSITION_CANDIDATE_V1", "rules": relation_algebra.candidate_rules(),
    "prohibitions": ["CAUSES is not inferred by generic composition", "ORDERED_AFTER never upgrades to CAUSES",
                     "REFERENCES composition is undefined by default", "EQUIVALENT_TO requires same fidelity scope"],
    "composition_results_are_candidates_not_observed_edges": True
})
dump("IR_MODEL_COMPLEXITY_COMPARISON.json", {
    "schema": "P1_IR_MODEL_COMPLEXITY_COMPARISON_V1", "status": "FINITE_CASE_COMPARISON",
    "models": [
        {"model": "A", "alphabet": 12, "grammar": "historical contracts recoverable in available corpus", "result": "baseline not fully executable for all cases; gaps in proof surface"},
        {"model": "B", "alphabet": 12, "grammar": "9 term sorts, 10 type constructors, 16 operator kinds, 20 relation kinds; selected laws now validated", "result": "most expressive currently executable model; complexity moved into grammar and profiles"},
        {"model": "C", "alphabet": "12 + isolated candidate tokens", "grammar": "no complete token semantics or fair full implementation", "result": "documentation/model thought experiment only; not fairly scored"}
    ], "complexity_dimensions": ["grammar productions", "type constructors", "relation laws", "validation rules", "term count", "test cost", "reverse loss obligations"],
    "no_global_minimality_claim": True,
    "executable_probes": run_model_comparison()
})
dump("IR_NATIVE_ROUNDTRIP_RESULTS.json", {
    "schema": "P1_IR_NATIVE_ROUNDTRIP_RESULTS_V1", "learning": learning,
    "specific_codec_profiles_executed_by_campaign_tests": ["all u8 bit values and octet packing", "signed i32 little endian", "strict UTF-8", "finite IEEE binary32 sample"],
    "other_historical_results": ["JSON-compatible native tree graph structural roundtrip", "D-Bus introspection reconstruction accepted by Gio in prior campaign"],
    "model_A_B_C_executable_probes": run_model_comparison(),
    "raw_DBus_message_binary_roundtrip_executed": False,
    "COM_WinRT_ETW_raw_binary_roundtrip_executed": False
})

(OUT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text("""# Formal model and runtime binding status\n\nThe added Lean 4.36 candidate proves complete roundtrip of a finite `CandidateTerm` record including identity, historical token, sort/category, epistemic phase, type key and source reference. It also proves type-seam rejection for composed signatures and list-based propagation associativity for loss records. The theorem output and `#print axioms` results are stored beside the Lean source.\n\nThese proofs concern the Lean model only. They do not prove Python adapter conformance, native ABI correctness, a raw byte layout, universal representation sufficiency, or runtime behavior. The Python side is connected only through bounded unit/integration test vectors and explicit profile identifiers. The earlier finite `bounded_term_roundtrip` theorem remains a projection of selected fields; the new complete descriptor theorem is separate and does not rewrite the historical theorem.\n\nLean toolchain: 4.36.0; strict `-DwarningAsError=true`; the new file compiles. The complete descriptor theorem and function composition theorem print no axioms; proposition/equality results may use Lean's standard `propext`. No `sorry` is used.\n""", encoding="utf-8")

(OUT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text("""# Binary representation and transformation learning — bounded campaign\n\n## Scope and evidence\n\nThis pass extends the existing candidate grammar and preserves the historical twelve-token alphabet. It adds finite codecs for signed integers, strict UTF-8 and IEEE binary32/64 samples; explicit formation checks; a partial relation-composition algebra; and a rule registry that checks typed seams, carries preconditions, intersects declared invariants, unions losses and retains evidence references. A bounded demonstrator extracts profiles from named Python standard-library contracts, runs multiple examples and counterexamples, then reuses encode/decode laws in compositions. This is contract extraction plus testing, not autonomous rule discovery.\n\nThe binary profile is not a universal interpretation: width, signedness, byte order, IEEE format, text encoding, normalization, ABI and schema are required context. The i32 and UTF-8 claims are limited to the named standard-library profiles and tested domain/boundaries. Binary32 explicitly reports rounding; NaNs and payload-preservation are outside the profile.\n\n## Historical industrial corpus\n\nThe prior campaign reported 137,804 raw descriptors and 10,745 grouped forms across COM, WinRT, GObject/GI and ETW. This pass uses those previous reports as a search corpus reference; it does not reread or requalify every descriptor. Those counts are not unique executable capabilities or fully qualified transformations. D-Bus contract reconstruction and Gio acceptance remain a separate structural profile; raw D-Bus message binary serialization was not added here.\n\n## Grammar and operators\n\nEvery historical token now has at least one candidate term-sort production, tested without changing the alphabet. ADD/SUB candidate formation is limited to two IN operands with identical supported numeric scalar types and an explicit matching result type. Equal types alone do not qualify arbitrary operations; string addition, unsupported operators, incompatible results and wrong arity are refused. Native names do not define meaning by themselves.\n\n## Relations and composition\n\nThe relation algebra composes a small set of explicit candidate rules for containment, inheritance, data dependency, control paths, order and equivalence in the same fidelity scope. It records derivation as a candidate, preserves both evidence lists and epistemic phases, and never derives causality from order. Other pairs, including generic reference composition, are refused. Composition preconditions remain seam obligations; no planner is claimed to discharge them automatically.\n\n## Learning loop demonstrated\n\nTwo codec families are exercised across multiple values, boundaries and invalid inputs. Their named native contracts are recorded with provenance, then their encoder/decoder pairs are reused through the candidate law registry. This demonstrates bounded rule reuse, not generalization beyond the declared profiles.\n\n## Formalization\n\nA separate Lean 4.36 file proves complete roundtrip of the finite candidate term descriptor, typed signature seam rejection, outer signature preservation and associative list propagation for loss labels. Strict compilation passes. The proof does not establish Python runtime conformance, actual binary byte encoding, universal sufficiency, or behavioral equivalence.\n\n## Remaining limits\n\nNo raw COM/WinRT/ETW binary layouts were reconstructed. WSLg/AT-SPI has no qualified controlled GTK application in this pass. The 137,804 corpus was not reprocessed. Model C remains an isolated thought model without full token semantics. No new primitive is proven irreducible; no minimality or universal sufficiency claim is made. Historical comparison and the independent Codex 2 pack are preserved by hash in the final evidence package.\n""", encoding="utf-8")

print(json.dumps({"output": str(OUT), "files_written": 18, "token_coverage": coverage["covered_count"],
                  "learning_status": learning["status"], "compositions": len(learning["reused_compositions"])}, indent=2))
