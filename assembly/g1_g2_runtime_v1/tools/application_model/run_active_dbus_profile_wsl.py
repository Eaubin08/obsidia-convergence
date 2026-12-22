from __future__ import annotations

import json
from pathlib import Path
import sys

from active_dbus_grammar_acquisition_wsl import run_profile


def main() -> int:
    if len(sys.argv) != 2:
        raise SystemExit("usage: run_active_dbus_profile_wsl.py OUTPUT_JSON")
    result = run_profile()
    output = Path(sys.argv[1])
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, sort_keys=True, indent=2) + "\n",
                      encoding="utf-8")
    print(json.dumps({
        "generated_type_terms": result["generated_type_terms"],
        "local_blob_roundtrips": result["local_message_blob_parse_roundtrips"],
        "automatic_counterexamples": result["automatic_counterexample_counts"],
        "message_sent_to_bus": result["message_sent_to_bus"],
    }, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
