"""UI-R06 : le service P1 prend les modules natifs du socle désigné par l'hôte, et ceux du dépôt sinon."""
from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest

CONSOLE = Path(__file__).resolve().parents[1]


def racine(valeur: str | None) -> Path:
    env = {k: v for k, v in os.environ.items() if k != "OBSIDIA_P1_ASSEMBLY"}
    if valeur is not None:
        env["OBSIDIA_P1_ASSEMBLY"] = valeur
    code = "from p1_governance_console.config.console_config import ASSEMBLY_ROOT; print(ASSEMBLY_ROOT)"
    out = subprocess.run([sys.executable, "-B", "-c", code], cwd=CONSOLE.parent, env=env, capture_output=True, text=True, check=True)
    return Path(out.stdout.strip())


def test_designated_socle_is_used(tmp_path):
    assert racine(str(tmp_path)) == tmp_path


@pytest.mark.parametrize("valeur", [None, "", "relatif/chemin", "C:/dossier/qui/n/existe/pas"])
def test_otherwise_the_repository_modules_stay(valeur):
    assert racine(valeur) == CONSOLE.parents[1]
