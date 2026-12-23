"""TEST_ONLY. No production trust, no authorizing verdict, no real keys."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from fixture_pre import native, genesis, b64
from fixture_full import sign_policy


def policy_successor(signed_candidate):
    _, a, root, der, verifier = signed_candidate
    body = deepcopy(a['trust_policy_candidate'])
    body.pop('policy_authentication')
    body['founder_decision_ids'] = [f'D{i}' for i in range(1,9)]
    body['decision_principles'] = {k:'LAB-ONLY '+k for k in body['founder_decision_ids']}
    prior = sign_policy({**body,'schema':'OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1','issuers':[],'verifiers':[]},root,der)
    successor = genesis.prepare_constituent_policy_successor_body(predecessor_envelopes=[prior],successor_source=body,successor_version='2')
    policy = sign_policy(successor['policy_body'],root,der)
    return policy, [prior], policy['policy_authentication']['signed_policy_sha256']


def sign_measurement(measurement, template, verifier, *, policy, context):
    """Use native challenge and canonical signature format; never modify verifier results."""
    m = deepcopy(measurement)
    assert m.get('independent_attestation') is None
    a = deepcopy(template)
    a['trust_policy_candidate'] = deepcopy(policy)
    a['challenge'] = native.prepare_c132_measurement_challenge(m, **context)
    c,b = a['challenge'],a['bundle']
    now = datetime.now(timezone.utc).isoformat()
    b['nonce'] = c['nonce']
    b['issued_at_utc'] = now
    signed = dict(b['signed_payload'])
    signed.update({k:v for k,v in c.items() if k in signed})
    signed['issued_at_utc'] = b['issued_at_utc']
    signed['expires_at_utc'] = b['expires_at_utc']
    b['signed_payload'] = signed
    b['signature_base64'] = b64(verifier.sign(native._canonical(signed)))
    outer = deepcopy(m)
    outer.pop('integrity_sha256')
    outer['independent_attestation'] = a
    outer['integrity_sha256'] = native._sha256(outer)
    return outer


def prepare_native_lot(canon, items, bindings, signed_candidate):
    """Nine historical synthetic measurement observations, bound to canonical PRE."""
    _,template,_,_,verifier = signed_candidate
    policy,history,pin = policy_successor(signed_candidate)
    scope = canon['pre_ctx']['approved_scope']
    bindings = {**bindings,'batch_execution_id':canon['env']['batch_execution_id'],
                'scope_hash':native.scope_fingerprint(scope)}
    ctx = dict(execution_authority_hash=canon['env']['execution_authority_hash'],
               pre_context_id=canon['pre_ctx']['context_id'],
               pre_context_record_hash=canon['pre_ctx']['context_record_hash'])
    result=[]
    for item in items:
        prov=deepcopy(item.provenance)
        prov['proposal_binding']={**bindings,'proposed_touched_files':scope}
        m=replace(item,**bindings,provenance=prov,
            observed_value={**item.observed_value,'approved_scope':scope,'actual_touched_files':scope},
            independent_attestation=None,integrity_sha256='').with_integrity().__dict__
        result.append(sign_measurement(m,template,verifier,policy=policy,context=ctx))
    assert len(result)==9 and len({m['rule_id'] for m in result})==9
    assert len({m['independent_attestation']['challenge']['nonce'] for m in result})==9
    return result, bindings, history, pin
