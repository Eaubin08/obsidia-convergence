"""Bounded extraction and synthesis over authentic Tinygrad rewrite evidence.

Hashes provide record integrity only. Native provenance is assigned only after
the pinned Tinygrad mechanism is rerun against the observation.
"""
from __future__ import annotations

import hashlib
import importlib.metadata
import inspect
import json
import operator
import time
from typing import Iterable


_HYPOTHESES = {"ADD": operator.add, "SUB": operator.sub, "MUL": operator.mul}
_EXPECTED_VERSION = "0.14.0"


def _canonical_hash(value: object) -> str:
    raw = json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def _tinygrad_version() -> str:
    try: version = importlib.metadata.version("tinygrad")
    except importlib.metadata.PackageNotFoundError as exc: raise ValueError("TINYGRAD_NOT_INSTALLED") from exc
    if version != _EXPECTED_VERSION: raise ValueError("TINYGRAD_VERSION_NOT_QUALIFIED")
    return version


def _native_matcher_rows():
    from tinygrad.uop.symbolic import fold_const_alu, symbolic_simple
    for index, (pattern, function) in enumerate(symbolic_simple.patterns):
        if function is fold_const_alu:
            yield index, pattern, function


def _allowed_ops() -> set[str]:
    return {op.name for _, pattern, _ in _native_matcher_rows() for op in pattern.op}


def _pattern_record(pattern: object, seen: dict[int, str] | None = None, node_id: str = "p0") -> dict[str, object]:
    seen = {} if seen is None else seen
    marker = id(pattern)
    if marker in seen: return {"pattern_ref": seen[marker], "repeated_object": True}
    seen[marker] = node_id
    op = getattr(pattern, "op", None)
    dtype = getattr(pattern, "dtype", None)
    match_dtype = getattr(pattern, "match_dtype", None)
    src = getattr(pattern, "src", None)
    if isinstance(op, (tuple, list, set, frozenset)):
        op_names = sorted(getattr(x, "name", str(x)) for x in op)
    elif op is None: op_names = None
    else: op_names = [getattr(op, "name", str(op))]
    children = []
    if src is not None:
        for index, item in enumerate(src):
            if isinstance(item, (tuple, list)):
                children.append([_pattern_record(child, seen, f"{node_id}.src{index}.{subindex}")
                                 for subindex, child in enumerate(item)])
            else: children.append(_pattern_record(item, seen, f"{node_id}.src{index}"))
    arg = getattr(pattern, "arg", None)
    if arg is not None and type(arg) not in (str, int, bool, float, type(None)):
        arg = {"native_type": type(arg).__qualname__,
               "native_name": getattr(arg, "name", None), "repr": repr(arg)[:160]}
    location = getattr(pattern, "location", None)
    early_reject = getattr(pattern, "early_reject", None)
    if isinstance(early_reject, (set, frozenset, tuple, list)):
        early_reject = sorted(getattr(item, "name", str(item)) for item in early_reject)
    if match_dtype is not None:
        match_dtype = [getattr(item, "name", str(item)) for item in match_dtype]
    return {"pattern_id": node_id, "native_type": type(pattern).__qualname__, "operations": op_names,
            "capture_name": getattr(pattern, "name", None),
            "dtype_constraint": getattr(dtype, "name", None), "match_dtype_constraints": match_dtype,
            "argument_constraint": arg,
            "children": children, "strict_length": getattr(pattern, "strict_length", None),
            "required_len": getattr(pattern, "required_len", None),
            "early_reject_operations": early_reject,
            "has_early_reject": early_reject is not None,
            "native_source_location": list(location) if isinstance(location, tuple) else None}


def tinygrad_fold_observation(op_name: str, *inputs: int | float | bool, dtype_name: str = "int32",
                             input_dtype_names: tuple[str, ...] | None = None) -> dict[str, object]:
    """Run one bounded local constant-fold callback; no backend realization."""
    version = _tinygrad_version()
    if op_name not in _allowed_ops() or not inputs or any(type(x) not in (int, float, bool) for x in inputs):
        raise ValueError("RULE_INDUCTION_INPUT_OUTSIDE_NATIVE_PROFILE")
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import Ops, UOp
    from tinygrad.uop.symbolic import fold_const_alu
    dtype = getattr(dtypes, dtype_name, None)
    if dtype is None: raise ValueError("TINYGRAD_DTYPE_UNAVAILABLE")
    op = getattr(Ops, op_name, None)
    if op is None: raise ValueError("TINYGRAD_OPERATION_UNAVAILABLE")
    matching = [(i, p) for i, p, f in _native_matcher_rows() if f is fold_const_alu and op in p.op]
    if not matching: raise ValueError("NATIVE_FOLD_RULE_NOT_AVAILABLE")
    pattern_index, pattern = matching[0]
    expected_arity = pattern.required_len
    if expected_arity is not None and len(inputs) != expected_arity:
        raise ValueError("NATIVE_PATTERN_ARITY_MISMATCH")
    source_names = input_dtype_names or tuple(dtype_name for _ in inputs)
    if len(source_names) != len(inputs): raise ValueError("TINYGRAD_INPUT_DTYPE_ARITY_MISMATCH")
    source_types = tuple(getattr(dtypes, name, None) for name in source_names)
    if any(t is None for t in source_types): raise ValueError("TINYGRAD_INPUT_DTYPE_UNAVAILABLE")
    sources = tuple(UOp(Ops.CONST, dtype=source_type, arg=x) for x, source_type in zip(inputs, source_types))
    root = UOp(op, dtype=dtype, src=sources)
    result = fold_const_alu(root)
    if result is None or result.op is not Ops.CONST:
        raise ValueError("NATIVE_FOLD_RULE_DID_NOT_RETURN_CONSTANT")
    source = inspect.getsource(fold_const_alu)
    source_hash = hashlib.sha256(source.encode("utf-8")).hexdigest()
    record: dict[str, object] = {
        "op": op_name, "inputs": list(inputs), "input_dtype_names": list(source_names), "output": result.arg,
        "dtype": dtype.name, "dtype_name": dtype_name,
        "itemsize_bytes": getattr(dtype, "itemsize", None),
        "dtype_count": getattr(dtype, "count", None),
        "width_bits": (getattr(dtype, "itemsize", None) * 8 if type(getattr(dtype, "itemsize", None)) is int else None),
        "rule": "fold_const_alu", "matcher": "symbolic_simple", "pattern_index": pattern_index,
        "source_path": inspect.getsourcefile(fold_const_alu),
        "source_line": inspect.getsourcelines(fold_const_alu)[1],
        "mechanism_source_sha256": source_hash, "source_sha256": source_hash,
        "tinygrad_version": version, "context": "UOp constants; fold_const_alu callback; no realization",
        "observation_status": "NATIVE_CALLBACK_REPLAYED",
        "provenance_status": "LOCAL_NATIVE_REPLAY_NOT_CRYPTOGRAPHIC_ATTESTATION",
        "execution_performed": False,
    }
    record["observation_sha256"] = _canonical_hash({k: v for k, v in record.items() if k != "observation_sha256"})
    return record


def verify_native_observation(record: dict[str, object]) -> bool:
    if type(record) is not dict or record.get("provenance_status") != "LOCAL_NATIVE_REPLAY_NOT_CRYPTOGRAPHIC_ATTESTATION": return False
    supplied = record.get("observation_sha256")
    if supplied != _canonical_hash({k: v for k, v in record.items() if k != "observation_sha256"}): return False
    try:
        replay = tinygrad_fold_observation(str(record["op"]), *record["inputs"], dtype_name=str(record["dtype_name"]),
                                           input_dtype_names=tuple(record["input_dtype_names"]))
    except (ValueError, KeyError, TypeError): return False
    fields = ("op", "inputs", "input_dtype_names", "output", "dtype", "dtype_name", "itemsize_bytes", "dtype_count", "width_bits", "tinygrad_version",
              "mechanism_source_sha256", "source_sha256", "pattern_index", "source_path", "source_line",
              "matcher", "context", "observation_status")
    return all(replay.get(k) == record.get(k) for k in fields)


def native_profile_contract(record: dict[str, object]) -> dict[str, object]:
    """Identity for one callback, operation and value interpretation profile."""
    return {"engine": "tinygrad", "version": record["tinygrad_version"],
            "mechanism": record["rule"], "mechanism_source_sha256": record["mechanism_source_sha256"],
            "matcher": record["matcher"], "pattern_index": record["pattern_index"],
            "operation": record["op"], "arity": len(record["inputs"]),
            "input_dtype_names": record["input_dtype_names"],
            "dtype_name_requested": record["dtype_name"], "dtype_name_result": record["dtype"],
            "itemsize_bytes": record["itemsize_bytes"], "dtype_count": record["dtype_count"],
            "width_bits": record["width_bits"],
            "interpretation": "direct fold_const_alu UOp CONST arg; no graph rewrite, lowering or execution",
            "domain": "exact Python int inputs accepted by pinned UOp constant constructor",
            "codomain": "folded UOp CONST arg under the reported Tinygrad DType"}


def _semantic_observation_key(row: dict[str, object]) -> str:
    return _canonical_hash({"contract": native_profile_contract(row),
                            "inputs": row["inputs"], "output": row["output"]})


def extract_tinygrad_fold_rule_manifest() -> dict[str, object]:
    version = _tinygrad_version()
    from tinygrad.uop.symbolic import fold_const_alu
    entries = []
    for index, pattern, function in _native_matcher_rows():
        file_name, line = pattern.location
        entries.append({"matcher": "symbolic_simple", "pattern_index": index,
                        "operations": sorted(op.name for op in pattern.op),
                        "recursive_pattern": _pattern_record(pattern),
                        "source_file": file_name, "source_line": line,
                        "callback_module": function.__module__, "callback_name": function.__name__})
    source = inspect.getsource(fold_const_alu)
    return {"tinygrad_version": version, "matcher_pattern_count": len(entries), "covered_operation_count": len(_allowed_ops()),
            "patterns": entries, "callback_source": source,
            "callback_source_sha256": hashlib.sha256(source.encode("utf-8")).hexdigest(),
            "callback_source_file": inspect.getsourcefile(fold_const_alu),
            "callback_source_line": inspect.getsourcelines(fold_const_alu)[1],
            "status": "NATIVE_RULE_SOURCE_EXTRACTED_NOT_GENERALIZED"}


def extract_tinygrad_pattern_catalogue() -> dict[str, object]:
    version = _tinygrad_version()
    from tinygrad.uop.symbolic import symbolic, symbolic_simple
    rows = []
    dedup: dict[str, list[str]] = {}
    for matcher_name, matcher in (("symbolic_simple", symbolic_simple), ("symbolic", symbolic)):
        for index, (pattern, function) in enumerate(matcher.patterns):
            try:
                lines, line_start = inspect.getsourcelines(function)
                source_hash = hashlib.sha256("".join(lines).encode("utf-8")).hexdigest()
            except (OSError, TypeError): line_start, source_hash = None, None
            path, pattern_line = getattr(pattern, "location", (None, None))
            recursive = _pattern_record(pattern)
            motif_hash = _canonical_hash(recursive)
            dedup.setdefault(motif_hash, []).append(f"{matcher_name}:{index}")
            rows.append({"matcher": matcher_name, "pattern_index": index,
                         "native_operations": sorted(op.name for op in pattern.op),
                         "src_arity": None if pattern.src is None else len(pattern.src), "strict_length": pattern.strict_length,
                         "required_len": pattern.required_len, "recursive_pattern": recursive,
                         "recursive_motif_sha256": motif_hash,
                         "pattern_source": path, "pattern_line": pattern_line,
                         "callback_module": function.__module__, "callback_name": function.__name__,
                         "callback_source": inspect.getsourcefile(function),
                         "callback_line": line_start, "callback_source_sha256": source_hash})
    return {"tinygrad_version": version, "matcher_counts": {"symbolic_simple": len(symbolic_simple.patterns),
                                                                   "symbolic": len(symbolic.patterns)},
            "pattern_count": len(rows), "unique_recursive_motif_count": len(dedup),
            "deduplicated_motifs": [{"motif_sha256": h, "occurrences": refs} for h, refs in sorted(dedup.items())],
            "patterns": rows, "status": "RECURSIVE_PATTERN_STRUCTURE_EXTRACTED_NOT_SEMANTICALLY_QUALIFIED"}


def induce_from_native_observations(observations: Iterable[dict[str, object]]) -> dict[str, object]:
    rows = list(observations)
    if not rows: return {"status": "NO_TRAINING_DATA", "candidates": [], "training_observation_count": 0}
    if any(not verify_native_observation(row) for row in rows):
        return {"status": "OBSERVATIONS_UNAUTHENTICATED_OR_REPLAY_MISMATCH", "candidates": [],
                "training_observation_count": len(rows), "integrity_is_provenance": False}
    if len({row["observation_sha256"] for row in rows}) != len(rows):
        return {"status": "DUPLICATE_TRAINING_OBSERVATIONS", "candidates": [], "training_observation_count": len(rows)}
    contracts = {_canonical_hash(native_profile_contract(row)) for row in rows}
    if len(contracts) != 1:
        return {"status": "MIXED_NATIVE_PROFILE_SCOPE", "candidates": [],
                "training_observation_count": len(rows), "scope_count": len(contracts)}
    if any(type(value) is not int for row in rows for value in row["inputs"]) or any(type(row["output"]) is not int for row in rows):
        return {"status": "INTEGER_HYPOTHESIS_DOMAIN_REQUIRED", "candidates": [],
                "training_observation_count": len(rows), "scope_count": len(contracts)}
    candidates = [name for name, function in _HYPOTHESES.items()
                  if all(function(*row["inputs"]) == row["output"] for row in rows)]
    if len(candidates) != 1:
        return {"status": "HYPOTHESIS_AMBIGUOUS_OR_UNSUPPORTED", "candidates": candidates,
                "training_observation_count": len(rows), "class": sorted(_HYPOTHESES)}
    selected = candidates[0]
    counterexamples = []
    for other in _HYPOTHESES:
        if other == selected: continue
        witness = next((pair for pair in ((0, 1), (1, 0), (2, 3), (3, 2), (-1, 2), (2, -1))
                        if _HYPOTHESES[selected](*pair) != _HYPOTHESES[other](*pair)), None)
        if witness is not None:
            target_contract = native_profile_contract(rows[0])
            target_operation = str(target_contract["operation"])
            native_witness = tinygrad_fold_observation(target_operation, *witness,
                                                        dtype_name=str(target_contract["dtype_name_requested"]),
                                                        input_dtype_names=tuple(target_contract["input_dtype_names"]))
            counterexamples.append({"rejected_hypothesis": other, "input": list(witness),
                                    "selected_output": _HYPOTHESES[selected](*witness),
                                    "rejected_output": _HYPOTHESES[other](*witness),
                                    "native_target_operation": target_operation,
                                    "native_witness": native_witness,
                                    "native_target_matches_selected": native_witness["output"] == _HYPOTHESES[selected](*witness),
                                    "native_target_eliminates_rejected": native_witness["output"] != _HYPOTHESES[other](*witness)})
    return {"status": "INDUCED_IN_BOUNDED_HYPOTHESIS_CLASS", "selected": selected,
            "target_contract": native_profile_contract(rows[0]),
            "problem_identity": _canonical_hash({"task": "synthesize_native_operation", "target_contract": native_profile_contract(rows[0]),
                                                 "training_case_ids": sorted(_semantic_observation_key(row) for row in rows)}),
            "training_observation_count": len(rows), "hypothesis_class": sorted(_HYPOTHESES),
            "counterexamples": counterexamples,
            "mechanism_hashes": sorted({row["mechanism_source_sha256"] for row in rows}),
            "observation_hashes": sorted(row["observation_sha256"] for row in rows),
            "integrity_status": "EACH_OBSERVATION_REPLAYED_LOCALLY", "proof_status": "NOT_A_GENERAL_THEOREM",
            "human_specified": ["candidate hypothesis class", "training input selection", "fidelity scope"]}


def validate_on_native_holdout(rule: dict[str, object], holdout: Iterable[dict[str, object]],
                               training_observations: Iterable[dict[str, object]] = ()) -> dict[str, object]:
    rows, training = list(holdout), list(training_observations)
    name = rule.get("selected")
    if rule.get("status") != "INDUCED_IN_BOUNDED_HYPOTHESIS_CLASS" or name not in _HYPOTHESES:
        return {"status": "RULE_NOT_APPLICABLE", "holdout_count": len(rows)}
    if not rows: return {"status": "NO_HELDOUT_DATA", "holdout_count": 0, "empirical_validation": False}
    if not training:
        return {"status": "TRAINING_SET_REQUIRED", "holdout_count": len(rows), "empirical_validation": False}
    if any(not verify_native_observation(row) for row in rows + training):
        return {"status": "OBSERVATIONS_UNAUTHENTICATED", "holdout_count": len(rows), "empirical_validation": False}
    rule_contract = rule.get("target_contract")
    if type(rule_contract) is not dict:
        return {"status": "RULE_TARGET_CONTRACT_MISSING", "holdout_count": len(rows), "empirical_validation": False}
    train_contracts = { _canonical_hash(native_profile_contract(row)) for row in training }
    holdout_contracts = { _canonical_hash(native_profile_contract(row)) for row in rows }
    if train_contracts != {_canonical_hash(rule_contract)} or holdout_contracts != train_contracts:
        return {"status": "HOLDOUT_CONTRACT_MISMATCH", "holdout_count": len(rows), "empirical_validation": False,
                "training_contract_count": len(train_contracts), "holdout_contract_count": len(holdout_contracts)}
    ids = {_semantic_observation_key(row) for row in rows}
    train_ids = {_semantic_observation_key(row) for row in training}
    if ids & train_ids:
        return {"status": "TRAINING_HOLDOUT_OVERLAP", "holdout_count": len(rows), "empirical_validation": False}
    replayed_rule = induce_from_native_observations(training)
    if (replayed_rule.get("selected") != name or sorted(replayed_rule.get("observation_hashes", []))
            != sorted(rule.get("observation_hashes", []))):
        return {"status": "TRAINING_RULE_BINDING_MISMATCH", "holdout_count": len(rows), "empirical_validation": False}
    unique_rows = {}
    for row in rows: unique_rows.setdefault(_semantic_observation_key(row), row)
    distinct_rows = list(unique_rows.values())
    mismatches = [{"inputs": row["inputs"], "native_output": row["output"],
                   "candidate_output": _HYPOTHESES[name](*row["inputs"]),
                   "target_operation": row["op"]}
                  for row in distinct_rows if _HYPOTHESES[name](*row["inputs"]) != row["output"]]
    status = ("RULE_REFUTED_ON_HELDOUT" if mismatches else
              "INSUFFICIENT_DISTINCT_HOLDOUT" if len(distinct_rows) < 2 else "EMPIRICALLY_MATCHED_ON_NATIVE_HOLDOUT")
    return {"status": status,
            "holdout_record_count": len(rows), "distinct_holdout_case_count": len(distinct_rows),
            "minimum_distinct_holdout_count": 2, "duplicate_records_ignored": len(rows) - len(distinct_rows),
            "mismatches": mismatches,
            "empirical_validation": not mismatches and len(distinct_rows) >= 2,
            "native_observation_hashes": sorted(row["observation_sha256"] for row in rows),
            "semantic_case_ids": sorted(unique_rows), "problem_identity": rule["problem_identity"],
            "proof_status": "NOT_A_GENERAL_THEOREM"}


def catalog_native_fold_profiles(sample_inputs: dict[str, tuple[int, ...]] | None = None) -> dict[str, object]:
    """Probe native constant folds with operation-family-specific type profiles.

    These are callback probes only. They do not prove that the corresponding UOp
    graph is valid after rewriting, lowering, rendering, or execution.
    """
    _tinygrad_version()
    from tinygrad.uop.symbolic import fold_const_alu
    rows = []
    for _, pattern, callback in _native_matcher_rows():
        if callback is not fold_const_alu: continue
        arity = pattern.required_len
        for op in sorted(op.name for op in pattern.op):
            base = (sample_inputs or {}).get(op)
            if base is not None:
                result_dtype, input_dtypes = "int32", tuple("int32" for _ in base)
                samples = [(tuple(base), input_dtypes)]
                profile_family = "caller_supplied_integer_profile"
            else:
                n = arity or 2
                integer_inputs = tuple("int32" for _ in range(n))
                if op in {"LOG2", "RECIPROCAL", "SIN", "SQRT", "EXP2", "POW", "FDIV"}:
                    result_dtype, input_dtypes = "float", tuple("float" for _ in range(n))
                    values = {"LOG2": (2.0,), "RECIPROCAL": (2.0,), "SIN": (0.5,),
                              "SQRT": (4.0,), "EXP2": (1.0,), "POW": (2.0, 3.0),
                              "FDIV": (6.0, 2.0)}.get(op, tuple(2.0 + i for i in range(n)))
                    samples = [(values, input_dtypes)]
                    profile_family = "float32_safe_domain_probe"
                elif op == "TRUNC":
                    result_dtype, input_dtypes = "int32", ("float",)
                    samples = [((3.75,), input_dtypes)]
                    profile_family = "float_to_integer_truncation_probe"
                elif op == "WHERE":
                    result_dtype, input_dtypes = "int32", ("bool", "int32", "int32")
                    samples = [((True, 7, 9), input_dtypes), ((False, 7, 9), input_dtypes)]
                    profile_family = "boolean_condition_integer_branches"
                elif op in {"CMPEQ", "CMPNE", "CMPLT"}:
                    result_dtype, input_dtypes = "bool", integer_inputs
                    samples = [((2, 3), input_dtypes), ((3, 3), input_dtypes)]
                    profile_family = "integer_comparison_boolean_result"
                elif op == "MULACC":
                    result_dtype, input_dtypes = "int32", ("int32", "int32", "int32")
                    samples = [((2, 3, 4), input_dtypes)]
                    profile_family = "ternary_integer_multiply_accumulate"
                else:
                    result_dtype, input_dtypes = "int32", integer_inputs
                    values = ((6, 2) if op in {"CDIV", "CMOD", "FLOORDIV", "FLOORMOD"}
                              else (2, 3) if n == 2 else tuple(2 + i for i in range(n)))
                    samples = [(values, input_dtypes), (tuple(0 for _ in range(n)), input_dtypes)]
                    profile_family = "integer_callback_probe"
            for sample_index, (inputs, source_dtypes) in enumerate(samples):
                try:
                    observation = tinygrad_fold_observation(op, *inputs, dtype_name=result_dtype,
                                                            input_dtype_names=tuple(source_dtypes))
                    rows.append({"op": op, "sample_index": sample_index, "inputs": list(inputs), "arity": len(inputs),
                                 "status": "NATIVE_CONSTANT_FOLD_OBSERVED",
                                 "observation_sha256": observation["observation_sha256"],
                                 "profile_family": profile_family,
                                 "input_dtype_names": list(source_dtypes),
                                 "result_dtype_name": result_dtype,
                                 "dtype": observation["dtype"], "output": observation["output"],
                                 "observation_scope": observation["context"]})
                except Exception as exc:
                    rows.append({"op": op, "sample_index": sample_index, "inputs": list(inputs), "arity": len(inputs),
                                 "profile_family": profile_family,
                                 "input_dtype_names": list(source_dtypes),
                                 "result_dtype_name": result_dtype,
                                 "status": "SAMPLE_REFUSED_OR_UNSUPPORTED",
                                 "reason": type(exc).__name__ + ":" + str(exc)[:180]})
    return {"tinygrad_version": _tinygrad_version(), "profile_count": len(rows),
            "operation_count": len(_allowed_ops()), "profile_families": sorted({r["profile_family"] for r in rows}),
            "profiles": rows,
            "scope": "typed operation-family-specific fold_const_alu callback probes; not full graph, lowering, renderer, or semantic qualification"}


def _poly_add(a: dict[tuple[int, int], int], b: dict[tuple[int, int], int], sign: int = 1) -> dict[tuple[int, int], int]:
    out = dict(a)
    for key, coefficient in b.items(): out[key] = out.get(key, 0) + sign * coefficient
    return {key: value for key, value in out.items() if value}


def _poly_mul(a: dict[tuple[int, int], int], b: dict[tuple[int, int], int]) -> dict[tuple[int, int], int]:
    out: dict[tuple[int, int], int] = {}
    for (ax, ay), av in a.items():
        for (bx, by), bv in b.items(): out[(ax + bx, ay + by)] = out.get((ax + bx, ay + by), 0) + av * bv
    return {key: value for key, value in out.items() if value}


def _poly_key(poly: dict[tuple[int, int], int]) -> tuple[tuple[int, int, int], ...]:
    return tuple((x, y, coeff) for (x, y), coeff in sorted(poly.items()) if coeff)


def synthesize_integer_expression(observations: Iterable[dict[str, object]], *, max_depth: int = 2,
                                  max_candidates: int = 500, max_seconds: float = 5.0,
                                  max_expression_chars: int = 160,
                                  problem: dict[str, object] | None = None) -> dict[str, object]:
    """Enumerate and quotient a bounded Z[x,y] grammar against a scoped target."""
    rows = list(observations)
    if not rows or any(not verify_native_observation(row) for row in rows):
        return {"status": "AUTHENTIC_NATIVE_OBSERVATIONS_REQUIRED", "candidate_count": 0}
    if any(type(value) is not int for row in rows for value in row["inputs"]) or any(type(row["output"]) is not int for row in rows):
        return {"status": "SYNTHESIS_INTEGER_PROFILE_REQUIRED", "candidate_count": 0}
    if (type(max_depth) is not int or not 1 <= max_depth <= 3 or type(max_candidates) is not int or max_candidates < 1
            or type(max_seconds) not in (int, float) or max_seconds <= 0 or type(max_expression_chars) is not int or max_expression_chars < 1):
        return {"status": "SEARCH_BUDGET_INVALID", "candidate_count": 0}
    problem = dict(problem or {})
    mode = problem.get("mode", "single_operation")
    contracts = [native_profile_contract(row) for row in rows]
    operations = sorted({str(c["operation"]) for c in contracts})
    if len(operations) > 1 and (mode != "common_operation_relation" or not isinstance(problem.get("relation"), str)
                                or not problem["relation"].strip()):
        return {"status": "MIXED_NATIVE_TARGETS_REQUIRE_EXPLICIT_TRANSFER_PROBLEM", "candidate_count": 0,
                "operations": operations, "required_problem_field": "relation"}
    common_fields = ("engine", "version", "mechanism", "mechanism_source_sha256", "matcher", "dtype_name_requested",
                     "dtype_name_result", "itemsize_bytes", "dtype_count", "width_bits", "interpretation", "domain", "codomain")
    if any(any(c[k] != contracts[0][k] for k in common_fields) for c in contracts[1:]):
        return {"status": "MIXED_NATIVE_CONTRACTS_UNSUPPORTED", "candidate_count": 0}
    unique = {_semantic_observation_key(row): row for row in rows}
    rows = list(unique.values())
    atoms = [
        ("x", lambda a,b: a, {(1,0):1}, 0), ("y", lambda a,b: b, {(0,1):1}, 0),
        ("0", lambda a,b: 0, {}, 0), ("1", lambda a,b: 1, {(0,0):1}, 0),
    ]
    expressions: list[tuple[str, object, dict[tuple[int,int],int], int]] = []
    syntax_seen: set[str] = set()
    budget_hit = False
    start = time.monotonic()
    for atom in atoms:
        if len(expressions) >= max_candidates or time.monotonic() - start >= max_seconds:
            budget_hit = True; break
        if len(atom[0]) <= max_expression_chars:
            expressions.append(atom); syntax_seen.add(atom[0])
    ops = (("+", operator.add, _poly_add), ("-", operator.sub, lambda a,b: _poly_add(a,b,-1)),
           ("*", operator.mul, _poly_mul))
    actual_depth = 0
    for depth in range(1, max_depth + 1):
        if budget_hit: break
        prior = [entry for entry in expressions if entry[3] < depth]
        exhausted_level = True
        for ls, lf, lp, _ in prior:
            for rs, rf, rp, _ in prior:
                for sym, op, polyop in ops:
                    text = f"({ls}{sym}{rs})"
                    if text in syntax_seen or len(text) > max_expression_chars: continue
                    if len(expressions) >= max_candidates or time.monotonic() - start >= max_seconds:
                        budget_hit = True; exhausted_level = False; break
                    expressions.append((text, lambda a,b,lf=lf,rf=rf,op=op: op(lf(a,b),rf(a,b)), polyop(lp,rp), depth))
                    syntax_seen.add(text); actual_depth = max(actual_depth, depth)
                if budget_hit: break
            if budget_hit: break
        if not exhausted_level: break
        if not prior: break
    elapsed = time.monotonic() - start
    evaluated = 0
    matches: list[tuple[str, tuple[tuple[int,int,int],...]]] = []
    for text, fn, poly, _ in expressions:
        if time.monotonic() - start >= max_seconds:
            budget_hit = True; break
        evaluated += 1
        if all(fn(*row["inputs"]) == row["output"] for row in rows): matches.append((text, _poly_key(poly)))
    classes: dict[tuple[tuple[int,int,int],...], list[str]] = {}
    for text, key in matches: classes.setdefault(key, []).append(text)
    class_records = [{"equivalence_id": _canonical_hash(key), "domain": "all integers Z^2",
                      "equivalence_kind": "ALGEBRAIC_POLYNOMIAL_IDENTITY_BY_COEFFICIENT_NORMAL_FORM",
                      "normal_form": [list(term) for term in key], "members": members,
                      "proof_scope": "closed grammar of integer polynomials under +,-,*"}
                     for key, members in sorted(classes.items())]
    complete = not budget_hit
    problem_record = {"mode": mode, "target_relation": problem.get("relation"),
                      "representation": problem.get("representation", "tinygrad UOp constant-fold callback"),
                      "target_function": operations[0] if len(operations) == 1 else None,
                      "variables": problem.get("variables", ["x", "y"]), "operations": operations,
                      "types": sorted({str(c["dtype_name_result"]) for c in contracts}),
                      "native_contracts": contracts,
                      "domain": problem.get("domain", "all integer pairs represented by current native constant-constructor profile"),
                      "codomain": problem.get("codomain", "native folded CONST arg"),
                      "fidelity": problem.get("fidelity", "exact output equality on distinct replayed native observations"),
                      "grammar": ["variables x,y", "constants 0,1", "binary +,-,*"],
                      "budget": {"max_depth": max_depth, "max_candidates": max_candidates,
                                 "max_seconds": max_seconds, "max_expression_chars": max_expression_chars},
                      "training_case_ids": sorted(unique)}
    return {"status": "SEARCH_COMPLETE_WITH_MATCHES" if complete and class_records else
            "SEARCH_COMPLETE_NO_MATCH" if complete else "SEARCH_INCOMPLETE_BUDGET",
            "problem": problem_record, "problem_identity": _canonical_hash(problem_record),
            "matches": [text for text, _ in matches], "equivalence_classes": class_records,
            "candidate_count": len(expressions), "generated_count": len(expressions), "evaluated_count": evaluated,
            "distinct_observation_count": len(rows), "max_depth": max_depth, "actual_depth": actual_depth,
            "candidate_limit": max_candidates, "max_seconds": max_seconds, "elapsed_seconds": elapsed,
            "max_expression_chars": max_expression_chars, "max_expression_length_generated": max(map(lambda x:len(x[0]), expressions), default=0),
            "search_complete_within_declared_space": complete,
            "space_exhausted": complete,
            "native_equivalence_proven": False,
            "human_specified": ["problem mode and fidelity", "grammar", "domain scope", "budgets"]}
