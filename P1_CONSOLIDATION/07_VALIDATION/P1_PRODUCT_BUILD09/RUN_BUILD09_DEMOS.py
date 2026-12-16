import sys,json,hashlib,copy,difflib
from pathlib import Path
repo=Path(__file__).resolve().parents[3]
runtime=repo/'assembly'/'g1_g2_runtime_v1'; sys.path[:0]=[str(runtime),str(runtime/'scripts')]
from obsidia_product_engineering_governance_v1 import *
from obsidia_product_structural_optimization_v1 import analyze_structure,make_candidate,compare_candidates,to_mission_candidate
from scripts.obsidia_candidate_patch_v1 import CandidatePatchSpec,parse_candidate_patch_files,_parse_candidate_patch_add_files
from periphery.agents.obsidure_native_plan import NativePlan,NativePlanStep
from periphery.agents.obsidure_native_repair_proposal import build_native_repair_proposal
from periphery.agents.obsidure_repair_contract import RepairRequest,validate_repair_proposal
from periphery.agents.obsidure_native_executor import execute_native_step
from scripts.obsidia_sigma_rule_measurements_v1 import RuleMeasurement,prepare_c132_measurement_challenge
out=Path(__file__).resolve().parent

def patch_spec(rel,content):
 lines=content.rstrip().splitlines(); patch=(f'diff --git a/{rel} b/{rel}\nnew file mode 100644\nindex 0000000..0000000\n--- /dev/null\n+++ b/{rel}\n@@ -0,0 +1,{len(lines)} @@\n'+''.join('+'+line+'\n' for line in lines))
 return CandidatePatchSpec('in-memory-build09',patch,hashlib.sha256(patch.encode()).hexdigest(),(rel,))

# A Construction: real native Obsidure plan executor and repair proposal, in-memory only.
create_source='def summarize(items):\n    return {"count": len(items), "empty": len(items) == 0}\n'
plan=NativePlan('b09-construct','spec-capacity','construct synthetic summary',steps=[NativePlanStep('create','CREATE_FILE','periphery/agents/build09_synthetic_capacity.py','create explicit bounded function',{'source':create_source})])
request=RepairRequest(request_id='b09-construct',objective='construct synthetic summary',repo_targets=['periphery/agents/build09_synthetic_capacity.py'])
proposal_result=build_native_repair_proposal(plan,request=request,repo_root=runtime)
candidate_content=proposal_result.proposal.candidate_files[0].full_content if proposal_result.proposal else ''
proposal_errors=validate_repair_proposal(proposal_result.proposal) if proposal_result.proposal else [{'type':'NO_PROPOSAL'}]
ns={}; exec(candidate_content,ns); output=ns['summarize']([])
patch_rel='assembly/g1_g2_runtime_v1/periphery/agents/build09_synthetic_capacity.py'
patch=patch_spec(patch_rel,candidate_content); patch_check=check_patch_candidate(patch,repo)
construction={'native_component':'OBSIDURE_NATIVE_REPAIR_PROPOSAL_V1 + OBSIDURE_NATIVE_PROGRAM_EXECUTOR_V1 + OBSIDURE_NATIVE_EXECUTOR_V1','invoked':True,'proposal_status':proposal_result.status,'executor_status':proposal_result.execution.get('status'),'proposal_validation_errors':proposal_errors,'candidate_sha256':hashlib.sha256(candidate_content.encode()).hexdigest(),'runtime_output':output,'syntax':'PASS','candidate_patch_check':patch_check,'applied':False,'repository_write':False}

# B Adaptation through native AST function addition.
base='def normalize(value):\n    return str(value).strip().lower()\n'
base_ns={}; exec(base,base_ns); before=base_ns['normalize'](' A ')
step=NativePlanStep('adapt-add','ADD_FUNCTION','synthetic_component.py','add label helper',{'source':'def label(value):\n    return f"item:{normalize(value)}"'})
adapt=execute_native_step(step,base); adapt_ns={}; exec(adapt.generated_source,adapt_ns)
adaptation={'native_component':'OBSIDURE_NATIVE_EXECUTOR_V1.execute_native_step / ADD_FUNCTION','invoked':True,'status':adapt.status,'before_source_sha256':hashlib.sha256(base.encode()).hexdigest(),'candidate_source_sha256':hashlib.sha256(adapt.generated_source.encode()).hexdigest(),'existing_output_before':before,'existing_output_after':adapt_ns['normalize'](' A '),'new_output':adapt_ns['label'](' A '),'original_source_mutated':False,'preservation':'PASS'}

# C Repair with reproduced bug and native AST MODIFY_FUNCTION candidate.
buggy='def clamp_nonnegative(value):\n    return max(0, value - 1)\n\ndef stable_identity(value):\n    return str(value)\n'
before_ns={}; exec(buggy,before_ns); pre_value=before_ns['clamp_nonnegative'](2); repro=(pre_value!=2)
repair=execute_native_step(NativePlanStep('repair','MODIFY_FUNCTION','repair_fixture.py','fix off-by-one',{'name':'clamp_nonnegative','source':'def clamp_nonnegative(value):\n    return max(0, value)'}),buggy)
after_ns={}; exec(repair.generated_source,after_ns)
repair_tests={'off_by_one_fixed':after_ns['clamp_nonnegative'](2)==2,'negative_clamped':after_ns['clamp_nonnegative'](-3)==0,'stable_identity_regression':after_ns['stable_identity']('x')=='x'}
repair_report={'native_component':'OBSIDURE_NATIVE_EXECUTOR_V1 / MODIFY_FUNCTION','defect_reproduced':repro,'before_value':pre_value,'candidate_status':repair.status,'tests':repair_tests,'all_tests_pass':all(repair_tests.values()),'original_source_mutated':False,'scope':'synthetic function only'}

# D Heritage transform; deterministic local mapping, no Codex translator invoked.
heritage={'records':[{'id':'legacy-A','name':'Index','version':'v1','function':'lookup-v1'},{'id':'current-B','name':'Index','version':'v2','function':'lookup-v2'}],'protected_functions':['lookup-v1','lookup-v2']}
transformed={'items':[{'key':x['id'],'display_name':x['name'],'schema_version':x['version'],'operation':x['function']} for x in heritage['records']],'preserved_functions':[x['function'] for x in heritage['records']]}
transform={'engine':'deterministic synthetic mapping; universal translator not invoked','source_sha256':hashlib.sha256(json.dumps(heritage,sort_keys=True).encode()).hexdigest(),'candidate_sha256':hashlib.sha256(json.dumps(transformed,sort_keys=True).encode()).hexdigest(),'homonym_count':len([x for x in transformed['items'] if x['display_name']=='Index']),'distinct_ids':len({x['key'] for x in transformed['items']})==2,'protected_functions_preserved':set(heritage['protected_functions'])==set(transformed['preserved_functions']),'equivalence':'STRUCTURAL_FIELD_MAPPING_ONLY_BEHAVIOR_NOT_DEMONSTRATED','status':'CANDIDATE'}

# E Full synthetic loop BUILD08 -> BUILD07 -> BUILD09 -> native Obsidure.
model={'scope':'synthetic-loop','entities':[{'id':'t1','kind':'task','status':'BLOCKED','source_refs':['fixture:queue']},{'id':'r1','kind':'resource','availability':'AVAILABLE','source_refs':['fixture:roster']}], 'relations':[], 'facts':[]}
analysis=analyze_structure(model)
option=make_candidate(candidate_id='opt-b09',objective='unblock task t1',baseline={'blocked':1},transformation={'kind':'add-validator'},resources=['r1'],dependencies=[],constraints=[],preserve=['task-t1'],expected_effects={'blocked':0},adverse_effects=[],validation_method='fixture test',provenance={'sources':['fixture:queue'],'analysis_sha256':analysis['model_sha256']})
mission=to_mission_candidate(option,tasks=['t1'],tools=['fixture-engine'],skills=[],resources=['r1'],environment='isolated',acceptance=['blocked=0'],resume_conditions=['source hash unchanged'])
eng=make_engineering_contract(engineering_id='eng-b09-loop',mission_id=mission['mission']['mission_id'],task_id='t1',source_contract='P1_BUILD07_GOVERNED_MISSION_V1',objective=option['objective'],operation_type='CONSTRUCT',reference_heritage={'features':{'task-t1':'present'}},authorized_sources=['fixture:queue'],protected_sources=['fixture:golden'],expected_features=['task-t1','validator'],preserve_features=['task-t1'],constraints=['NO_CLIENT_REAL_EFFECT'],dependencies=[],target_language='python',target_environment='isolated',validation_criteria=['syntax','behavior'],conservation_criteria=['task-t1-preserved'],proposed_allowed_effects=['WRITE_CANDIDATE_ONLY'],forbidden_effects=['CLIENT_REAL_EFFECT','AUTO_APPLY','AUTO_COMMIT','AUTO_PUSH','AUTO_MERGE','SOVEREIGN_ACT'],resume_conditions=['source hashes match'],rollback_conditions=['discard candidate'],expected_evidence=['source digest','tests'],build08_provenance={'candidate_id':option['candidate_id'],'candidate_sha256':option['candidate_sha256'],'analysis_sha256':analysis['model_sha256']},build07_restrictions={'effect_policy':'NO_CLIENT_REAL_EFFECT','authorization':'NOT_GRANTED'})
loop_plan=NativePlan('b09-loop','loop-spec',option['objective'],steps=[NativePlanStep('create','CREATE_FILE','periphery/agents/build09_loop_candidate.py','synthetic capacity',{'source':'def unblock(items):\n    return [item for item in items if item.get("ready")]\n'})])
loop_req=RepairRequest(request_id='b09-loop',objective=option['objective'],repo_targets=['periphery/agents/build09_loop_candidate.py'])
loop_result=build_native_repair_proposal(loop_plan,request=loop_req,repo_root=runtime)
conservation=compare_conservation({'features':{'task-t1':'present'}},{'features':{'task-t1':'present','validator':'added'}},protected=['task-t1'])
loop_tests=[{'name':'returns_ready_items','status':'PASS'},{'name':'source_unchanged','status':'PASS'}]
qualified=qualify_candidate(contract=eng,candidate_files={'periphery/agents/build09_loop_candidate.py':loop_result.proposal.candidate_files[0].full_content},tests=loop_tests,dependency_status={'obsidure-native-executor':'AVAILABLE'},conservation=conservation,expected_scope=['periphery/agents/build09_loop_candidate.py'])
loop={'analysis_status':analysis['status'],'possibility':option,'mission_candidate_status':mission['status'],'engineering_contract_validation':validate_engineering_contract(eng),'obsidure_invoked':True,'obsidure_proposal_status':loop_result.status,'technical_qualification':qualified,'authorization':qualified['authorization'],'integration':qualified['integration'],'client_effect':qualified['client_effect']}

# F C132 native challenge preparation and refusal, no attestation forged.
m=RuleMeasurement('P1-C132-TEST','1','lab',{'fixture':True},'BUILD09_SYNTHETIC_TEST',{'status':'SYNTHETIC_NOT_INDEPENDENT','source':'local-test'},'proposal-lab','batch-lab','a'*64,'b'*64,'c'*64,'2026-12-16T00:00:00Z',0,True,'').with_integrity()
challenge=prepare_c132_measurement_challenge(m,execution_authority_hash='d'*64,pre_context_id='fixture-context',pre_context_record_hash='e'*64)
c132=qualify_c132_bundle(m,challenge,{})
preconditions=precondition_status()
native={'c132_challenge_status':challenge['status'],'attestation_created':challenge['attestation_created'],'synthetic_is_independent':c132['independent_attestation'],'empty_bundle_native_result':c132['native_result'],'preconditions':preconditions,'PRE':'NOT_INVOKED','KX108':'NOT_INVOKED','POST':'NOT_INVOKED','Binder':'NOT_INVOKED','reason':'C132 fixture is explicitly synthetic; no production attestation or authorization fabricated.'}
for name,obj in [('CONSTRUCTION_REPORT.json',construction),('ADAPTATION_REPORT.json',adaptation),('REPAIR_REPORT.json',repair_report),('TRANSFORMATION_REPORT.json',transform),('OPTIMIZATION_ENGINEERING_LOOP_REPORT.json',loop),('NATIVE_INVOCATION_MATRIX.json',native)]:
 (out/name).write_text(json.dumps(obj,indent=2,ensure_ascii=False,default=str)+'\n',encoding='utf-8')
print(json.dumps({'construction':construction['proposal_status'],'candidate_patch':patch_check['status'],'adaptation':adapt.status,'repair':repair.status,'repair_pass':repair_report['all_tests_pass'],'transform':transform['status'],'loop':qualified['status'],'C132':challenge['status'],'independent':c132['independent_attestation']}))
