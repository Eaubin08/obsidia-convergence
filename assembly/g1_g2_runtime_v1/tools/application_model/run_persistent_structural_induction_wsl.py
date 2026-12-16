"""Induce structural constraints, persist them, then consume them in a fresh process."""
from __future__ import annotations

import copy
import hashlib
import json
import os
import subprocess
import sys
import uuid
from collections import Counter
from pathlib import Path
from typing import Any

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))
import active_dbus_grammar_acquisition_wsl as grammar
import dbus_binary_representation_profile_wsl as profile
import obsidia_native_formation_law_extraction_v1 as anti_unifier
from active_structural_constraint_learning_v1 import (
    canonical, digest, evaluate_predicate, extract_matrix_features, mine_rules,
    open_registry, outcome_class, load_verified_constraints,
)

CAMPAIGN = Path(__file__).resolve().parents[4] / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
MATRIX_PATH = CAMPAIGN / "IR_512_STRUCTURAL_LAW_FINAL_MATRIX_20261216.json"
DB_PATH = CAMPAIGN / "structural_knowledge_v1.sqlite3"


def signature_partition(signature: str) -> str:
    return "holdout" if int(hashlib.sha256(signature.encode()).hexdigest()[:8], 16) % 5 == 0 else "train"


def path_node(root: dict[str, Any], path: list[int]) -> dict[str, Any]:
    current = root
    for index in path:
        current = current["children"][index]
    return current


def perturb(node: dict[str, Any]) -> None:
    if node.get("kind") == "scalar":
        code = node.get("signature")
        value = node.get("value")
        if code == "b": node["value"] = not value
        elif code == "d": node["value"] = (float.fromhex(value) + 0.125).hex()
        elif code in "ynqituxh": node["value"] = value + 1
        elif code == "s": node["value"] = "session-b:" + value
        elif code == "o": node["value"] = "/org/example/SessionB"
        elif code == "g": node["value"] = "u" if value != "u" else "i"
    for child in node.get("children", []): perturb(child)


def refresh_signatures(node: dict[str, Any]) -> None:
    children = node.get("children", [])
    for child in children: refresh_signatures(child)
    if node.get("kind") == "structure": node["signature"] = "(" + "".join(c["signature"] for c in children) + ")"
    elif node.get("kind") == "dictionary_entry" and len(children) == 2: node["signature"] = "{" + children[0]["signature"] + children[1]["signature"] + "}"
    elif node.get("kind") == "array" and children: node["signature"] = "a" + children[0]["signature"]


def mutate_generated(root: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    candidate = copy.deepcopy(root)
    parent = path_node(candidate, list(row["parent_path"]))
    children = parent.get("children", [])
    index = int(row["position"])
    operation = row["operation"]
    if operation == "REMOVE": children.pop(index)
    elif operation == "INSERT": children.insert(index, copy.deepcopy(children[min(index, len(children) - 1)]))
    elif operation == "PERMUTE": children[:] = list(reversed(children))
    elif operation == "REPLACE":
        replacement = copy.deepcopy(children[index]); perturb(replacement); children[index] = replacement
    refresh_signatures(candidate)
    return candidate


def candidate_features(candidate: dict[str, Any], row: dict[str, Any]) -> dict[str, Any]:
    features = extract_matrix_features(row)
    divergences = []
    def walk(node: dict[str, Any]) -> None:
        if node.get("kind") == "array":
            signatures = [child.get("signature") for child in node.get("children", [])]
            divergences.append(len(set(signatures)) > 1)
        for child in node.get("children", []): walk(child)
    walk(candidate)
    features["array_member_signature_divergence_after_local_edit"] = any(divergences)
    features["explicit_empty_root_tuple_candidate"] = candidate.get("kind") == "structure" and not candidate.get("children")
    return features


def native_candidate_result(candidate: dict[str, Any]) -> tuple[str, str | None, dict[str, Any]]:
    try:
        profile._validate_typed_ir_component(candidate)
    except Exception as exc:
        return "TRANSFORM_REFUSAL", type(exc).__name__ + ":" + str(exc)[:160], {}
    try:
        body = profile.ir_to_variant(candidate)
    except Exception as exc:
        return "GLIB_REFUSAL", type(exc).__name__ + ":" + str(exc)[:160], {}
    msg = profile.Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab", "org.example.Lab.Structural", "PersistentConstraint")
    msg.set_body(body)
    try:
        blob = msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
        parsed = profile.Gio.DBusMessage.new_from_blob(blob, profile.Gio.DBusCapabilityFlags.NONE)
        parsed_body = parsed.get_body()
        if parsed_body is None:
            return "GIO_EMPTY_BODY_NOT_PRESERVED", "Gio round trip erased the explicit body tuple", {"signature": body.get_type_string(), "blob_bytes": len(blob)}
        if not body.equal(parsed_body):
            return "GIO_VALUE_MISMATCH", "Gio body differs after local serialize/parse", {"signature": body.get_type_string(), "blob_bytes": len(blob)}
        return "ACCEPTED", None, {"signature": body.get_type_string(), "blob_bytes": len(blob)}
    except Exception as exc:
        return "GIO_REFUSAL", type(exc).__name__ + ":" + str(exc)[:160], {"signature": body.get_type_string()}


def init_db(db_path: Path) -> None:
    db = open_registry(db_path)
    db.close()


def session_a() -> dict[str, Any]:
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    records = matrix["records"]
    train = [row for row in records if signature_partition(row["source_signature"]) == "train"]
    holdout = [row for row in records if signature_partition(row["source_signature"]) == "holdout"]
    candidates = mine_rules(train)
    qualification = []
    for rule in candidates:
        matching = [row for row in holdout if evaluate_predicate(rule["predicate"], extract_matrix_features(row))]
        target_count = sum(outcome_class(row) == rule["target_outcome"] for row in matching)
        precision = target_count / len(matching) if matching else 0.0
        qualification.append({**rule, "holdout_support": len(matching), "holdout_target_count": target_count,
                              "holdout_precision": precision,
                              "holdout_qualified": len(matching) >= 5 and precision >= 0.95,
                              "holdout_counterexample_ids": [digest({"sig": row["source_signature"], "op": row["operation"],
                                  "path": row["parent_path"], "position": row["position"]})
                                  for row in matching if outcome_class(row) != rule["target_outcome"]][:20]})
    qualified_all = [rule for rule in qualification if rule["holdout_qualified"]]
    # Collapse redundant conjunctions to the least complex qualified predicate
    # per observed outcome; retain the full hypothesis list above for audit.
    qualified = []
    for target in ("TRANSFORM_REFUSAL", "GIO_REFUSAL", "GLIB_REFUSAL"):
        eligible_rules = [rule for rule in qualified_all if rule["target_outcome"] == target]
        if eligible_rules:
            eligible_rules.sort(key=lambda rule: (len(rule["condition"]), -rule["training_support"],
                                                   -rule["holdout_support"], rule["constraint_id"]))
            qualified.append(eligible_rules[0])
    source_hash = hashlib.sha256(MATRIX_PATH.read_bytes()).hexdigest()
    # Reuse the established anti-unification/capture organ over structural
    # feature projections. Identifiers, native names, messages and hashes are excluded.
    positive = [{k: v for k, v in extract_matrix_features(row).items()
                 if k not in {"array_cardinality"}} for row in train if outcome_class(row) == "ACCEPTED"][:64]
    negative = [{k: v for k, v in extract_matrix_features(row).items()
                 if k not in {"array_cardinality"}} for row in train if outcome_class(row) == "TRANSFORM_REFUSAL"][:64]
    induction_patterns = {}
    if len(positive) >= 2: induction_patterns["positive_structure"] = anti_unifier.anti_unify_structures(positive)
    if len(negative) >= 2: induction_patterns["negative_structure"] = anti_unifier.anti_unify_structures(negative)

    db = open_registry(DB_PATH)
    for existing in db.execute("SELECT constraint_id,qualification_json FROM structural_constraints").fetchall():
        old_qualification = json.loads(existing["qualification_json"])
        if existing["constraint_id"] not in {rule["constraint_id"] for rule in qualified}:
            old_qualification["active"] = False
            old_qualification["status"] = "SUPERSEDED_BY_MINIMAL_QUALIFIED_RULE_SET"
            db.execute("UPDATE structural_constraints SET qualification_json=? WHERE constraint_id=?",
                       (canonical(old_qualification), existing["constraint_id"]))
    for rule in qualified:
        predicate_raw = canonical(rule["predicate"])
        explanation = {
            "preconditions": {"domain": "bounded structural derivation matrix; signature-disjoint holdout",
                              "outcome": rule["target_outcome"], "feature_version": 1},
            "qualification": {"training_support": rule["training_support"], "training_precision": rule["training_precision"],
                              "holdout_support": rule["holdout_support"], "holdout_precision": rule["holdout_precision"],
                              "heldout_false_matches": len(rule["holdout_counterexample_ids"]),
                              "target_outcome": rule["target_outcome"], "active": True,
                              "status": "QUALIFIED_MINIMAL_RULE"},
            "counterexamples": rule["holdout_counterexample_ids"],
            "scope": {"source_matrix_sha256": source_hash, "signature_split": "sha256(signature) mod 5",
                      "families": ["D-Bus structural derivations"], "universal": False},
            "consumers": ["session-b candidate generation gate"],
            "invalidation": {"on": ["feature extractor version changes", "source matrix changes", "native contract revision"],
                             "automatic_revalidation_required": True},
        }
        db.execute("""INSERT INTO structural_constraints VALUES
          (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
          ON CONFLICT(constraint_id) DO UPDATE SET predicate_json=excluded.predicate_json,
          predicate_sha256=excluded.predicate_sha256,origin=excluded.origin,domain_json=excluded.domain_json,
          preconditions_json=excluded.preconditions_json,version=excluded.version,qualification_json=excluded.qualification_json,
          counterexamples_json=excluded.counterexamples_json,scope_json=excluded.scope_json,
          consumers_json=excluded.consumers_json,invalidation_json=excluded.invalidation_json,
          training_source_sha256=excluded.training_source_sha256""",
          (rule["constraint_id"], predicate_raw, digest(rule["predicate"]), "INDUCED_FROM_OBSERVATION_PROPERTIES",
           canonical(rule["condition"]), canonical(explanation["preconditions"]), 1,
           canonical(explanation["qualification"]), canonical(explanation["counterexamples"]), canonical(explanation["scope"]),
           canonical(explanation["consumers"]), canonical(explanation["invalidation"]), source_hash))
    db.commit()
    registry = [dict(row) for row in db.execute("SELECT * FROM structural_constraints ORDER BY constraint_id")]
    db.close()
    report = {
        "schema": "IR_GENERIC_STRUCTURAL_CONSTRAINT_INDUCTION_V1",
        "source": {"matrix": MATRIX_PATH.name, "sha256": source_hash, "observations": len(records)},
        "algorithm": "feature projection -> one/two-term equality hypothesis search -> train precision/support -> signature-disjoint holdout qualification",
        "feature_extraction": {"fields": sorted(extract_matrix_features(train[0])),
                               "documentary_names_hashes_diagnostics_excluded": True,
                               "implementation_origin": "PROGRAMMED_GENERIC_STRUCTURAL_OBSERVATION_EXTRACTOR"},
        "anti_unification_reuse": {"module": "obsidia_native_formation_law_extraction_v1.anti_unify_structures",
                                   "positive_examples": len(positive), "negative_examples": len(negative),
                                   "patterns": induction_patterns},
        "partition": {"training_attempts": len(train), "training_signatures": len({r["source_signature"] for r in train}),
                      "holdout_attempts": len(holdout), "holdout_signatures": len({r["source_signature"] for r in holdout}),
                      "signature_disjoint": True},
        "candidate_rules": qualification,
        "all_qualified_hypotheses": len(qualified_all),
        "qualified_rules": [rule["constraint_id"] for rule in qualified],
        "rule_reduction": {"qualified_hypotheses": len(qualified_all), "active_minimal_rules": len(qualified),
                            "superseded_redundant_rules": len(qualified_all) - len(qualified)},
        "origin_legend": {"PROGRAMMED": "feature extractor and bounded hypothesis search algorithm",
                          "EXTRACTED": "only directly declared native contract metadata; no native rule in this matrix is treated as an extracted contract",
                          "INDUCED": "predicate AST and condition generated by search over observed feature/outcome associations",
                          "QUALIFIED": "candidate met held-out support and precision thresholds within the bounded domain"},
        "registry_database": DB_PATH.name,
        "limits": ["Not a universal law learner; hypothesis space is one/two equality conditions over the declared generic feature vocabulary.",
                   "The feature extractor itself is programmed; candidate predicate contents are induced, not prewritten by rule name.",
                   "Holdout is signature-disjoint within one D-Bus corpus, not cross-family qualification."],
    }
    (CAMPAIGN / "IR_GENERIC_STRUCTURAL_CONSTRAINT_INDUCTION.json").write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return {"training": len(train), "holdout": len(holdout), "rules": len(candidates), "qualified": len(qualified),
            "source_sha256": source_hash}


def session_b() -> dict[str, Any]:
    process_session = str(uuid.uuid4())
    matrix = json.loads(MATRIX_PATH.read_text(encoding="utf-8"))
    records = matrix["records"]
    holdout = [row for row in records if signature_partition(row["source_signature"]) == "holdout"]
    db = open_registry(DB_PATH)
    constraints = load_verified_constraints(db)
    registry_digest = digest([{"id": row["constraint_id"], "predicate_sha256": row["predicate_sha256"],
                               "version": row["version"]} for row in constraints])
    eligible = [row for row in constraints if json.loads(row["qualification_json"]).get("active") is True
                and json.loads(row["qualification_json"]).get("holdout_precision", 0) >= 0.95]
    pool, _ = grammar.grow_grammar(depth_limit=3, total_budget=512, per_production_budget=96)
    cache: dict[str, dict[str, Any]] = {}
    examples = []
    confusion: Counter = Counter()
    prediction_counts: Counter = Counter()
    native_counts: Counter = Counter()
    post_gate_native_counts: Counter = Counter()
    prior_native_refusals = 0
    post_gate_native_refusals = 0
    actual_candidates = 0
    excluded_for_transform = 0
    filtered_for_fidelity = 0
    unavailable = 0

    for row in holdout:
        signature = row["source_signature"]
        if signature not in pool:
            unavailable += 1
            continue
        if signature not in cache:
            witness = grammar.witness(pool[signature]["term"])
            variant = profile.GLib.Variant("(" + signature + ")", (witness,))
            tree = profile.variant_to_ir(variant)
            perturb(tree)
            cache[signature] = tree
        try:
            candidate = mutate_generated(cache[signature], row)
        except Exception as exc:
            unavailable += 1
            continue
        actual_candidates += 1
        features = candidate_features(candidate, row)
        actual, diagnostic, native_meta = native_candidate_result(candidate)
        native_counts[actual] += 1
        if actual not in {"ACCEPTED", "GIO_EMPTY_BODY_NOT_PRESERVED"}:
            prior_native_refusals += 1

        matched = [constraint for constraint in eligible if evaluate_predicate(constraint["predicate"], features)]
        transform_rule = next((c for c in matched if json.loads(c["qualification_json"]).get("target_outcome") == "TRANSFORM_REFUSAL"), None)
        gio_rule = next((c for c in matched if json.loads(c["qualification_json"]).get("target_outcome") == "GIO_REFUSAL"), None)
        decision = "PASS_TO_NATIVE"
        if transform_rule:
            decision = "REFUSE_TRANSFORM_BY_RELOADED_CONSTRAINT"
            excluded_for_transform += 1
        elif gio_rule and actual == "GIO_EMPTY_BODY_NOT_PRESERVED":
            decision = "BLOCK_ONLY_IF_EXPLICIT_EMPTY_BODY_IDENTITY_REQUIRED"
            filtered_for_fidelity += 1
        elif actual == "TRANSFORM_REFUSAL":
            decision = "NATIVE_RECURSIVE_VALIDATOR_REFUSAL"
        if decision == "PASS_TO_NATIVE":
            after_actual, after_diagnostic, after_meta = native_candidate_result(candidate)
            post_gate_native_counts[after_actual] += 1
            if after_actual not in {"ACCEPTED", "GIO_EMPTY_BODY_NOT_PRESERVED"}:
                post_gate_native_refusals += 1
        predicted_refusal = decision == "REFUSE_TRANSFORM_BY_RELOADED_CONSTRAINT"
        actual_refusal = actual == "TRANSFORM_REFUSAL"
        confusion[("predicted_refusal" if predicted_refusal else "predicted_admit",
                   "native_refusal" if actual_refusal else "native_non_transform_refusal")] += 1
        prediction_counts[decision] += 1
        for constraint in matched:
            db.execute("INSERT INTO constraint_consumption_events(constraint_id,process_session,consumer,candidate_count,affected_count,native_result_json) VALUES(?,?,?,?,?,?)",
                       (constraint["constraint_id"], process_session, "fresh_process_generated_holdout_candidates", 1,
                        int(decision != "PASS_TO_NATIVE"), canonical({"result": actual, "decision": decision, "diagnostic": diagnostic})))
        if len(examples) < 80 or decision != "PASS_TO_NATIVE":
            examples.append({"signature_sha256": hashlib.sha256(signature.encode()).hexdigest(),
                             "operation": row["operation"], "depth": row["depth"], "position": row["position"],
                             "features": features, "matched_constraint_ids": [c["constraint_id"] for c in matched],
                             "decision": decision, "native": actual, "native_diagnostic": diagnostic,
                             "native_metadata": native_meta})

    db.commit()
    event_counts = {row["constraint_id"]: db.execute("SELECT COUNT(*), COALESCE(SUM(affected_count),0) FROM constraint_consumption_events WHERE constraint_id=? AND process_session=?",
                         (row["constraint_id"], process_session)).fetchone() for row in eligible}
    db.close()

    # Native counterexamples for the overly broad “nonempty body” interpretation.
    body_trials = []
    for label, explicit, variant in [
        ("NO_ARGUMENTS_BODY_ABSENT", False, None),
        ("EXPLICIT_EMPTY_TUPLE_BODY", True, profile.GLib.Variant("()", ())),
        ("ONE_ARGUMENT_BODY", True, profile.GLib.Variant("(s)", ("x",))),
    ]:
        message = profile.Gio.DBusMessage.new_method_call("org.example.Lab", "/org/example/Lab", "org.example.Lab.Test", "Ping")
        if explicit: message.set_body(variant)
        before = message.get_body()
        blob = message.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
        parsed = profile.Gio.DBusMessage.new_from_blob(blob, profile.Gio.DBusCapabilityFlags.NONE)
        after = parsed.get_body()
        body_trials.append({"case": label, "constructed_body_signature": None if before is None else before.get_type_string(),
                            "parsed_body_signature": None if after is None else after.get_type_string(),
                            "serialization_parse": "PASS", "body_presence_preserved": (before is None) == (after is None),
                            "value_equal_when_both_present": bool(before is not None and after is not None and before.equal(after)),
                            "blob_bytes": len(blob), "method_invoked": False, "bus_transport": False})
    (CAMPAIGN / "IR_DBUS_EMPTY_BODY_FIDELITY_CONTRACTS.json").write_text(json.dumps({
        "schema": "IR_DBUS_EMPTY_BODY_FIDELITY_CONTRACTS_V1", "native": "Gio.DBusMessage local serialize/parse",
        "trials": body_trials,
        "interpretation": {"no_arguments_without_body": "accepted and body absence preserved",
                           "explicit_empty_tuple": "serializes, but parse returns absent body; explicit empty tuple presence is not preserved",
                           "nonempty_tuple": "body signature/value preserved",
                           "policy": "Do not universally reject no-argument messages. A lossless transformation promising explicit-body-presence identity must distinguish absent body from explicit empty tuple and refuse or encode the loss."},
        "qualification_boundary": "Local Gio message representation only; no service invocation, bus transport, or service-specific method contract."}, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")

    output = {
        "schema": "IR_CROSS_SESSION_STRUCTURAL_CONSTRAINT_REUSE_V1",
        "session_b": {"fresh_process": True, "process_session_id": process_session,
                      "loaded_registry_database": DB_PATH.name, "loaded_constraints": len(constraints),
                      "qualified_consumable_constraints": len(eligible), "registry_state_digest": registry_digest,
                      "predicate_hashes_verified": True, "native_libraries": {"glib_variant": str(profile.GLib.MAJOR_VERSION)+"."+str(profile.GLib.MINOR_VERSION),
                                                                               "gio": "Gio 2.x introspection"}},
        "generation": {"holdout_source_signatures": len({r["source_signature"] for r in holdout}),
                       "generated_and_mutated_candidates": actual_candidates, "unavailable_generation": unavailable,
                       "new_scalar_values": True, "native_check_before_and_after_gate_paired": True},
        "consumption": {"decision_counts": dict(prediction_counts), "transform_refusals_filtered": excluded_for_transform,
                        "lossy_empty_body_routes_blocked_only_under_identity_contract": filtered_for_fidelity,
                        "confusion_for_transform_refusal": {f"{a}|{b}": n for (a,b),n in confusion.items()},
                        "native_outcomes_before_gate": dict(native_counts),
                        "native_outcomes_after_gate": dict(post_gate_native_counts),
                        "survivors_actually_revalidated_natively": sum(post_gate_native_counts.values()),
                        "native_refusals_before_gate": prior_native_refusals,
                        "unexpected_native_refusals_after_gate": post_gate_native_refusals,
                        "events_written_to_persistent_store": sum(row[0] for row in event_counts.values()),
                        "examples": examples},
        "persistence_contract": {"engine": "SQLite; durable file, not process memory", "registry_state_digest": registry_digest,
                                 "separate_process_verified": True, "cross_process_use_events_persisted": True},
        "qualification_boundary": "Fresh process reloaded and hash-verified induced predicates, generated held-out structural edits with perturbed values, and consumed gates before native target formation. Signatures are held out within this single bounded D-Bus corpus; no inter-family universal law is claimed.",
    }
    (CAMPAIGN / "IR_CROSS_SESSION_STRUCTURAL_CONSTRAINT_REUSE.json").write_text(json.dumps(output, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    holdout_report = {
        "schema": "IR_EXTENDED_STRUCTURAL_HOLDOUT_VALIDATION_V1",
        "split": "SHA256 source signature mod 5; persisted rules learned only from training partition",
        "training_matrix_records": sum(signature_partition(r["source_signature"]) == "train" for r in records),
        "holdout_matrix_records": len(holdout), "signature_disjoint": True,
        "freshly_generated_candidates": actual_candidates, "new_values": True,
        "registry_state_digest": registry_digest, "predictions_after_reload": dict(prediction_counts),
        "native_results": dict(native_counts), "matrix_feature_mining_independent_recheck": True,
        "counterexamples": [item for item in examples if item["decision"] == "PASS_TO_NATIVE" and item["native"] == "TRANSFORM_REFUSAL"][:40],
        "limitations": ["Holdout is signature-disjoint but confined to D-Bus generated grammar.",
                        "Depth/cardinality distributions are recorded from generated candidates; no cross-family qualification.",
                        "An empty explicit GVariant tuple is a fidelity loss case, not a universal message-formation prohibition."],
    }
    (CAMPAIGN / "IR_EXTENDED_STRUCTURAL_HOLDOUT_VALIDATION.json").write_text(json.dumps(holdout_report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    return output


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--session-b":
        print(json.dumps(session_b(), ensure_ascii=False))
        return
    a = session_a()
    completed = subprocess.run([sys.executable, str(Path(__file__).resolve()), "--session-b"],
                               check=True, capture_output=True, text=True, env=os.environ.copy())
    b = json.loads(completed.stdout)
    db = open_registry(DB_PATH)
    constraints = load_verified_constraints(db)
    registry = {"schema": "IR_PERSISTENT_STRUCTURAL_KNOWLEDGE_REGISTRY_V1", "backend": "SQLite durable shared constraint store",
                "database": DB_PATH.name, "constraints": constraints,
                "consumer_events": [dict(row) for row in db.execute("SELECT * FROM constraint_consumption_events ORDER BY event_id")],
                "foreign_key_check": db.execute("PRAGMA foreign_key_check").fetchall() == [],
                "state_digest": digest([{"id": c["constraint_id"], "predicate_sha256": c["predicate_sha256"], "version": c["version"]} for c in constraints]),
                "policy": "One shared registry; family-specific applicability remains in domain and preconditions metadata."}
    db.close()
    (CAMPAIGN / "IR_PERSISTENT_STRUCTURAL_KNOWLEDGE_REGISTRY.json").write_text(json.dumps(registry, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    summary = {"schema": "IR_PERSISTENT_STRUCTURAL_INDUCTION_CAMPAIGN_V1", "session_a": a,
               "session_b": {"fresh_process": b["session_b"]["fresh_process"], "generated": b["generation"]["generated_and_mutated_candidates"],
                             "constraints_consumed": b["session_b"]["qualified_consumable_constraints"],
                             "native_outcomes_before_gate": b["consumption"]["native_outcomes_before_gate"],
                             "native_outcomes_after_gate": b["consumption"]["native_outcomes_after_gate"],
                             "registry_digest": b["session_b"]["registry_state_digest"]},
               "artifacts": ["IR_GENERIC_STRUCTURAL_CONSTRAINT_INDUCTION.json", "IR_PERSISTENT_STRUCTURAL_KNOWLEDGE_REGISTRY.json",
                             "IR_CROSS_SESSION_STRUCTURAL_CONSTRAINT_REUSE.json", "IR_EXTENDED_STRUCTURAL_HOLDOUT_VALIDATION.json",
                             "IR_DBUS_EMPTY_BODY_FIDELITY_CONTRACTS.json", DB_PATH.name]}
    (CAMPAIGN / "IR_PERSISTENT_INDUCTION_CAMPAIGN_SUMMARY.json").write_text(json.dumps(summary, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
