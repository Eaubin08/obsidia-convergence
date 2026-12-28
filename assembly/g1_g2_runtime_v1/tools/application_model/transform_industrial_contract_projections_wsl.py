"""Apply existing four structural laws to bounded projections of real native declarations."""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import dbus_binary_representation_profile_wsl as profile

repo=Path(__file__).resolve().parents[3]
campaign=repo.parents[0]/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
artifact=campaign/"IR_COM_WINRT_GI_ETW_ACTIVE_CONTRACT_CONSUMPTION_20261216.json"
report=json.loads(artifact.read_text(encoding="utf-8"))
rows=[]
for family,contracts in report["samples_by_family"].items():
    for n,c in enumerate(contracts[:12]):
        params=[(p["name"],p["native_type"]) for p in c["parameters"]]
        # Loss-bounded projection: family, descriptor kind, name, parameter name/type labels,
        # count, and return label. Raw declarations remain in source artifacts.
        source=profile.GLib.Variant("(sssa(ss)is)",(family,c["descriptor_kind"],c["name"],params,c["cardinality"],c["return_type"]))
        src_tree=profile.variant_to_ir(source); profile._validate_typed_ir_component(src_tree)
        src=json.dumps(src_tree,ensure_ascii=False,sort_keys=True,separators=(",",":")).encode()
        ops=[
          {"operation":"REMOVE","parent_path":[],"index":1},
          {"operation":"REPLACE","parent_path":[],"index":2,"component":profile.variant_to_ir(profile.GLib.Variant("s",c["name"]+"#candidate"))},
          {"operation":"INSERT","parent_path":[],"index":6,"component":profile.variant_to_ir(profile.GLib.Variant("s","projection-marker"))},
          {"operation":"PERMUTE","parent_path":[],"index":0,"permutation":[2,0,1,3,4,5]},
        ]
        for edit in ops:
            try:
                target,residual,ev=profile.apply_tuple_structure_transform(src,edit)
                ttree=json.loads(target); profile._validate_typed_ir_component(ttree)
                body=profile.ir_to_variant(ttree)
                msg=profile.Gio.DBusMessage.new_method_call("org.example.Lab","/org/example/Lab","org.example.Lab.Structural","ContractProjection")
                msg.set_body(body); blob=msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
                parsed=profile.Gio.DBusMessage.new_from_blob(blob,profile.Gio.DBusCapabilityFlags.NONE)
                if parsed.get_body() is None or not parsed.get_body().equal(body): raise ValueError("NATIVE_PROJECTION_MISMATCH")
                rebuilt=profile.reverse_tuple_component_projection(target,residual)
                reverse_ok=json.loads(rebuilt)==src_tree
                if not reverse_ok: raise ValueError("INDEPENDENT_REVERSE_MISMATCH")
                rows.append({"family":family,"contract_identity":c["native_identity"],"source_descriptor_kind":c["descriptor_kind"],
                  "operation":edit["operation"],"source_signature":source.get_type_string(),"target_signature":body.get_type_string(),
                  "projection_parameter_cardinality":c["cardinality"],"glib":"PASS","gio":"PASS","reverse":"PASS",
                  "residual_sha256":ev["residual_sha256"],"source_used_by_inverse":False,
                  "qualification":"STRUCTURAL_TRANSFORM_OF_LOSS_BOUNDED_TYPED_METADATA_PROJECTION; does not mutate/register/invoke native declaration"})
            except Exception as exc:
                rows.append({"family":family,"contract_identity":c["native_identity"],"operation":edit["operation"],
                    "status":"REFUSED","error_type":type(exc).__name__,"diagnostic":str(exc)[:180]})
counts={f:{"sample_contracts":len(report["samples_by_family"][f][:12]),"transformation_attempts":sum(r.get("family")==f for r in rows),
 "passed":sum(r.get("family")==f and r.get("status") is None for r in rows),"refused":sum(r.get("family")==f and r.get("status")=="REFUSED" for r in rows)} for f in report["families"]}
report["structural_projection_campaign"]={"same_existing_laws_for_all_families":["REMOVE","INSERT","REPLACE","PERMUTE"],"counts":counts,
 "attempts":len(rows),"passed":sum(r.get("status") is None for r in rows),"refused":sum(r.get("status")=="REFUSED" for r in rows),
 "native_gio":"local message serialization/parse only","inverse":"existing target+residual reverse; source used only in external comparison",
 "losses":["This is a loss-bounded common typed projection of declaration metadata.","Native ABI type identities are retained as text labels in projection and are not executable COM/WinRT/GI/ETW declarations."],"rows":rows}
artifact.write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"attempts":len(rows),"passed":report["structural_projection_campaign"]["passed"],"refused":report["structural_projection_campaign"]["refused"],"families":counts},ensure_ascii=False))
