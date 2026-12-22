"""Validate D-Bus introspection XML with GLib's native Gio parser."""
from __future__ import annotations

import json
import sys

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio


def main() -> int:
    xml = sys.stdin.read(1_000_001)
    if len(xml.encode("utf-8")) > 1_000_000:
        print(json.dumps({"status": "REFUSED", "reason": "DBUS_XML_SIZE_LIMIT"}))
        return 2
    try:
        node = Gio.DBusNodeInfo.new_for_xml(xml)
    except Exception as exc:
        print(json.dumps({"status": "NATIVE_REJECTED", "error_type": type(exc).__name__,
                          "diagnostic": str(exc)[:500], "validator": "GLIB_GIO_DBUS_NODE_INFO"}))
        return 3
    interfaces = []
    for interface in node.interfaces or []:
        interfaces.append({"name": interface.name,
                           "methods": [item.name for item in (interface.methods or [])],
                           "signals": [item.name for item in (interface.signals or [])],
                           "properties": [item.name for item in (interface.properties or [])]})
    print(json.dumps({"status": "NATIVE_PARSE_ACCEPTED", "validator": "GLIB_GIO_DBUS_NODE_INFO",
                      "root_node_name": node.path, "interfaces": interfaces,
                      "native_parser_diagnostic": None,
                      "scope": "NATIVE_XML_AND_INTROSPECTION_PARSE_ONLY",
                      "method_name_uniqueness_check": "NOT_ENFORCED_BY_THIS_GIO_PARSER",
                      "signal_argument_direction_check": "ENFORCED_BY_GIO_PARSE"}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
