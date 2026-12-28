from __future__ import annotations

import hashlib
import json
import difflib
from pathlib import Path
import shutil
import sys
import xml.etree.ElementTree as ET
import zipfile
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
RUNTIME = ROOT / "assembly" / "g1_g2_runtime_v1"
OUT = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_IR_BINARY_MATH_LEARNING_20261215"
OUT.mkdir(parents=True, exist_ok=True)
sys.path.insert(0, str(RUNTIME))

from obsidia_ir_model_comparison_v1 import run_model_comparison
from obsidia_ir_candidate_grammar_v1 import historical_token_grammar_coverage

CHECKPOINT = ROOT / "P1_CONSOLIDATION" / "00_DIRECTION" / "CHECKPOINT_GLOBAL.json"
GLOBAL_MANIFEST = ROOT / "P1_CONSOLIDATION" / "06_SOURCES_ET_DEPENDANCES" / "SOURCE_MANIFEST.json"
CAPABILITY = ROOT / "P1_CONSOLIDATION" / "02_ARCHITECTURE" / "PRODUCT_1_CAPABILITY_MATRIX.md"
PREVIOUS_CAMPAIGN = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_IR_GRAMMAR_CONVERGENCE_20261215"
PREVIOUS_ZIP = ROOT / "P1_CONSOLIDATION" / "07_VALIDATION" / "P1_TRANSLATOR_CODEX1_IR_GRAMMAR_CONVERGENCE_20261215.zip"
CODEX2_ZIP = Path(r"C:\Users\User\Downloads\P1_TRANSLATOR_CODEX2_IR_SUFFICIENCY_INDUSTRIAL_REVERSE_CONVERGENCE_20261215.zip")
PREVIOUS_ZIP_SHA = "c342928801b51502f6bb602ec5ff84e0ad3bee597704b6740106e1b5bc5ce04c"
CODEX2_ZIP_SHA = "92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0"
JUNIT = OUT / "P1_IR_BINARY_MATH_CONSOLIDATED_JUNIT_20261215.xml"


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def dump(path: Path, value: object) -> None:
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def append_json_object(path: Path, additions: dict[str, object]) -> str:
    raw = path.read_bytes()
    bom = b"\xef\xbb\xbf" if raw.startswith(b"\xef\xbb\xbf") else b""
    body = raw[len(bom):]
    end = len(body.rstrip()) - 1
    if end < 0 or body[end:end + 1] != b"}":
        raise SystemExit(f"Expected a JSON object at {path}")
    parsed = json.loads(raw.decode("utf-8-sig"))
    if not isinstance(parsed, dict) or set(parsed).intersection(additions):
        raise SystemExit(f"JSON root shape or addendum key conflict at {path}")
    existing = body[:end].rstrip()
    separator = b"" if existing.endswith(b"{") else b"," 
    rendered_lines = json.dumps(additions, ensure_ascii=False, indent=2).splitlines()[1:-1]
    rendered = "\n".join(rendered_lines).encode("utf-8")
    insertion = separator + b"\n" + b"\n".join(b"  " + line for line in rendered.splitlines()) + b"\n"
    updated = bom + existing + insertion + body[end:]
    json.loads(updated.decode("utf-8-sig"))
    path.write_bytes(updated)
    return hashlib.sha256(updated).hexdigest()


def read_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8-sig"))


if sha(PREVIOUS_ZIP) != PREVIOUS_ZIP_SHA or sha(CODEX2_ZIP) != CODEX2_ZIP_SHA:
    raise SystemExit("Historical reference archive hash mismatch; refusing to finalize.")


# Re-run the artifact producer after tests have emitted the final JUnit.
import subprocess
subprocess.run([sys.executable, str(ROOT / "tools" / "application_model" / "build_binary_learning_campaign_v1.py")],
               cwd=ROOT, check=True, stdout=subprocess.PIPE, text=True, encoding="utf-8")

suite = ET.parse(JUNIT).getroot()
junit_suites = [element for element in suite.iter() if element.tag == "testsuite"]
if len(junit_suites) != 1:
    raise SystemExit("Expected one consolidated pytest JUnit testsuite")
counts = {key: int(junit_suites[0].attrib[key]) for key in ("tests", "errors", "failures", "skipped")}
if counts != {"tests": 185, "errors": 0, "failures": 0, "skipped": 0}:
    raise SystemExit(f"Unexpected final JUnit results: {counts}")

targeted = subprocess.run([sys.executable, "-m", "pytest",
                           "assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py",
                           "-q", "--junitxml=" + str(OUT / "P1_IR_BINARY_MATH_TARGETED_JUNIT_20261215.xml")],
                          cwd=ROOT, check=True, capture_output=True, text=True, encoding="utf-8")
if "20 passed" not in targeted.stdout:
    raise SystemExit(f"Unexpected targeted test result: {targeted.stdout}")

changed_source_paths = [
    "assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_binary_representation_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_relation_algebra_candidate_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_representation_learning_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_model_comparison_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py",
    "tools/application_model/build_binary_learning_campaign_v1.py",
    "tools/application_model/finalize_binary_learning_campaign_v1.py",
    "tools/application_model/package_binary_learning_campaign_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_application_model_discovery_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_translation_composition_v1.py",
    "assembly/g1_g2_runtime_v1/contracts/P1_APPLICATION_OPERATIONAL_IR_PROJECTION_CANDIDATE_V1.json",
    "assembly/g1_g2_runtime_v1/contracts/REVERSE_OS_INTERLANGUAGE_CANON_V1/evidence/reverse_os_interlanguage_canon_v1.json",
    "assembly/g1_g2_runtime_v1/tests/integration/test_application_model_discovery_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_l2_structural_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_operation_graph_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_structural_reverse_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_trace_and_os3_binding_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_sufficiency_research_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_translation_composition_v1.py",
    "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
    "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/P1_IR_BINARY_MATH_CONSOLIDATED_JUNIT_20261215.xml",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/P1_IR_BINARY_MATH_TARGETED_JUNIT_20261215.xml",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/formal/IR_REPRESENTATION_AND_COMPOSITION_V1.lean",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/formal/LEAN_STRICT_COMPILATION_AND_AXIOMS.txt",
]

# Preserve the independently deduplicated historical cases and comparison matrix.
for name in ("IR_DEDUPLICATED_COUNTEREXAMPLES.json",):
    shutil.copyfile(PREVIOUS_CAMPAIGN / name, OUT / name)
cross = read_json(PREVIOUS_CAMPAIGN / "IR_CROSS_CODEX_CONVERGENCE_MATRIX.json")
cross["same_corpus_executable_probes"] = run_model_comparison()
cross["codex2_archive_sha256_verified"] = "92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0"
cross["codex2_worktree_modified"] = False
cross["canonical_alphabet_changed"] = False
dump(OUT / "IR_CROSS_CODEX_CONVERGENCE_MATRIX.json", cross)

# Record the present completion status without erasing earlier F-01..F-12 provenance.
obligations = read_json(PREVIOUS_CAMPAIGN / "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json")
updates = {
    "F-01": "12/12 historical tokens have candidate term-sort productions; 20 targeted grammar tests and 185 consolidated tests pass; grammar remains candidate, not canon.",
    "F-02": "Scoped identity, recursive type formation and relation domains are implemented and covered by finite tests.",
    "F-03": "Named fidelity classes and profile loss records added; a general information-theoretic loss calculus remains open.",
    "F-04": "Lean complete descriptor roundtrip plus runtime bounded tests; no proof of Python adapter conformance.",
    "F-05": "JSON-compatible tree, strict UTF-8 and bounded integer profiles roundtrip; D-Bus contract accepted by Gio in prior campaign; broader inversion open.",
    "F-06": "Declaration, availability, invocation, observation and execution remain explicit phases; tests preserved.",
    "F-07": "Scoped identity, member-path consistency and duplicate identity countertests pass.",
    "F-08": "Native JSON tree is decomposed into typed terms; opaque-only claims remain insufficient.",
    "F-09": "Partial relation algebra tested; no order-to-cause inference; D-Bus relation/correlation limits preserved.",
    "F-10": "Async and lifecycle terms remain partial; no runtime async producer profile qualified in this pass.",
    "F-11": "Codex 2 archive hash verified read-only; same conceptual probes run against actual A/B APIs; C remains unimplemented and unscored.",
    "F-12": "Finite test and corpus limits reported; no universal coverage inference.",
}
for item in obligations.get("obligations", []):
    if item.get("id") in updates:
        item["status"] = updates[item["id"]]
obligations["binary_representation_addendum"] = {
    "profiles": ["u8 bit/octet map (all 256 values)", "signed i32 little endian bounded vectors", "strict UTF-8 finite vectors", "IEEE binary32 rounding sample"],
    "raw_DBus_COM_WinRT_ETW_binary_layouts_qualified": False,
    "universal_sufficiency_or_minimality_claimed": False,
}
dump(OUT / "IR_SUFFICIENCY_FORMAL_OBLIGATIONS.json", obligations)

coverage = historical_token_grammar_coverage()
binary_matrix = read_json(OUT / "IR_BINARY_REPRESENTATION_MATRIX.json")
binary_matrix["mathematical_profiles"] = {
    "unsigned_word": {
        "domain": "0 <= x < 2^w", "bits_low_to_high": "b_i = floor(x / 2^i) mod 2",
        "decode": "sum(b_i * 2^i)", "octet_pack": "each consecutive eight low-to-high bits form one little-endian octet",
        "proof_and_test": "Lean theorem for bounded natural bit list; Python comparison exhaustive for w=8 and campaign vectors for w=32"},
    "signed_twos_complement": {
        "domain": "-2^(w-1) <= x < 2^(w-1)", "encode_unsigned_residue": "u = x mod 2^w",
        "decode_signed": "u if u < 2^(w-1), else u - 2^w", "status": "standard-library codec bounded tests; no Lean byte-layout theorem"},
    "ieee_float": {"status": "binary32 sample exercised; roundoff reported; complete IEEE semantics not formalized"},
    "utf8": {"status": "strict codec finite vectors; no normalization; malformed sequences refused"},
}
binary_matrix["grammar_coverage"] = coverage
dump(OUT / "IR_BINARY_REPRESENTATION_MATRIX.json", binary_matrix)

model_path = OUT / "IR_MODEL_COMPLEXITY_COMPARISON.json"
models = read_json(model_path)
models["executable_probe_outcome"] = run_model_comparison()
models["complexity_note"] = "The 12-token candidate shifts descriptive distinctions into typed terms, type constructors, operator profiles and relation rules; token count alone is not a complexity metric."
dump(model_path, models)

qualification = {
    "schema": "P1_IR_BINARY_MATH_LEARNING_QUALIFICATION_V1",
    "campaign": "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215",
    "current_tests": counts,
    "targeted_grammar_tests": {"tests": 20, "passed": 20, "failures": 0, "errors": 0, "skips": 0},
    "historical_reference_tests": {"reported": 175, "replayed_as_current": False},
    "lean": {"toolchain": "Lean 4.36.0", "strict_compile": "PASS", "axioms": "see formal/LEAN_STRICT_COMPILATION_AND_AXIOMS.txt", "runtime_binding_proved": False},
    "candidate_grammar": {"historical_tokens": 12, "covered": coverage["covered_count"], "new_canonical_tokens": 0},
    "binary": {"u8_exhaustive_values": 256, "signed_i32_vectors": 5, "strict_utf8_vectors": 5, "float_sample": "binary32 0.1 rounded and loss recorded"},
    "learning": {"status": "BOUNDED_RULE_REUSE_DEMONSTRATED", "autonomous_inference": False, "source_contract_profiles": 2, "compositions_reused": 2},
    "industrial_corpus": {"previously_reported_raw_descriptors": 137804, "previously_reported_grouped_forms": 10745, "reprocessed_this_pass": False},
    "codex2": {"archive_hash_verified": True, "read_only": True, "worktree_modified": False, "source_integrated": False},
    "atspi": {"bindings_installed": True, "controlled_gtk_application_qualified": False},
    "universal_sufficiency_proved": False, "minimality_proved": False, "irreducible_new_token_proved": False,
    "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
}
dump(OUT / "P1_IR_BINARY_MATH_QUALIFICATION_20261215.json", qualification)

dump(OUT / "P1_IR_INDUSTRIAL_CORPUS_INDEX_20261215.json", {
    "schema": "P1_IR_INDUSTRIAL_CORPUS_INDEX_V1", "source": "prior Codex1 campaign reports and user-provided verified inventory",
    "raw_descriptor_counts": {"COM": 97526, "WinRT": 36893, "GObject_GI": 593, "ETW": 2792, "total": 137804},
    "grouped_form_counts": {"COM": 1983, "WinRT": 5866, "GObject_GI": 174, "ETW": 2722, "total": 10745},
    "reprocessed_this_pass": False,
    "profiled_this_pass": ["Python integer bytes", "strict UTF-8", "IEEE binary32 sample", "historical IR token productions", "candidate relation composition"],
    "not_qualified": ["raw COM ABI layouts", "raw WinRT metadata bytes", "ETW payload binary parsing", "raw D-Bus message wire binary", "GTK/AT-SPI controlled app path"],
    "counts_are_not_unique_executable_qualified_capabilities": True,
})

report = """# Binary representation and mathematical transformation learning

## Construction and qualification

The campaign preserves the historical twelve-token IR. The candidate grammar now forms all 12 tokens and rejects mismatched native scalar/type pairs, decimal NaN/invalid lexical values, native-tree path/member mismatch, operator arity mismatch, unqualified arithmetic types and unsupported string arithmetic. ADD/SUB semantic formation is deliberately qualified only for the arbitrary-precision `integer` profile: bounded integer overflow and IEEE operator semantics remain unqualified.

The binary codec exposes low-to-high bits and octet packing. The finite u8 profile was exhaustively compared for all 256 values with Python little-endian bytes. A bounded Lean theorem establishes the corresponding list-of-bits natural-number roundtrip. This is not a proof of Python implementation conformance or of general ABIs. Signed i32 uses the named width/signedness/byte-order profile and boundary vectors. Strict UTF-8 preserves accepted text without Unicode normalization. IEEE binary32 demonstrates and records rounding for a finite sample.

The transformation law registry checks exact representation seams, preserves downstream preconditions as seam obligations, intersects declared invariants, carries evidence references and propagates losses. The partial relation algebra derives only explicitly listed candidate relations; it does not infer a cause from temporal order. Its outputs remain candidates rather than observed or canonical edges.

The bounded learning demonstration records native standard-library contract origins, exercises multiple examples and counterexamples, and reuses two encoder/decoder compositions. This is auditable contract extraction and profile testing, not autonomous rule discovery.

## Model comparison

Model A was executed for equal JSON payloads with distinct source references; it preserves data structure but does not establish two external entity identities. Model B was executed for scoped entities, ADD/SUB distinction and typed term formation. Model C's proposed extra token names still have no complete semantics or validator; it is therefore marked unimplemented and not scored as a failed or superior model. The same conceptual probe list is recorded, with limits for APIs that cannot exercise a case.

## Corpus and formal limits

Prior reports list 137,804 raw descriptors and 10,745 grouped forms. This pass did not reprocess those descriptors; they remain an industrial corpus index, not newly qualified capabilities. No raw COM, WinRT, ETW or D-Bus wire layout was qualified here. The prior D-Bus introspection reconstruction/Gio acceptance remains a structural result, not a raw binary or service behavior proof.

The new Lean file compiles under Lean 4.36.0 with warnings as errors. It proves the finite descriptor roundtrip including sort, bounded unsigned bit-list roundtrip, signature seam rejection and loss-label composition associativity. It does not prove Python adapter conformance, universal sufficiency, minimality, or runtime behavior. Previous eight application theorems and Codex2's ADD/SUB theorem were not rebuilt or modified.

AT-SPI bindings are installed, but this pass has no qualified controlled GTK application. The Codex2 archive was hash-verified and read-only; no Codex2 worktree or source was modified. KX108 mother, authority rails and holds remain untouched.
"""
(OUT / "IR_FOUNDATIONAL_RESEARCH_REPORT.md").write_text(report, encoding="utf-8")

formal_report = """# Formal qualification and runtime binding boundary

Lean 4.36.0 strict compilation (`-DwarningAsError=true`) passes for `IR_REPRESENTATION_AND_COMPOSITION_V1.lean`. Its bounded unsigned bit-list theorem proves `valueOfBitsLE (bitsLE width value) = value` for natural values below `2^width`. The candidate descriptor roundtrip preserves scope/local identity, historical token, sort, epistemic phase, type key and source reference. Signature composition rejects a type seam mismatch; outer types are preserved on a compatible seam; loss labels compose associatively.

The axiom report is adjacent to the source. `candidate_term_roundtrip_complete` and function-composition associativity use no axioms; proposition/equality theorems use Lean's standard `propext`, and the bit arithmetic proof also reports `Quot.sound`. No `sorry` is used.

This formalizes a mathematical model, not the Python runtime or host ABI. Python connections are finite tests: exhaustive u8 bit/octets, boundary/vector signed i32, strict UTF-8, and selected graph/operator profiles. Runtime binding conformance is not formally proven. The historical `bounded_term_roundtrip` remains partial; the new complete descriptor theorem does not rewrite it or imply arbitrary runtime graph reconstruction.
"""
(OUT / "IR_FORMAL_RUNTIME_BINDING_REPORT.md").write_text(formal_report, encoding="utf-8")

# Exact byte backups allow audit of existing global documents; addenda are inserted
# at the JSON root without re-serializing or normalizing their historic contents.
checkpoint_before = CHECKPOINT.read_bytes()
manifest_before = GLOBAL_MANIFEST.read_bytes()
(OUT / "CHECKPOINT_GLOBAL_PRE_BINARY_MATH_20261215.json").write_bytes(checkpoint_before)
(OUT / "SOURCE_MANIFEST_PRE_BINARY_MATH_20261215.json").write_bytes(manifest_before)

now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
current_sha = sha(JUNIT)
checkpoint_sha = append_json_object(CHECKPOINT, {
    "latest_codex1_binary_math_learning": {
        "campaign": "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215",
        "as_of_utc": now,
        "tests": counts,
        "targeted_grammar": "20/20 PASS",
        "junit": "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/P1_IR_BINARY_MATH_CONSOLIDATED_JUNIT_20261215.xml",
        "junit_sha256": current_sha,
        "lean_strict": "PASS", "historical_tokens_covered": 12, "new_canonical_tokens": 0,
        "u8_values_exhaustively_compared": 256, "model_c_executable": False,
        "universal_sufficiency_proved": False, "minimality_proved": False,
        "codex2_read_only": True, "codex2_worktree_modified": False,
        "KX108_ONLY": True, "FREEZE": "HOLD", "RELEASE": "HOLD",
    },
    "updated_utc_codex1_binary_math_learning": now,
})

CAPABILITY_SECTION = b"""

## IR binary representation and transformation-learning campaign (15 December 2026)

The canonical twelve-token alphabet is preserved. Candidate grammar coverage now exercises 12/12 token productions. The candidate ADD/SUB rule is limited to arbitrary-precision integers; bounded overflow and floating-point operator semantics remain open. The u8 low-to-high bit/octet mapping was exhaustively checked over 256 values. Signed i32, strict UTF-8 and an IEEE binary32 rounding profile were exercised under explicit contracts.

The relation algebra is partial and candidate-only; it does not derive causality from order. A provenance-bearing transformation-law registry checks representation seams and propagates preconditions and losses. The bounded learning demonstration extracts named standard-library profiles and reuses them in two tested compositions; it is not autonomous inference. Current consolidated qualification: 185/185 PASS; targeted grammar: 20/20 PASS; Lean 4.36.0 strict compile: PASS. No universal sufficiency, minimality, runtime binding proof or new canonical primitive is claimed.
"""
raw_capability = CAPABILITY.read_bytes()
if b"## IR binary representation and transformation-learning campaign (15 December 2026)" not in raw_capability:
    CAPABILITY.write_bytes(raw_capability + CAPABILITY_SECTION)

# Build a complete text diff against the prior audited Codex1 pack after all
# campaign documents and append-only global records have reached their final
# content. The global source manifest is intentionally excluded because it
# records this diff's digest and would otherwise be self-referential.
diff_rel = "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/P1_TRANSLATOR_CODEX1_BINARY_MATH_COMPLETE.diff"
diff_path = ROOT / diff_rel
excluded_campaign_names = {
    "P1_IR_BINARY_MATH_SOURCE_MANIFEST.json",
    "SOURCE_MANIFEST_PRE_BINARY_MATH_20261215.json",
    "CHECKPOINT_GLOBAL_PRE_BINARY_MATH_20261215.json",
    "P1_TRANSLATOR_CODEX1_BINARY_MATH_COMPLETE.diff",
}
diff_paths = set(changed_source_paths)
diff_paths.discard("P1_CONSOLIDATION/06_SOURCES_ET_DEPENDANCES/SOURCE_MANIFEST.json")
diff_paths.discard(diff_rel)
for path in OUT.rglob("*"):
    if path.is_file() and path.name not in excluded_campaign_names:
        diff_paths.add("P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/" + path.relative_to(OUT).as_posix())
with zipfile.ZipFile(PREVIOUS_ZIP, "r") as previous_archive:
    previous_names = set(previous_archive.namelist())
    chunks: list[str] = []
    for rel in sorted(diff_paths):
        current_path = ROOT / rel
        if not current_path.is_file():
            continue
        try:
            current_text = current_path.read_text(encoding="utf-8-sig")
        except UnicodeDecodeError:
            continue
        old_text = ""
        if rel in previous_names:
            try:
                old_text = previous_archive.read(rel).decode("utf-8-sig")
            except UnicodeDecodeError:
                continue
        if old_text == current_text:
            continue
        chunks.extend(difflib.unified_diff(
            old_text.splitlines(keepends=True), current_text.splitlines(keepends=True),
            fromfile=("a/" + rel) if rel in previous_names else "/dev/null",
            tofile="b/" + rel, n=3,
        ))
diff_path.write_text("".join(chunks), encoding="utf-8", newline="")

source_paths = [
    "assembly/g1_g2_runtime_v1/obsidia_ir_candidate_grammar_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_binary_representation_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_relation_algebra_candidate_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_representation_learning_v1.py",
    "assembly/g1_g2_runtime_v1/obsidia_ir_model_comparison_v1.py",
    "assembly/g1_g2_runtime_v1/tests/integration/test_ir_candidate_grammar_v1.py",
    "tools/application_model/build_binary_learning_campaign_v1.py",
    "tools/application_model/finalize_binary_learning_campaign_v1.py",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/P1_TRANSLATOR_CODEX1_BINARY_MATH_COMPLETE.diff",
    "P1_CONSOLIDATION/02_ARCHITECTURE/PRODUCT_1_CAPABILITY_MATRIX.md",
    "P1_CONSOLIDATION/00_DIRECTION/CHECKPOINT_GLOBAL.json",
    "P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/P1_IR_BINARY_MATH_CONSOLIDATED_JUNIT_20261215.xml",
]
source_paths.extend("P1_CONSOLIDATION/07_VALIDATION/P1_IR_BINARY_MATH_LEARNING_20261215/" + p.relative_to(OUT).as_posix()
                    for p in OUT.rglob("*") if p.is_file() and p.name != "P1_IR_BINARY_MATH_SOURCE_MANIFEST.json")
campaign_entries = []
for rel in sorted(set(source_paths)):
    path = ROOT / rel
    if path.is_file():
        campaign_entries.append({"path": rel, "bytes": path.stat().st_size, "sha256": sha(path),
                                 "kind": "source/test/contract/evidence", "status": "current_worktree"})
campaign_manifest = {
    "schema": "P1_IR_BINARY_MATH_CAMPAIGN_SOURCE_MANIFEST_V1",
    "campaign": "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215",
    "created_utc": now, "tests": counts, "files": campaign_entries,
    "previous_codex1_pack_sha256": "c342928801b51502f6bb602ec5ff84e0ad3bee597704b6740106e1b5bc5ce04c",
    "codex2_pack_sha256": "92878b899de7f03d1ec4fc0ab8d8abe445a274e0a25d2910606d49b444240cb0",
}
dump(OUT / "P1_IR_BINARY_MATH_SOURCE_MANIFEST.json", campaign_manifest)

global_manifest_sha_before_addendum = sha(GLOBAL_MANIFEST)
global_manifest_sha = append_json_object(GLOBAL_MANIFEST, {
    "latest_codex1_binary_math_campaign_addendum": {
        "campaign": "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215",
        "created_utc": now,
        "base_manifest_sha256": global_manifest_sha_before_addendum,
        "files": campaign_entries,
        "file_count_note": "append-only campaign entries; historic base files/file_count preserved",
    }
})

print(json.dumps({"campaign": "P1_TRANSLATOR_CODEX1_BINARY_REPRESENTATION_MATHEMATICAL_LEARNING_CONVERGENCE_20261215",
                  "tests": counts, "targeted_tests": 20, "checkpoint_sha256": checkpoint_sha,
                  "global_source_manifest_sha256": global_manifest_sha,
                  "campaign_files": len(campaign_entries), "u8_exhaustive": 256,
                  "checkpoint_and_manifest_historical_bytes_backed_up": True}, indent=2))
