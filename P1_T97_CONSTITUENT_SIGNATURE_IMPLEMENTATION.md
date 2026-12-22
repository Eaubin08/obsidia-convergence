# P1-T97 — Signature constituante Genesis native

## État

Le contrat de préparation/import/vérification est construit et raccordé à Genesis/G4Q. Le dossier exact de signature a été préparé à partir de la déclaration T93, du DOCX Constitution V0.3 et du certificat public déjà présent dans le corpus G4P. **Aucune signature constituante réelle n’a été créée par Codex.** Le dossier reste `PREPARED_AWAITING_HUMAN_SIGNATURE`; la déclaration T93 originale reste inchangée.

Déclaration T93 : fichier SHA-256 `E1C05F2C1B17B8C83A307A91EE9C52EAE945DBA9E521F3426CA7E11ACD82B023`; payload canonique SHA-256 `91be3ccf1293ecc92196f49a1c3abd6392c9fbb851db797a14b3708cc84e579d`.

Dossier nouvellement préparé : [constituent_signature_dossier.json](C:/Users/User/obsidia-convergence-p1-build-repair/assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_dossier.json), SHA-256 fichier `8FD7E285FCC1FEC5C50EDD5C7D0620661D5CCAEACFE3377BE5F232CB86915F7A`. Il est lié au hash Constitution `1fe919245d4cab07273060c509d3866f3bc621be3d7a5b13b210072b4b9e53dd`, au certificat DER `3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2`, au thumbprint Windows donné, à l’identité `FOUNDER-ETIENNE` et au périmètre `INITIAL_INTERNAL_AUTHORITY_DECLARATION`. Il expire le `2026-12-03T21:31:22Z`; après expiration, préparer un nouveau dossier dans un chemin absent, sans écraser celui-ci.

T95 original [genesis_g4q_transition_candidate.json](C:/Users/User/obsidia-convergence-p1-build-repair/assembly/g1_g2_runtime_v1/candidate_artifacts/p1_r08/genesis/genesis_g4q_transition_candidate.json) conserve le SHA-256 `489935F42061449F501906AE412FC76DAF04610B3F4B0F267E1B2C5F3095ECB5`. Aucun des deux artefacts R08 n’a été modifié.

## Contrat cryptographique exact

- Contrat : `OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_V1`, version `1.0-candidate`.
- Algorithme : RSA 3072 bits minimum, PKCS#1 v1.5, SHA-256 (`RSASSA-PKCS1-v1_5-SHA256`), conforme au mécanisme de vérification G4P existant.
- Canonicalisation : JSON UTF-8, clés triées, séparateurs `,` et `:`, Unicode non échappé, NaN/interdits.
- Octets signés : `b"OBSIDIA-FOUNDER-CONSTITUENT-SIGNATURE-V1\x00" + canonical_json(signed_payload)`. Le préfixe de domaine distingue explicitement cette signature du message G4P.
- `signed_payload` lie : schéma/version de contrat, schéma et hash canonique du contenu de déclaration, référence Constitution et hash SHA-256 des octets DOCX, identité déclarée, référence SHA-1 du certificat Windows et SHA-256 DER, périmètre constituant, temps UTC d’émission/expiration et nonce aléatoire Genesis de 256 bits.
- L’empreinte Constitution est comparée à la référence `:SHA256:<digest>` avant préparation et à nouveau lors de la vérification. La déclaration, son périmètre, le certificat, les octets signés et le dossier sont liés avant import et vérification.
- Le nonce est consommé une fois dans une table SQLite Genesis propre au type de signature. Genesis/G4Q ne consomme pas un second nonce : il re-vérifie cryptographiquement le même paquet et exige une ligne anti-rejeu déjà consommée pour ce contexte exact. La base locale n’a pas de résistance au rollback démontrée.
- Le reçu dit seulement `CONSTITUENT_SIGNATURE_CRYPTOGRAPHICALLY_VALID`. Il ne dit pas que l’identité civile est vérifiée, que G4Q a établi la liaison identité–clé, que l’acte est qualifié, que le mandat est enregistré ou que l’autorité est activée.

Une signature G4P ne satisfait pas ce contrat : le schéma de réponse diffère, les champs d’enveloppe ne correspondent pas et la signature G4P couvre le challenge G4P plutôt que les octets Genesis domain-separated.

## Fichiers et raccordements

- `assembly/g1_g2_runtime_v1/scripts/obsidia_founder_constituent_signature_v1.py` : préparation des octets, import structurel, vérification RSA/certificat/Constitution/temporalité, registre anti-rejeu et reçu non autorisant.
- `assembly/g1_g2_runtime_v1/scripts/obsidia_founder_genesis_candidate_v1.py` : API Genesis existante étendue par les façades `prepare_constituent_signature_dossier`, `import_constituent_signature` et `verify_constituent_signature`. Aucun accès à une clé privée.
- `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_genesis_g4q_v1.py` : `prepare_genesis_g4q_transition` accepte maintenant le paquet et le reçu, re-vérifie la signature avec la clé publique, vérifie le contexte anti-rejeu existant et expose le résultat. Une signature valide retire seulement le blocage de signature; les autres blocages G4Q persistent.
- `assembly/g1_g2_runtime_v1/scripts/obsidia_p1_admin_cli_v1.py` : commandes `founder signature-prepare`, `signature-import`, `signature-verify` et `signature-consume-g4q`. Les sorties T97 utilisent un create-only writer qui refuse d’écraser un fichier existant.
- `assembly/g1_g2_runtime_v1/tests/integration/test_p1_t97_constituent_signature.py` : tests RSA sur certificats/clefs éphémères de laboratoire.
- `assembly/g1_g2_runtime_v1/candidate_artifacts/p1_t97/constituent_signature_dossier.json` : dossier de signature public, non signé, produit avec les références réelles fournies.

## Commandes CLI

Depuis `assembly/g1_g2_runtime_v1`, préparation (déjà exécutée) :

```powershell
py -3 scripts/obsidia_p1_admin_cli_v1.py founder signature-prepare --declaration candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json --constitution C:\Users\User\Downloads\OBSIDIA_01_Constitution_P1_V0.3.docx --output candidate_artifacts/p1_t97/constituent_signature_dossier.json
```

Après signature humaine, importer dans un nouveau fichier :

```powershell
py -3 scripts/obsidia_p1_admin_cli_v1.py founder signature-import --dossier candidate_artifacts/p1_t97/constituent_signature_dossier.json --response candidate_artifacts/p1_t97/constituent_signature_response.json --output candidate_artifacts/p1_t97/constituent_signature_package.json
```

Vérifier et consommer le nonce une seule fois :

```powershell
py -3 scripts/obsidia_p1_admin_cli_v1.py founder signature-verify --declaration candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json --constitution C:\Users\User\Downloads\OBSIDIA_01_Constitution_P1_V0.3.docx --package candidate_artifacts/p1_t97/constituent_signature_package.json --replay-db candidate_artifacts/p1_t97/constituent_signature_replay.sqlite --output candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json
```

Consommer le reçu par la transition Genesis/G4Q (re-vérification du même paquet et lecture du nonce déjà consommé) :

```powershell
py -3 scripts/obsidia_p1_admin_cli_v1.py founder signature-consume-g4q --declaration candidate_artifacts/p1_r08/genesis/founder_declaration_candidate.json --package candidate_artifacts/p1_t97/constituent_signature_package.json --receipt candidate_artifacts/p1_t97/constituent_signature_verification_receipt.json --constitution C:\Users\User\Downloads\OBSIDIA_01_Constitution_P1_V0.3.docx --replay-db candidate_artifacts/p1_t97/constituent_signature_replay.sqlite --output candidate_artifacts/p1_t97/genesis_g4q_transition_with_signature_candidate.json
```

## Intervention humaine PC1 — commande exacte

Cette commande signe seulement le contenu précis encodé dans le dossier, avec le certificat existant du magasin `CurrentUser\My`. Elle n’exporte pas la clé privée et refuse d’écraser la réponse. Elle n’a **pas** été exécutée par Codex.

```powershell
$ErrorActionPreference = 'Stop'
$runtime = 'C:\Users\User\obsidia-convergence-p1-build-repair\assembly\g1_g2_runtime_v1'
$dossierPath = Join-Path $runtime 'candidate_artifacts\p1_t97\constituent_signature_dossier.json'
$responsePath = Join-Path $runtime 'candidate_artifacts\p1_t97\constituent_signature_response.json'
$thumbprint = '227AEFB3999E8963EC5639C3538DC3CA03D76510'
$expectedDerSha256 = '3482ccfe2d182d89ce7266a25387d0511c6c8e22ff9623ef2c04ca1cfa65e7a2'
$expectedSubject = 'CN=OBSIDIA-ADMIN-FOUNDER-ETIENNE'
if (Test-Path -LiteralPath $responsePath) { throw 'Refus d’écraser une réponse existante.' }
$dossier = Get-Content -LiteralPath $dossierPath -Raw | ConvertFrom-Json
$cert = Get-Item -LiteralPath "Cert:\CurrentUser\My\$thumbprint"
if ($cert.Thumbprint -ne $thumbprint -or $cert.Subject -ne $expectedSubject -or -not $cert.HasPrivateKey) { throw 'Certificat attendu absent, différent ou sans clé privée accessible.' }
$sha = [System.Security.Cryptography.SHA256]::Create()
$derSha256 = (($sha.ComputeHash($cert.RawData) | ForEach-Object { $_.ToString('x2') }) -join '')
if ($derSha256 -ne $expectedDerSha256 -or $derSha256 -ne $dossier.signed_payload.certificate_der_sha256) { throw 'Le certificat Windows ne correspond pas au dossier.' }
$signingInput = [Convert]::FromBase64String($dossier.signing_input_base64)
$rsa = [System.Security.Cryptography.X509Certificates.RSACertificateExtensions]::GetRSAPrivateKey($cert)
if ($null -eq $rsa -or $rsa.KeySize -lt 3072) { throw 'Clé RSA attendue indisponible ou trop courte.' }
$signature = $rsa.SignData($signingInput, [System.Security.Cryptography.HashAlgorithmName]::SHA256, [System.Security.Cryptography.RSASignaturePadding]::Pkcs1)
$response = [ordered]@{
    schema = 'OBSIDIA_FOUNDER_CONSTITUENT_SIGNATURE_RESPONSE_V1'
    signed_payload_sha256 = $dossier.signed_payload_sha256
    signing_input_sha256 = $dossier.signing_input_sha256
    signature_algorithm = 'RSASSA-PKCS1-v1_5-SHA256'
    certificate_der_sha256 = $derSha256
    certificate_thumbprint_sha1 = $cert.Thumbprint
    signature_base64 = [Convert]::ToBase64String($signature)
}
$json = $response | ConvertTo-Json -Depth 4
[System.IO.File]::WriteAllText($responsePath, $json + [Environment]::NewLine, [System.Text.UTF8Encoding]::new($false))
$rsa.Dispose()
$sha.Dispose()
Write-Output "Signature response written: $responsePath"
```

L’étape humaine est volontaire. Elle ne modifie pas le magasin de certificats et n’exporte aucune clé. Si le certificat exige un déverrouillage local, l’humain effectue cette action dans son contexte Windows; aucun secret ne doit être transmis à la CLI.

## Tests ciblés

- `py -3 -m py_compile scripts/obsidia_founder_constituent_signature_v1.py scripts/obsidia_founder_genesis_candidate_v1.py scripts/obsidia_p1_genesis_g4q_v1.py scripts/obsidia_p1_admin_cli_v1.py` : PASS.
- Depuis `assembly/g1_g2_runtime_v1`, `py -3 -m pytest tests/integration/test_p1_t97_constituent_signature.py tests/integration/test_p1_genesis_g4q_convergence_v1.py tests/integration/test_founder_genesis_candidate_v1.py -q` : **28 PASS**.
- Aide des commandes `founder signature-prepare` et `founder signature-consume-g4q` : PASS.
- La commande native `signature-prepare` a produit le dossier R08/T97 à partir des entrées réelles; aucun appel de signature n’a été réalisé.
- Cas exercés : signature valide RSA laboratoire; contenu/périmètre substitué; mauvais certificat/clé; référence et octets de Constitution modifiés; réponse G4P refusée; nonce rejoué; signature absente de G4Q; signature valide consommée alors que certification civile et enregistrement restent absents; commandes CLI d’import et de vérification.

Les clés privées de tests sont générées en mémoire. La clé privée du certificat Windows réel n’a pas été chargée, utilisée ou exportée.

## Blocages résiduels

- La signature constituante réelle nécessite l’intervention volontaire du fondateur sur PC1; aucun reçu de vérification réel n’existe avant cette action.
- La possession de la clé/certificat ne démontre ni l’identité civile ni la liaison identité–clé G4Q; certification civile, émetteur reconnu, liaison signée et révocation fraîche restent exigés.
- La consommation d’une signature valide dans Genesis/G4Q ne constitue pas l’autorité, n’enregistre aucun mandat et ne l’active pas. Le registraire C655, l’ancrage C675 et le consommateur C875 requis restent indisponibles/à qualifier.
- Le nonce est anti-rejeu dans une base candidate locale; la résistance au rollback et l’autorité de cette base ne sont pas prouvées.
- Legal validation et ratification constitutionnelle restent `PENDING`/`FALSE`; KX108 reste inchangé; G4Q, FREEZE et RELEASE restent HOLD.
