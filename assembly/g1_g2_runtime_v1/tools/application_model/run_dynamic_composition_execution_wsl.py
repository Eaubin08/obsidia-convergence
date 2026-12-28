"""Execute value-sensitive competing routes through the historical composer."""
import copy, hashlib, json, sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import obsidia_translation_composition_v1 as composer
import dbus_binary_representation_profile_wsl as profile

repo=Path(__file__).resolve().parents[4]
campaign=repo/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
source=profile.GLib.Variant("((isb))",((7,"seven",True),))
source_ir=profile.variant_to_ir(source)
profile._validate_typed_ir_component(source_ir)
source_bytes=json.dumps(source_ir,sort_keys=True,separators=(",",":")).encode()
failed_intermediates=[]
valid_residuals=[]
execution=[]

def edge(src,dst,name,fn,*,loss=(),inverse="EXACT_TYPED_INVERSE",out_contract=None,in_contract=None):
    return {"source":src,"target":dst,"engine":name,"fn":fn,"loss":list(loss),"inverse":inverse,
      "input_contract":in_contract or {"representation":src,"python_type":"bytes","schema_id":"TYPED_IR_BYTES_V1"},
      "output_contract":out_contract or {"representation":dst,"python_type":"bytes","schema_id":"TYPED_IR_BYTES_V1"}}

def broken_value_route(value,context):
    tree=json.loads(value)
    # Deliberately produce a dynamically invalid intermediate value, while the declared edge contract is compatible.
    tree["children"][0]["children"][0]["value"]="not-an-integer"
    try: profile._validate_typed_ir_component(tree)
    except Exception as exc:
        failed_intermediates.append({"stage":"after_direct_route_edge","diagnostic":str(exc),"kind":"DYNAMIC_FORMATION_REFUSAL"})
        raise ValueError("DYNAMIC_INTERMEDIATE_FORMATION_REFUSED:"+str(exc)) from exc
    raise AssertionError("counterexample unexpectedly passed the recursive validator")

def remove_first(value,context):
    profile._validate_typed_ir_component(json.loads(value))
    target,residual,ev=profile.apply_tuple_structure_transform(value,{"operation":"REMOVE","parent_path":[0],"index":0})
    profile._validate_typed_ir_component(json.loads(target)); valid_residuals.append(residual)
    execution.append({"operation":"REMOVE","input_sha256":ev["source_ir_sha256"],"output_sha256":ev["target_ir_sha256"],"residual_sha256":ev["residual_sha256"],"intermediate_validated":True})
    return target

def permute_tail(value,context):
    profile._validate_typed_ir_component(json.loads(value))
    target,residual,ev=profile.apply_tuple_structure_transform(value,{"operation":"PERMUTE","parent_path":[0],"index":0,"permutation":[1,0]})
    profile._validate_typed_ir_component(json.loads(target)); valid_residuals.append(residual)
    execution.append({"operation":"PERMUTE","input_sha256":ev["source_ir_sha256"],"output_sha256":ev["target_ir_sha256"],"residual_sha256":ev["residual_sha256"],"intermediate_validated":True})
    return target

edges=[{**edge("S","T","direct-low-cost-invalid-intermediate",broken_value_route),
         "required_context":{"projection_policy":"strict"}},
       edge("S","M","typed-remove",remove_first),
       edge("M","T","typed-permute",permute_tail)]
first=composer.select_transformation_path("S","T",edges=edges,context={"projection_policy":"strict"})
assert len(first)==1 and first[0]["engine"]=="direct-low-cost-invalid-intermediate"
failure=None
try:
    composer.compose_translation(source_format="S",target_format="T",source=source_bytes,source_ref="local:synthetic-typed-ir",context={"projection_policy":"strict"},edges=edges)
except composer.TranslationCompositionError as exc:
    failure={"message":str(exc),"failed_engine":getattr(exc,"edge_engine",None),"failed_source":getattr(exc,"edge_source",None),"failed_target":getattr(exc,"edge_target",None),"failed_edge_identity":getattr(exc,"edge_identity",None)}
assert failure and failed_intermediates
retry_context={"projection_policy":"strict","exclude_edge_identities":[failure["failed_edge_identity"]]}
second=composer.select_transformation_path("S","T",edges=edges,context=retry_context)
assert [e["engine"] for e in second]==["typed-remove","typed-permute"]
valid_residuals.clear(); execution.clear()
result=composer.compose_translation(source_format="S",target_format="T",source=source_bytes,source_ref="local:synthetic-typed-ir",context=retry_context,edges=edges)
target=result["result"]
target_tree=json.loads(target); profile._validate_typed_ir_component(target_tree)
body=profile.ir_to_variant(target_tree)
msg=profile.Gio.DBusMessage.new_method_call("org.example.Lab","/org/example/Lab","org.example.Lab.Structural","DynamicComposition")
msg.set_body(body); blob=msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE); parsed=profile.Gio.DBusMessage.new_from_blob(blob,profile.Gio.DBusCapabilityFlags.NONE)
assert parsed.get_body() is not None and body.equal(parsed.get_body())
reversed_value=target
reverse_rows=[]
for operation,residual in zip(("PERMUTE","REMOVE"),reversed(valid_residuals)):
    reversed_value=profile.reverse_tuple_component_projection(reversed_value,residual)
    profile._validate_typed_ir_component(json.loads(reversed_value))
    reverse_rows.append({"operation_inverse":operation,"residual_sha256":hashlib.sha256(residual).hexdigest(),"intermediate_validated":True})
assert json.loads(reversed_value)==source_ir
report={"schema":"IR_DYNAMIC_COMPOSITION_EXECUTION_RESULTS_V1","engine":"historical select_transformation_path + compose_translation",
 "source_contract":"GLib-formed ((isb)) local typed structure","source_sha256":hashlib.sha256(source_bytes).hexdigest(),
 "initial_static_selection":[e["engine"] for e in first],"dynamic_failure":failure,"invalid_intermediate":failed_intermediates,
 "retry_context":retry_context,"retry_selection":[e["engine"] for e in second],"excluded_engine_wide":False,"composition_status":result.get("status"),
 "runtime_transition_evidence":execution,"intermediates_validated":all(r["intermediate_validated"] for r in execution),
 "target_signature":body.get_type_string(),"native_gio_serialization_parse":"PASS",
 "residual_count":len(valid_residuals),"reverse_order":reverse_rows,"reverse_used_source":False,"reverse_equal_source_external_comparison":json.loads(reversed_value)==source_ir,
 "path_not_preconstructed":True,"selection_repeated_through_same_engine":True,
 "qualification":"BOUNDED_SYNTHETIC_VALUE_SENSITIVE_COMPOSITION; callback performs recursive typing checks at each edge; no service invocation/transport"}
(campaign/"IR_DYNAMIC_COMPOSITION_EXECUTION_RESULTS_20261216.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
(campaign/"IR_COMPOSITION_INTERMEDIATE_VALUE_VALIDATION_20261216.json").write_text(json.dumps({"schema":"IR_COMPOSITION_INTERMEDIATE_VALUE_VALIDATION_V1","transitions":execution,"invalid_intermediate_refusal":failed_intermediates,"recovered_by_alternate_route":True,"alternate_route":[e["engine"] for e in second],"final_glib_gio":"PASS","scope":"synthetic typed IR only; runtime checks reside in edge callbacks composed by existing engine"},ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"selected_initial":report["initial_static_selection"],"failure":failure,"retry":report["retry_selection"],"target":body.get_type_string(),"reverse":report["reverse_equal_source_external_comparison"]},ensure_ascii=False))
