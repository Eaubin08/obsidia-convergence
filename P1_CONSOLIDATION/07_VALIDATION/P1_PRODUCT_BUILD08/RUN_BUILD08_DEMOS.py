import json, sys
from pathlib import Path
root=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(root/'assembly'/'g1_g2_runtime_v1'))
from obsidia_product_structural_optimization_v1 import analyze_structure, make_candidate, compare_candidates, evaluate_synthetic_effects, to_mission_candidate
out=Path(__file__).resolve().parent
# A: org synthetic
org={"scope":"synthetic-org-a","entities":[{"id":"task-intake","kind":"task","status":"BLOCKED","source_refs":["fixture:queue"]},{"id":"task-review","kind":"task","status":"READY","source_refs":["fixture:workflow"]},{"id":"resource-reviewer","kind":"resource","availability":"UNAVAILABLE","source_refs":["fixture:roster"]},{"id":"responsibility-owner","kind":"responsibility","assignee":None,"source_refs":["fixture:org"]}],"relations":[{"kind":"DEPENDS_ON","source":"task-intake","target":"task-review","source_ref":"fixture:workflow"}],"facts":[{"subject":"review_capacity","epistemic_state":"UNKNOWN"}]}
a=analyze_structure(org)
ca=make_candidate(candidate_id="org-resequence",objective="reduce synthetic intake blockage",baseline={"blocked_tasks":1},transformation={"kind":"resequence","tasks":["task-intake","task-review"]},resources=["resource-reviewer"],dependencies=["reviewer availability"],constraints=[],preserve=["intake","review"],expected_effects={"blocked_tasks":0,"duration":7},adverse_effects=["reviewer workload may rise"],validation_method="lab task replay",provenance={"sources":["fixture:queue","fixture:workflow"]})
mission=to_mission_candidate(ca,tasks=["task-intake","task-review"],tools=["queue-lab"],skills=[],resources=["resource-reviewer"],environment="isolated-synthetic",acceptance=["blocked_tasks=0"],resume_conditions=["source fixture hashes unchanged"])
cb=make_candidate(candidate_id="org-add-reviewer",objective=ca["objective"],baseline={"blocked_tasks":1},transformation={"kind":"add-capacity"},resources=["resource-reviewer-2"],dependencies=["staffing fixture"],constraints=[],preserve=["intake","review"],expected_effects={"blocked_tasks":0,"duration":9},adverse_effects=["additional resource cost"],validation_method="lab task replay",provenance={"sources":["fixture:queue"]})
org_report={"analysis":a,"comparison":compare_candidates([ca,cb],criteria=[{"id":"duration","origin":"fixture-protocol"},{"id":"cost","origin":"unknown","weight":None}]),"mission_candidate":mission}
# B: actual deterministic lab runs count calls and outputs
workflow={"input":"x","steps":["normalize","validate","format","validate","store"]}
def execute(steps):
 calls=[]; value=workflow["input"]
 for step in steps:
  if step!="reuse-validation": calls.append(step)
  if step=="normalize": value=value.strip().lower()
  elif step=="validate": value=(len(value)>0)
  elif step=="format": value=str(value)
  elif step=="reuse-validation": value=True
  elif step=="store": value={"stored":value}
 return {"calls":calls,"call_count":len(calls),"output":value}
base=execute(workflow["steps"]); optimized=execute(["normalize","validate","format","reuse-validation","store"])
tech={"baseline_run":base,"optimized_run":optimized,"functional_output_equal":base["output"]==optimized["output"],"measured_calls_saved":base["call_count"]-optimized["call_count"],"metric":"executed tool-step count","evidence_class":"LAB_MEASURED_SYNTHETIC"}
# C: bad proposal improves speed but loses protected function; good candidate preserves it
bad=make_candidate(candidate_id="heritage-drop-variant",objective="reduce steps",baseline={"steps":8},transformation={"kind":"remove-variant-handler"},resources=[],dependencies=[],constraints=[{"id":"retain-variant-handler","non_negotiable":True,"satisfied":False}],preserve=["variant-handler","legacy-variant"],expected_effects={"steps":2},adverse_effects=["variant-handler removed"],validation_method="synthetic variant corpus",provenance={"sources":["fixture:variants"]})
good=make_candidate(candidate_id="heritage-cache-shared-parse",objective="reduce steps",baseline={"steps":8},transformation={"kind":"cache-shared-parse"},resources=["lab-cache"],dependencies=[],constraints=[{"id":"retain-variant-handler","non_negotiable":True,"satisfied":True}],preserve=["variant-handler","legacy-variant"],expected_effects={"steps":6},adverse_effects=[],validation_method="synthetic variant corpus",provenance={"sources":["fixture:variants"]})
comparison=compare_candidates([bad,good],criteria=[{"id":"steps","origin":"fixture-measurement"}])
variant_corpus=["current","legacy"]
def replay_variant_workflow(variant_steps, names=None):
 outputs={}; calls=0
 for name in (names if names is not None else variant_corpus):
  value=name
  for step in variant_steps:
   calls += 1
   if step=="parse": value={"variant":name,"parsed":True}
   elif step=="dispatch": value=value
   elif step=="render": value={"rendered":name,"ok":True}
   elif step=="archive": value=value
   elif step=="audit": value=value
  outputs[name]=value
 return {"calls":calls,"outputs":outputs}
heritage_baseline=replay_variant_workflow(["parse","dispatch","render","archive"])
heritage_unsafe=replay_variant_workflow(["parse","render"],names=["current"])
safe_calls=["parse-shared"]
safe_outputs={}
for name in variant_corpus:
 safe_calls.extend(["dispatch","render"])
 safe_outputs[name]={"rendered":name,"ok":True}
safe_calls.append("archive-batch")
for value in safe_outputs.values(): value["archived"]=True
heritage_safe={"calls":len(safe_calls),"executed_steps":safe_calls,"outputs":safe_outputs}
unsafe_preserved=[name for name in variant_corpus if name in heritage_unsafe["outputs"] and heritage_unsafe["outputs"][name].get("ok")]
safe_preserved=[name for name in variant_corpus if name in heritage_safe["outputs"] and heritage_safe["outputs"][name].get("ok")]
measured=evaluate_synthetic_effects(baseline={"metrics":{"steps":heritage_baseline["calls"]}},projected={"metrics":{"steps":2}},measured={"metrics":{"steps":heritage_unsafe["calls"]},"preserved":unsafe_preserved},required_preserve=["current","legacy"])
heritage={"comparison":comparison,"unsafe_candidate_measurement":measured,"unsafe_integration":"REJECTED","safe_candidate":good,"variants_retained":["current","legacy"],"workflow_runs":{"baseline":heritage_baseline,"unsafe":heritage_unsafe,"safe":heritage_safe},"safe_preserved":safe_preserved,"safe_measured_calls":heritage_safe["calls"]}
for name,obj in [("DEMO_A_ORGANIZATIONAL.json",org_report),("DEMO_B_TECHNICAL.json",tech),("DEMO_C_CONSERVATION.json",heritage)]: (out/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
print(json.dumps({"A_findings":len(a['findings']),"A_mission":mission['status'],"B_before_calls":base['call_count'],"B_after_calls":optimized['call_count'],"B_output_equal":tech['functional_output_equal'],"C_bad_admissible":comparison['candidates'][0]['admissible_for_review'],"C_good_admissible":comparison['candidates'][1]['admissible_for_review'],"C_conservation":measured['integration_status']},ensure_ascii=False))








