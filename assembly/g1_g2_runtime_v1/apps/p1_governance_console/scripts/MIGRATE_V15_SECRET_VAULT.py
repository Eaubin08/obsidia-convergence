"""Explicit, local migration from the V15 plaintext vault to Windows DPAPI."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

APPS_DIR = Path(__file__).resolve().parents[2]
if str(APPS_DIR) not in sys.path:
    sys.path.insert(0, str(APPS_DIR))

from p1_governance_console.adapters.secret_store_v16 import migrate_legacy_plaintext_vault
from p1_governance_console.registry.store import ConsoleRegistry


def main() -> int:
    parser = argparse.ArgumentParser(description="Migrate the local V15 secret vault to Windows DPAPI without printing credentials.")
    parser.add_argument("--confirm-migrate-legacy-vault", action="store_true", help="Required to replace the plaintext vault with encrypted entries.")
    parser.add_argument("--vault-path", type=Path, help="Optional path; defaults beside the P1 SQLite registry.")
    args = parser.parse_args()
    if not args.confirm_migrate_legacy_vault:
        parser.error("pass --confirm-migrate-legacy-vault to perform the local in-place migration")

    registry = ConsoleRegistry()
    vault_path = args.vault_path or (registry.db_path.parent / "secrets_vault.json")
    records = registry.list_api_connections() + registry.list_mcp_connections()
    try:
        result = migrate_legacy_plaintext_vault(records, vault_path)
    except RuntimeError as exc:
        print(f"Migration stopped safely: {exc}", file=sys.stderr)
        return 2
    print(f"{result['status']}; encrypted entries: {result['migrated_entries']}; credential values were not displayed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
