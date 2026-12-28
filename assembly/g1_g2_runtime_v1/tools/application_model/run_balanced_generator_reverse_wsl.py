from __future__ import annotations

import json
from pathlib import Path
import sys

from dbus_binary_representation_profile_wsl import balanced_generator_intrinsic_reverse_profiles


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_balanced_generator_reverse_wsl.py OUTPUT_JSON")
    result = balanced_generator_intrinsic_reverse_profiles(values_per_derivation=2)
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: result[key] for key in ("generated_derivation_trees", "unique_signatures",
        "value_profile_count", "native_byteorder_trials", "passed", "refused_or_mismatched")}, sort_keys=True))
    return int(result["refused_or_mismatched"] != 0)


if __name__ == "__main__":
    raise SystemExit(main())
