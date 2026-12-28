from __future__ import annotations

import json
from pathlib import Path
import sys

from active_dbus_grammar_acquisition_wsl import native_atomic_value_domains


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_native_atomic_domains_wsl.py OUTPUT_JSON")
    result = native_atomic_value_domains()
    path = Path(sys.argv[1])
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                    encoding="utf-8")
    print(json.dumps({"type_codes": result["type_codes"], "candidate_values": result["candidate_values"],
                      "accepted": sum(row["status"] == "NATIVE_VALUE_ACCEPTED" for row in result["records"]),
                      "refused": sum(row["status"] == "NATIVE_VALUE_REFUSED" for row in result["records"]),
                      "transport_performed": result["transport_performed"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
