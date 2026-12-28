from __future__ import annotations

import base64
import hashlib
import json
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

RUNTIME = Path(__file__).resolve().parents[2]
if str(RUNTIME) not in sys.path:
    sys.path.insert(0, str(RUNTIME))


def _b64(value: bytes) -> str:
    return base64.b64encode(value).decode("ascii")


def _sign(key, payload: bytes) -> str:
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import padding
    return _b64(key.sign(payload, padding.PKCS1v15(), hashes.SHA256()))


def _signed_policy(genesis, key, cert_der: bytes, body: dict, now: datetime) -> dict:
    from cryptography.hazmat.primitives import serialization

    public_der = key.public_key().public_bytes(serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)
    dossier = genesis.prepare_g4q_constituent_policy_signature_dossier(
        policy_body=body, root_certificate_der=cert_der, now=now,
        expires_utc=(now + timedelta(days=5)).isoformat().replace("+00:00", "Z"),
        expected_der_sha256=hashlib.sha256(cert_der).hexdigest(),
        expected_spki_sha256=hashlib.sha256(public_der).hexdigest())
    response = {"schema": genesis.CONSTITUENT_POLICY_SIGNATURE_RESPONSE_SCHEMA,
        "signed_authentication_payload_sha256": dossier["signed_authentication_payload_sha256"],
        "signing_input_sha256": dossier["signing_input_sha256"],
        "certificate_der_sha256": dossier["root_certificate_der_sha256"],
        "certificate_thumbprint_sha1": dossier["certificate_thumbprint_sha1"],
        "signature_algorithm": dossier["signature_algorithm"],
        "signature_base64": _sign(key, base64.b64decode(dossier["signing_input_base64"]))}
    return genesis.import_g4q_constituent_policy_signature(
        dossier=dossier, response=response, now=now)["policy"]


@pytest.fixture
def g4q_lab(tmp_path, monkeypatch):
    """Ephemeral synthetic issuer/root keys and isolated SQLite only."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import rsa
    from cryptography.x509.oid import NameOID
    from scripts import obsidia_p1_genesis_g4q_v1 as genesis
    from scripts import obsidia_p1_admin_cli_v1 as admin

    now = datetime.now(timezone.utc).replace(microsecond=0)
    root_key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
    issuer_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    root_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic G4Q lab root")])
    issuer_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, "synthetic lab issuer")])

    def certificate(name, key, issuer, signer):
        return (x509.CertificateBuilder().subject_name(name).issuer_name(issuer)
            .public_key(key.public_key()).serial_number(x509.random_serial_number())
            .not_valid_before((now - timedelta(days=1)).replace(tzinfo=None))
            .not_valid_after((now + timedelta(days=10)).replace(tzinfo=None))
            .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
            .add_extension(x509.KeyUsage(digital_signature=True, content_commitment=False,
                key_encipherment=False, data_encipherment=False, key_agreement=False,
                key_cert_sign=False, crl_sign=False, encipher_only=False, decipher_only=False), critical=True)
            .sign(signer, hashes.SHA256()).public_bytes(serialization.Encoding.DER))

    root_der = certificate(root_name, root_key, root_name, root_key)
    issuer_der = certificate(issuer_name, issuer_key, root_name, root_key)
    monkeypatch.setattr(genesis, "PINNED_G4Q_CONSTITUENT_ROOT_SHA256",
        hashlib.sha256(root_der).hexdigest())
    monkeypatch.setattr(admin, "G4Q_LAB_ROOT", tmp_path / "isolated-g4q-lab")

    principles = {f"D{i}": {"decision_id": f"D{i}", "preserved": True} for i in range(1, 9)}
    v1 = _signed_policy(genesis, root_key, root_der, {
        "schema": "OBSIDIA_G4Q_BOOTSTRAP_POLICY_V1", "policy_id": "lab-policy",
        "policy_version": "1", "status": "CONSTITUENTLY_RECOGNIZED",
        "sovereign_activation": False, "founder_decision_ids": [f"D{i}" for i in range(1, 9)],
        "decision_principles": principles, "issuers": []}, now)
    issuer_public_der = issuer_key.public_key().public_bytes(serialization.Encoding.DER,
        serialization.PublicFormat.SubjectPublicKeyInfo)
    successor_source = {k: v for k, v in v1.items() if k != "policy_authentication"}
    successor_source["issuers"] = [{"issuer_id": "issuer:synthetic-lab", "status": "RECOGNIZED",
        "public_key_der_sha256": hashlib.sha256(issuer_public_der).hexdigest(),
        "scopes": ["HUMAN_IDENTITY_TO_KEY", "REVOCATION"],
        "jurisdictions": ["jurisdiction:synthetic-lab"]}]
    unsigned_v2 = genesis.prepare_constituent_policy_successor_body(
        predecessor_envelopes=[v1], successor_source=successor_source,
        successor_version="2", now=now)["policy_body"]
    v2 = _signed_policy(genesis, root_key, root_der, unsigned_v2, now)
    chain = [_b64(issuer_der), _b64(root_der)]
    database = tmp_path / "isolated-g4q-lab" / "g4q_candidate_replay" / "nonce.sqlite"
    store = genesis.G4QCandidateNonceStore(database,
        allowed_root=tmp_path / "isolated-g4q-lab" / "g4q_candidate_replay")
    return {"genesis": genesis, "admin": admin, "now": now,
        "issuer_key": issuer_key, "issuer_key_der": issuer_public_der,
        "issuer_id": "issuer:synthetic-lab", "jurisdiction": "jurisdiction:synthetic-lab",
        "chain": chain, "policy": v2, "predecessors": [v1], "store": store,
        "database": database, "tmp": tmp_path}


def _issue(ctx, *, issuer_id=None, jurisdiction=None, ttl=300):
    return ctx["genesis"].prepare_g4q_identity_key_challenge(
        issuer_id=issuer_id or ctx["issuer_id"],
        issuer_jurisdiction_ref=jurisdiction or ctx["jurisdiction"],
        issuer_certificate_chain_der_base64=ctx["chain"], policy=ctx["policy"],
        policy_predecessor_envelopes=ctx["predecessors"], replay_store=ctx["store"],
        ttl_seconds=ttl, now=ctx["now"])


def _package(ctx, challenge, *, mutate=None):
    native = ctx["genesis"]._load_module("p1_s4_test_g4q_contract",
        ctx["genesis"].C655_ROOT / "reference" / "C585000" / "g4q_reference" / "g4q_q_candidate.py")
    start = challenge["issued_utc"]
    end = challenge["expires_utc"]
    issuer = ctx["issuer_id"]
    founder = "FOUNDER-ETIENNE"
    cert_hash = challenge["public_certificate_sha256"]
    nonce = challenge["nonce"]
    binding = {"schema": "G4Q_Q_FOUNDER_KEY_BINDING_V1", "issuer_id": issuer,
        "founder_id": founder, "public_certificate_sha256": cert_hash,
        "challenge_nonce": nonce, "audience": "OBSIDIA:G4Q:FOUNDER_KEY_BINDING",
        "issued_utc": start, "expires_utc": end}
    identity = {"schema": "OBSIDIA_G4Q_CIVIL_IDENTITY_ATTESTATION_V1",
        "founder_id": founder, "public_certificate_sha256": cert_hash,
        "external_identity_verification_reference": "LAB-SYNTHETIC-ONLY",
        "issuer_id": issuer, "issuer_scope": "HUMAN_IDENTITY_TO_KEY",
        "audience": "OBSIDIA:G4Q:FOUNDER_KEY_BINDING", "nonce": nonce,
        "issued_utc": start, "expires_utc": end, "status": "SIGNED"}
    revocation = {"schema": "G4Q_Q_REVOCATION_SNAPSHOT_V1", "issuer_id": issuer,
        "issued_utc": start, "expires_utc": end, "revoked_certificate_sha256": []}
    if mutate:
        mutate(binding, identity, revocation)
    binding["signature_base64"] = _sign(ctx["issuer_key"], native.canonical(binding))
    identity_payload = {k: v for k, v in identity.items() if k not in {"signature_base64", "status"}}
    identity["signature_base64"] = _sign(ctx["issuer_key"], native.canonical(identity_payload))
    revocation["signature_base64"] = _sign(ctx["issuer_key"], native.canonical(revocation))
    genesis_dir = RUNTIME / "candidate_artifacts"
    paths = {"T93": ("p1_r08/genesis/founder_declaration_candidate.json", "e1c05f2c1b17b8c83a307a91ee9c52eae945dba9e521f3426ca7e11acd82b023"),
        "T98B": ("p1_t97/constituent_signature_response.json", "b71c5656fefafc5aabe1b8c44c5f0c48cb91b481568d2fc991110e315ba238e7"),
        "T98B_PACKAGE": ("p1_t97/constituent_signature_package.json", "6b821fa29552b69553ecb9bccfa4b2b408a57159a316f73fdb57957c25d26997"),
        "T99": ("p1_t97/constituent_signature_verification_receipt.json", "872c4b4692c9f4eaa71f009586cc0179db7adc2824338aed4ba00192c4a1aef9"),
        "T100": ("p1_t97/genesis_g4q_transition_with_signature_candidate.json", "1f62e8ed8d3aa570041f7efd63647602bbcd86e21a4054e13a1f93f25bc6ecc3")}
    t93 = json.loads((genesis_dir / paths["T93"][0]).read_text(encoding="utf-8-sig"))
    t100_path = genesis_dir / paths["T100"][0]
    t100 = json.loads(t100_path.read_text(encoding="utf-8-sig"))
    genesis_ref = {"evidence_sha256_by_id": {key: value[1] for key, value in paths.items()},
        "declaration_payload_sha256": t93["provenance"]["payload_sha256"],
        "transition_sha256": t100.get("source_transition_sha256") or hashlib.sha256(t100_path.read_bytes()).hexdigest()}
    receipt = ctx["genesis"].P1_R06B_G4P_RECEIPT
    package = {"schema": "OBSIDIA_G4Q_EVIDENCE_PACKAGE_V1",
        "founder_key_binding": binding, "civil_identity_attestation": identity,
        "revocation_snapshot": revocation, "issuer_certificate_chain_der_base64": ctx["chain"],
        "genesis_transition_ref": genesis_ref,
        "g4p_evidence_ref": {"sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(),
            "status": "HISTORICALLY_VERIFIED_UNAUTHENTICATED_PROVENANCE"},
        "g4q_challenge": challenge}
    package["provenance"] = {"source_sha256": hashlib.sha256(
        ctx["genesis"]._canonical(package)).hexdigest(), "preserved_originals": True}
    return package


def _admin_admit(ctx, tmp_path, challenge_result, package, output_name="result"):
    package_path = tmp_path / f"{output_name}-package.json"
    challenge_path = tmp_path / f"{output_name}-challenge.json"
    policy_path = tmp_path / f"{output_name}-policy.json"
    predecessor_path = tmp_path / f"{output_name}-predecessors.json"
    output_path = tmp_path / f"{output_name}-out.json"
    package_path.write_text(json.dumps(package), encoding="utf-8")
    challenge_path.write_text(json.dumps(challenge_result), encoding="utf-8")
    policy_path.write_text(json.dumps(ctx["policy"]), encoding="utf-8")
    predecessor_path.write_text(json.dumps(ctx["predecessors"]), encoding="utf-8")
    rc = ctx["admin"].main(["founder", "g4q-admit", "--evidence-package", str(package_path),
        "--policy", str(policy_path), "--policy-predecessors", str(predecessor_path),
        "--challenge", str(challenge_path), "--expected-nonce", package["founder_key_binding"]["challenge_nonce"],
        "--replay-db", str(ctx["database"]), "--output", str(output_path)])
    result = json.loads(output_path.read_text(encoding="utf-8")) if output_path.exists() else {}
    return rc, result


def _admin_prepare_challenge(ctx, output_name="issued"):
    tmp_path = ctx["tmp"]
    policy_path = tmp_path / f"{output_name}-policy.json"
    predecessor_path = tmp_path / f"{output_name}-predecessors.json"
    chain_path = tmp_path / f"{output_name}-issuer-chain.json"
    output_path = tmp_path / f"{output_name}-challenge.json"
    policy_path.write_text(json.dumps(ctx["policy"]), encoding="utf-8")
    predecessor_path.write_text(json.dumps(ctx["predecessors"]), encoding="utf-8")
    chain_path.write_text(json.dumps({"issuer_certificate_chain_der_base64": ctx["chain"]}), encoding="utf-8")
    rc = ctx["admin"].main(["founder", "g4q-challenge-prepare",
        "--issuer-id", ctx["issuer_id"], "--issuer-jurisdiction-ref", ctx["jurisdiction"],
        "--issuer-certificate-chain", str(chain_path), "--policy", str(policy_path),
        "--policy-predecessors", str(predecessor_path), "--replay-db", str(ctx["database"]),
        "--ttl-seconds", "300", "--output", str(output_path)])
    result = json.loads(output_path.read_text(encoding="utf-8")) if output_path.exists() else {}
    return rc, result


def test_native_g4q_challenge_is_bound_and_consumed_by_g4q_admit(g4q_lab, capsys):
    ctx = g4q_lab
    prepare_rc, challenge_result = _admin_prepare_challenge(ctx)
    capsys.readouterr()
    assert prepare_rc == 0
    challenge = challenge_result["challenge"]
    assert challenge_result["status"] == "G4Q_CHALLENGE_ISSUED_CANDIDATE_NONAUTHORIZING"
    assert {"subject_id", "public_certificate_sha256", "public_key_spki_sha256",
        "issuer_id", "issuer_public_key_sha256", "scope", "purpose", "nonce",
        "issued_utc", "expires_utc"}.issubset(challenge)
    package = _package(ctx, challenge)
    rc, result = _admin_admit(ctx, ctx["tmp"], challenge_result, package, "valid")
    capsys.readouterr()
    assert rc == 0
    assert result["status"] == "G4Q_EVIDENCE_ADMITTED_CANDIDATE"
    assert result["challenge_review"]["valid"] is True
    assert result["nonce_consumed_once"] is True
    assert result["authorizing"] is False and result["decision_authority"] == "KX108_ONLY"

    replay_rc, replay = _admin_admit(ctx, ctx["tmp"], challenge_result, package, "replay")
    capsys.readouterr()
    assert replay_rc == 0  # CLI preserves its established JSON-status convention for scoped HOLD codes.
    assert replay["status"] == "HOLD_G4Q_CHALLENGE_INVALID"
    assert replay["reason"] == "G4Q_CHALLENGE_REPLAYED"


def test_native_g4q_challenge_rejects_expiry_key_identity_scope_and_revocation(g4q_lab):
    ctx = g4q_lab
    challenge_result = _issue(ctx)
    challenge = challenge_result["challenge"]
    expired = ctx["genesis"].verify_g4q_identity_key_challenge(
        challenge=challenge, evidence={"g4q_challenge": challenge},
        expected_nonce=challenge["nonce"], policy=ctx["policy"],
        issuer_key_der=ctx["issuer_key_der"], challenge_store=ctx["store"],
        now=datetime.fromisoformat(challenge["expires_utc"].replace("Z", "+00:00")) + timedelta(seconds=1))
    assert expired["reason"] == "G4Q_CHALLENGE_EXPIRED_OR_INVALID_WINDOW"

    cases = [
        ("key-substitution", lambda b, i, r: b.update(public_certificate_sha256="f" * 64), "HOLD_G4Q_CHALLENGE_INVALID"),
        ("identity-substitution", lambda b, i, r: i.update(founder_id="OTHER-PERSON"), "HOLD_G4Q_CHALLENGE_INVALID"),
        ("scope-divergence", lambda b, i, r: i.update(issuer_scope="MACHINE_IDENTITY"), "HOLD_G4Q_CHALLENGE_INVALID"),
        ("revoked", lambda b, i, r: r.update(revoked_certificate_sha256=[challenge["public_certificate_sha256"]]), "HOLD_G4Q_EVIDENCE_INVALID"),
    ]
    for name, mutate, expected_status in cases:
        issued = _issue(ctx)
        altered_challenge = issued["challenge"]
        package = _package(ctx, altered_challenge, mutate=mutate)
        result = ctx["genesis"].verify_g4q_evidence_candidate(package,
            expected_nonce=altered_challenge["nonce"], policy=ctx["policy"],
            policy_predecessor_envelopes=ctx["predecessors"], challenge=altered_challenge,
            challenge_store=ctx["store"], now=ctx["now"])
        assert result["status"] == expected_status, (name, result)
        assert result["evidence_admitted"] is False and result["authorizing"] is False

    with pytest.raises(ValueError, match="G4Q_CHALLENGE_ISSUER_NOT_RECOGNIZED"):
        _issue(ctx, issuer_id="issuer:unknown")
