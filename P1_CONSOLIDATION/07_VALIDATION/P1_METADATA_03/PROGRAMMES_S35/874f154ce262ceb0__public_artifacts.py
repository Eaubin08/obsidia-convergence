"""Exact public historical dependency paths taken from pinned test sources.
No directories, credentials, active stores or private keys transferred.
"""
from pathlib import Path
import run_s35b1 as B

# Six runtime paths from native Genesis reader and the G4Q challenge fixture.
RUNTIME_PUBLIC={
 'candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json':'e1c05f2c1b17b8c83a307a91ee9c52eae945dba9e521f3426ca7e11acd82b023',
 'candidate_artifacts/p1_t97/constituent_signature_response.json':'b71c5656fefafc5aabe1b8c44c5f0c48cb91b481568d2fc991110e315ba238e7',
 'candidate_artifacts/p1_t97/constituent_signature_package.json':'6b821fa29552b69553ecb9bccfa4b2b408a57159a316f73fdb57957c25d26997',
 'candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json':'872c4b4692c9f4eaa71f009586cc0179db7adc2824338aed4ba00192c4a1aef9',
 'candidate_artifacts/p1_t97/genesis_g4q_transition_with_signature_candidate.json':'1f62e8ed8d3aa570041f7efd63647602bbcd86e21a4054e13a1f93f25bc6ecc3',
 'candidate_artifacts/p1_r06b/g4p/native_possession_result_pc2.json':'6261864f7b0480ec129f634fdd72073d2646f3433f9eab9aa5a5c4e9bbdd26fe',
}
REPO_PUBLIC={
 'P1_CONSOLIDATION/03_AUTORITES/CONFIGURATION_CONFIANCE_G4Q_C132_CANDIDATE.json':None,
 'P1_CONSOLIDATION/03_AUTORITES/G4Q_CONSTITUENT_ROOT_SIGNED_POLICY_CANDIDATE.json':None,
 'P1_CONSOLIDATION/13_S22_TECHNICAL_CLOSURE/CANDIDATES/C655_REGISTRAR_D4_G4Q_POLICY_SIGNED_CANDIDATE.json':None,
 'P1_CONSOLIDATION/13_S22_TECHNICAL_CLOSURE/CANDIDATES/C655_G4Q_POLICY_V2_SUCCESSOR_SIGNED_CANDIDATE.json':None,
}

def stage_public(source,target,paths):
    found={};missing=[]
    for n,pin in paths.items():
        try:p=B.safe(source,n)
        except FileNotFoundError:missing.append(n);continue
        size=p.stat().st_size
        if size>B.MAX_FILE:raise ValueError('PUBLIC_FILE_LIMIT:'+n)
        b=p.read_bytes();h=B.digest(b)
        if len(b)!=size or B.sha(p)!=h:raise ValueError('PUBLIC_SOURCE_DRIFT:'+n)
        if pin is not None and h!=pin:raise ValueError('HISTORICAL_PIN_MISMATCH:'+n)
        B.check_public(n,b)
        dest=target/n
        if dest.exists() or dest.is_symlink():
            if B.sha(B.safe(target,n))!=h:raise ValueError('PUBLIC_TARGET_CONFLICT:'+n)
        else:
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open('xb') as f:f.write(b)
        if B.sha(B.safe(target,n))!=h:raise ValueError('PUBLIC_COPY_HASH_MISMATCH:'+n)
        found[n]=h
    return {'copied_or_present_sha256':found,'missing':missing}
