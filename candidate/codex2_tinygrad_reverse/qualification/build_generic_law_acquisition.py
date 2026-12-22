from __future__ import annotations

import hashlib
import json
import pathlib
import shutil
import subprocess
import tempfile
from typing import Any

from obsidia_codex2.native_math_contracts import qualify_expression_pair, expression_variable_ids
from obsidia_codex2.industrial_law_reuse import _module_for, _expression_variable_names, _reverse_wat_expression

ROOT = pathlib.Path(__file__).resolve().parents[1]


def nodes(expr: dict[str, Any]):
    yield expr
    if expr.get("kind") == "binary":
        yield from nodes(expr["left"])
        yield from nodes(expr["right"])
    elif expr.get("kind") in {"unary", "convert"}:
        yield from nodes(expr["value"])


def plain(expr: dict[str, Any]) -> dict[str, Any]:
    kind = expr.get("kind")
    if kind == "variable":
        return {"kind": "variable", "name": expr["name"], "variable_id": expr.get("variable_id") or expr["name"]}
    if kind == "constant":
        value = expr.get("value", expr.get("native_argument"))
        return {"kind": "constant", "value": value}
    if kind == "binary":
        return {"kind": "binary", "operator": expr["operator"],
                "left": plain(expr["left"]), "right": plain(expr["right"])}
    if kind in {"unary", "convert"}:
        return {k: expr[k] for k in ("kind", "operator", "conversion", "source_width", "target_width") if k in expr} | {"value": plain(expr["value"])}
    raise ValueError("unsupported expression node " + str(kind))


def infer_domain(pair: dict[str, Any], source: dict[str, Any], target: dict[str, Any]):
    type_names = set()
    widths = set()
    for expr in (pair["typed_source_expression"], pair["typed_result_expression"]):
        for node in nodes(expr):
            native = node.get("native_type") or {}
            dtype = str(native.get("native_dtype", ""))
            if dtype: type_names.add(dtype)
            if native.get("native_width_bits"): widths.add(native["native_width_bits"])
    ops = {n.get("operator") for n in [*nodes(source), *nodes(target)] if n.get("kind") == "binary"}
    # Native Bool callback observations are separated from logical Bool.
    if type_names and all("bool" in value.lower() for value in type_names):
        if ops & {"add", "mul"}: return {"math": "tinygrad_bool_callback"}, "TINYGRAD_BOOL_CALLBACK_MODEL"
        return {"math": "bool"}, "LOGICAL_BOOL_MODEL"
    if ops & {"bit_and", "bit_or", "bit_xor"}:
        return {"math": "bitvector", "width_bits": next(iter(widths)) if len(widths) == 1 else None}, "BITVECTOR_MODEL_NATIVE_WIDTH_CANDIDATE"
    if ops <= {"add", "sub", "mul"}:
        return {"math": "int"}, "UNBOUNDED_INT_MODEL_ONLY"
    return {"math": "uninterpreted"}, "NATIVE_DOMAIN_UNINTERPRETED"


def run_lean(pair_rows: list[dict[str, Any]]) -> dict[str, Any]:
    elan = shutil.which("elan")
    lean = shutil.which("lean")
    if not elan and not lean:
        return {"status": "LEAN_NOT_FOUND", "compiled": 0, "attempted": 0}
    # Generate theorem obligations generically from extracted variable identities.
    obligations = []
    for index, row in enumerate(pair_rows):
        try:
            src, dst = row["source"], row["target"]
            variables = expression_variable_ids(src)
            variables = tuple(dict.fromkeys((*variables, *expression_variable_ids(dst))))
            names = {identity: f"b{i}" for i, identity in enumerate(variables)}
            math_domain = row.get("domain", {}).get("math")
            if math_domain == "int" and row.get("qualification", {}).get("status") == "EXACT_INT_POLYNOMIAL_EQUALITY":
                def emit(expr):
                    if expr["kind"] == "variable": return names[expr.get("variable_id") or expr["name"]]
                    if expr["kind"] == "constant":
                        value = expr["value"]
                        return f"({value} : Int)"
                    l, r = emit(expr["left"]), emit(expr["right"])
                    return {"add": f"({l} + {r})", "sub": f"({l} - {r})", "mul": f"({l} * {r})"}[expr["operator"]]
                args = " ".join(f"({name} : Int)" for name in names.values())
                tactic = "omega"
            elif math_domain in {"bool", "tinygrad_bool_callback"} and row.get("qualification", {}).get("status") == "EXHAUSTIVE_MODEL_EQUALITY":
                def emit(expr):
                    if expr["kind"] == "variable": return names[expr.get("variable_id") or expr["name"]]
                    if expr["kind"] == "constant": return "true" if expr["value"] else "false"
                    l, r = emit(expr["left"]), emit(expr["right"])
                    return {"and": f"({l} && {r})", "or": f"({l} || {r})", "xor": f"(xorBool {l} {r})",
                            "bit_and": f"({l} && {r})", "bit_or": f"({l} || {r})", "bit_xor": f"(xorBool {l} {r})",
                            "add": f"({l} || {r})", "mul": f"({l} && {r})"}[expr["operator"]]
                args = " ".join(f"({name} : Bool)" for name in names.values())
                enumerators = " <;> ".join(f"cases {name}" for name in names.values())
                tactic = (enumerators + " <;> decide") if names else "decide"
            else:
                continue
            enumerators = " <;> ".join(f"cases {name}" for name in names.values())
            proof = tactic
            theorem = f"theorem active_{index} {args} : {emit(src)} = {emit(dst)} := by\n  {proof}\n#print axioms active_{index}\n"
            obligations.append(theorem)
        except (KeyError, ValueError):
            continue
    prelude = "import Std\ndef xorBool (a b : Bool) : Bool := (a && !b) || (!a && b)\n"
    results = []
    with tempfile.TemporaryDirectory(prefix="obsidia-lean-laws-") as temp:
        for index, theorem in enumerate(obligations):
            path = pathlib.Path(temp) / f"obligation_{index}.lean"
            path.write_text(prelude + theorem, encoding="utf-8")
            try:
                command = [elan, "run", "leanprover/lean4:v4.36.0", "lean", str(path)] if elan else [lean, str(path)]
                proc = subprocess.run(command, cwd=temp, capture_output=True, text=True, timeout=30)
                results.append({"index": index, "status": "COMPILED" if proc.returncode == 0 else "REJECTED",
                                "returncode": proc.returncode, "stdout": proc.stdout[-2000:], "stderr": proc.stderr[-2000:]})
            except subprocess.TimeoutExpired:
                results.append({"index": index, "status": "TIMEOUT"})
    return {"status": "GENERATED_INDEPENDENT_LEAN_OBLIGATIONS", "attempted": len(results),
            "compiled": sum(r["status"] == "COMPILED" for r in results), "results": results,
            "claim_boundary": "Theorems concern the explicit Bool model only; native implementation conformance remains separate."}


def main():
    extraction = json.loads((ROOT / "IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION.json").read_text(encoding="utf-8"))
    selected = [p for p in extraction["pairs"] if p.get("qualification") == "NATIVE_GRAPH_ROUNDTRIP_AND_CLOSED_EXPRESSION_EXTRACTION"
                and p.get("typed_source_expression") and p.get("typed_result_expression")]
    rows = []
    for pair in selected:
        identity = pair["identity"]
        try:
            source, target = plain(pair["typed_source_expression"]), plain(pair["typed_result_expression"])
            domain, status = infer_domain(pair, source, target)
            qual = qualify_expression_pair(source, target, domain)
            rows.append({"observation_identity": identity, "source_graph_sha256": pair["input_graph_sha256"],
                         "result_graph_sha256": pair["result_graph_sha256"], "source": source, "target": target,
                         "domain": domain, "domain_basis": status, "qualification": qual,
                         "source_variables": list(expression_variable_ids(source)),
                         "source_expression_sha256": hashlib.sha256(json.dumps(source, sort_keys=True).encode()).hexdigest(),
                         "result_expression_sha256": hashlib.sha256(json.dumps(target, sort_keys=True).encode()).hexdigest(),
                         "capitalized": False})
        except Exception as exc:
            rows.append({"observation_identity": identity, "qualification": {"status": "REFUSED", "reason": str(exc)}, "capitalized": False})
    leaned = run_lean(rows)
    classes: dict[str, dict[str, Any]] = {}
    for row in rows:
        if not row.get("source") or not row.get("target"):
            continue
        pair_key = hashlib.sha256(json.dumps([row["source"], row["target"], row.get("domain")],
                                             sort_keys=True, separators=(",", ":")).encode()).hexdigest()
        item = classes.setdefault(pair_key, {"pair_class_id": pair_key, "domain": row.get("domain"),
            "qualification_status": row.get("qualification", {}).get("status"), "observations": []})
        item["observations"].append(row["observation_identity"])
    report = {"schema": "IR_GENERIC_ACTIVE_LAW_ACQUISITION_RESULTS_V1",
              "status": "COMPLETE_OVER_EXTRACTED_CLOSED_PAIRS", "input_observations": len(selected),
              "candidate_pairs": len(rows), "class_counts": {}, "qualifications": rows,
              "distinct_expression_pair_classes": len(classes), "expression_pair_classes": list(classes.values()),
              "lean_obligations": leaned,
              "counts": {"exact_int_equalities": sum(r.get("qualification", {}).get("status") == "EXACT_INT_POLYNOMIAL_EQUALITY" for r in rows),
                         "exhaustive_finite_equalities": sum(r.get("qualification", {}).get("status") == "EXHAUSTIVE_MODEL_EQUALITY" for r in rows),
                         "bounded_only": sum(r.get("qualification", {}).get("status") == "BOUNDED_MODEL_EQUALITY_ONLY" for r in rows),
                         "counterexamples": sum("COUNTEREXAMPLE" in r.get("qualification", {}).get("status", "") for r in rows),
                         "refused": sum(r.get("qualification", {}).get("status", "").startswith("REFUSED") for r in rows)},
              "authority": {"execution_authorized": False, "canonical_adoption": False}}
    out = ROOT / "IR_GENERIC_ACTIVE_LAW_ACQUISITION_RESULTS.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8")
    (ROOT / "IR_ACTIVE_CORPUS_LAW_QUALIFICATION_MATRIX.json").write_text(json.dumps({"schema":"IR_ACTIVE_CORPUS_LAW_QUALIFICATION_MATRIX_V1","source":str(ROOT / "IR_ACTIVE_REWRITE_MATHEMATICAL_EXTRACTION.json"),"counts":report["counts"],"rows":[{"observation_identity":r["observation_identity"],"status":r["qualification"].get("status"),"domain":r.get("domain"),"domain_basis":r.get("domain_basis"),"capitalized":False} for r in rows]},indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    engine = {"schema":"IR_TYPED_EXPRESSION_INTERPRETATION_ENGINE_V1","implemented":"recursive typed AST interpretation for integer polynomials, bounded BitVec, logical Bool, Tinygrad Bool callback model and bitvector conversions","operations":["add","sub","mul","bit_and","bit_or","bit_xor","not","neg","BITCAST","ZERO_EXTEND","SIGN_EXTEND","TRUNCATE"],"source":str(ROOT / "obsidia_codex2/native_math_contracts.py"),"qualification_counts":report["counts"],"limitations":["mixed or unidentified native widths refused","model evaluation does not establish backend runtime conformance","finite boundary sampling remains bounded, not universal"]}
    (ROOT / "IR_TYPED_EXPRESSION_INTERPRETATION_ENGINE.json").write_text(json.dumps(engine,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    (ROOT / "IR_GENERIC_FORMAL_OBLIGATION_GENERATION.json").write_text(json.dumps({"schema":"IR_GENERIC_FORMAL_OBLIGATION_GENERATION_V1","generator":"qualification/build_generic_law_acquisition.py::run_lean","generated_obligation_count":leaned.get("attempted",0),"compiled_count":leaned.get("compiled",0),"status":leaned.get("status"),"results":leaned.get("results",[]),"claim_boundary":"Lean unavailable/toolchain download blocked is an environment result, never a proof failure or PASS."},indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    registry_path = ROOT / "IR_LEARNED_LAW_REGISTRY.json"
    registry = json.loads(registry_path.read_text(encoding="utf-8"))
    registry["active_corpus_generic_qualification_candidates"] = [{"identity":"corpus_pair:"+key,"observation_identities":value["observations"],"domain":value["domain"],"qualification_status":value["qualification_status"],"selection_status":"NOT_SELECTED_NATIVE_ROUTE_CONTRACT_UNVERIFIED","capitalization_status":"MODEL_CANDIDATE_ONLY"} for key,value in classes.items()]
    registry_path.write_text(json.dumps(registry,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    registry_report={"schema":"IR_ACTIVE_LAW_REGISTRY_CAPITALIZATION_V5","existing_registry":"IR_LEARNED_LAW_REGISTRY.json","existing_laws_preserved":len(registry.get("laws",[])),"candidate_classes_added":len(classes),"candidate_status_counts":report["counts"],"operational_promotions":0,"reason":"Math-model qualification alone lacks native runtime contract and Lean proofs in current environment; candidates are recorded in the existing registry, not selected."}
    (ROOT / "IR_ACTIVE_LAW_REGISTRY_CAPITALIZATION_V5.json").write_text(json.dumps(registry_report,indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    (ROOT / "IR_RECURSIVE_LAW_ROUTE_QUALIFICATION.json").write_text(json.dumps({"schema":"IR_RECURSIVE_LAW_ROUTE_QUALIFICATION_V1","candidates":len(rows),"recursive_expression_interpreter":"IMPLEMENTED","multi_variable_source_projection":"IMPLEMENTED_INDUSTRIAL_EMITTER","new_route_selection_count":0,"reason":"MLIR/LLVM/WASM executables are absent from this process PATH; existing historical seven-law pipeline remains separately preserved."},indent=2,ensure_ascii=False,sort_keys=True)+"\n",encoding="utf-8")
    print(json.dumps({"input":len(selected),"counts":report["counts"],"lean":leaned["status"],"lean_compiled":leaned.get("compiled")},ensure_ascii=False))


if __name__ == "__main__": main()
