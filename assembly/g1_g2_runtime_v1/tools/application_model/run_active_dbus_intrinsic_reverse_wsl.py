from __future__ import annotations

import json
from pathlib import Path
import sys

from dbus_binary_representation_profile_wsl import active_grammar_intrinsic_reverse_profiles


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_active_dbus_intrinsic_reverse_wsl.py OUTPUT_JSON")
    result = active_grammar_intrinsic_reverse_profiles()
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    print(json.dumps({key: result[key] for key in (
        "unique_generated_signatures", "profile_trials", "intrinsic_reconstruction_passed",
        "intrinsic_reconstruction_refused", "full_message_byte_equal_profiles", "profiles_with_handles")},
        sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
