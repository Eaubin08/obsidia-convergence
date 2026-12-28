"""Detached evidence rehydration, not a new authority or a nonce replay.
The authentic PRE's existing translation hash is checked by the native ticket
consumer after this returns. Never use outside the temporary qualification.
"""
from contextvars import ContextVar
from pathlib import Path
import json, os, stat
ACTIVE_EVIDENCE = ContextVar('S34_D3_K1_EVIDENCE', default=None)

def _literal_inside(p, root, *, regular=False):
    p=Path(p); root=Path(root)
    if not p.is_absolute() or '..' in p.parts or root not in p.resolve(strict=True).parents:
        raise ValueError('EVIDENCE_OUTSIDE_LAB')
    for x in (p,*p.parents):
        s=x.lstat()
        if stat.S_ISLNK(s.st_mode) or getattr(s,'st_file_attributes',0)&0x400:
            raise ValueError('EVIDENCE_REDIRECTION')
    if regular and (not p.is_file() or p.stat().st_nlink!=1):raise ValueError('EVIDENCE_NOT_REGULAR')
    return p.resolve(strict=True)

def retranslation_inputs(record, execution_dir, pre_execution_context_dir):
    raw=record.get('canonical_envelope',{}).get('raw_engine',{})
    if raw.get('qualification_only') is not True or raw.get('production_authority') is not False:
        # Never change ordinary record revalidation.
        return {}
    active=ACTIVE_EVIDENCE.get()
    if active is None:raise ValueError('LAB_EVIDENCE_CONTEXT_REQUIRED')
    root,proof,expected_record_id=active
    lab=Path(os.environ['S34_D_LAB_ROOT']).resolve(strict=True)
    root=_literal_inside(root,lab)
    proof=_literal_inside(proof,root,regular=True)
    ex=_literal_inside(execution_dir,root);cx=_literal_inside(pre_execution_context_dir,root)
    if record.get('decision_record_id')!=expected_record_id:raise ValueError('LAB_EVIDENCE_RECORD_MISMATCH')
    d=json.loads(proof.read_bytes())
    if set(d)!={'schema','decision_record_id','decision_record_hash','execution_dir','context_dir','measurements','bindings'} or d['schema']!='P1_S34_D3_PRE_EVIDENCE_V1':raise ValueError('LAB_EVIDENCE_SCHEMA')
    if d['decision_record_id']!=expected_record_id or d['decision_record_hash']!=record.get('decision_record_hash') or Path(d['execution_dir'])!=ex or Path(d['context_dir'])!=cx:raise ValueError('LAB_EVIDENCE_BINDING')
    if not isinstance(d['measurements'],list) or len(d['measurements'])!=9 or not isinstance(d['bindings'],dict):raise ValueError('LAB_EVIDENCE_LOT_INVALID')
    return {'rule_measurements':d['measurements'],'expected_measurement_bindings':d['bindings']}
