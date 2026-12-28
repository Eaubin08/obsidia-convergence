# Personal ceremony: distinct C655 registrar key

Status: commands prepared, not executed. They do not create a mandate, certificate, G4Q recognition, or registry entry. Do not copy the private key into an active registry. The private key created by the holder must remain under the holder's control.

The existing G4Q verifier accepts RSA keys of at least 3072 bits. The commands below generate an RSA-3072 key and encrypt its PKCS#8 private PEM with a passphrase entered interactively. This key is distinct in purpose from the pinned constituent-root key. Key creation alone grants no authority.

## Local key creation (manual execution by the holder only)

```powershell
$Stamp = Get-Date -Format 'yyyyMMdd_HHmmss'
$RegistrarKeyDir = Join-Path $env:USERPROFILE ("ObsidiaP1Human\C655_REGISTRAR_KEY_{0}" -f $Stamp)
if (Test-Path -LiteralPath $RegistrarKeyDir) { throw "Directory already exists: $RegistrarKeyDir" }
New-Item -ItemType Directory -Path $RegistrarKeyDir | Out-Null
icacls $RegistrarKeyDir /inheritance:r | Out-Null
icacls $RegistrarKeyDir /grant:r "$($env:USERDOMAIN)\$($env:USERNAME):(OI)(CI)F" | Out-Null
$env:C655_REGISTRAR_KEY_DIR = $RegistrarKeyDir
$Python = @"
import getpass, hashlib, os
from pathlib import Path
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import rsa

out = Path(os.environ["C655_REGISTRAR_KEY_DIR"])
secret = getpass.getpass("PKCS#8 passphrase (minimum 16 characters): ")
if len(secret) < 16:
    raise SystemExit("Refused: passphrase must contain at least 16 characters.")
key = rsa.generate_private_key(public_exponent=65537, key_size=3072)
private_pem = key.private_bytes(serialization.Encoding.PEM,
    serialization.PrivateFormat.PKCS8,
    serialization.BestAvailableEncryption(secret.encode("utf-8")))
public_pem = key.public_key().public_bytes(serialization.Encoding.PEM,
    serialization.PublicFormat.SubjectPublicKeyInfo)
public_der = key.public_key().public_bytes(serialization.Encoding.DER,
    serialization.PublicFormat.SubjectPublicKeyInfo)
with (out / "c655_registrar_private_encrypted.pem").open("xb") as f:
    f.write(private_pem)
with (out / "c655_registrar_public.pem").open("xb") as f:
    f.write(public_pem)
print("PRIVATE_KEY_FILE=c655_registrar_private_encrypted.pem (encrypted; do not copy/share)")
print("PUBLIC_KEY_FILE=c655_registrar_public.pem")
print("PUBLIC_PEM_SHA256=" + hashlib.sha256(public_pem).hexdigest())
print("PUBLIC_SPKI_DER_SHA256=" + hashlib.sha256(public_der).hexdigest())
"@
$Python | python -
Remove-Item Env:C655_REGISTRAR_KEY_DIR
Get-FileHash -Algorithm SHA256 (Join-Path $RegistrarKeyDir 'c655_registrar_public.pem')
```

## Separate steps still required

1. The holder verifies and keeps the encrypted private key locally. Only the public key and its SPKI fingerprint enter the mandate dossier.
2. Obtain a current identity-to-key binding and revocation evidence from a recognized G4Q issuer. No production issuer is configured yet.
3. Complete the D4 mandate with the applicable jurisdiction, contextual time mode and basis references, and the canonical Obsidia `delegated_organization_ref`.
4. Prepare the Genesis origin act and G4Q policy row using the exact registrar public key. The founder signs those acts personally through the existing process.
5. C655 registration, C675 anchoring and C875 resolution remain blocked until the applicable authority and evidence are qualified; current lifecycle fixtures are `LAB_ONLY`.

No registrar mandate transfers constituent authority or crosses into a client jurisdiction. Client mandates require that client's competent authority and jurisdiction.
