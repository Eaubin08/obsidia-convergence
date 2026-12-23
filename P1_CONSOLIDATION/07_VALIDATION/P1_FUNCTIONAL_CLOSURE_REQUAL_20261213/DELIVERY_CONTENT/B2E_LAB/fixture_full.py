import copy
from datetime import datetime, timezone, timedelta
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import padding
from fixture_pre import genesis, digest, b64

def sign_policy(body, root, der):
    p = copy.deepcopy(body)
    p.pop('policy_authentication', None)
    now = datetime.now(timezone.utc)
    issued=(now-timedelta(minutes=1)).replace(microsecond=0).isoformat().replace('+00:00','Z')
    expires=(now+timedelta(minutes=10)).replace(microsecond=0).isoformat().replace('+00:00','Z')
    payload=genesis._constituent_policy_auth_payload(p,root_der_sha256=digest(der),issued_utc=issued,
        expires_utc=expires,signature_algorithm=genesis.CONSTITUENT_POLICY_RSA_ALGORITHM)
    p['policy_authentication']={'schema':genesis.CONSTITUENT_POLICY_AUTH_SCHEMA,
        'root_certificate_der_base64':b64(der),'root_certificate_der_sha256':digest(der),
        'issued_utc':issued,'expires_utc':expires,'signature_algorithm':genesis.CONSTITUENT_POLICY_RSA_ALGORITHM,
        'signed_policy_sha256':digest(genesis._canonical(p)),
        'signed_authentication_payload_sha256':digest(genesis._canonical(payload)),
        'signature_base64':b64(root.sign(genesis.CONSTITUENT_POLICY_AUTH_DOMAIN+genesis._canonical(payload),padding.PKCS1v15(),hashes.SHA256()))}
    return p

