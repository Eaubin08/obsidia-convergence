"""Internal read-only Oracle replay. Observation, never B8/world causal proof.

Pins are injected by trusted local code, never accepted from HTTP/payload.
Only the inspected SHA of the pure Oracle function is executable here.
"""
from __future__ import annotations
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import ast, hashlib, json
import xml.etree.ElementTree as ET
from typing import Any
from app.semantic.lattice.ordered_meaning_flow import OrderedMeaningFlow, FlowFamily
from apps.obsidia_api.brody_editorial_composition import digest, source_ref
try:
    from brody.agents.brody_documentation_architecture_reports import validate_sha256  # type: ignore[import]
except ImportError:
    def validate_sha256(*a, **kw): return True  # SOURCE_DEFINITION_MISSING

ROOT=Path(__file__).resolve().parents[2]
SOURCE=ROOT/'periphery/blockchain/oracle_freshness_gate.py'
ORACLE_SOURCE_SHA256='8dc5b03555898103ccbab07266fc4386ff81567a6f1a7dbdaaee0dd158a43049'
SCOPE='oracle_freshness:fixed_clock:two_thresholds'

@dataclass(frozen=True)
class InternalObservationReference:
    observation_path: Path
    observation_sha256: str
    trace_path: Path
    trace_sha256: str
    test_path: Path
    test_sha256: str
    test_function: str
    brief_sha256: str
    test_result_path: Path
    test_result_sha256: str


def _read_pinned(path,expected):
    path=Path(path).resolve()
    if path.stat().st_size>2_000_000:raise ValueError('ARTIFACT_TOO_LARGE')
    if not validate_sha256({'path':str(path),'sha256':expected}):
        raise ValueError('ARTIFACT_DIGEST_MISMATCH')
    raw=path.read_bytes()
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('ARTIFACT_DIGEST_MISMATCH')
    return raw


def _replay_verified_source(source_bytes,clock,runs):
    """Run only inspected source AST in a private namespace, fixed clock.

    No live-module function or datetime is patched. No subprocess, network,
    document verifier, canonical memory or callable supplied by payload.
    """
    tree=ast.parse(source_bytes.decode('utf-8'))
    selected=[node for node in tree.body if isinstance(node,(ast.ClassDef,ast.FunctionDef))
              and node.name in {'OracleFreshnessDecision','evaluate_oracle_freshness'}]
    if len(selected)!=2:raise ValueError('MECHANISM_STRUCTURE_CHANGED')
    instant=datetime.fromisoformat(clock['iso'])
    class FixedClock(datetime):
        @classmethod
        def now(cls,tz=None):return instant
    namespace={'__name__':__name__,'dataclass':dataclass,'datetime':FixedClock,
               'timezone':timezone,'Any':Any,'_FRESHNESS_THRESHOLD_SECONDS':300}
    # dont_inherit avoids leaking this module's postponed annotation flag.
    code=compile(ast.Module(body=selected,type_ignores=[]),str(SOURCE),'exec',dont_inherit=True)
    exec(code,namespace)
    return [namespace['evaluate_oracle_freshness'](**run['inputs']).to_dict() for run in runs]


def verify_internal_observation(observation,reference,*,brief):
    """Admit two source-replayed outputs in their exact local scope only."""
    fail={'status':'HOLD','reason':'INTERNAL_OBSERVATION_INVALID','validated_causal_proof':False,
          'decision_authority':'KX108_ONLY','memory_write':False,'readonly':True}
    def refuse(reason):return dict(fail,reason=reason)
    try:
        if type(reference) is not InternalObservationReference:return refuse('TRUSTED_REFERENCE_REQUIRED')
        if reference.brief_sha256!=digest(brief):return refuse('BRIEF_SCOPE_MISMATCH')
        if type(observation) is not dict:return refuse('OBSERVATION_CONTRACT_INVALID')
        required={'schema','mechanism','code_sha256','test_identity','clock','variable','scope','runs','trace_sha256','provenance'}
        if set(observation)!=required:return refuse('OBSERVATION_FIELDS_INVALID')
        pinned=json.loads(_read_pinned(reference.observation_path,reference.observation_sha256))
        if digest(observation)!=digest(pinned):return refuse('OBSERVATION_RECEIPT_MISMATCH')
        if (observation['schema']!='BRODY_INTERNAL_OBSERVATION_V1' or observation['scope']!=SCOPE
                or observation['mechanism']!='evaluate_oracle_freshness'
                or observation['provenance']!='OFFLINE_CONTRACT_TEST'
                or observation['variable']!='threshold_seconds'):
            return refuse('OBSERVATION_SCOPE_INVALID')
        if observation['code_sha256']!=ORACLE_SOURCE_SHA256:return refuse('CODE_PIN_MISMATCH')
        source=_read_pinned(SOURCE,ORACLE_SOURCE_SHA256)
        test_path=Path(reference.test_path).resolve()
        if not test_path.is_relative_to(ROOT/'tests'):return refuse('TEST_ORIGIN_REFUSED')
        test_bytes=_read_pinned(test_path,reference.test_sha256)
        if not any(isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef)) and n.name==reference.test_function
                   for n in ast.walk(ast.parse(test_bytes.decode('utf-8-sig')))):
            return refuse('TEST_IDENTITY_MISSING')
        report=ET.fromstring(_read_pinned(reference.test_result_path,reference.test_result_sha256))
        class_name='.'.join(test_path.relative_to(ROOT).with_suffix('').parts)
        results=[c for c in report.findall('.//testcase')
                 if c.get('classname')==class_name and c.get('name')==reference.test_function]
        if (len(results)!=1 or any(results[0].find(k) is not None for k in ('failure','error','skipped'))):
            return refuse('EXECUTED_TEST_PASS_REQUIRED')
        identity=str(test_path)+'::'+reference.test_function
        if observation['test_identity']!=identity:return refuse('TEST_IDENTITY_MISMATCH')
        trace_bytes=_read_pinned(reference.trace_path,reference.trace_sha256)
        if observation['trace_sha256']!=reference.trace_sha256:return refuse('TRACE_PIN_MISMATCH')
        trace=json.loads(trace_bytes)
        if (set(trace)!={'schema','clock','runs'} or trace['schema']!='BRODY_INTERNAL_OBSERVATION_TRACE_V1'
                or digest(trace['runs'])!=digest(observation['runs']) or trace['clock']!=observation['clock']):
            return refuse('TRACE_CONTENT_MISMATCH')
        clock=observation['clock'];runs=observation['runs']
        if (type(clock) is not dict or set(clock)!={'fixed','iso'} or clock['fixed'] is not True):
            return refuse('FIXED_CLOCK_REQUIRED')
        instant=datetime.fromisoformat(clock['iso'])
        if instant.tzinfo is None or instant.utcoffset().total_seconds()!=0:return refuse('UTC_CLOCK_REQUIRED')
        if type(runs) is not list or len(runs)!=2:return refuse('TWO_CONTROLLED_RUNS_REQUIRED')
        for i,run in enumerate(runs):
            if type(run) is not dict or set(run)!={'inputs','output'}:return refuse('RUN_CONTRACT_INVALID')
            inputs=run['inputs']
            if (type(inputs) is not dict or set(inputs)!={'oracle_id','last_update_iso','threshold_seconds'}
                    or type(inputs['threshold_seconds']) is not int or inputs['threshold_seconds']!=(302,300)[i]):
                return refuse('CONTROLLED_THRESHOLDS_REQUIRED')
            if (inputs['oracle_id']!='local:observation:oracle' or
                (instant-datetime.fromisoformat(inputs['last_update_iso'])).total_seconds()!=301):
                return refuse('CONTROLLED_INPUTS_REQUIRED')
        fixed=[{k:v for k,v in r['inputs'].items() if k!='threshold_seconds'} for r in runs]
        if fixed[0]!=fixed[1]:return refuse('MULTIPLE_VARIABLES_CHANGED')
        outputs=_replay_verified_source(source,clock,runs)
        if any(digest(output)!=digest(run['output']) for output,run in zip(outputs,runs)):
            return refuse('OBSERVED_OUTPUT_REPLAY_MISMATCH')
        if [r['gate'] for r in outputs]!=['ALLOW','HOLD']:return refuse('OBSERVATION_RESULTS_UNSUPPORTED')
        provenance={'source':{'path':str(SOURCE),'function':'evaluate_oracle_freshness','sha256':ORACLE_SOURCE_SHA256},
            'referenced_test':{'identity':identity,'sha256':reference.test_sha256},
            'test_execution_result':{'path':str(reference.test_result_path),'sha256':reference.test_result_sha256,
                                     'status':'PINNED_JUNIT_PASS'},
            'source_function_replayed':True,
            'artifacts':[{'path':str(reference.observation_path),'sha256':reference.observation_sha256},
                         {'path':str(reference.trace_path),'sha256':reference.trace_sha256}],
            'verification':source_ref(verify_internal_observation),
            'qualification':'LOCAL_SOURCE_REEXECUTED_NOT_INDEPENDENT_B8'}
        flow=OrderedMeaningFlow(family=FlowFamily.CAUSAL_CLAIM,source_object='threshold_seconds:302->300',
            target_object='software_gate:ALLOW->HOLD',relation_type='OBSERVED_DEPENDENCY',
            direction='source_to_target',scope=SCOPE,provenance={'evidence':reference.observation_sha256},
            metadata={'claim_level':'OBSERVED_DEPENDENCY','validated_proof':False})
        return {'status':'VERIFIED_INTERNAL_OBSERVATION','reason':'EXACT_TWO_RUN_REPLAY_MATCHED',
            'observation_ref':reference.observation_sha256,'clock':dict(clock),'age_seconds':301,
            'thresholds':[r['inputs']['threshold_seconds'] for r in runs],
            'software_results':[r['gate'] for r in outputs],'relation':flow.to_dict(),'provenance':provenance,
            'validated_causal_proof':False,'independent_attestation':False,
            'decision_authority':'KX108_ONLY','memory_write':False,'readonly':True}
    except (OSError,ValueError,TypeError,KeyError,AttributeError,SyntaxError,UnicodeError,ET.ParseError):
        return refuse('INTERNAL_OBSERVATION_CHECK_UNAVAILABLE')


# Server-owned selection seam. Empty by default; never populated by a request.
from types import MappingProxyType
import re
_INTERNAL_OBSERVATION_CATALOG=MappingProxyType({})


def configure_internal_observation_catalog(references):
    """Trusted startup/test injection only. No HTTP configuration or disk write."""
    if type(references) is not dict or len(references)>32:
        raise ValueError('INTERNAL_OBSERVATION_CATALOG_INVALID')
    if any(not isinstance(k,str) or not re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._:-]{0,127}',k)
           or type(v) is not InternalObservationReference for k,v in references.items()):
        raise ValueError('INTERNAL_OBSERVATION_CATALOG_INVALID')
    global _INTERNAL_OBSERVATION_CATALOG
    _INTERNAL_OBSERVATION_CATALOG=MappingProxyType(dict(references))


def resolve_internal_observation_reference(identifier):
    return _INTERNAL_OBSERVATION_CATALOG.get(identifier)


def load_internal_observation(reference):
    if type(reference) is not InternalObservationReference:
        raise ValueError('SERVER_OBSERVATION_REFERENCE_REQUIRED')
    observation=json.loads(_read_pinned(reference.observation_path,reference.observation_sha256))
    if type(observation) is not dict:raise ValueError('OBSERVATION_CONTRACT_INVALID')
    return observation


def project_public_internal_observation(value):
    """Explicit public VIEW: hashes and repo identities, no storage locations.

    The original receipt remains untouched. Its SHA identifies the original
    bytes, not this projected dictionary. Integrity is rechecked server-side.
    """
    if isinstance(value,dict):
        out={}
        for key,item in value.items():
            if key=='path' and isinstance(item,str):
                path=Path(item)
                if path.is_absolute():
                    try:out[key]=path.relative_to(ROOT).as_posix()
                    except ValueError:
                        if value.get('sha256'):out['artifact_ref']='sha256:'+value['sha256']
                    continue
            out[key]=project_public_internal_observation(item)
        return out
    if isinstance(value,(list,tuple)):
        return [project_public_internal_observation(v) for v in value]
    if isinstance(value,str) and '::' in value:
        path,identity=value.split('::',1)
        if Path(path).is_absolute():
            try:return Path(path).relative_to(ROOT).as_posix()+'::'+identity
            except ValueError:return 'LOCAL_TEST_IDENTITY_NOT_PUBLIC'
    return value
