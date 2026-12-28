from __future__ import annotations

import json
from pathlib import Path
import sys

from dbus_binary_representation_profile_wsl import (
    dbus_full_message_reverse_profiles,
    structural_transform_composition_profiles,
)


def write(path: str, report: dict) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: run_dbus_message_profiles_wsl.py FULL_MESSAGE_JSON STRUCTURAL_TRANSFORMS_JSON")
    full = dbus_full_message_reverse_profiles()
    transforms = structural_transform_composition_profiles()
    write(sys.argv[1], full)
    write(sys.argv[2], transforms)
    print(json.dumps({"full_message_reverse": [full["passed"], full["profiles"]],
        "structural_transforms": [transforms["operation_profiles_passed"], transforms["operations_tested"]],
        "negative_controls": [transforms["negative_controls_passed"], len(transforms["negative_controls"])]}, sort_keys=True))
    return int(full["refused_or_mismatched"] != 0 or transforms["operation_profiles_refused_or_failed"] != 0 or
               transforms["negative_controls_passed"] != len(transforms["negative_controls"]))


if __name__ == "__main__":
    raise SystemExit(main())
