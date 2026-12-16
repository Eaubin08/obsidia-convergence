"""Turn an existing introspection declaration artifact into local typed contracts."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
import sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib
import active_dbus_grammar_acquisition_wsl as grammar


def run(xml_path: Path) -> dict:
    raw = xml_path.read_bytes()
    xml_text = raw.decode("utf-8")
    root = Gio.DBusNodeInfo.new_for_xml(xml_text)
    pool, _ = grammar.grow_grammar(depth_limit=3, total_budget=512, per_production_budget=96)
    contracts, method_rows, signal_rows, property_rows, unsupported = [], [], [], [], []
    additional_witnesses = {
        "a{ss}": {"candidate": "value"},
        "a{sv}": {"candidate": GLib.Variant("s", "value")},
        "a{sas}": {"candidate": ["value"]},
    }
    def witness(sig):
        if sig in pool:
            return grammar.witness(pool[sig]["term"]), "BALANCED_512_TERM_POOL"
        if sig in additional_witnesses:
            return additional_witnesses[sig], "FIXED_ADDITIONAL_NATIVE_WITNESS"
        raise KeyError(sig)
    for interface in root.interfaces:
        for method in interface.methods:
            inputs = [{"name": arg.name or f"arg_{i}", "signature": arg.signature}
                      for i, arg in enumerate(method.in_args or [])]
            outputs = [{"name": arg.name or f"arg_{i}", "signature": arg.signature}
                       for i, arg in enumerate(method.out_args or [])]
            row = {"interface": interface.name, "member": method.name,
                   "input_fields": inputs, "output_fields": outputs,
                   "input_cardinality": len(inputs), "output_cardinality": len(outputs),
                   "invocation_performed": False}
            signatures = [x["signature"] for x in inputs + outputs]
            try:
                for sig in signatures:
                    if not GLib.VariantType.string_is_valid(sig) or not GLib.Variant.is_signature(sig):
                        raise ValueError("NATIVE_SIGNATURE_REFUSED:" + sig)
                    GLib.VariantType.new(sig)
                supported = set(pool) | set(additional_witnesses)
                missing = [sig for sig in signatures if sig not in supported]
                if missing:
                    row["formation_status"] = "SIGNATURE_VALID_BUT_WITNESS_OUTSIDE_512_TERM_POOL"
                    row["uncovered_signatures"] = sorted(set(missing))
                    unsupported.extend({"interface": interface.name, "member": method.name,
                                        "signature": sig, "reason": "OUTSIDE_BOUNDED_WITNESS_POOL"}
                                       for sig in sorted(set(missing)))
                else:
                    in_sig = "(" + "".join(x["signature"] for x in inputs) + ")"
                    out_sig = "(" + "".join(x["signature"] for x in outputs) + ")"
                    in_values = [witness(x["signature"])[0] for x in inputs]
                    out_values = [witness(x["signature"])[0] for x in outputs]
                    if inputs:
                        GLib.Variant(in_sig, tuple(in_values))
                    if outputs:
                        GLib.Variant(out_sig, tuple(out_values))
                    row.update({"input_contract_signature": in_sig,
                        "output_contract_signature": out_sig,
                        "witness_provenance": sorted(set(witness(x["signature"])[1]
                            for x in inputs + outputs)),
                        "formation_status": "NATIVE_GLIB_CONTRACT_WITNESS_CONSTRUCTED"})
                    contracts.append({"interface": interface.name, "member": method.name,
                        "kind": "METHOD", "input": {"signature": in_sig, "fields": inputs,
                            "cardinality": len(inputs)}, "output": {"signature": out_sig,
                            "fields": outputs, "cardinality": len(outputs)},
                        "constraints": ["ORDERED_FIELDS", "DECLARED_CARDINALITY", "GLIB_NATIVE_SIGNATURES"],
                        "witness_provenance": sorted(set(witness(x["signature"])[1]
                            for x in inputs + outputs)),
                        "business_behavior_invoked": False})
            except Exception as exc:
                row["formation_status"] = "NATIVE_FORMATION_REFUSED"
                row["diagnostic"] = type(exc).__name__ + ":" + str(exc)[:180]
            method_rows.append(row)
        for signal in interface.signals:
            args = [{"name": arg.name or f"arg_{i}", "signature": arg.signature}
                    for i, arg in enumerate(signal.args or [])]
            statuses = [GLib.VariantType.string_is_valid(arg["signature"]) and
                        GLib.Variant.is_signature(arg["signature"]) for arg in args]
            signal_rows.append({"interface": interface.name, "member": signal.name,
                "ordered_fields": args, "cardinality": len(args),
                "signature_status": "NATIVE_VALID" if all(statuses) else "NATIVE_REFUSED",
                "event_emitted": False})
        for prop in interface.properties:
            valid = GLib.VariantType.string_is_valid(prop.signature) and GLib.Variant.is_signature(prop.signature)
            property_rows.append({"interface": interface.name, "member": prop.name,
                "signature": prop.signature, "access_flags": int(prop.flags),
                "native_signature_status": "NATIVE_VALID" if valid else "NATIVE_REFUSED",
                "property_read_or_written": False})
    return {"schema": "IR_NATIVE_INTROSPECTION_CONTRACT_CONSUMPTION_V1",
        "source": {"artifact": xml_path.name, "sha256": hashlib.sha256(raw).hexdigest(),
            "native_parser": "Gio.DBusNodeInfo.new_for_xml", "native_parse": "PASS",
            "provenance": "EXISTING_CAMPAIGN_INTROSPECTION_ARTIFACT; this run re-parsed the stored XML"},
        "interface_count": len(root.interfaces), "method_count": len(method_rows),
        "signal_count": len(signal_rows), "property_count": len(property_rows),
        "method_contract_count": len(contracts), "method_rows": method_rows,
        "contracts": contracts, "signals": signal_rows, "properties": property_rows,
        "witness_pool_size": len(pool), "unsupported_or_unwitnessed": unsupported,
        "methods_invoked": False, "signals_emitted": False, "properties_read_or_written": False,
        "transport_performed": False,
        "qualification": "DECLARATION_DERIVED_TYPED_CONTRACT_CANDIDATES; no method behavior or transport qualification"}


if __name__ == "__main__":
    report = run(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(report, ensure_ascii=False,
        sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("interface_count", "method_count", "signal_count",
        "property_count", "method_contract_count", "witness_pool_size", "methods_invoked")}, sort_keys=True))
