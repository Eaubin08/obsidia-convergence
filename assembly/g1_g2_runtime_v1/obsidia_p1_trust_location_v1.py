"""P1-OPERATIONAL-01 : où se trouvent, sur ce poste, les éléments de confiance personnels du Fondateur (clé K1 protégée, magasin PRE).

Ce module ne lit, ne déchiffre, ne copie et ne crée AUCUNE clé : il désigne un dossier et constate la présence de fichiers. Le chargeur DPAPI et le noyau
sont inchangés ; ils reçoivent l'emplacement par LOCALAPPDATA, comme avant, et dans le seul sous-processus de rejeu.
Ordre : variable OBSIDIA_P1_CONFIANCE, puis dossier dédié s'il contient déjà quelque chose, puis emplacement historique.
"""
from __future__ import annotations

import os
import stat
import subprocess
from pathlib import Path

VARIABLE = "OBSIDIA_P1_CONFIANCE"
PRE = "2cc400452cc04eb1b183cef2f50e9f9f"
RECORD = "kxpre-37ca3e8f8137f0d0ce3508f8f420c361"
APPROBATION = "appr-build-ee7baeafe487407c9e86a667e8eb4198"
CLE = Path("Obsidia/KX108/kernel-hmac-v1.dpapi")
# le strict nécessaire au rejeu, relatif à la racine de confiance
ELEMENTS = {"cle_k1_protegee": CLE, "enregistrement_pre": Path(f"Obsidia/p1_native_pre/{PRE}/decisions/{RECORD}.json"),
            "demande_d_approbation": Path(f"Obsidia/p1_native_pre/{PRE}/approval_request.json"),
            "approbation_de_build": Path(f"Obsidia/p1_native_pre/{PRE}/execution/approvals/{APPROBATION}/approval.json"),
            "enveloppe_d_execution": Path(f"Obsidia/p1_native_pre/{PRE}/execution/executions/25bb5b8d5be90b91/execution.json"),
            "correctif_candidat": Path(f"Obsidia/p1_native_pre/{PRE}/candidate.patch"),
            "proposition_de_lot": Path(f"Obsidia/p1_native_pre/{PRE}/selector/batches/150d87993a4feb71/batch_proposal.json")}
COMPTES_ADMIS = ("S-1-5-18", "S-1-5-32-544")                                  # système, administrateurs


def dedie() -> Path:
    return Path.home() / "ObsidiaP1Confiance"


def historique() -> Path:
    return Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")


def localiser() -> tuple[Path, str]:
    if v := os.environ.get(VARIABLE):
        return Path(v), "CONFIGURE"
    if historique() != Path.home() / "AppData" / "Local":                      # un appelant s'est isolé (démonstration, essai) : son isolement l'emporte
        return historique(), "HISTORIQUE"
    if (dedie() / "Obsidia").is_dir():
        return dedie(), "DEDIE"
    return historique(), "HISTORIQUE"


def magasin_pre(racine: Path | None = None) -> Path:
    return (racine or localiser()[0]) / "Obsidia" / "p1_native_pre" / PRE


def relocaliser(chemin: str | Path) -> Path:
    """La demande PRE scellée enregistre des chemins absolus. Si le fichier n'y est plus, désigne son homologue dans le magasin de confiance ; l'appelant vérifie toujours la même empreinte."""
    p = Path(chemin)
    if p.exists():
        return p
    parts = str(chemin).replace("\\", "/").split("/")
    if PRE not in parts or ".." in parts:
        return p
    return magasin_pre().joinpath(*parts[parts.index(PRE) + 1:])


def _redirige(p: Path) -> bool:
    try:
        i = p.lstat()
    except OSError:
        return False
    return p.is_symlink() or bool(getattr(i, "st_file_attributes", 0) & getattr(stat, "FILE_ATTRIBUTE_REPARSE_POINT", 0x400))


def verifier(racine: Path | None = None) -> dict:
    """Présence et emplacement seulement. Un dossier dans un dépôt Git ou atteint par une jonction est refusé : il pourrait être publié ou détourné."""
    r, origine = (Path(racine), "FOURNI") if racine else localiser()
    ko = []
    if not r.is_absolute():
        ko.append("CHEMIN_NON_ABSOLU")
    if any(_redirige(x) for x in (r, r / "Obsidia", r / "Obsidia" / "KX108", magasin_pre(r))):
        ko.append("CHEMIN_REDIRIGE")
    if origine != "HISTORIQUE" and any((x / ".git").exists() for x in (r, *r.parents)):
        ko.append("DANS_UN_DEPOT_GIT")
    if origine != "HISTORIQUE" and os.path.normcase(Path.home() / "AppData") in (os.path.normcase(x) for x in (r, *r.parents)):
        ko.append("DANS_APPDATA")
    p = {n: (r / c).is_file() for n, c in ELEMENTS.items()}
    return {"racine": str(r), "origine": origine, "presents": p, "ecarts": ko, "rejouable": all(p.values()) and not ko, "cle_lue": False}


def environnement(racine: Path | None = None) -> dict:
    """Environnement du seul sous-processus de rejeu : le chargeur DPAPI inchangé y trouve l'emplacement choisi."""
    r = Path(racine) if racine else localiser()[0]
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("OBSIDIA_")}
    env.update(PYTHONUTF8="1", PYTHONDONTWRITEBYTECODE="1", LOCALAPPDATA=str(r))
    env[VARIABLE] = str(r)
    return env


def permissions(racine: Path) -> dict:
    """Qui peut ouvrir le dossier ? Rend un avis, sans exposer de nom de compte."""
    if os.name != "nt":
        m = stat.S_IMODE(Path(racine).stat().st_mode)
        return {"restreint": not m & 0o077, "heritage": False, "comptes_etrangers": int(bool(m & 0o077))}
    s = "$a=(New-Object IO.DirectoryInfo $env:P1_DOSSIER).GetAccessControl('Access');$m=[Security.Principal.WindowsIdentity]::GetCurrent().User.Value;$a.AreAccessRulesProtected;$a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])|%{if($_.IdentityReference.Value -eq $m){'MOI'}else{$_.IdentityReference.Value}}"
    p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", s], env={**os.environ, "P1_DOSSIER": str(racine)}, capture_output=True, text=True)
    l = p.stdout.split()
    if p.returncode or not l:
        return {"restreint": False, "heritage": None, "comptes_etrangers": None, "motif": "PERMISSIONS_ILLISIBLES"}
    autres = [x for x in l[1:] if x != "MOI" and x not in COMPTES_ADMIS]
    return {"restreint": l[0] == "True" and "MOI" in l[1:] and not autres, "heritage": l[0] != "True", "comptes_etrangers": len(autres)}


def preparer(racine: Path | None = None) -> dict:
    """Crée le dossier VIDE et le réserve au compte courant. N'y place rien : la restauration est un geste personnel."""
    r = Path(racine) if racine else Path(os.environ.get(VARIABLE) or dedie())
    v = verifier(r)
    if v["ecarts"]:
        raise ValueError("EMPLACEMENT_REFUSE:" + ",".join(v["ecarts"]))
    neuf = not r.exists()
    if not neuf and any(r.iterdir()):
        raise ValueError("DOSSIER_NON_VIDE")                                  # on ne change pas les droits d'un dossier déjà garni
    r.mkdir(parents=True, exist_ok=True)
    if os.name == "nt":
        s = "$p=$env:P1_DOSSIER;$i=New-Object IO.DirectoryInfo $p;$a=$i.GetAccessControl('Access');$a.SetAccessRuleProtection($true,$false);foreach($x in @($a.Access)){[void]$a.RemoveAccessRule($x)};foreach($c in @([Security.Principal.WindowsIdentity]::GetCurrent().User,(New-Object Security.Principal.SecurityIdentifier 'S-1-5-18'))){$a.AddAccessRule((New-Object Security.AccessControl.FileSystemAccessRule($c,'FullControl','ContainerInherit,ObjectInherit','None','Allow')))};$i.SetAccessControl($a)"
        p = subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", s], env={**os.environ, "P1_DOSSIER": str(r)}, capture_output=True, text=True)
        if p.returncode:
            raise OSError("PERMISSIONS_NON_POSEES")
    else:
        r.chmod(0o700)
    return {"racine": str(r), "cree": neuf, "permissions": permissions(r), "contenu": "VIDE", "cle_lue": False}
