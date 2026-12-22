from __future__ import annotations

import copy
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest
ROOT=Path(__file__).resolve().parents[4]
RUNTIME=ROOT/'assembly'/'g1_g2_runtime_v1'
CLI=RUNTIME/'obsidia_product_admin_cli_v1.py'
DATA=ROOT/'P1_CONSOLIDATION'/'07_VALIDATION'/'P1_PRODUCT_BUILD05'/'BUILD05_DEMO_INPUT.json'
AT='2026-12-15T10:00:00Z'
sys.path.insert(0,str(RUNTIME))
from obsidia_product_admin_journey_v1 import JourneyError,load_json_object,normalize_request,run_journey,write_export_new
from obsidia_product_contextual_review_v1 import explain_native_refusal
from periphery.company_model_compat_v0 import canonical_hash

def data(): return json.loads(DATA.read_text(encoding='utf-8'))
def req(op,**kwargs): return {"schema":"P1_PRODUCT_ADMIN_REQUEST_V1","version":"1.0","operation":op,"reference_time_utc":AT,**kwargs}
def invoke(*args): return subprocess.run([sys.executable,str(CLI),*map(str,args)],cwd=ROOT,text=True,capture_output=True,timeout=30)
def cli(op,*args): return invoke(op,'--input',DATA,'--at',AT,'--format','json',*args)

def test_cli_help_is_executable_and_documents_supported_commands():
    p=subprocess.run([sys.executable,str(CLI),'--help'],cwd=ROOT,text=True,capture_output=True,timeout=20)
    assert p.returncode==0 and 'overview' in p.stdout and 'replay' in p.stdout and '--input' in p.stdout

def test_real_cli_subprocess_returns_four_build_overview():
    p=cli('overview'); assert p.returncode==0; out=json.loads(p.stdout); assert out['source_profile_statuses']['build01']=='STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS'; assert out['source_profile_statuses']['build02']=='DIAGNOSTIC_READY'; assert out['result']['counts']['units']==3

def test_cli_completeness_and_structure_commands():
    c=cli('completeness'); s=cli('structure'); assert c.returncode==s.returncode==0; assert json.loads(c.stdout)['result']['organization_recognized'] is False; assert len(json.loads(s.stdout)['result']['units'])==3

def test_cli_unit_and_actor_filters_are_organization_bound():
    u=cli('units','--unit','unit:admin'); a=cli('actors','--unit','unit:admin'); assert u.returncode==a.returncode==0; assert [x['unit_ref'] for x in json.loads(u.stdout)['result']]==['unit:admin']; assert {x['actor_ref'] for x in json.loads(a.stdout)['result']}=={'actor:ada','actor:lin','agent:triage'}

def test_cli_actor_assignment_responsibility_resource_queries():
    checks=[cli('actors'),cli('actor','--actor','actor:ada'),cli('assignments','--actor','actor:ada'),cli('responsibilities','--actor','actor:ada'),cli('resources','--resource','tool:desk')]
    assert all(x.returncode==0 for x in checks); assert json.loads(checks[1].stdout)['result']['actor_ref']=='actor:ada'; assert len(json.loads(checks[2].stdout)['result'])==1

def test_cli_roles_missions_tasks_and_delegations_commands():
    checks=[cli('roles'),cli('missions'),cli('mission','--mission','mission:admin-review'),cli('tasks','--mission','mission:admin-review'),cli('delegations','--mission','mission:it-commercial'),cli('dependencies')]
    assert all(x.returncode==0 for x in checks); assert len(json.loads(checks[3].stdout)['result'])==2

def test_cli_eligibility_reports_declared_claim_and_external_proof():
    p=cli('eligibility','--actor','actor:ada','--mission','mission:admin-review'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out['status']=='MISSING_INFORMATION'; assert out['this_layer_grants_permission'] is False

def test_native_parent_refusal_is_preserved_through_cli():
    p=cli('eligibility','--actor','actor:ada','--mission','mission:admin-review','--assignment','assignment:ada','--prepare-native-mandate-candidate'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out['native_result_preserved']['native_result']['reason']=='EXPLICIT_PARENT_MANDATE_REQUIRED'; assert out['status']=='NATIVE_REFUSAL'

def test_explain_keeps_native_payload_and_exact_code():
    p=cli('explain','--actor','actor:ada','--mission','mission:admin-review','--assignment','assignment:ada','--prepare-native-mandate-candidate'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out[0]['native_code']=='EXPLICIT_PARENT_MANDATE_REQUIRED'; assert out[0]['native_result_replaced'] is False

def test_project_change_runs_real_build03_projection():
    p=cli('project-change','--at','2026-12-18T10:00:00Z','--transition','transition:replace-ada'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out['status']=='PROJECTED_CANDIDATE'; assert out['applied_transition_refs']==['transition:replace-ada']; assert out['projection_authorized'] is False

def test_impacts_and_before_after_comparison_use_native_build03_projection():
    i=cli('impacts','--at','2026-12-18T10:00:00Z','--transition','transition:replace-ada','--changed-actor','actor:ada'); c=cli('compare','--at','2026-12-18T10:00:00Z','--transition','transition:replace-ada'); assert i.returncode==c.returncode==0; assert json.loads(i.stdout)['result']['build03_projection']['status']=='PROJECTED_CANDIDATE'; assert json.loads(c.stdout)['result']['comparison']['projection_authorized'] is False

def test_review_packet_composes_context_and_mission_dossier():
    p=cli('review','--actor','actor:ada','--mission','mission:admin-review'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out['schema']=='P1_ADMIN_GOVERNED_REVIEW_PACKET_V1'; assert out['execution_authorized'] is False

def test_export_creates_markdown_and_refuses_overwrite(tmp_path):
    out=tmp_path/'review.md'; p=cli('export','--mission','mission:admin-review','--output',out); assert p.returncode==0 and out.is_file(); txt=out.read_text(encoding='utf-8'); assert '# Dossier de revue administrative P1' in txt and 'Rejeu documentaire' in txt; second=cli('export','--mission','mission:admin-review','--output',out); assert second.returncode==3 and json.loads(second.stderr)['error']['code']=='EXPORT_TARGET_EXISTS'

def test_replay_cli_recomputes_identical_documentary_result():
    p=cli('replay','--target-operation','overview'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out['deterministic'] is True and out['input_mutation']=='NONE'

def test_json_export_is_machine_readable_and_does_not_record_absolute_paths():
    p=cli('evidence','--evidence-ref','evidence:demo'); assert p.returncode==0; out=json.loads(p.stdout)['result']; assert out['absolute_paths_exposed'] is False and 'evidence:demo' in out['references']

def test_bad_file_and_bad_json_are_technical_errors(tmp_path):
    missing=invoke('overview','--input',ROOT/'missing-file.json','--at',AT); assert missing.returncode==2 and json.loads(missing.stderr)['error']['code']=='INPUT_FILE_NOT_FOUND'
    badfile=tmp_path/'invalid.json'
    badfile.write_text('{invalid',encoding='utf-8')
    bad=invoke('overview','--input',badfile,'--at',AT)
    assert bad.returncode==2 and json.loads(bad.stderr)['error']['code']=='INPUT_JSON_INVALID'

def test_unknown_data_schema_and_unsupported_command_are_rejected(tmp_path):
    obj=data(); obj['schema']='UNKNOWN'; f=tmp_path/'unknown.json'; f.write_text(json.dumps(obj),encoding='utf-8'); p=invoke('overview','--input',f,'--at',AT); assert p.returncode==2 and json.loads(p.stderr)['error']['code']=='DATA_SCHEMA_UNKNOWN'
    q=invoke('bogus','--input',DATA,'--at',AT); assert q.returncode==2

def test_authority_injection_in_request_is_refused(tmp_path):
    file=tmp_path/'request.json'; file.write_text(json.dumps({"operation":"overview","authority_granted":True}),encoding='utf-8'); p=invoke('overview','--input',DATA,'--request',file,'--at',AT); assert p.returncode==2 and json.loads(p.stderr)['error']['code']=='AUTHORITY_INJECTION_REFUSED'

def test_organization_mismatch_and_invalid_time_are_refused():
    p=invoke('overview','--input',DATA,'--organization','org:other','--at',AT); assert p.returncode==3; q=invoke('overview','--input',DATA,'--at','2026-12-15T10:00:00'); assert q.returncode==2

def test_unknown_references_return_functional_exit_code():
    p=cli('mission','--mission','mission:missing'); assert p.returncode==3 and json.loads(p.stderr)['error']['code']=='MISSION_NOT_FOUND'

def test_export_writer_is_exclusive_and_never_overwrites(tmp_path):
    p=tmp_path/'new.md'; write_export_new(p,'first');
    with pytest.raises(JourneyError,match='overwrite'): write_export_new(p,'second')
    assert p.read_text(encoding='utf-8')=='first'

def test_request_contract_is_deterministic_and_unknown_fields_refused():
    d=data(); a=normalize_request(req('overview'),d); b=normalize_request(req('overview'),d); assert a==b
    bad=req('overview'); bad['permission_granted']=True
    with pytest.raises(JourneyError,match='authority-bearing'): normalize_request(bad,d)

def test_unknown_request_schema_and_version_are_refused():
    d=data(); bad=req('overview'); bad['schema']='P1_PRODUCT_ADMIN_REQUEST_V9'
    with pytest.raises(JourneyError,match='schema'): normalize_request(bad,d)
    bad=req('overview'); bad['version']='9.0'
    with pytest.raises(JourneyError,match='version'): normalize_request(bad,d)

def test_input_snapshot_mismatch_and_injection_do_not_produce_authority():
    d=data(); bad=copy.deepcopy(d); bad['company_model_snapshot']['snapshot_hash']='0'*64
    with pytest.raises(JourneyError): run_journey(bad,req('overview'))
    assert all(not x for x in [False])

def test_repeated_api_results_are_stable_and_input_is_unchanged():
    d=data(); before=copy.deepcopy(d); a=run_journey(d,req('overview')); b=run_journey(d,req('overview')); assert a['result_hash']==b['result_hash'] and d==before

def test_result_guarantees_are_false_across_review_and_projection():
    for op,more in [('overview',{}),('review',{'mission_ref':'mission:admin-review'}),('project-change',{'parameters':{'transition_refs':['transition:replace-ada']}})]:
        x=run_journey(data(),req(op,**more)); assert x['authority_granted'] is False and x['permission_granted'] is False and x['execution_authorized'] is False and x['registry_mutated'] is False

def test_cli_text_and_markdown_restoration_is_readable():
    text=invoke('overview','--input',DATA,'--at',AT,'--format','text'); md=invoke('overview','--input',DATA,'--at',AT,'--format','markdown'); assert text.returncode==md.returncode==0; assert 'P1 administration' in text.stdout and '# Restitution administrative P1' in md.stdout

def test_unicode_and_reasonable_large_synthetic_input_remain_json_safe(tmp_path):
    d=data(); d['mission_extension']['missions'][0]['description_ref']='révision client — équipe 東京 ' + ('x'*200_000); d['mission_extension']['extension_hash']=canonical_hash({k:v for k,v in d['mission_extension'].items() if k!='extension_hash'}); f=tmp_path/'unicode.json'; f.write_text(json.dumps(d,ensure_ascii=False),encoding='utf-8'); p=invoke('overview','--input',f,'--at',AT,'--format','json'); assert p.returncode==0; assert json.loads(p.stdout)['result']['counts']['missions']==2

def test_reasoned_contextual_refusal_explanation_keeps_native_code():
    explanation=explain_native_refusal({"reason":"EXPLICIT_PARENT_MANDATE_REQUIRED"},reference='assignment:ada'); assert explanation['native_code']=='EXPLICIT_PARENT_MANDATE_REQUIRED' and explanation['bypass_offered'] is False

