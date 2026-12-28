from __future__ import annotations

import json
from pathlib import Path
import sys

from active_dbus_grammar_acquisition_wsl import balanced_derivation_profile


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_balanced_dbus_derivation_profile_wsl.py OUTPUT_JSON")
    result = balanced_derivation_profile()
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "generated_derivation_terms", "unique_signatures", "depth_counts", "production_counts",
        "native_type_acceptances", "native_value_constructions", "local_blob_parse_roundtrips",
        "contains_variant_terms")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
