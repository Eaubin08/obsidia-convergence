"""Read-only adapter to Codex 1's archived JSON Schema formation engine.

Tinygrad operation and arity constraints remain sourced from Tinygrad UPat.
Codex 1 contributes the generic schema witness generator and native schema
validator; its application-specific cardinality laws are never transferred.
"""
from __future__ import annotations

import hashlib
import json
import pathlib
import subprocess
import sys
import zipfile
from typing import Any


def mixed_radix_offsets(cardinalities: tuple[int, ...], candidate_index: int) -> tuple[int, ...]:
    """Map a linear index bijectively to one point in a finite product domain."""
    if any(type(size) is not int or size < 1 for size in cardinalities):
        raise ValueError("FORMATION_ENUM_CARDINALITY_INVALID")
    if type(candidate_index) is not int or candidate_index < 0:
        raise ValueError("FORMATION_CANDIDATE_INDEX_INVALID")
    product = 1
    for size in cardinalities:
        product *= size
    index = candidate_index % product if product else 0
    offsets = []
    for size in cardinalities:
        offsets.append(index % size)
        index //= size
    return tuple(offsets)


def load_codex1_formation_factory(archive_path: pathlib.Path, expected_sha256: str,
                                  reference_root: pathlib.Path, *, persistent_constraints=None):
    raw_archive = archive_path.read_bytes()
    archive_sha = hashlib.sha256(raw_archive).hexdigest()
    if archive_sha != expected_sha256:
        raise ValueError("CODEX1_FORMATION_ARCHIVE_SHA256_MISMATCH")
    member = "assembly/g1_g2_runtime_v1/tools/application_model/active_schema_grammar_acquisition_v1.py"
    with zipfile.ZipFile(archive_path) as archive:
        if archive.testzip() is not None:
            raise ValueError("CODEX1_FORMATION_ARCHIVE_CRC_FAILURE")
        manifest_lines = [line for line in archive.read("campaign/MANIFEST.sha256").decode("utf-8-sig").splitlines()
                          if line.strip()]
        manifest = {}
        for line in manifest_lines:
            digest, relative = line.split(None, 1)
            relative = relative.strip().lstrip("* ")
            manifest[relative] = digest
            if hashlib.sha256(archive.read(relative)).hexdigest() != digest:
                raise ValueError("CODEX1_FORMATION_MANIFEST_MISMATCH:" + relative)
        if member not in manifest:
            raise ValueError("CODEX1_FORMATION_SOURCE_NOT_IN_MANIFEST")
        source = archive.read(member)
        if hashlib.sha256(source).hexdigest() != manifest[member]:
            raise ValueError("CODEX1_FORMATION_SOURCE_HASH_MISMATCH")
    destination = reference_root / pathlib.PurePosixPath(member).name
    destination.parent.mkdir(parents=True, exist_ok=True)
    if destination.exists() and destination.read_bytes() != source:
        raise ValueError("REFUSING_TO_OVERWRITE_DIVERGENT_CODEX1_FORMATION_SOURCE")
    if not destination.exists():
        destination.write_bytes(source)

    worker = pathlib.Path(__file__).with_name("codex1_schema_worker.py")
    host_python = pathlib.Path(sys.base_prefix) / "python.exe"
    if not host_python.is_file():
        raise ValueError("CODEX1_SCHEMA_ENGINE_HOST_PYTHON_NOT_FOUND")
    process = subprocess.Popen([str(host_python), str(worker), str(destination), manifest[member]],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
        text=True, encoding="utf-8", bufsize=1)
    ready = json.loads(process.stdout.readline())
    if ready.get("status") != "READY" or ready.get("source_sha256") != manifest[member]:
        process.kill()
        raise ValueError("CODEX1_SCHEMA_ENGINE_WORKER_STARTUP_FAILED:" + str(ready))
    from tinygrad.dtype import dtypes
    from tinygrad.uop.ops import Invalid, Ops
    from .matcher_acquisition import _children_for

    stats = {"plans_requested": 0, "plans_generated": 0, "plans_schema_validated": 0,
             "plans_refused": 0, "source_member_sha256": manifest[member],
             "archive_sha256": archive_sha, "manifest_entries_verified": len(manifest),
             "source_copied_byte_identically": destination.read_bytes() == source,
             "formation_engine_host": ready, "open_domain_plans": 0,
             "unit_domain_plans": 0, "distinct_witnesses": 0,
             "chosen_operation_counts": {}, "chosen_dtype_counts": {},
             "domain_cardinality_histogram": {},
             "domain_combinations_possible": 0, "domain_combinations_explored": 0,
             "domain_schemas_observed": 0, "domain_combination_coverage": [],
             "learned_native_constraints": [], "learned_constraints_consumed": 0,
             "persistent_constraints_loaded": 0, "persistent_constraints_consumed": 0,
             "refusal_observations_by_cause": {}}
    seen_witnesses: set[str] = set()
    domain_schemas: dict[str, dict[str, Any]] = {}
    learned_by_pattern: dict[str, list[dict[str, str]]] = {}
    pattern_scope_by_object: dict[int, dict[str, Any]] = {}
    void_ops = {Ops.STACK, Ops.SINK, Ops.END, Ops.SOURCE}
    bool_result_ops = {getattr(Ops, name) for name in
        ("CMPEQ", "CMPNE", "CMPLT", "CMPLE", "CMPGT", "CMPGE") if hasattr(Ops, name)}
    def native_result_dtype(op, pattern_arg=None):
        if op in void_ops: return dtypes.void
        if op in bool_result_ops or (op == Ops.CONST and pattern_arg is Invalid): return dtypes.bool
        return dtypes.int

    def factory(pattern: Any, variant: int, expected_dtype: Any = None):
        if pattern.is_any:
            return None
        stats["plans_requested"] += 1
        ops = tuple(pattern.op or ())
        children = _children_for(pattern, variant)
        op_domain = ops or ((Ops.CONST,) if pattern.arg is not None else (Ops.BUFFER,))
        op_names = [getattr(op, "name", str(op)) for op in op_domain]
        match_dtypes = tuple(pattern.match_dtype or ())
        if expected_dtype is not None:
            if match_dtypes and expected_dtype not in match_dtypes:
                stats["plans_refused"] += 1
                raise ValueError("CODEX1_SCHEMA_PLAN_EXPECTED_DTYPE_OUTSIDE_UPAT_DOMAIN")
            dtype_domain = (expected_dtype,)
        elif match_dtypes:
            dtype_domain = match_dtypes
        else:
            dtype_domain = tuple(dict.fromkeys(native_result_dtype(op, pattern.arg) for op in op_domain))
        dtype_names = list(dict.fromkeys(str(dtype) for dtype in dtype_domain))
        arity = len(children)
        schema = {"type": "object", "properties": {
            "native_operation": {"enum": op_names},
            "native_dtype": {"enum": dtype_names},
            "source_arity": {"type": "integer", "minimum": arity, "maximum": arity}},
            "required": ["native_operation", "native_dtype", "source_arity"],
            "additionalProperties": False}
        if not match_dtypes and expected_dtype is None and len(op_domain) > 1:
            # Native result-type relations constrain the product: comparison
            # operations yield Bool; other non-void operations use Int here.
            relation_rules = []
            for operation in op_domain:
                result_dtype = native_result_dtype(operation, pattern.arg)
                relation_rules.append({"if": {"properties": {"native_operation": {"const": operation.name}},
                                                "required": ["native_operation"]},
                                       "then": {"properties": {"native_dtype": {"const": str(result_dtype)}},
                                                "required": ["native_dtype"]}})
            schema["allOf"] = relation_rules
        scope = pattern_scope_by_object.get(id(pattern))
        if scope is None:
            from .native_constraint_learning import stable_pattern_descriptor, stable_pattern_identity
            descriptor = stable_pattern_descriptor(pattern, tinygrad_version="0.14.0")
            scope = {"identity": stable_pattern_identity(pattern, tinygrad_version="0.14.0"),
                     "descriptor": descriptor, "context": "standalone"}
            pattern_scope_by_object[id(pattern)] = scope
        scope_id = scope["identity"]
        learned = list(learned_by_pattern.get(scope_id, []))
        persisted = persistent_constraints.constraints_for(scope_id) if persistent_constraints else []
        if persisted:
            stats["persistent_constraints_loaded"] += len(persisted)
            for item in persisted:
                pair = item.get("rejected_pair", {})
                learned.append({"native_operation": pair.get("native_operation"),
                                "native_dtype": pair.get("native_dtype"),
                                "constraint_id": item.get("constraint_id"),
                                "persistent": True})
        if learned:
            schema.setdefault("allOf", []).extend([{"not": {"properties": {
                "native_operation": {"const": item["native_operation"]},
                "native_dtype": {"const": item["native_dtype"]}},
                "required": ["native_operation", "native_dtype"]}}
                for item in learned])
            stats["learned_constraints_consumed"] += sum(not item.get("persistent") for item in learned)
            stats["persistent_constraints_consumed"] += sum(bool(item.get("persistent")) for item in learned)
        schema_key = None
        try:
            base_schema = {key: value for key, value in schema.items() if key != "allOf"}
            base_schema_key = hashlib.sha256(json.dumps(base_schema, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            # Pattern identity matters: equal enum domains can have different
            # native UPat constraints and must not share coverage accounting.
            schema_key = f"{base_schema_key}:pattern:{scope_id}"
            validation_schema_key = hashlib.sha256(json.dumps(schema, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
            enum_fields = [(name, len(spec["enum"])) for name, spec in schema["properties"].items()
                           if isinstance(spec, dict) and spec.get("enum")]
            radices = tuple(size for _, size in enum_fields)
            linear_index = variant % max(1, __import__("math").prod(radices))
            offsets = mixed_radix_offsets(radices, variant) if radices else ()
            if schema_key not in domain_schemas:
                product = __import__("math").prod(radices) if radices else 1
                excluded_pairs = {(item["native_operation"], item["native_dtype"]) for item in learned
                                  if item["native_operation"] in op_names and item["native_dtype"] in dtype_names}
                if not match_dtypes and expected_dtype is None:
                    for operation in op_domain:
                        required_dtype = native_result_dtype(operation, pattern.arg)
                        excluded_pairs.update((operation.name, str(dtype)) for dtype in dtype_domain
                                              if dtype != required_dtype)
                effective_product = max(0, product - len(excluded_pairs))
                domain_schemas[schema_key] = {"schema_sha256": schema_key,
                    "radices": list(radices), "possible": product, "effective": effective_product,
                    "pattern_identity": scope_id,
                    "excluded_native_pairs": [list(pair) for pair in sorted(excluded_pairs)], "explored": set(),
                    "selected": set(), "refused": 0}
                stats["domain_combinations_possible"] += product
            domain_schemas[schema_key]["explored"].add(linear_index)
            request = {"schema": schema, "candidate_index": variant,
                       "enum_fields": [name for name, _ in enum_fields],
                       "enum_offsets": list(offsets)}
            process.stdin.write(json.dumps(request, separators=(",", ":")) + "\n")
            process.stdin.flush()
            response_line = process.stdout.readline()
            if not response_line:
                stats["plans_refused"] += 1
                raise ValueError("CODEX1_SCHEMA_ENGINE_WORKER_TERMINATED")
            response = json.loads(response_line)
            if response.get("status") != "VALID" or response.get("errors"):
                stats["plans_refused"] += 1
                raise ValueError("CODEX1_SCHEMA_GENERATED_PLAN_INVALID:" + str(response.get("errors", [])))
            witness = response["witness"]
            stats["plans_generated"] += 1
            stats["plans_schema_validated"] += 1
            cardinality = len(op_names) * len(dtype_names)
            stats["open_domain_plans" if cardinality > 1 else "unit_domain_plans"] += 1
            key = str(cardinality)
            stats["domain_cardinality_histogram"][key] = stats["domain_cardinality_histogram"].get(key, 0) + 1
            witness_key = json.dumps(witness, sort_keys=True, separators=(",", ":"))
            domain_schemas[schema_key]["selected"].add(witness_key)
            if witness_key not in seen_witnesses:
                seen_witnesses.add(witness_key)
                stats["distinct_witnesses"] += 1
            for field, counts in (("native_operation", stats["chosen_operation_counts"]),
                                  ("native_dtype", stats["chosen_dtype_counts"])):
                counts[witness[field]] = counts.get(witness[field], 0) + 1
            return {**witness, "schema_sha256": hashlib.sha256(json.dumps(
                schema, sort_keys=True, separators=(",", ":")).encode()).hexdigest(),
                "engine": "Codex1 Draft 2020-12 witness generator + validator",
                "constraint_origin": "Tinygrad native UPat admissible op/match_dtype/source-child count",
                "admissible_operations": op_names, "admissible_dtypes": dtype_names,
                "generation_domain_cardinality": cardinality,
                "raw_product_cardinality": __import__("math").prod(radices) if radices else 1,
                "effective_product_cardinality": domain_schemas[schema_key]["effective"],
                "validation_schema_sha256": validation_schema_key,
                "learned_constraints_applied": len(learned),
                "enum_domain_indices": {name: offset for (name, _), offset in zip(enum_fields, offsets)},
                "enumeration_index": linear_index,
                "candidate_index": variant,
                "application_constraints_transferred": False}
        except Exception:
            if 'schema_key' in locals() and schema_key in domain_schemas:
                domain_schemas[schema_key]["refused"] += 1
            if stats["plans_refused"] < stats["plans_requested"] - stats["plans_generated"]:
                stats["plans_refused"] += 1
            raise

    def set_pattern_context(pattern: Any, callback_id: str, matcher_name: str) -> str:
        from .native_constraint_learning import stable_pattern_descriptor, stable_pattern_identity
        descriptor = stable_pattern_descriptor(pattern, callback_id=callback_id, tinygrad_version="0.14.0")
        identity = stable_pattern_identity(pattern, callback_id=callback_id, tinygrad_version="0.14.0")
        pattern_scope_by_object[id(pattern)] = {"identity": identity, "descriptor": descriptor,
                                                "context": matcher_name + ":" + callback_id}
        return identity

    def record_native_refusal(pattern: Any, plan: dict[str, Any], reason: str) -> None:
        if type(plan) is not dict or not plan.get("native_operation") or not plan.get("native_dtype"):
            return
        from .native_constraint_learning import PersistentConstraintRegistry
        scope = pattern_scope_by_object.get(id(pattern))
        if scope is None:
            descriptor = {"pattern": "unidentified"}
            scope = {"identity": "unidentified", "descriptor": descriptor}
        scope_id = scope["identity"]
        learned = learned_by_pattern.setdefault(scope_id, [])
        pair = {"native_operation": str(plan["native_operation"]),
                "native_dtype": str(plan["native_dtype"])}
        if pair in learned:
            return
        learned.append(pair)
        observation = {
            "scope": {"pattern_identity": scope_id,
                      "pattern_operation_domain": [getattr(op, "name", str(op)) for op in tuple(pattern.op or ())],
                      "pattern_dtype_domain": [str(dtype) for dtype in tuple(pattern.match_dtype or ())],
                      "stable_pattern_context": scope.get("context")},
            "rejected_pair": pair, "native_refusal_reason": str(reason)[:240],
            "constraint": "NOT(native_operation=op AND native_dtype=dtype)",
            "status": "SCOPED_CANDIDATE_CONSTRAINT_FOR_NEXT_SCHEMA_VALIDATION"}
        stats["learned_native_constraints"].append(observation)
        if persistent_constraints is not None:
            persistent_constraints.record_refusal(pattern_identity=scope_id,
                descriptor=scope["descriptor"], reason="TINYGRAD_UPAT_MATCH_RETURNED_NO_MATCH",
                stage="UPAT_MATCH", plan=plan, native_observation=True)
            persistent_constraints.save()

    def record_non_native_refusal(pattern: Any, plan: dict[str, Any] | None, reason: str) -> None:
        from .native_constraint_learning import classify_refusal
        classification = classify_refusal(reason, stage="CONSTRUCTION")
        key = classification["category"]
        stats["refusal_observations_by_cause"][key] = stats["refusal_observations_by_cause"].get(key, 0) + 1

    def finalize_stats():
        stats["domain_schemas_observed"] = len(domain_schemas)
        stats["domain_combinations_explored"] = sum(len(item["explored"]) for item in domain_schemas.values())
        stats["domain_combination_coverage"] = [{"schema_sha256": item["schema_sha256"],
            "enum_radices": item["radices"], "pattern_identity": item.get("pattern_identity"),
            "raw_product_cardinality": item["possible"],
            "effective_product_cardinality_after_learned_constraints": item["effective"],
            "excluded_native_pairs": item["excluded_native_pairs"],
            "combinations_explored": len(item["explored"]),
            "distinct_valid_plans": len(item["selected"]), "refusal_attempts": item["refused"]}
            for item in domain_schemas.values()]
        return stats

    def close():
        finalize_stats()
        if process.poll() is None:
            try:
                process.stdin.write('{"shutdown":true}\n')
                process.stdin.flush()
                process.wait(timeout=5)
            except Exception:
                process.kill()
        stats["formation_engine_worker_exit_code"] = process.poll()

    import atexit
    atexit.register(close)
    factory.close = close
    factory.finalize_stats = finalize_stats
    factory.record_native_refusal = record_native_refusal
    factory.record_non_native_refusal = record_non_native_refusal
    factory.set_pattern_context = set_pattern_context
    return factory, stats
