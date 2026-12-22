from __future__ import annotations

import json
from pathlib import Path
import sys

from active_dbus_grammar_acquisition_wsl import native_type_descriptor_qualification


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_native_type_descriptor_qualification_wsl.py OUTPUT_JSON")
    report = native_type_descriptor_qualification()
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({"cases": len(report["records"]), "fake_case": next(x for x in report["records"] if x["descriptor"] == "FAKE")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
