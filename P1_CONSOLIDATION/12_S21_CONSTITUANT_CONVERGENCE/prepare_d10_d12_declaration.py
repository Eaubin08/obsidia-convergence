from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "assembly" / "g1_g2_runtime_v1"))
from scripts.obsidia_founder_genesis_candidate_v1 import prepare_constituent_declaration


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--declared-identity-id", required=True)
    parser.add_argument("--public-key-id", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    act_path = here / "ACTE_D10_D12_CANDIDAT.json"
    act = json.loads(act_path.read_text(encoding="utf-8"))
    act_digest = hashlib.sha256(act_path.read_bytes()).hexdigest()
    if act.get("signature_state") != "NOT_SIGNED":
        raise SystemExit("ACT_SCOPE_NOT_UNSIGNED")
    constitution = Path(act["constitution_ref"]).as_posix()
    declaration = prepare_constituent_declaration(
        declared_identity_id=args.declared_identity_id,
        constitution_ref=f"{constitution}:SHA256:{act['constitution_sha256']}",
        g4p_public_key_id=args.public_key_id,
        constituent_scope=f"P1_D10_D12_ACT_SHA256:{act_digest}",
        contract_version="FOUNDER_CONSTITUENT_DECLARATION_V1",
        source_ref=f"P1_S21:{act_path.as_posix()}#sha256={act_digest}",
    )
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    if output.exists():
        raise SystemExit("OUTPUT_ALREADY_EXISTS")
    output.write_text(json.dumps(declaration, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
