"""Reconnaissance de la version présente d'Obsidure (P1-METADATA-05). Le manifeste seul change ; Obsidure n'est pas modifié. Le HOLD Ecom doit SURVIVRE."""
import hashlib
from pathlib import Path

import obsidia_portability_contract_v1 as P

RT = Path(P.__file__).parent
OBS, ECOM = "periphery.agents.agent_obsidure", "periphery.ecom_attestation"


def inspecter(m):
    return P.inspect_portability(m, runtime_root=RT, resolver=lambda module: str(RT / (module.replace(".", "/") + ".py")) if "." in module else str(RT / "scripts" / (module + ".py")))


def etats(r):
    return {e["module"]: e["status"] for e in r["entries"]}


def test_obsidure_reconnue_et_ecom_toujours_en_attente():
    r = inspecter(P.load_manifest())
    assert etats(r)[OBS] == P.AVAILABLE_PINNED and etats(r)[ECOM] == P.UNPINNED_PRESENT
    assert r["status"] == "HOLD" and r["blocking_modules"] == [ECOM] and r["execution_authorized"] is False


def test_l_ancienne_version_devient_remplacee_et_non_acceptee():
    m = P.load_manifest()
    e = next(x for x in m["entries"] if x["module"] == OBS)
    assert e["superseded_sha256"] == ["fbf8f84de0f21e74f2b5faa55a6e6cef38b2a3fc812e26a6636935da06030d25"]
    e["superseded_sha256"].append(hashlib.sha256((RT / e["relative_path"]).read_bytes()).hexdigest())
    assert etats(inspecter(m))[OBS] == P.WRONG_VERSION_SUPERSEDED


def test_un_octet_de_plus_redonne_le_hold():
    f = RT / "periphery/agents/agent_obsidure.py"                           # copie de laboratoire seulement
    assert "p1lab_" in str(f)
    avant = f.read_bytes()
    try:
        f.write_bytes(avant + b"\n")
        assert etats(inspecter(P.load_manifest()))[OBS] == P.HASH_DIVERGENT
    finally:
        f.write_bytes(avant)
    assert etats(inspecter(P.load_manifest()))[OBS] == P.AVAILABLE_PINNED
