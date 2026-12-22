"""Aggregate per-attempt evidence emitted by the structural law runner."""
import json
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
CAMPAIGN = ROOT / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
SOURCE = CAMPAIGN / "IR_512_DERIVATION_STRUCTURAL_LAW_CAMPAIGN.json"
TARGET = CAMPAIGN / "IR_512_STRUCTURAL_LAW_FINAL_MATRIX_20261216.json"

data = json.loads(SOURCE.read_text(encoding="utf-8"))
rows = data["attempt_records"]
assert len(rows) == 6128 and data["derivation_tree_count"] == 512

def aggregate(key):
    groups = defaultdict(Counter)
    for row in rows:
        value = row.get(key)
        if key == "byte_order_validation":
            value = "|".join(f"{item['byteorder']}:{item['gio_status']}" for item in value) if value else "NOT_REACHED"
        if isinstance(value, list):
            value = ".".join(map(str, value)) or "ROOT"
        if value is None:
            value = "NONE"
        c = groups[str(value)]
        c["attempts"] += 1
        c["distinct_transformations"] += 1
        c["reversible"] += int(row["reversible"])
        c["glib_pass"] += int(row["glib_variant_validation"] == "PASS")
        c["gio_pass"] += int(row["gio_dbus_validation"] == "PASS")
        c["glib_refused_or_error"] += int(row["glib_variant_validation"] == "REFUSED_OR_ERROR")
        c["gio_refused"] += int(row["gio_dbus_validation"] == "REFUSED")
        c["transformation_refused"] += int(row["refusal_category"] is not None and row["refusal_category"].startswith("TRANSFORM_CONSTRAINT"))
    return {k: dict(v) for k, v in sorted(groups.items())}

unique = {(r["operation"], r["source_signature"], tuple(r["parent_path"]), r["position"], r.get("target_signature"), r.get("residual_sha256"))
          for r in rows}
refusals = Counter(r["refusal_category"] for r in rows if r["refusal_category"])
out = {
    "schema": "IR_512_STRUCTURAL_LAW_FINAL_MATRIX_V1",
    "source_artifact": SOURCE.name,
    "source_rows": len(rows),
    "attempts": len(rows),
    "distinct_transformations": len(unique),
    "dimensions": {key: aggregate(key) for key in (
        "operation", "source_kind_family", "source_signature", "parent_kind",
        "parent_signature_before", "parent_signature_after", "parent_cardinality_before",
        "parent_cardinality_after", "child_signatures_before", "child_signatures_after",
        "proposed_child_signatures_after", "depth", "position",
        "configured_byte_order", "byte_order_validation", "refusal_category", "reversible",
        "glib_variant_validation", "gio_dbus_validation")},
    "refusal_category_counts": dict(sorted(refusals.items())),
    "byte_order_qualification": "The baseline mass counts remain per attempted transformation. Each successfully formed target now has separate little and big serialization/deserialization and target/residual Reverse profiles; refused transformations have no target endian trial.",
    "endian_validation_trials": sum(len(r.get("byte_order_validation", [])) for r in rows),
    "records": rows,
    "qualification": "Attempt-level evidence from the latest runner source. Gio success/refusal is independent of the Python transform; GLib variant construction is recorded as its preceding native validation stage."
}
TARGET.write_text(json.dumps(out, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
endian_rows=[]
for row in rows:
    for trial in row.get("byte_order_validation",[]):
        endian_rows.append({"operation":row["operation"],"source_signature":row["source_signature"],
            "depth":row["depth"],"parent_path":row["parent_path"],"position":row["position"],
            "transformation_reversible":row["reversible"],**trial})
endian_out={"schema":"IR_STRUCTURAL_BINARY_ENDIAN_QUALIFICATION_V1",
 "source_matrix":TARGET.name,"attempts_not_multiplied":len(rows),
 "distinct_transformations_not_multiplied":len(unique),"reversible_transformations":sum(bool(r["reversible"]) for r in rows),
 "native_endian_trials":len(endian_rows),"trials_by_order":{order:sum(r["byteorder"]==order for r in endian_rows) for order in ("little","big")},
 "trial_outcomes":{status:sum(r.get("gio_status")==status for r in endian_rows) for status in sorted({r.get("gio_status") for r in endian_rows})},
 "measures":["structural transformation attempt","GLib target construction","Gio serialization","Gio deserialization","binary identity after parse-reserialize","value equivalence","typed signature preservation","selected metadata preservation","Reverse from target and independent residual","external byte identity comparison"],
 "records":endian_rows,"transport_performed":False,"service_method_invoked":False,
 "qualification":"Little/big endian validation is per successful structural target; endian trials are not counted as additional transformation laws. Byte identity is expected within an order for parse-reserialize and for reconstructed source message; cross-order bytes are not asserted equal."}
(CAMPAIGN/"IR_STRUCTURAL_BINARY_ENDIAN_QUALIFICATION_20261216.json").write_text(json.dumps(endian_out,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"artifact": str(TARGET), "attempts": len(rows), "distinct_transformations": len(unique), "refusals": dict(refusals)}, ensure_ascii=False))
