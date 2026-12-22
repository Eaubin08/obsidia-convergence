"""Bounded mass exercise of existing typed structural laws over the 512-term grammar."""
from __future__ import annotations

import json
import copy
import hashlib
from collections import Counter
from pathlib import Path

import active_dbus_grammar_acquisition_wsl as grammar
import dbus_binary_representation_profile_wsl as profile


def _structure_parents(node, path=()):
    if node.get("kind") == "structure" and node.get("children"):
        yield list(path), node
    for index, child in enumerate(node.get("children", [])):
        yield from _structure_parents(child, path + (index,))


def _kind_family(signature):
    if signature.startswith("a{"):
        return "dictionary_array"
    if signature.startswith("a"):
        return "array"
    if signature.startswith("("):
        return "structure"
    return "scalar_or_variant"


def _at_path(node, path):
    current=node
    for index in path:
        current=current["children"][index]
    return current


def _parent_type_features(root, parent_path, edit):
    parent=_at_path(root,parent_path); before=[child["signature"] for child in parent.get("children",[])]
    op=edit["operation"]; index=edit.get("index"); after=list(before)
    if op=="REMOVE": after.pop(index)
    elif op=="INSERT": after.insert(index,edit["component"]["signature"])
    elif op=="REPLACE": after[index]=edit["component"]["signature"]
    elif op=="PERMUTE": after=[before[i] for i in edit["permutation"]]
    ancestors=[]
    for depth in range(len(parent_path)+1):
        candidate=_at_path(root,parent_path[:depth])
        if candidate.get("kind") in {"array","structure","dictionary_entry"}:
            ancestors.append({"path":parent_path[:depth],"kind":candidate.get("kind"),
                "signature":candidate.get("signature"),"cardinality":len(candidate.get("children",[])),
                "child_signatures":[x.get("signature") for x in candidate.get("children",[])]})
    return {"parent_kind":parent.get("kind"),"parent_signature_before":parent.get("signature"),
        "parent_cardinality_before":len(before),"child_signatures_before":before,
        "proposed_child_signatures_after":after,"proposed_parent_signature_after":"("+"".join(after)+")",
        "ancestor_container_constraints":ancestors}


def _native_dbus_validate(raw):
    tree = json.loads(raw)
    try:
        body = profile.ir_to_variant(tree)
    except Exception as exc:
        raise RuntimeError("NATIVE_GLIB_REFUSED:" + type(exc).__name__ + ":" + str(exc)[:160]) from exc
    try:
        message = profile.Gio.DBusMessage.new_method_call(
            "org.example.Lab", "/org/example/Lab", "org.example.Lab.Structural", "GeneratedLaw")
        message.set_body(body)
        blob = message.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
        parsed = profile.Gio.DBusMessage.new_from_blob(blob, profile.Gio.DBusCapabilityFlags.NONE)
    except Exception as exc:
        raise RuntimeError("NATIVE_GIO_DBUS_REFUSED:" + type(exc).__name__ + ":" + str(exc)[:160]) from exc
    parsed_body = parsed.get_body()
    if parsed_body is None:
        raise RuntimeError("NATIVE_GIO_DBUS_REFUSED:EMPTY_BODY_NOT_PRESERVED")
    if not body.equal(parsed_body):
        raise ValueError("NATIVE_DBus_PARSE_VALUE_MISMATCH")
    return body.get_type_string()


def _native_endian_profile(source, target, residual):
    rows=[]
    for name, byteorder in (("little", profile.Gio.DBusMessageByteOrder.LITTLE_ENDIAN),
                            ("big", profile.Gio.DBusMessageByteOrder.BIG_ENDIAN)):
        try:
            target_ir=json.loads(target); profile._validate_typed_ir_component(target_ir)
            target_body=profile.ir_to_variant(target_ir)
            restored=profile.reverse_tuple_component_projection(target,residual)
            restored_ir=json.loads(restored); profile._validate_typed_ir_component(restored_ir)
            restored_body=profile.ir_to_variant(restored_ir)
            original_body=profile.ir_to_variant(json.loads(source))
            def message(body):
                msg=profile.Gio.DBusMessage.new_method_call("org.example.Lab","/org/example/Lab",
                    "org.example.Lab.Structural","GeneratedLaw")
                msg.set_serial(900); msg.set_byte_order(byteorder); msg.set_body(body)
                blob=msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
                parsed=profile.Gio.DBusMessage.new_from_blob(blob,profile.Gio.DBusCapabilityFlags.NONE)
                rebuilt=parsed.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
                return msg, parsed, blob, rebuilt
            tmsg,tparsed,tblob,trebuilt=message(target_body)
            smsg,sparsed,sblob,srebuilt=message(original_body)
            rmsg,rparsed,rblob,rrebuilt=message(restored_body)
            body_present=tparsed.get_body() is not None
            accepted=body_present and tparsed.get_body().equal(target_body)
            rows.append({"byteorder":name,"target_serialization":"PASS" if tblob else "EMPTY_BLOB",
                "target_deserialization":"PASS" if accepted else "REFUSED_OR_EMPTY_BODY",
                "target_binary_identity_after_parse_reserialize":tblob==trebuilt,
                "value_equivalence":accepted,"signature_preserved":body_present and tparsed.get_body().get_type_string()==target_body.get_type_string(),
                "metadata_preserved":tparsed.get_message_type()==tmsg.get_message_type() and tparsed.get_path()==tmsg.get_path()
                    and tparsed.get_interface()==tmsg.get_interface() and tparsed.get_member()==tmsg.get_member()
                    and tparsed.get_byte_order()==byteorder,
                "source_binary_identity_after_parse_reserialize":sblob==srebuilt,
                "reverse_binary_identity_to_external_source":rblob==sblob,
                "reverse_consumed_only_target_and_residual":True,
                "source_comparison_external_to_inverse":True,
                "source_target_binary_equal":sblob==tblob,
                "source_target_value_equal":original_body.equal(target_body),
                "target_blob_sha256":hashlib.sha256(tblob).hexdigest(),
                "source_blob_sha256":hashlib.sha256(sblob).hexdigest(),
                "reversed_blob_sha256":hashlib.sha256(rblob).hexdigest(),
                "gio_status":"PASS" if accepted else "REFUSED"})
        except Exception as exc:
            rows.append({"byteorder":name,"gio_status":"REFUSED","error_type":type(exc).__name__,"diagnostic":str(exc)[:180],
                "reverse_consumed_only_target_and_residual":True,"source_comparison_external_to_inverse":True})
    return rows


def _replace_value(node):
    """Produce a same-typed value change where a scalar witness exists."""
    changed = copy.deepcopy(node)
    if changed.get("kind") == "scalar":
        code = changed["signature"]
        value = changed["value"]
        if code == "d":
            changed["value"] = (float.fromhex(value) + 1.0).hex()
        elif code == "b":
            changed["value"] = not value
        elif code == "s":
            changed["value"] = value + ".candidate"
        elif code == "o":
            changed["value"] = "/org/example/Candidate"
        elif code == "g":
            changed["value"] = "s" if value != "s" else "i"
        elif code == "y":
            changed["value"] = 0 if value == 255 else value + 1
        else:
            changed["value"] = value + 1
        return changed, True
    for index, child in enumerate(changed.get("children", [])):
        replacement, changed_value = _replace_value(child)
        if changed_value:
            changed["children"][index] = replacement
            return changed, True
    return changed, False


def run():
    pool, _ = grammar.grow_grammar(depth_limit=3, total_budget=512, per_production_budget=96)
    counts = Counter()
    refusals = Counter()
    signature_count = Counter()
    examples = []
    attempts = []
    for signature, derivation in sorted(pool.items()):
        term = derivation["term"]
        witness = grammar.witness(term)
        native = profile.GLib.Variant("(" + signature + ")", (witness,))
        source = json.dumps(profile.variant_to_ir(native), ensure_ascii=False,
                            sort_keys=True, separators=(",", ":")).encode("utf-8")
        root = json.loads(source)
        for parent_path, parent in _structure_parents(root):
            children = parent["children"]
            candidates = []
            for index in range(len(children)):
                candidates.append({"operation": "REMOVE", "index": index})
                replacement, value_changed = _replace_value(children[index])
                candidates.append({"operation": "REPLACE", "index": index,
                                   "component": replacement,
                                   "replacement_value_changed": value_changed})
            for index in range(len(children) + 1):
                if children:
                    candidates.append({"operation": "INSERT", "index": index,
                                       "component": children[min(index, len(children) - 1)]})
            if len(children) > 1:
                candidates.append({"operation": "PERMUTE", "index": 0,
                                   "permutation": list(reversed(range(len(children))))})
            for edit in candidates:
                operation = edit["operation"]
                if operation == "REPLACE":
                    counts["REPLACE_VALUE_CHANGED" if edit.get("replacement_value_changed")
                           else "REPLACE_VALUE_UNCHANGED_EMPTY_CONTAINER"] += 1
                key = (operation, signature)
                signature_count[key] += 1
                selection = {"parent_path": parent_path, **edit}
                selection.pop("replacement_value_changed", None)
                parent_features=_parent_type_features(root,parent_path,edit)
                row = {"source_signature": signature, "source_kind_family": _kind_family(signature),
                       "operation": operation, "depth": len(parent_path),
                       "parent_path": parent_path, "position": edit.get("index"),
                       **parent_features,
                       "configured_byte_order": "NATIVE_DEFAULT_UNCONTROLLED",
                       "glib_variant_validation": "PENDING", "gio_dbus_validation": "PENDING",
                       "reversible": False, "refusal_category": None,
                       "target_signature": None}
                try:
                    target, residual, evidence = profile.apply_tuple_structure_transform(source, selection)
                    target_tree=json.loads(target.decode("utf-8"))
                    target_parent=_at_path(target_tree,parent_path)
                    row["parent_signature_after"] = target_parent.get("signature")
                    row["parent_cardinality_after"] = len(target_parent.get("children",[]))
                    row["child_signatures_after"] = [x.get("signature") for x in target_parent.get("children",[])]
                    restored = profile.reverse_tuple_component_projection(target, residual)
                    if restored != source:
                        raise ValueError("INDEPENDENT_REVERSE_MISMATCH")
                    counts[operation + ":REVERSIBLE"] += 1
                    row["reversible"] = True
                    row["byte_order_validation"] = _native_endian_profile(source, target, residual)
                    try:
                        target_signature = _native_dbus_validate(target)
                        counts[operation + ":NATIVE_GIO_DBUS_ACCEPTED"] += 1
                        native_result = "NATIVE_GIO_DBUS_ACCEPTED"
                        row["glib_variant_validation"] = "PASS"
                        row["gio_dbus_validation"] = "PASS"
                        row["target_signature"] = target_signature
                    except Exception as exc:
                        reason = type(exc).__name__ + ":" + str(exc)[:160]
                        refusals[operation + ":" + reason] += 1
                        if "NATIVE_GLIB_REFUSED:" in str(exc):
                            layer = "NATIVE_GLIB_REFUSED"
                        elif "NATIVE_GIO_DBUS_REFUSED:" in str(exc):
                            layer = "NATIVE_GIO_DBUS_REFUSED"
                        else:
                            layer = "NATIVE_VALIDATION_ERROR"
                        counts[operation + ":" + layer] += 1
                        native_result = layer
                        row["glib_variant_validation"] = "PASS" if layer == "NATIVE_GIO_DBUS_REFUSED" else "REFUSED_OR_ERROR"
                        row["gio_dbus_validation"] = "REFUSED" if layer == "NATIVE_GIO_DBUS_REFUSED" else "NOT_REACHED_OR_ERROR"
                        row["refusal_category"] = layer + ":" + type(exc).__name__
                        target_signature = None
                    row["residual_sha256"] = evidence["residual_sha256"]
                    if len(examples) < 80:
                        examples.append({"source_signature": signature,
                            "source_derivation": repr(derivation["term"]), "parent_path": parent_path,
                            "operation": operation, "index": edit.get("index"),
                            "replacement_value_changed": edit.get("replacement_value_changed"),
                            "target_signature": target_signature, "native_status": native_result,
                            "residual_sha256": evidence["residual_sha256"],
                            "inverse_consumed_only_target_and_residual": True,
                            "residual_minimality": "NOT_ESTABLISHED"})
                except Exception as exc:
                    reason = type(exc).__name__ + ":" + str(exc)[:160]
                    refusals[operation + ":" + reason] += 1
                    counts[operation + ":TRANSFORM_REFUSED"] += 1
                    row["refusal_category"] = "TRANSFORM_CONSTRAINT:" + type(exc).__name__ + ":" + str(exc)[:160]
                    row["glib_variant_validation"] = "NOT_REACHED"
                    row["gio_dbus_validation"] = "NOT_REACHED"
                attempts.append(row)
    handle_signatures = sorted(signature for signature in pool if "h" in signature)
    handle_attempts = sum(count for (operation, signature), count in signature_count.items()
                          if "h" in signature)
    return {"schema": "IR_512_DERIVATION_STRUCTURAL_LAW_CAMPAIGN_V1",
        "derivation_tree_count": len(pool), "distinct_signatures": len(pool),
        "operation_counts": dict(sorted(counts.items())),
        "attempts_by_operation_and_source_signature": dict(sorted((f"{op}|{sig}", n)
            for (op, sig), n in signature_count.items())),
        "refusal_classes": dict(sorted(refusals.items())), "sample_rows": examples,
        "attempt_records": attempts,
        "source_blob_retained": False, "source_value_passed_to_inverse": False,
        "inverse_contract": ["serialized target IR", "independent typed residual"],
        "native_validation": "GLib.Variant plus local Gio.DBusMessage serialization and parse",
        "handle_profiles": {"source_signatures_containing_h": len(handle_signatures),
            "structural_attempts": handle_attempts, "descriptor_created": False,
            "unix_fd_list_attached": False, "transport_performed": False,
            "qualification": "STRUCTURAL_HANDLE_TYPE_ONLY; no FD transport claim"},
        "message_sent_to_bus": False, "service_method_invoked": False,
        "qualification": "BOUNDED_GENERATED_STRUCTURAL_LAWS; no universal grammar or semantic equivalence claim"}


if __name__ == "__main__":
    print(json.dumps(run(), ensure_ascii=False, sort_keys=True))
