from __future__ import annotations

import json
from pathlib import Path
import sys

from dbus_binary_representation_profile_wsl import refine_automatically_valid_tuple_mutations


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_dbus_mutation_refinement_wsl.py OUTPUT_JSON")
    result = refine_automatically_valid_tuple_mutations()
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "mutations_total", "mutated_signatures_distinct", "valid_tuple_component_removals",
        "structural_projection_profiles", "native_byteorder_trials", "residual_reverse_passed")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
