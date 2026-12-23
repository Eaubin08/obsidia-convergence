"""Synthetic-only tests of C132 replay injection and detached envelope binding.
No external witness is qualified; the temporary constituent pin exists only in pytest.
"""
import base64
import copy
import hashlib
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace
import pytest
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa, padding
from cryptography.x509.oid import NameOID
from scripts import obsidia_p1_genesis_g4q_v1 as genesis
from scripts import obsidia_sigma_rule_measurements_v1 as native


def digest(data): return hashlib.sha256(data).hexdigest()
def b64(data): return base64.b64encode(data).decode('ascii')
def certificate(key, now, label, root=False):
    name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, label)])
    builder = (x509.CertificateBuilder().subject_name(name).issuer_name(name)
        .public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - timedelta(days=1)).not_valid_after(now + timedelta(days=1)))
    if root:
        builder = builder.add_extension(x509.BasicConstraints(ca=False,path_length=None),critical=True)
        builder = builder.add_extension(x509.KeyUsage(digital_signature=True,content_commitment=False,
            key_encipherment=False,data_encipherment=False,key_agreement=False,key_cert_sign=False,
            crl_sign=False,encipher_only=False,decipher_only=False),critical=True)
    return builder.sign(key, hashes.SHA256() if root else None).public_bytes(serialization.Encoding.DER)

@pytest.fixture
def signed_candidate(monkeypatch):
    now = datetime.now(timezone.utc)
    verifier = ed25519.Ed25519PrivateKey.generate()
    cert = certificate(verifier, now, 'LAB-ONLY verifier')
    spki = verifier.public_key().public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    issuer = ed25519.Ed25519PrivateKey.generate()
    root = rsa.generate_private_key(public_exponent=65537,key_size=3072)
    root_der = certificate(root, now, 'LAB-ONLY constituent', root=True)
    monkeypatch.setattr(genesis,'PINNED_G4Q_CONSTITUENT_ROOT_SHA256',digest(root_der))
    m = native.RuleMeasurement(rule_id='SYNTHETIC-RULE',rule_version='1',domain='TOOLING_BUILD',
        observed_value={'result':'synthetic'},producer_id='synthetic-producer',provenance={'source':'lab'},
        proposal_id='LAB-PROPOSAL',batch_execution_id='LAB-BATCH',proposal_hash='a'*64,
        candidate_patch_hash='b'*64,scope_hash='c'*64,measured_at=now.isoformat(),measure_age_s=0,
        measure_valid=True,integrity_sha256='').with_integrity().__dict__
    challenge = native.prepare_c132_measurement_challenge(m,execution_authority_hash='d'*64,
        pre_context_id='LAB-PRE',pre_context_record_hash='e'*64)
    def evidence(name): return {'evidence_ref':'synthetic:'+name,'sha256':digest(name.encode())}
    independence = {name:evidence(name) for name in ('physical','cryptographic','administrative')}
    requirements = ('no_self_review','distinct_keys_and_signatures','no_admin_control_by_operator',
        'isolated_environment','mandate_and_competence','replayable_measurements',
        'traceable_results_and_contradictions','cannot_modify_evaluated_results',
        'kx108_remains_exclusive_execution_authority')
    profile = {name:evidence(name) for name in requirements}
    rev = {'schema':'P1_C132_REVOCATION_SNAPSHOT_V1','issuer_id':'LAB-ISSUER',
        'issued_at_utc':(now-timedelta(seconds=10)).isoformat(),'expires_at_utc':(now+timedelta(minutes=5)).isoformat(),
        'revoked_certificate_der_sha256':[]}
    rev['signature_base64'] = b64(issuer.sign(native._canonical(rev)))
    bundle = {'verifier_id':'LAB-VERIFIER','machine_id':'LAB-MACHINE','issuer_id':'LAB-ISSUER',
        'scope':challenge['scope'],'nonce':challenge['nonce'],'issued_at_utc':now.isoformat(),
        'expires_at_utc':(now+timedelta(minutes=4)).isoformat(),'certificate_der_base64':b64(cert),
        'certificate_der_sha256':digest(cert),'public_key_fingerprint_sha256':digest(spki),
        'revocation_snapshot':rev,'independence_evidence':independence,'independence_contract_evidence':profile}
    fields = ('challenge_id','nonce','scope','challenge_sha256','measurement_sha256','measurement_integrity_sha256',
        'rule_id','rule_version','producer_id','provenance_sha256','observed_value_sha256','proposal_id','proposal_hash',
        'candidate_patch_hash','scope_hash','batch_execution_id','execution_authority_hash','pre_context_id','pre_context_record_hash')
    signed = {k:challenge[k] for k in fields}
    signed.update({k:bundle[k] for k in ('verifier_id','machine_id','issuer_id','certificate_der_sha256',
        'public_key_fingerprint_sha256','issued_at_utc','expires_at_utc')})
    signed.update(revocation_snapshot_sha256=native._sha256(rev),independence_evidence_sha256=native._sha256(independence),
        independence_contract_evidence_sha256=native._sha256(profile))
    bundle.update(signed_payload=signed,signature_base64=b64(verifier.sign(native._canonical(signed))))
    policy = {'schema':'P1_C132_RECOGNIZED_TRUST_POLICY_V1','status':'CONSTITUENTLY_RECOGNIZED','sovereign_activation':False,
        'policy_id':'LAB-C132','policy_version':'1',
        'verifiers':[{'verifier_id':bundle['verifier_id'],'machine_id':bundle['machine_id'],'issuer_id':bundle['issuer_id'],
        'scope':bundle['scope'],'certificate_der_sha256':digest(cert),
        'independence_evidence_sha256':{k:v['sha256'] for k,v in independence.items()},'independence_contract':profile}],
        'issuers':[{'issuer_id':'LAB-ISSUER','public_key_der_or_raw_base64':b64(issuer.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw))}]}
    issued=(now-timedelta(minutes=1)).replace(microsecond=0).isoformat().replace('+00:00','Z')
    expires=(now+timedelta(minutes=10)).replace(microsecond=0).isoformat().replace('+00:00','Z')
    payload=genesis._constituent_policy_auth_payload(policy,root_der_sha256=digest(root_der),issued_utc=issued,
        expires_utc=expires,signature_algorithm=genesis.CONSTITUENT_POLICY_RSA_ALGORITHM)
    policy['policy_authentication']={'schema':genesis.CONSTITUENT_POLICY_AUTH_SCHEMA,
        'root_certificate_der_base64':b64(root_der),'root_certificate_der_sha256':digest(root_der),
        'issued_utc':issued,'expires_utc':expires,'signature_algorithm':genesis.CONSTITUENT_POLICY_RSA_ALGORITHM,
        'signed_policy_sha256':digest(genesis._canonical(policy)),
        'signed_authentication_payload_sha256':digest(genesis._canonical(payload)),
        'signature_base64':b64(root.sign(genesis.CONSTITUENT_POLICY_AUTH_DOMAIN+genesis._canonical(payload),padding.PKCS1v15(),hashes.SHA256()))}
    a={'challenge':challenge,'bundle':bundle,'trust_policy_candidate':policy}
    return m,a,root,root_der,verifier

