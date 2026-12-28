"""Exercise all ordered pairs of four structural families and compare reverse paths."""
import copy,hashlib,json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import dbus_binary_representation_profile_wsl as profile

repo=Path(__file__).resolve().parents[3]
campaign=repo.parents[0]/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
source=profile.GLib.Variant("(isb)",(7,"seven",True))
source_tree=profile.variant_to_ir(source); profile._validate_typed_ir_component(source_tree)
source_bytes=json.dumps(source_tree,sort_keys=True,separators=(",",":")).encode()
families=("REMOVE","INSERT","REPLACE","PERMUTE")

def scalar_change(node):
    n=copy.deepcopy(node); code=n["signature"]; v=n["value"]
    if code=="b": n["value"]=not v
    elif code=="s": n["value"]=v+"#r"
    elif code=="i": n["value"]=v+1
    elif code=="u": n["value"]=v+1
    return n

def apply(value,op):
    tree=json.loads(value); profile._validate_typed_ir_component(tree); children=tree["children"]
    if op=="REMOVE": sel={"operation":op,"parent_path":[],"index":0}
    elif op=="INSERT": sel={"operation":op,"parent_path":[],"index":1,"component":profile.variant_to_ir(profile.GLib.Variant("u",99))}
    elif op=="REPLACE": sel={"operation":op,"parent_path":[],"index":0,"component":scalar_change(children[0])}
    else: sel={"operation":op,"parent_path":[],"index":0,"permutation":[1,0]+list(range(2,len(children)))}
    target,residual,ev=profile.apply_tuple_structure_transform(value,sel)
    profile._validate_typed_ir_component(json.loads(target))
    return target,residual,ev

def native(target):
    body=profile.ir_to_variant(json.loads(target))
    msg=profile.Gio.DBusMessage.new_method_call("org.example.Lab","/org/example/Lab","org.example.Lab.Structural","CompositionPair")
    msg.set_body(body); blob=msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
    parsed=profile.Gio.DBusMessage.new_from_blob(blob,profile.Gio.DBusCapabilityFlags.NONE)
    return parsed.get_body() is not None and parsed.get_body().equal(body),body.get_type_string()

def sequence(first,second):
    a,ra,_=apply(source_bytes,first); b,rb,_=apply(a,second)
    restored=profile.reverse_tuple_component_projection(b,rb)
    restored=profile.reverse_tuple_component_projection(restored,ra)
    return {"target":b,"target_signature":json.loads(b)["signature"],"residuals":[ra,rb],
      "reverse_pass":json.loads(restored)==source_tree,"native":native(b)}

rows=[]; equivalence= {}
for left in families:
  for right in families:
    pair=f"{left}->{right}"
    try:
      lr=sequence(left,right); rl=sequence(right,left)
      same=lr["target"]==rl["target"]
      rows.append({"ordered_pair":pair,"both_orders_compatible":True,"left_then_right_signature":lr["target_signature"],
        "right_then_left_signature":rl["target_signature"],"equal_final_typed_representation":same,
        "equal_transform_path_identity":left==right,"residual_order_reversed":True,
        "residuals_differ":[hashlib.sha256(x).hexdigest() for x in lr["residuals"]]!=[hashlib.sha256(x).hexdigest() for x in rl["residuals"]],
        "reverse_left_then_right":lr["reverse_pass"],"reverse_right_then_left":rl["reverse_pass"],
        "native_gio_left_then_right":lr["native"][0],"native_gio_right_then_left":rl["native"][0],
        "native_signatures":[lr["native"][1],rl["native"][1]],
        "equality_qualification":"target equality only; does not establish historical path/effect/residual equality"})
      equivalence[pair]="EQUAL_TARGETS" if same else "NONCOMMUTING_TARGETS"
    except Exception as exc:
      rows.append({"ordered_pair":pair,"both_orders_compatible":False,"refusal":type(exc).__name__+":"+str(exc)[:180],
        "equal_final_typed_representation":False,"qualification":"composition contract or intermediate validation refusal"})
      equivalence[pair]="INCOMPATIBLE_OR_REFUSED"
summary={x:sum(v==x for v in equivalence.values()) for x in sorted(set(equivalence.values()))}
out={"schema":"IR_STRUCTURAL_COMPOSITION_EQUIVALENCE_RESULTS_V1","source_signature":source.get_type_string(),
 "families":list(families),"ordered_pairs_attempted":len(rows),"classification":summary,"equivalence_by_ordered_pair":equivalence,
 "equivalence_definitions":{"target":"canonical typed IR bytes equal","path":"ordered family names equal","effect":"not independently qualified beyond typed IR output","information_loss":"all selected operations in this bounded profile carry reversible residuals; information loss outside projection not assessed","inverse":"target and residuals consumed in reverse order"},
 "rows":rows,"source_used_by_inverse":False,"external_source_comparison":True,"native_calls":"local GLib/Gio only, no bus transport",
 "qualification":"Bounded three-field structure with value-changing replacement and inserted unsigned scalar. Commutativity is measured pairwise; no universal algebraic law inferred."}
(campaign/"IR_STRUCTURAL_COMPOSITION_EQUIVALENCE_RESULTS_20261216.json").write_text(json.dumps(out,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"pairs":len(rows),"classification":summary},ensure_ascii=False))
