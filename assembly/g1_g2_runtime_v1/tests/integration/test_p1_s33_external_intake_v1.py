from copy import deepcopy
from datetime import timedelta
import pytest
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from scripts import s33_external_intake as m

@pytest.fixture
def case(tmp_path):
    k=Ed25519PrivateKey.generate();r=m.public_role(k.public_key(),'candidate-a','machine-a','admin-a');t=m.now();req=m.prepare(r,'CHECKPOINT_WITNESS','candidate-jurisdiction',expected_role_sha256=m.digest(r),at=t)
    for label in m.LABELS: (tmp_path/(label+'.bin')).write_bytes(('synthetic '+label).encode())
    rep=m.respond(req,k,tmp_path,expected_request_sha256=m.digest(req),at=t)
    return k,r,t,req,rep,tmp_path

def check(c):
    k,r,t,req,rep,p=c;return m.review(req,rep,p,expected_request_sha256=m.digest(req),at=t)

def test_valid_is_not_qualification(case):
    out=check(case);assert out['proof_of_key_possession'] and out['evidence_bytes_match'];assert not any(out[k] for k in ('mandate_verified','competence_verified','administrative_independence_verified','physical_independence_verified','witness_recognized','anti_rollback_proven','nonce_consumed','authorizing'))

def test_key_substitution(case):
    k,r,t,req,rep,p=case
    with pytest.raises(ValueError,match='PRIVATE_KEY_ROLE_MISMATCH'):m.respond(req,Ed25519PrivateKey.generate(),p,expected_request_sha256=m.digest(req),at=t)

def test_wrong_role_pin(case):
    k,r,t,req,rep,p=case
    with pytest.raises(ValueError,match='OUT_OF_BAND_ROLE_PIN_MISMATCH'):m.prepare(r,'CHECKPOINT_WITNESS','x',expected_role_sha256='0'*64)

def test_wrong_request_pin(case):
    k,r,t,req,rep,p=case
    with pytest.raises(ValueError,match='REQUEST_PIN_MISMATCH'):m.review(req,rep,p,expected_request_sha256='0'*64,at=t)

@pytest.mark.parametrize('field,value',[('nonce','a'*64),('function','PRODUCER'),('jurisdiction_ref','wrong')])
def test_rebound_request(case,field,value):
    k,r,t,req,rep,p=case;req[field]=value
    with pytest.raises(ValueError,match='RESPONSE_BINDING_MISMATCH'):check(case)

def test_response_forgery(case):
    case[4]['body']['function']='PRODUCER'
    with pytest.raises(InvalidSignature):check(case)

def test_expired(case):
    k,r,t,req,rep,p=case
    with pytest.raises(ValueError,match='REQUEST_EXPIRED'):m.review(req,rep,p,expected_request_sha256=m.digest(req),at=t+timedelta(hours=25))

def test_evidence_tamper(case):
    (case[5]/'mandate.bin').write_bytes(b'changed')
    with pytest.raises(ValueError,match='EVIDENCE_HASH_MISMATCH'):check(case)

def test_missing_evidence(case):
    (case[5]/'competence.bin').unlink()
    with pytest.raises(ValueError,match='EVIDENCE_SET_MISMATCH'):check(case)

def test_extra_evidence(case):
    (case[5]/'extra.bin').write_bytes(b'not requested')
    with pytest.raises(ValueError,match='EVIDENCE_SET_MISMATCH'):check(case)

def test_no_overwrite(tmp_path):
    p=tmp_path/'file';m.write_json(p,{'x':1})
    with pytest.raises(FileExistsError):m.write_json(p,{'x':2})
    assert m.read_json(p)=={'x':1}

def test_duplicate_json(tmp_path):
    p=tmp_path/'file';p.write_text('{"a":1,"a":2}')
    with pytest.raises(ValueError,match='DUPLICATE_JSON_FIELD'):m.read_json(p)

def test_diagnostic_repeated_not_new_admission(case):
    assert check(case)==check(case);assert check(case)['nonce_consumed'] is False
