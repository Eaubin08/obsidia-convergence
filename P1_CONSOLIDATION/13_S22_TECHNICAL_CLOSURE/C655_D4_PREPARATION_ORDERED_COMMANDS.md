# C655 D4: ordered personal preparation commands

Status: command sequence prepared only. Do not start until the founder confirms the parameters listed below. Commands create candidate files only. No command in this procedure signs, registers, anchors, activates or grants execution authority.

## Parameters requiring founder confirmation

- Technical internal reference: proposed `org:obsidia:internal`; confirm this exact stable reference or provide the selected value and confirm uniqueness.
- Technical organization jurisdiction reference: supply the applicable exact reference. This is a software scope value and does not prove a legal jurisdiction.
- Founder-confirmed provenance reference for the technical organization identifier.
- Legal entity identity, legal form, registration country/authority, registry number, current official record, and evidence linking that legal entity to Obsidia, if legal qualification is required. None is supplied in the current files.
- Registrar mandate jurisdiction, `INDEFINITE` mode, start time in UTC, and contextual time-basis references.
- Registrar key profile confirmation. Existing verifier profile supports RSA 3072; the prepared key ceremony uses that profile. The key remains a role key, separate from the constituent root.

## 1. Set confirmed values in PowerShell

Run from the repository root after replacing every placeholder and confirming the proposed technical reference:

```powershell
$RepoRoot = 'C:\Users\User\obsidia-convergence-p1-build-repair'
$ScriptRoot = Join-Path $RepoRoot 'assembly\g1_g2_runtime_v1'
$OrgRef = 'org:obsidia:internal' # proposed; founder must confirm
$OrgJurisdictionRef = '<FOUNDER-CONFIRMED-TECHNICAL-JURISDICTION-REF>'
$RegistrarJurisdiction = '<FOUNDER-CONFIRMED-REGISTRAR-JURISDICTION-REF>'
$FounderOrgProvenanceRef = '<EXISTING-FOUNDER-CONFIRMED-PROVENANCE-REF>'
$MandateStartUtc = '<FOUNDER-CONFIRMED-UTC-START>'
$TemporalBasisRef = '<EXISTING-APPLICABLE-POLICY-CONTRACT-OR-MISSION-REF>'
$Declaration = Join-Path $ScriptRoot 'candidate_artifacts\p1_r08\genesis\founder_declaration_candidate.json'
$CandidateRoot = Join-Path $RepoRoot 'P1_CONSOLIDATION\13_S22_TECHNICAL_CLOSURE\CANDIDATES'
$RegistrarKeyDir = '<PATH-PRINTED-BY-REGISTRAR-KEY-CEREMONY>'
$RegistrarPublicKey = Join-Path $RegistrarKeyDir 'c655_registrar_public.pem'
```

Do not treat `org:obsidia:internal` as an official legal-entity identifier. It is only a proposed technical key in the internal namespace.

## 2. Create the distinct registrar role key

Use the already prepared PowerShell block in [C655_REGISTRAR_KEY_CEREMONY_COMMANDS.md](C655_REGISTRAR_KEY_CEREMONY_COMMANDS.md). Execute that block manually only after the founder confirms the key profile and storage location. It prompts for the private-key encryption passphrase, writes the private key encrypted, and prints public-key fingerprints. It creates no certificate or G4Q identity binding.

After the ceremony, set `$RegistrarKeyDir` to the printed directory and inspect only the public key:

```powershell
Get-FileHash -Algorithm SHA256 -LiteralPath $RegistrarPublicKey
```

Do not transmit or place the private key in the candidate repository or registry.

## 3. Prepare the technical organization reference with existing native contracts

This produces a Company Model claim snapshot and an organization-jurisdiction candidate only after the founder confirms the reference and provenance. The native contract labels the graph `UNVERIFIED_ORGANIZATIONAL_CLAIM`; the separate legal qualification object remains `NOT_PROVIDED`.

```powershell
Set-Location $ScriptRoot
New-Item -ItemType Directory -Force -Path $CandidateRoot | Out-Null
$env:P1_C655_ORG_REF = $OrgRef
$env:P1_C655_ORG_JURISDICTION = $OrgJurisdictionRef
$env:P1_C655_ORG_PROVENANCE = $FounderOrgProvenanceRef
$env:P1_C655_CANDIDATE_OUT = Join-Path $CandidateRoot 'OBSIDIA_INTERNAL_ORGANIZATION_REFERENCE_CANDIDATE.json'
$Python = @"
import json, os
from datetime import datetime, timezone
from pathlib import Path
from periphery.company_model_v0 import company_node_v0, company_model_snapshot_v0
from scripts.obsidia_constitutional_jurisdiction_v1 import prepare_organization_jurisdiction

org = os.environ['P1_C655_ORG_REF']
jurisdiction = os.environ['P1_C655_ORG_JURISDICTION']
provenance = os.environ['P1_C655_ORG_PROVENANCE']
out = Path(os.environ['P1_C655_CANDIDATE_OUT'])
if any(not value or value.startswith('<') for value in (org, jurisdiction, provenance)):
    raise SystemExit('Founder-confirmed reference, jurisdiction and provenance are required.')
node = company_node_v0(organization_id=org, record_id=org, kind='ORGANIZATION',
    claim_state='DECLARED', valid_at=datetime.now(timezone.utc).isoformat(),
    provenance_refs=[provenance], evidence_refs=[])
snapshot = company_model_snapshot_v0(org, [node], [])
organization = prepare_organization_jurisdiction(
    organization_ref=org, organization_jurisdiction=jurisdiction,
    functions=['registrar'], rights=['C655_MANDATE_REGISTRATION_AND_LIFECYCLE'],
    duties=['verify_origin_scope_duration_rights_limits_and_delegation',
            'record_and_preserve_verified_mandate_provenance'],
    limits=['no_authority_creation', 'no_execution_admissibility',
            'no_registration_without_all_D4_conditions', 'no_scope_or_jurisdiction_expansion'])
if organization.get('schema') != 'OBSIDIA_ORGANIZATION_JURISDICTION_CANDIDATE_V1':
    raise SystemExit('Native organization contract refused candidate: ' + str(organization))
result = {
    'schema': 'P1_C655_ORGANIZATION_REFERENCE_PREPARATION_V1',
    'status': 'TECHNICAL_REFERENCE_CANDIDATE_ONLY',
    'technical_identity': {'organization_ref': org, 'model_snapshot': snapshot,
        'organization_authority_verified': False, 'canonical_status': 'AWAITING_FOUNDER_CONFIRMATION'},
    'organization_jurisdiction_candidate': organization,
    'juridical_qualification': {'status': 'NOT_PROVIDED_NOT_INFERRED', 'evidence_refs': [],
        'official_name': None, 'legal_form': None, 'registering_jurisdiction': None,
        'registry_identifier': None, 'link_to_obsidia_brand': None},
    'authority_effect': False, 'registry_mutation': False, 'policy_activated': False,
    'execution_authorized': False, 'decision_authority': 'KX108_ONLY'}
try:
    with out.open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=True, indent=2)
        stream.write('\\n')
except FileExistsError:
    raise SystemExit('Candidate already exists; choose a new output path and preserve the existing one.')
print(out)
"@
$Python | python -
Remove-Item Env:P1_C655_ORG_REF,Env:P1_C655_ORG_JURISDICTION,Env:P1_C655_ORG_PROVENANCE,Env:P1_C655_CANDIDATE_OUT
```

This does not qualify a legal entity and must not be imported into an active register.

## 4. Prepare the D4 initial registrar mandate candidate

The proposed mode is explicitly `INDEFINITE`; no expiry is supplied. Founder confirmation of a UTC start and applicable time-basis references is still required. The role remains revocable and subject to current C655 restrictions, suspension, revocation, key/revocation evidence, and the applicable C675/C875 checks.

```powershell
python scripts/obsidia_p1_admin_cli_v1.py founder mandate-prepare `
  --mandate-id M-C655-REGISTRAR-D4-INITIAL-CANDIDATE `
  --holder FOUNDER-ETIENNE `
  --function registrar `
  --jurisdiction $RegistrarJurisdiction `
  --origin-authority-ref FOUNDER_AS_INITIAL_CONSTITUENT_UNDER_ARTICLE_31 `
  --declaration $Declaration `
  --right C655_MANDATE_REGISTRATION_AND_LIFECYCLE `
  --duty verify_origin_scope_duration_rights_limits_and_delegation `
  --duty record_and_preserve_verified_mandate_provenance `
  --limit no_authority_creation `
  --limit no_execution_admissibility `
  --limit no_registration_without_all_D4_conditions `
  --limit no_scope_or_jurisdiction_expansion `
  --delegable-right C655_MANDATE_REGISTRATION_AND_LIFECYCLE `
  --delegable-function registrar `
  --require-delegated-organization-relationship `
  --delegated-relationship-kind EMPLOYMENT `
  --delegated-organization-ref $OrgRef `
  --delegation-condition 'employee relationship with the confirmed internal Obsidia organization must be current and independently verified; contract alone grants no authority' `
  --delegation-condition 'child function, rights, jurisdiction, organization, contract, mission and validity window remain within the parent mandate' `
  --delegation-condition 'no implied subdelegation' `
  --delegation-condition 'no constituent or sovereign powers delegated' `
  --validity-kind INDEFINITE `
  --valid-from-utc $MandateStartUtc `
  --temporal-basis-ref decision:D4 `
  --temporal-basis-ref $TemporalBasisRef `
  --evidence-ref $FounderOrgProvenanceRef `
  --evidence-ref $RegistrarPublicKey `
  --output $CandidateRoot\C655_REGISTRAR_D4_INITIAL_CANDIDATE.json
```

The command writes a candidate file, not a registered mandate. If any confirmed parameter is missing, stop before running it.

## 5. Prepare the founder-origin act and signature dossier

Run the existing native commands only against the completed candidate. The founder then signs the exact prepared dossier personally using the established procedure. Do not call import/verify before that personal signature exists.

```powershell
python scripts/obsidia_p1_admin_cli_v1.py founder mandate-origin-grant-prepare `
  --mandate $CandidateRoot\C655_REGISTRAR_D4_INITIAL_CANDIDATE.json `
  --constitution-ref 'CONSTITUTION-V0.3-CANDIDATE:SHA256:1fe919245d4cab07273060c509d3866f3bc621be3d7a5b13b210072b4b9e53dd' `
  --g4p-public-key-id 3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2 `
  --output $CandidateRoot\registrar-origin-declaration.json
python scripts/obsidia_p1_admin_cli_v1.py founder signature-prepare `
  --declaration $CandidateRoot\registrar-origin-declaration.json `
  --constitution (Join-Path $RepoRoot 'P1_CONSOLIDATION\01_CONSTITUTION\SOURCES_REFERENCE_V03\OBSIDIA_01_Constitution_P1_V0.3.docx') `
  --output $CandidateRoot\registrar-origin-dossier.json
# HUMAN STEP: founder personally signs this exact dossier through the existing controlled process.
python scripts/obsidia_p1_admin_cli_v1.py founder signature-import `
  --dossier $CandidateRoot\registrar-origin-dossier.json `
  --response $CandidateRoot\personal-signature-response.json `
  --output $CandidateRoot\registrar-origin-package.json
python scripts/obsidia_p1_admin_cli_v1.py founder signature-verify `
  --declaration $CandidateRoot\registrar-origin-declaration.json `
  --constitution (Join-Path $RepoRoot 'P1_CONSOLIDATION\01_CONSTITUTION\SOURCES_REFERENCE_V03\OBSIDIA_01_Constitution_P1_V0.3.docx') `
  --package $CandidateRoot\registrar-origin-package.json `
  --replay-db $CandidateRoot\registrar-genesis-replay.sqlite `
  --output $CandidateRoot\registrar-origin-verification.json
```

## 6. Prepare, personally sign and verify the G4Q policy candidate

Only after the exact mandate and public-key evidence are complete, prepare a policy body that preserves D1-D8 byte-for-byte and adds the exact D4 registrar row. The existing policy currently has no registrar row and no production issuer. The founder signs the prepared policy dossier personally; the commands below do not sign automatically.

```powershell
python scripts/obsidia_p1_admin_cli_v1.py founder g4q-policy-prepare `
  --policy-body $CandidateRoot\D4_POLICY_BODY_D1_D8_PLUS_REGISTRAR.json `
  --root-certificate-der (Join-Path $RepoRoot 'P1_CONSOLIDATION\03_AUTORITES\G4Q_CONSTITUENT_ROOT_CANDIDATE.der') `
  --output $CandidateRoot\registrar-policy-dossier.json
# HUMAN STEP: founder personally signs this exact policy dossier through the existing controlled process.
python scripts/obsidia_p1_admin_cli_v1.py founder g4q-policy-import `
  --dossier $CandidateRoot\registrar-policy-dossier.json `
  --response $CandidateRoot\personal-policy-signature-response.json `
  --output $CandidateRoot\registrar-policy-signed-candidate.json
python scripts/obsidia_p1_admin_cli_v1.py founder g4q-policy-verify-candidate `
  --policy $CandidateRoot\registrar-policy-signed-candidate.json
```

This policy-candidate procedure is not a production issuer qualification or sovereign activation. C655 receipt registration, C675 anchor, C875 resolution, G4Q civil admission and KX108 admissibility remain separate gates. Do not mutate active registries, run Writers, or activate any authority.

## S22 report recovery boundary

The restored report and existing JSON deltas are preserved. The prior local report version recorded in the manifest as 30,702 bytes with SHA-256 `7f99e7bfa1c8fa039908d4e1de8df90f223809ed409f824f2687ead4ceb16973` was not recoverable byte-for-byte. The available backup dated 2026-12-10 14:28:22 UTC was 11,742 bytes with SHA-256 `487c4c52917dffdf480366be78babf7ed39c732e05d3a66d5d13c1455a32a19a`; the current restored copy includes the carried-forward C655 note. The exact narrative present only in the 30,702-byte version is unavailable. Machine-readable S22 result, C655 receipt-emitter delta, contextual-validation result, mandate preparation and checkpoint remain available; their contents are not replaced with guessed narrative.
