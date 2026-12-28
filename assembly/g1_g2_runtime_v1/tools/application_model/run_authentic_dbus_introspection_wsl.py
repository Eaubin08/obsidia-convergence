from __future__ import annotations

import json
from pathlib import Path
import sys

from active_dbus_grammar_acquisition_wsl import acquire_fixed_session_bus_introspection


def main() -> int:
    if len(sys.argv) != 3:
        raise SystemExit("usage: run_authentic_dbus_introspection_wsl.py OUTPUT_JSON OUTPUT_XML")
    result = acquire_fixed_session_bus_introspection()
    json_path, xml_path = map(Path, sys.argv[1:])
    json_path.parent.mkdir(parents=True, exist_ok=True)
    xml_path.parent.mkdir(parents=True, exist_ok=True)
    xml_path.write_text(result["raw_xml"], encoding="utf-8")
    report = {key: value for key, value in result.items() if key != "raw_xml"}
    report["raw_xml_artifact"] = xml_path.name
    json_path.write_text(json.dumps(report, ensure_ascii=False, sort_keys=True, indent=2) + "\n", encoding="utf-8")
    print(json.dumps({key: report[key] for key in ("native_parse", "interface_count", "method_count",
        "signal_count", "property_count", "calls_outside_fixed_readonly_introspection")}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
