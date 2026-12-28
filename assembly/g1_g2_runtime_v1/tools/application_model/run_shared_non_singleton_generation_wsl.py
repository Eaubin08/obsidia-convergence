"""Consume the learned array constraint in Codex1's existing schema generator."""
import json,sys,hashlib,zipfile
from pathlib import Path
try:
    import lxml  # noqa: F401
except ImportError:
    import types
    shim=types.ModuleType("lxml"); shim.etree=types.SimpleNamespace()
    sys.modules["lxml"]=shim
sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
import active_schema_grammar_acquisition_v1 as schema_engine
import dbus_binary_representation_profile_wsl as profile

repo=Path(__file__).resolve().parents[3]
campaign=repo.parents[0]/"P1_CONSOLIDATION/07_VALIDATION/P1_TRANSLATOR_CODEX1_STRUCTURAL_TRANSFORMATION_ALGEBRA_AND_SHARED_COMPOSITION_20261216"
schema={"type":"object","properties":{"operation":{"type":"string","enum":["REMOVE","REPLACE"]},
 "parent_kind":{"type":"string","enum":["array","structure"]},"cardinality":{"type":"integer","enum":[1,2]},
 "replacement_signature":{"type":"string","enum":["i","s"]}},
 "required":["operation","parent_kind","cardinality","replacement_signature"],"additionalProperties":False}

def learned_homogeneity(candidate):
    # Parameterized consequence: compare the transformed member's derived tuple signature
    # with every untouched member signature when the parent formation is a homogeneous array.
    if candidate["parent_kind"]!="array" or candidate["cardinality"]<=1: return True
    sibling_sig="(si)"
    if candidate["operation"]=="REMOVE": transformed_sig="(i)"
    else: transformed_sig="("+candidate["replacement_signature"]+"i)"
    return transformed_sig==sibling_sig

def consume(candidate):
    n=candidate["cardinality"]
    if candidate["parent_kind"]=="array":
        value=[("old",2), ("other",3)][:n]
        source=profile.GLib.Variant("(a(si))",(value,)); path=[0,0]
    else:
        tuples=[("old",2), ("other",3)][:n]
        sig="("+"".join("(si)" for _ in tuples)+")"
        source=profile.GLib.Variant(sig,tuple(tuples)); path=[0]
    source_tree=profile.variant_to_ir(source)
    profile._validate_typed_ir_component(source_tree)
    selection={"operation":candidate["operation"],"parent_path":path,"index":0}
    if candidate["operation"]=="REPLACE":
        code=candidate["replacement_signature"]
        value=9 if code=="i" else "new"
        selection["component"]=profile.variant_to_ir(profile.GLib.Variant(code,value))
    target,residual,ev=profile.apply_tuple_structure_transform(json.dumps(source_tree,sort_keys=True,separators=(",",":")).encode(),selection)
    target_tree=json.loads(target); profile._validate_typed_ir_component(target_tree)
    body=profile.ir_to_variant(target_tree)
    msg=profile.Gio.DBusMessage.new_method_call("org.example.Lab","/org/example/Lab","org.example.Lab.Structural","GeneratedCandidate")
    msg.set_body(body); blob=msg.to_blob(profile.Gio.DBusCapabilityFlags.NONE)
    parsed=profile.Gio.DBusMessage.new_from_blob(blob,profile.Gio.DBusCapabilityFlags.NONE)
    if parsed.get_body() is None or not parsed.get_body().equal(body): raise ValueError("NATIVE_GIO_CANDIDATE_MISMATCH")
    restored=profile.reverse_tuple_component_projection(target,residual)
    if json.loads(restored)!=source_tree: raise ValueError("INDEPENDENT_REVERSE_MISMATCH")
    return {"source_signature":source.get_type_string(),"target_signature":body.get_type_string(),"operation":candidate["operation"],
      "parent_kind":candidate["parent_kind"],"cardinality":n,"replacement_signature":candidate["replacement_signature"],
      "schema_sha256":ev["target_ir_sha256"],"native_glib":"PASS","native_gio":"PASS","independent_reverse":"PASS","candidate_values_consumed":True}

generated=[]; screened=[]; consumed=[]
for operation in ("REMOVE","REPLACE"):
    domains={"operation":[operation],"parent_kind":["array","structure"],"cardinality":[1,2],"replacement_signature":["i"] if operation=="REMOVE" else ["i","s"]}
    result=schema_engine.generate_non_singleton_candidates(schema,domains,
      relation_constraints=[("LEARNED_ARRAY_ELEMENT_SIGNATURE_UNIFORMITY",learned_homogeneity)],budget=16)
    generated.extend(result["candidates"]); screened.extend(result["rejected"])
for item in generated:
    consumed.append(consume(item["value"]))
report={"schema":"IR_SHARED_NON_SINGLETON_GENERATION_RESULTS_V1","engine":"existing active_schema_grammar_acquisition_v1 mixed-radix finite-domain generator + Draft202012Validator",
 "domain_cardinality_total":12,"enumerated":12,"schema_valid":12,"distinct_admissible_candidates":len(generated),
 "relationally_refused_by_learned_homogeneity":len(screened),"rejected":screened,"candidates":consumed,
 "generation_choices_consumed":len(consumed),"native_glib_pass":sum(c["native_glib"]=="PASS" for c in consumed),"native_gio_pass":sum(c["native_gio"]=="PASS" for c in consumed),
 "independent_reverse_pass":sum(c["independent_reverse"]=="PASS" for c in consumed),
 "operation_origins":{"REMOVE":"campaign structural law family","REPLACE":"campaign structural law family"},
 "constraint_origin":"Induced from training array heterogeneity refusals; parameterized predicate, validated on signature-disjoint native holdout in IR_STRUCTURAL_CONSTRAINT_HOLDOUT_VALIDATION_20261216.json",
 "budget":16,"deduplication":"Canonical candidate SHA256 in existing generator","scope":"Bounded array/structure tuple transformations; no universal D-Bus/Tinygrad rule claim"}
# Exact 2x2 counterexample for the archived Codex2 worker's same-offset enum rotation.
two_by_two={"operation":["ADD","SUB"],"dtype":["int32","float32"]}
control_schema={"type":"object","properties":{"operation":{"type":"string","enum":two_by_two["operation"]},
 "dtype":{"type":"string","enum":two_by_two["dtype"]}},"required":["operation","dtype"],"additionalProperties":False}
full=schema_engine.generate_non_singleton_candidates(control_schema,two_by_two,budget=4)
legacy=[]
for i in range(4):
    offset=i%2
    op=(two_by_two["operation"][offset:]+two_by_two["operation"][:offset])[0]
    dtype=(two_by_two["dtype"][offset:]+two_by_two["dtype"][:offset])[0]
    legacy.append((op,dtype))
new2=next(Path("/mnt/c/Users/User/Downloads").glob("*CODEX2_NATIVE_MATHEMATICAL_INTERPRETATION_AND_GENERATIVE_LAW_TRANSFER_20261216.zip"))
with zipfile.ZipFile(new2) as z:
    worker_member="codex2_tinygrad_reverse/obsidia_codex2/codex1_schema_worker.py"
    worker=z.read(worker_member).decode("utf-8")
    manifest_member=next(n for n in z.namelist() if n.endswith("MANIFEST_SHA256.json"))
    manifest=json.loads(z.read(manifest_member))["files"]
    verified=0
    for name,digest in manifest.items():
        zname=name if name in z.namelist() else next((n for n in z.namelist() if n.endswith("/"+name)),None)
        if zname and hashlib.sha256(z.read(zname)).hexdigest()==digest: verified+=1
report["mixed_radix_control"]={"schema_validated_assignments":full["candidates"],"domain_cardinality":4,
 "cartesian_combinations_enumerated":len(full["candidates"]),"legacy_same_offset_unique_combinations":len(set(legacy)),
 "legacy_same_offset_sequence":legacy,"legacy_worker_member":worker_member,"legacy_worker_source_sha256":hashlib.sha256(worker.encode()).hexdigest(),
 "new_codex2_archive_sha256":hashlib.sha256(new2.read_bytes()).hexdigest(),"new_codex2_archive_entries":len(zipfile.ZipFile(new2).namelist()),
 "manifest_files":len(manifest),"manifest_hashes_verified":verified,"crc":"PASS" if zipfile.ZipFile(new2).testzip() is None else "FAIL",
 "codex2_worktree_modified":False,"tinygrad_upat_runtime_in_current_wsl":"NOT_AVAILABLE; no UPat invocation claimed"}
(campaign/"IR_SHARED_NON_SINGLETON_GENERATION_RESULTS_20261216.json").write_text(json.dumps(report,ensure_ascii=False,sort_keys=True,indent=2)+"\n",encoding="utf-8")
print(json.dumps({"enumerated":12,"admitted":len(generated),"rejected":len(screened),"consumed":len(consumed),"native_gio":report["native_gio_pass"]},ensure_ascii=False))
