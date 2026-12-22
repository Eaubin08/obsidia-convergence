"""S33-D2: offline candidate intake, NOT qualification or authority.
No runtime imports, no active registry, no network. Private keys never exported.
"""
import argparse, base64, getpass, hashlib, json, os, secrets, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey

DOMAIN = b'OBSIDIA-S33-EXTERNAL-INTAKE-V1\x00'
ROLES = ('PRODUCER','MEASUREMENT_VERIFIER','EVIDENCE_REVIEWER','CHECKPOINT_WITNESS','QUALIFICATION_STATUS_ISSUER')
LABELS = ('mandate','competence','admin_separation','machine_control','key_control')
FIELDS = {'actor_id','machine_id','admin_domain_id','spki_sha256','spki_der_base64'}
MAX_FILE = 8*1024*1024

def need(ok, reason):
    if not ok: raise ValueError(reason)
def canon(x): return json.dumps(x,sort_keys=True,separators=(',',':'),ensure_ascii=False,allow_nan=False).encode('utf-8')
def sha(data): return hashlib.sha256(data).hexdigest()
def digest(x): return sha(canon(x))
def b64(x): return base64.b64encode(x).decode('ascii')
def unb64(x): return base64.b64decode(x,validate=True)
def hexhash(x): return isinstance(x,str) and len(x)==64 and all(c in '0123456789abcdef' for c in x)
def now(): return datetime.now(timezone.utc)
def dt(x):
    t=datetime.fromisoformat(x)
    need(t.tzinfo is not None,'TIMEZONE_REQUIRED');return t

def read_bytes(p):
    p=Path(p);need(p.is_file() and not p.is_symlink(),'FILE_REQUIRED:'+p.name)
    need(p.stat().st_size<=MAX_FILE,'FILE_TOO_LARGE:'+p.name)
    with p.open('rb') as f: data=f.read(MAX_FILE+1)
    need(0<len(data)<=MAX_FILE,'INVALID_FILE_SIZE:'+p.name);return data

def unique(pairs):
    out={}
    for k,v in pairs:
        need(k not in out,'DUPLICATE_JSON_FIELD');out[k]=v
    return out

def read_json(p): return json.loads(read_bytes(p).decode('utf-8-sig'),object_pairs_hook=unique,parse_constant=lambda x: (_ for _ in ()).throw(ValueError('INVALID_JSON_CONSTANT')))
def write_new(p,data):
    with Path(p).open('xb') as f: f.write(data); f.flush(); os.fsync(f.fileno())
def write_json(p,x): write_new(p,canon(x)+b'\n')
def role_key(role):
    need(type(role) is dict and set(role)==FIELDS,'ROLE_FIELDS_INVALID')
    for k in ('actor_id','machine_id','admin_domain_id'):
        v=role[k];need(isinstance(v,str) and 0<len(v.strip())<=200 and v==v.strip(),'ROLE_ID_INVALID:'+k)
    der=unb64(role['spki_der_base64']);key=serialization.load_der_public_key(der)
    need(isinstance(key,Ed25519PublicKey),'ED25519_REQUIRED')
    need(sha(der)==role['spki_sha256'] and der==key.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo),'ROLE_PIN_MISMATCH')
    return key

def public_role(key,actor,machine,admin):
    need(isinstance(key,Ed25519PublicKey),'ED25519_REQUIRED')
    der=key.public_bytes(serialization.Encoding.DER,serialization.PublicFormat.SubjectPublicKeyInfo)
    r=dict(actor_id=actor,machine_id=machine,admin_domain_id=admin,spki_sha256=sha(der),spki_der_base64=b64(der));role_key(r);return r

def prepare(role,function,jurisdiction,*,expected_role_sha256,ttl_hours=24,at=None):
    role_key(role);need(digest(role)==expected_role_sha256,'OUT_OF_BAND_ROLE_PIN_MISMATCH')
    need(function in ROLES,'ROLE_FUNCTION_INVALID');need(isinstance(jurisdiction,str) and bool(jurisdiction.strip()) and len(jurisdiction)<=300,'JURISDICTION_REQUIRED')
    need(type(ttl_hours) is int and 1<=ttl_hours<=24,'ENROLLMENT_WINDOW_INVALID')
    at=at or now()
    return dict(schema='P1_S33_EXTERNAL_INTAKE_CHALLENGE_V1',purpose='CANDIDATE_EVIDENCE_INTAKE_ONLY',role=role,function=function,jurisdiction_ref=jurisdiction,nonce=secrets.token_hex(32),issued_utc=at.isoformat(),expires_utc=(at+timedelta(hours=ttl_hours)).isoformat(),required_evidence=list(LABELS))

def check_request(request,at):
    need(type(request) is dict and set(request)=={'schema','purpose','role','function','jurisdiction_ref','nonce','issued_utc','expires_utc','required_evidence'},'REQUEST_FIELDS_INVALID')
    need(request['schema']=='P1_S33_EXTERNAL_INTAKE_CHALLENGE_V1' and request['purpose']=='CANDIDATE_EVIDENCE_INTAKE_ONLY','REQUEST_PURPOSE_INVALID')
    need(request['function'] in ROLES and isinstance(request['jurisdiction_ref'],str) and bool(request['jurisdiction_ref'].strip()) and len(request['jurisdiction_ref'])<=300 and hexhash(request['nonce']) and request['required_evidence']==list(LABELS),'REQUEST_SCOPE_INVALID')
    a,b=dt(request['issued_utc']),dt(request['expires_utc']);need(a<=at<b and timedelta(0)<b-a<=timedelta(hours=24),'REQUEST_EXPIRED_OR_INVALID')
    return role_key(request['role'])

def evidence_manifest(directory):
    directory=Path(directory);need(directory.is_dir() and not directory.is_symlink(),'EVIDENCE_DIRECTORY_REQUIRED')
    # Fixed filenames are intentionally opaque: original bytes, not claims interpreted by software.
    need({p.name for p in directory.iterdir()}=={k+'.bin' for k in LABELS},'EVIDENCE_SET_MISMATCH')
    total=0;out={}
    for label in LABELS:
        data=read_bytes(directory/(label+'.bin'));total+=len(data);need(total<=MAX_FILE,'EVIDENCE_TOTAL_TOO_LARGE')
        out[label]={'sha256':sha(data),'bytes':len(data)}
    return out

def respond(request,private,evidence,*,expected_request_sha256,at=None):
    at=at or now();pub=check_request(request,at)
    need(digest(request)==expected_request_sha256,'REQUEST_PIN_MISMATCH')
    need(isinstance(private,Ed25519PrivateKey) and private.public_key().public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw)==pub.public_bytes(serialization.Encoding.Raw,serialization.PublicFormat.Raw),'PRIVATE_KEY_ROLE_MISMATCH')
    body=dict(schema='P1_S33_EXTERNAL_INTAKE_RESPONSE_V1',request_sha256=digest(request),role_sha256=digest(request['role']),nonce=request['nonce'],function=request['function'],jurisdiction_ref=request['jurisdiction_ref'],issued_utc=at.isoformat(),evidence=evidence_manifest(evidence),claim='CANDIDATE_SUBMISSION_NOT_QUALIFICATION')
    return dict(body=body,signature_base64=b64(private.sign(DOMAIN+canon(body))))

def review(request,response,evidence,*,expected_request_sha256,at=None):
    at=at or now();pub=check_request(request,at)
    need(digest(request)==expected_request_sha256,'REQUEST_PIN_MISMATCH')
    need(type(response) is dict and set(response)=={'body','signature_base64'},'RESPONSE_FIELDS_INVALID')
    body=response['body'];need(type(body) is dict and set(body)=={'schema','request_sha256','role_sha256','nonce','function','jurisdiction_ref','issued_utc','evidence','claim'},'RESPONSE_BODY_INVALID')
    pub.verify(unb64(response['signature_base64']),DOMAIN+canon(body))
    expected=dict(schema='P1_S33_EXTERNAL_INTAKE_RESPONSE_V1',request_sha256=digest(request),role_sha256=digest(request['role']),nonce=request['nonce'],function=request['function'],jurisdiction_ref=request['jurisdiction_ref'],claim='CANDIDATE_SUBMISSION_NOT_QUALIFICATION')
    need(all(body[k]==v for k,v in expected.items()),'RESPONSE_BINDING_MISMATCH')
    need(dt(request['issued_utc'])<=dt(body['issued_utc'])<=at<dt(request['expires_utc']),'RESPONSE_TIME_INVALID')
    need(body['evidence']==evidence_manifest(evidence),'EVIDENCE_HASH_MISMATCH')
    return dict(schema='P1_S33_EXTERNAL_INTAKE_REVIEW_V1',status='SIGNED_CANDIDATE_RECEIVED_HOLD',request_sha256=digest(request),response_sha256=digest(response),role=request['role'],function=request['function'],jurisdiction_ref=request['jurisdiction_ref'],evidence=body['evidence'],proof_of_key_possession=True,evidence_bytes_match=True,mandate_verified=False,competence_verified=False,administrative_independence_verified=False,physical_independence_verified=False,witness_recognized=False,anti_rollback_proven=False,nonce_consumed=False,authorizing=False,decision_authority='KX108_ONLY',release='HOLD')

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='cmd',required=True)
    a=s.add_parser('public-role');a.add_argument('--public-key',required=True);a.add_argument('--actor',required=True);a.add_argument('--machine',required=True);a.add_argument('--admin-domain',required=True);a.add_argument('--output',required=True)
    a=s.add_parser('prepare');a.add_argument('--role',required=True);a.add_argument('--role-pin',required=True);a.add_argument('--function',choices=ROLES,required=True);a.add_argument('--jurisdiction',required=True);a.add_argument('--output',required=True)
    a=s.add_parser('respond');a.add_argument('--request',required=True);a.add_argument('--request-pin',required=True);a.add_argument('--private-key',required=True);a.add_argument('--evidence',required=True);a.add_argument('--output',required=True);a.add_argument('--approve-signature',action='store_true')
    a=s.add_parser('review');a.add_argument('--request',required=True);a.add_argument('--request-pin',required=True);a.add_argument('--response',required=True);a.add_argument('--evidence',required=True);a.add_argument('--output',required=True)
    a=s.add_parser('digest');a.add_argument('file')
    args=p.parse_args()
    if args.cmd=='digest': print(digest(read_json(args.file)));return
    if args.cmd=='public-role':
        result=public_role(serialization.load_pem_public_key(read_bytes(args.public_key)),args.actor,args.machine,args.admin_domain)
    elif args.cmd=='prepare': result=prepare(read_json(args.role),args.function,args.jurisdiction,expected_role_sha256=args.role_pin)
    elif args.cmd=='respond':
        need(args.approve_signature,'EXPLICIT_ACTOR_SIGNATURE_APPROVAL_REQUIRED')
        request=read_json(args.request);check_request(request,now());need(digest(request)==args.request_pin,'REQUEST_PIN_MISMATCH')
        print(json.dumps(request,indent=2,ensure_ascii=False));print(json.dumps(evidence_manifest(args.evidence),indent=2))
        need(input('Signer cette demande candidate uniquement ? Saisir SIGNER : ')=='SIGNER','SIGNATURE_CANCELLED')
        secret=getpass.getpass('Mot de passe de la cle privee locale chiffree : ').encode();need(bool(secret),'ENCRYPTED_KEY_REQUIRED')
        private=serialization.load_pem_private_key(read_bytes(args.private_key),password=secret)
        result=respond(request,private,args.evidence,expected_request_sha256=args.request_pin)
    else: result=review(read_json(args.request),read_json(args.response),args.evidence,expected_request_sha256=args.request_pin)
    write_json(args.output,result);print('OUTPUT='+str(args.output));print('CANONICAL_SHA256='+digest(result));print('QUALIFICATION=HOLD');print('KX108_ONLY');print('RELEASE=HOLD')

if __name__=='__main__':
    try: main()
    except Exception as exc:
        print('HOLD:'+ (str(exc) or type(exc).__name__),file=sys.stderr);sys.exit(1)
