"""Structural PRE/POST contract verification. No sovereign verdict, rule registration or execution."""
from __future__ import annotations
from datetime import datetime
from pathlib import PurePosixPath, PureWindowsPath, Path
import re
from scripts import obsidia_test_contract as tc

H = re.compile(r'[0-9a-f]{64}\Z')

def _hash(x):
    return isinstance(x,str) and H.fullmatch(x) is not None

def _path(x):
    if not isinstance(x,str) or not x or '\\' in x or ':' in x or '\x00' in x:
        return False
    p=PurePosixPath(x)
    return not p.is_absolute() and not PureWindowsPath(x).is_absolute() and all(v not in ('','.','..') for v in x.split('/'))

def _result(phase,status,reason,**details):
    return {'schema':'P1_TOOLING_BUILD_PHASE_STRUCTURAL_REVIEW_V2', 'phase':phase,
            'status':status,'reason':reason, **details,
            'decision_authority':'KX108_ONLY','sovereign_allow':False,
            'execution_authorized':False,'independent_attestation':False}

def validate_post_contract_definition(contract, expected_hash, *, target_path, candidate_entry_id, batch_id):
    """A definition, not an execution result. Reject unbound phase extensions."""
    if not isinstance(contract,dict) or not _hash(expected_hash):
        return 'CONTRACT_ABSENT_OR_HASH_INVALID'
    fields=set(tc._CONTRACT_BOUND_FIELDS)|{'checks','decision_authority'}
    if set(contract)!=fields or type(contract.get('test_contract_schema_version')) is not int or contract['test_contract_schema_version']!=tc.SCHEMA_VERSION or contract.get('decision_authority')!='KX108_ONLY':
        return 'CONTRACT_SCHEMA_OR_UNBOUND_FIELDS'
    if not all(isinstance(contract.get(k),str) and contract[k] for k in ('contract_id','candidate_entry_id')):
        return 'CONTRACT_ID_INVALID'
    if batch_id is not None and (not isinstance(batch_id,str) or not batch_id):
        return 'CONTRACT_ID_INVALID'
    if not _path(target_path) or (contract['target_path'],contract['candidate_entry_id'],contract['batch_id'])!=(target_path,candidate_entry_id,batch_id):
        return 'CONTRACT_EXECUTION_BINDING_MISMATCH'
    checks=contract.get('checks')
    if not isinstance(checks,list) or not checks:
        return 'POST_CONTRACT_EMPTY_OR_INVALID'
    seen=set(); required=0
    for c in checks:
        if not isinstance(c,dict) or set(c)!=set(tc._CHECK_BOUND_FIELDS):
            return 'CHECK_SCHEMA_OR_UNBOUND_FIELDS'
        i=c['check_id']; kind=c['check_type']
        if not isinstance(i,str) or not i or i in seen:
            return 'CHECK_ID_MISSING_OR_DUPLICATE'
        seen.add(i)
        if type(c['required']) is not bool:
            return 'CHECK_REQUIRED_NOT_BOOLEAN'
        required+=c['required']
        if type(c['timeout_seconds']) is not int or c['timeout_seconds']<=0 or c['cwd_policy']!='REPO_ROOT':
            return 'CHECK_EXECUTION_CONTRACT_INVALID'
        if kind==tc.CHECK_TYPE_SUBPROCESS:
            if not isinstance(c['argv'],list) or not c['argv'] or not all(isinstance(a,str) and '\x00' not in a for a in c['argv']) or not c['argv'][0] or type(c['expected_exit_code']) is not int:
                return 'CHECK_ARGV_INVALID'
        elif kind==tc.CHECK_TYPE_TARGET_SHA256:
            if c['target_path']!=target_path or not _hash(c['expected_target_sha256']):
                return 'CHECK_TARGET_BINDING_INVALID'
        elif kind==tc.CHECK_TYPE_DIFF_SCOPE:
            ps=c['expected_diff_paths']
            if not isinstance(ps,list) or not all(_path(p) for p in ps) or len(ps)!=len(set(ps)) or not set(ps).issubset({target_path}):
                return 'CHECK_DIFF_SCOPE_INVALID'
        else:
            return 'CHECK_TYPE_UNKNOWN'
    if not required:
        return 'POST_REQUIRED_CHECKS_EMPTY'
    if tc.compute_test_contract_hash(contract)!=expected_hash:
        return 'CONTRACT_HASH_MISMATCH'
    return None


def _time(s):
    t=datetime.fromisoformat(s.replace('Z','+00:00'))
    if t.tzinfo is None: raise ValueError('timezone')
    return t


def review_post_result(contract, *, expected_binding, target_path, candidate_entry_id, batch_id, result_id, results_dir):
    """Review stored result against explicit expected bindings; NOT proof of prior ALLOW.
    The eventual POST consumer must independently authenticate PRE + actual writer receipt.
    No test runner is invoked by this function.
    """
    if not isinstance(expected_binding,dict) or set(expected_binding)!={'batch_execution_id','child_execution_id','execution_authority_hash','approval_id','test_contract_hash'} or not all(isinstance(v,str) and v for v in expected_binding.values()) or not _hash(expected_binding['execution_authority_hash']):
        return _result('POST','HOLD','EXPECTED_BINDING_INVALID')
    err=validate_post_contract_definition(contract,expected_binding['test_contract_hash'],target_path=target_path,candidate_entry_id=candidate_entry_id,batch_id=batch_id)
    if err: return _result('POST','HOLD',err)
    try:
        r=tc.load_test_contract_result(result_id,Path(results_dir))
        ok,reason=tc.verify_test_contract_result_artifact(r)
    except (TypeError,ValueError,AttributeError,OSError):
        return _result('POST','HOLD','RESULT_MALFORMED')
    if not ok: return _result('POST','HOLD',reason)
    if (set(r)!=set(tc._RESULT_BOUND_FIELDS)|{'result_record_hash'} or r.get('result_id')!=result_id or tc._compute_result_identity(r)!=result_id or r.get('decision_authority')!='KX108_ONLY' or any(r.get(k)!=v for k,v in expected_binding.items())):
        return _result('POST','HOLD','RESULT_BINDING_MISMATCH')
    expected=contract['checks']; actual=r.get('checks')
    if not isinstance(actual,list) or len(actual)!=len(expected) or type(r.get('check_count')) is not int or r['check_count']!=len(expected) or type(r.get('required_check_count')) is not int or r['required_check_count']!=sum(c['required'] for c in expected):
        return _result('POST','HOLD','RESULT_CHECK_SET_MISMATCH')
    try:
        start,end=_time(r['started_at']),_time(r['finished_at'])
        if not start<=end<=_time(r['created_at']): raise ValueError('record time')
        prev=start
        for c,a in zip(expected,actual):
            if not isinstance(a,dict) or a.get('check_id')!=c['check_id'] or a.get('required') is not c['required'] or a.get('result') not in {tc.RESULT_PASS,tc.RESULT_FAIL,tc.RESULT_ERROR}:
                return _result('POST','HOLD','RESULT_CHECK_BINDING_MISMATCH')
            x,y=_time(a['started_at']),_time(a['finished_at'])
            if not prev<=x<=y<=end: raise ValueError('check time')
            prev=y
            if a['result']==tc.RESULT_PASS and c['check_type']==tc.CHECK_TYPE_TARGET_SHA256 and (a.get('actual_target_sha256')!=c['expected_target_sha256'] or a.get('expected_target_sha256')!=c['expected_target_sha256']):
                return _result('POST','HOLD','RESULT_TARGET_POSTCONDITION_MISMATCH')
            if a['result']==tc.RESULT_PASS and c['check_type']==tc.CHECK_TYPE_DIFF_SCOPE and (a.get('actual_diff_paths')!=sorted(c['expected_diff_paths']) or a.get('expected_diff_paths')!=sorted(c['expected_diff_paths'])):
                return _result('POST','HOLD','RESULT_DIFF_POSTCONDITION_MISMATCH')
            if a['result']==tc.RESULT_PASS and c['check_type']==tc.CHECK_TYPE_SUBPROCESS and a.get('exit_code')!=c['expected_exit_code']:
                return _result('POST','HOLD','RESULT_EXIT_CODE_MISMATCH')
    except (TypeError,ValueError,KeyError,AttributeError):
        return _result('POST','HOLD','RESULT_TIME_INVALID')
    required=[a['result'] for a in actual if a['required']]
    derived=tc.AGGREGATE_TEST_EXECUTION_ERROR if tc.RESULT_ERROR in required else tc.AGGREGATE_REQUIRED_TEST_FAILED if any(x!=tc.RESULT_PASS for x in required) else tc.AGGREGATE_ALL_REQUIRED_PASS
    if r.get('aggregate_status')!=derived:
        return _result('POST','HOLD','RESULT_AGGREGATE_MISMATCH')
    return _result('POST','CANDIDATE_REVIEW_READY' if derived==tc.AGGREGATE_ALL_REQUIRED_PASS else 'HOLD',derived,
        result_record_hash=r['result_record_hash'],post_tests_status=derived,
        structural_valid=True,result_started_at=r['started_at'],
        native_projection=_native_projection(actual,r['required_check_count']),
        pre_allow_authenticated=False,writer_receipt_authenticated=False)



def _native_projection(checks,required_count):
    n_pass=sum(c['result']==tc.RESULT_PASS for c in checks)
    if any(c['result']==tc.RESULT_ERROR for c in checks): value='PARTIAL'
    elif any(c['result']==tc.RESULT_FAIL for c in checks): value='FAIL'
    elif n_pass==required_count==len(checks): value='PASS'
    else: value='PARTIAL'
    failure=next((f"{c['check_id']}:{c['result']}" for c in checks if c['result']!=tc.RESULT_PASS),'')
    return {'tests_results':value,'gates_results':value,'first_failure':failure}


def _contract_context(envelope,binding):
    from scripts import obsidia_batch_execution as E
    if (not isinstance(envelope,dict) or envelope.get('integrity_verified') is not True
            or envelope.get('batch_execution_id')!=binding.get('batch_execution_id')
            or envelope.get('execution_authority_hash')!=binding.get('execution_authority_hash')
            or E.compute_execution_authority_hash(envelope)!=binding.get('execution_authority_hash')
            or envelope.get('test_contract_hash')!=binding.get('test_contract_hash')):
        raise ValueError('ENVELOPE_BINDING_MISMATCH')
    children=[c for c in envelope.get('children',[]) if c.get('child_execution_id')==binding.get('child_execution_id')]
    if len(children)!=1: raise ValueError('CHILD_AMBIGUOUS')
    child=children[0]
    return envelope.get('test_contract'),dict(target_path=child.get('target_path'),candidate_entry_id=child.get('candidate_entry_id'),batch_id=envelope.get('batch_id'))


def review_pre_definition(envelope,binding,state):
    """PRE validates only the immutable future obligation. No result or runner."""
    try:
        contract,context=_contract_context(envelope,binding)
        err=validate_post_contract_definition(contract,binding['test_contract_hash'],**context)
        if err: return _result('PRE','HOLD',err)
        if state.get('tests_results')!='UNKNOWN' or state.get('gates_results')!='UNKNOWN':
            return _result('PRE','HOLD','UNEXPECTED_PRE_RESULT_PROJECTION')
        return _result('PRE','CANDIDATE_REVIEW_READY','PRE_CONTRACT_BOUND',post_tests_status='NOT_YET_OBSERVABLE')
    except (ValueError,TypeError,KeyError,AttributeError,OSError):
        return _result('PRE','HOLD','PRE_CONTRACT_CONTEXT_INVALID')


def review_measured_post(envelope,binding,pre,state,results_dir):
    """Structural cross-check after PRE authentication; NOT a writer attestation.
    Caller must independently qualify the full POST provenance through KX108.
    The result directory is explicit host configuration, never a measurement field.
    """
    try:
        if results_dir is None: return _result('POST','HOLD','POST_RESULT_STORE_REQUIRED')
        if 'pre_c132_evidence' not in pre: return _result('POST','HOLD','MEASURED_PRE_EVIDENCE_REQUIRED')
        contract,context=_contract_context(envelope,binding)
        expected={k:binding[k] for k in ('batch_execution_id','child_execution_id','execution_authority_hash','approval_id','test_contract_hash')}
        r=review_post_result(contract,expected_binding=expected,result_id=binding['test_result_id'],results_dir=results_dir,**context)
        if r.get('structural_valid') is not True: return r
        if r['result_record_hash']!=binding['test_result_record_hash']:
            return _result('POST','HOLD','POST_RESULT_HASH_BINDING_MISMATCH')
        if _time(r['result_started_at'])<_time(pre['created_at']):
            return _result('POST','HOLD','POST_RESULT_PREDATES_PRE')
        if any(state.get(k)!=v for k,v in r['native_projection'].items()):
            return _result('POST','HOLD','POST_RESULT_STATE_MISMATCH')
        return r
    except (ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError):
        return _result('POST','HOLD','POST_CONTRACT_CONTEXT_INVALID')
