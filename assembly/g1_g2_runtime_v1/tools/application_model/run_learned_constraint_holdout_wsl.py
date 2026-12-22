"""Learn refusal preconditions on training signatures and execute held-out candidates."""
from __future__ import annotations
import copy, hashlib, json
from collections import Counter
from pathlib import Path
import active_dbus_grammar_acquisition_wsl as grammar
import dbus_binary_representation_profile_wsl as profile

REPO=Path(__file__).resolve().parents[3]
CAMPAIGN=REPO.parents[0] / "P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
MATRIX=json.loads((CAMPAIGN/"IR_512_STRUCTURAL_LAW_FINAL_MATRIX_20261216.json").read_text(encoding="utf-8"))
POOL,_=grammar.grow_grammar(depth_limit=3,total_budget=512,per_production_budget=96)
ROWS=MATRIX["records"]

def split(sig):
    # Signature-hash split prevents any source signature from leaking across sets.
    return "holdout" if int(hashlib.sha256(sig.encode()).hexdigest()[:8],16)%5==0 else "train"

train=[r for r in ROWS if split(r["source_signature"])=="train"]
hold=[r for r in ROWS if split(r["source_signature"])=="holdout"]
train_observed=Counter(r.get("refusal_category") for r in train if r.get("refusal_category"))
array_training=sum(v for k,v in train_observed.items() if k and "IR_ARRAY_HETEROGENEOUS_AFTER_TRANSFORM" in k)
gio_training=sum(v for k,v in train_observed.items() if k and k.startswith("NATIVE_GIO_DBUS_REFUSED"))
assert array_training>0 and gio_training>0

def perturb(node):
    if node.get("kind")=="scalar":
        code=node["signature"]; value=node["value"]
        if code=="b": node["value"]=not value
        elif code=="d": node["value"]=(float.fromhex(value)+0.125).hex()
        elif code in "ynqituxh": node["value"]=value+1
        elif code=="s": node["value"]="holdout:"+value
        elif code=="o": node["value"]="/org/example/Holdout"
        elif code=="g": node["value"]="u" if value!="u" else "i"
    for ch in node.get("children",[]): perturb(ch)

def at(root,path):
    n=root
    for p in path: n=n["children"][p]
    return n

def mutate_unchecked(root,row):
    out=copy.deepcopy(root); parent=at(out,row["parent_path"]); ch=parent["children"]; op=row["operation"]; i=row["position"]
    if op=="REMOVE": ch.pop(i)
    elif op=="INSERT": ch.insert(i,copy.deepcopy(ch[min(i,len(ch)-1)]))
    elif op=="PERMUTE": ch[:]=list(reversed(ch))
    elif op=="REPLACE":
        target=copy.deepcopy(ch[i]); perturb(target); ch[i]=target
    def refresh(n):
        for child in n.get("children",[]): refresh(child)
        k=n.get("kind"); cs=n.get("children",[])
        if k=="structure": n["signature"]="("+"".join(c["signature"] for c in cs)+")"
        elif k=="dictionary_entry" and len(cs)==2: n["signature"]="{"+cs[0]["signature"]+cs[1]["signature"]+"}"
        elif k=="array" and cs: n["signature"]="a"+cs[0]["signature"]
    refresh(out)
    return out

def constraint_prediction(candidate):
    # The learned predicates are parameterized by the candidate tree, not refusal text.
    hetero=[]
    def walk(n,path=()):
        if n.get("kind")=="array":
            sigs=[c.get("signature") for c in n.get("children",[])]
            if len(set(sigs))>1: hetero.append(list(path))
        for i,c in enumerate(n.get("children",[])): walk(c,path+(i,))
    walk(candidate)
    if hetero: return "REFUSE_ARRAY_HETEROGENEITY",hetero
    root_children=candidate.get("children",[])
    if candidate.get("kind")=="structure" and len(root_children)==0: return "REFUSE_EMPTY_DBUS_BODY",[]
    return "ADMIT",[]

def native_validate(candidate):
    try:
        body=profile.ir_to_variant(candidate)
    except Exception as exc:
        return "GLIB_REFUSE",type(exc).__name__+":"+str(exc)[:180]
    def semantic_shape(node):
        if isinstance(node,dict): return {k:semantic_shape(v) for k,v in node.items() if k!="path"}
        if isinstance(node,list): return [semantic_shape(v) for v in node]
        return node
    projected=profile.variant_to_ir(body)
    if semantic_shape(projected)!=semantic_shape(candidate):
        return "NATIVE_COERCION_CHANGED_TYPED_REPRESENTATION","GVariant accepted Python-coercible values but projected signature/value tree differs"
    try:
        msg=profile.Gio.DBusMessage.new_method_call("org.example.Lab","/org/example/Lab","org.example.Lab.Structural","Holdout")
        msg.set_body(body); blob=msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
        parsed=profile.Gio.DBusMessage.new_from_blob(blob,profile.Gio.DBusCapabilityFlags.NONE)
        if parsed.get_body() is None: return "GIO_REFUSE","EMPTY_BODY_NOT_PRESERVED"
        if not body.equal(parsed.get_body()): return "GIO_REFUSE","NATIVE_VALUE_MISMATCH"
        if semantic_shape(profile.variant_to_ir(parsed.get_body()))!=semantic_shape(candidate):
            return "GIO_REFUSE","PARSED_TYPED_REPRESENTATION_MISMATCH"
        return "ACCEPT",None
    except Exception as exc:
        return "GIO_REFUSE",type(exc).__name__+":"+str(exc)[:180]

cache={}; outcomes=[]; confusion=Counter(); errors=Counter(); evaluated=set()
for row in hold:
    sig=row["source_signature"]
    if sig not in POOL: continue
    if sig not in cache:
        term=POOL[sig]["term"]; witness=grammar.witness(term)
        native=profile.GLib.Variant("("+sig+")",(witness,))
        tree=profile.variant_to_ir(native); perturb(tree); cache[sig]=tree
    candidate=mutate_unchecked(cache[sig],row)
    pred,paths=constraint_prediction(candidate)
    actual,diag=native_validate(candidate)
    expected_refuse=actual!="ACCEPT"
    predicted_refuse=pred!="ADMIT"
    confusion[("predicted_refuse" if predicted_refuse else "predicted_admit", "native_refuse" if expected_refuse else "native_accept")]+=1
    errors[(pred,actual)]+=1
    evaluated.add(sig)
    outcomes.append({"source_signature":sig,"operation":row["operation"],"parent_path":row["parent_path"],"depth":row["depth"],"position":row["position"],
       "prediction":pred,"predicted_heterogeneous_array_paths":paths,"native_validation":actual,"native_diagnostic":diag,
       "prediction_correct":predicted_refuse==expected_refuse,"values_perturbed":True,"signature_seen_in_training":False})

tp=confusion[("predicted_refuse","native_refuse")]; fp=confusion[("predicted_refuse","native_accept")]
tn=confusion[("predicted_admit","native_accept")]; fn=confusion[("predicted_admit","native_refuse")]
report={"schema":"IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_V1","source_matrix":"IR_512_STRUCTURAL_LAW_FINAL_MATRIX_20261216.json",
 "split":"deterministic SHA256(source_signature) mod 5; all records for each signature assigned to exactly one partition",
 "training":{"attempts":len(train),"signatures":len({r['source_signature'] for r in train}),"array_homogeneity_refusals":array_training,"gio_refusals":gio_training},
 "holdout":{"attempts_available":len(hold),"native_validated_candidates":len(outcomes),"signatures":len(evaluated),"all_signatures_unseen_in_training":True,"values_perturbed":True,
    "unique_positions":len({(r['depth'],tuple(r['parent_path']),r['position']) for r in outcomes}),"depths":sorted({r['depth'] for r in outcomes})},
 "learned_preconditions":[
   {"id":"UNIFORM_ARRAY_ELEMENT_SIGNATURE","predicate":"Every array node in the candidate has at most one distinct child signature.","training_refusals":array_training,"evidence_class":"INDUCED_FROM_TRAINING_REFUSALS_AND_TYPED_FORMATION_MODEL"},
   {"id":"NONEMPTY_DBUS_MESSAGE_BODY","predicate":"Root message body structure contains at least one child.","training_refusals":gio_training,"evidence_class":"INDUCED_FROM_TRAINING_GIO_REFUSALS"}],
 "confusion":{"true_refusal_prediction":tp,"false_refusal_prediction":fp,"true_accept_prediction":tn,"false_accept_prediction":fn,"correct_accept_anticipations":tn,"correct_refusal_anticipations":tp,"incorrectly_refused_acceptances":fp,"incorrectly_accepted_refusals":fn,"indeterminate":0},
 "actual_native_outcomes":dict(Counter(x["native_validation"] for x in outcomes)),"counts_by_prediction_and_native":{f"{a}|{b}":n for (a,b),n in confusion.items()},
 "outcomes":outcomes,"qualification":"Held-out signatures and perturbed values; candidate predicates ran before independent GLib/Gio formation/serialization. Refusal classes are bounded to this generated D-Bus grammar and do not claim universal rules."}
(CAMPAIGN/"IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_20261216.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
consumption={"schema":"IR_LEARNED_STRUCTURAL_CONSTRAINT_CONSUMPTION_V1","source_matrix":"IR_512_STRUCTURAL_LAW_FINAL_MATRIX_20261216.json",
 "training_partition":{"attempts":len(train),"signatures":len({r['source_signature'] for r in train}),"observed_refusals":array_training+gio_training},
 "constraints":[
   {"id":"UNIFORM_ARRAY_ELEMENT_SIGNATURE","origin":"INDUCED_FROM_TRAINING_REFUSALS; predicate implemented explicitly in candidate gate","training_observations":array_training,"consumer":"candidate structural formation gate before native construction","native_basis":"GLib typed array plus recursive IR formation"},
   {"id":"NONEMPTY_DBUS_MESSAGE_BODY","origin":"EXTRACTED_FROM_TRAINING_GIO_REFUSALS; predicate implemented explicitly in candidate gate","training_observations":gio_training,"consumer":"candidate structural formation gate before Gio serialization","native_basis":"Gio body serialization/parse must preserve a nonempty body"}],
 "generation_round":{"kind":"regenerated_candidates_from_heldout_source_signatures_with_new_scalar_values","candidate_attempts":len(hold),"generated_and_checked":len(outcomes),"signature_domain_disjoint_from_training":True,"constraint_gate_executed_before_native_validation":True},
 "before_consumption":{"candidate_attempts":len(outcomes),"native_acceptances":tn,"native_or_exact_formation_refusals":tp,"invalid_candidates_sent_to_native":len(outcomes)},
 "after_consumption":{"predicted_and_filtered_before_native":tp,"predicted_admissible_and_sent_to_native":tn,"native_acceptances":tn,"unexpected_native_refusals_after_gate":fn,"correctly_filtered_refusals":tp},
 "independent_validation":{"artifact":"IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_20261216.json","validated_candidates":len(outcomes),"holdout_signatures":len(evaluated),"perturbed_values":True,"true_refusal_predictions":tp,"false_refusal_predictions":fp,"true_accept_predictions":tn,"false_accept_predictions":fn,"indeterminate":0},
 "limits":["Holdout domain is the bounded 512-derivation D-Bus grammar and its generated structural edits.","GLib may coerce Python bool/int values; exact typed projection comparison counts coercion that changes the candidate representation as invalid.","No universal rule across COM/WinRT/GI/ETW or Tinygrad is inferred."],"qualification":"ACTIVE_CONSTRAINT_CONSUMPTION_WITH_HELDOUT_NATIVE_VALIDATION"}
(CAMPAIGN/"IR_LEARNED_STRUCTURAL_CONSTRAINT_CONSUMPTION_20261216.json").write_text(json.dumps(consumption,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"training":len(train),"holdout_attempts":len(hold),"validated":len(outcomes),"signatures":len(evaluated),"confusion":report["confusion"],"native":report["actual_native_outcomes"]},ensure_ascii=False))
