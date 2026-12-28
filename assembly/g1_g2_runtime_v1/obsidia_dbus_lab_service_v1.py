"""Synthetic D-Bus service for bounded application-model laboratory tests."""
from __future__ import annotations

import sys
import os

import gi
gi.require_version("Gio", "2.0")
from gi.repository import Gio, GLib

BUS_NAME = "org.example.ObsidiaP1Lab"
OBJECT_PATH = "/org/example/ObsidiaP1Lab"
INTERFACE = "org.example.ObsidiaP1Lab.Counter"
XML = f'''<node name="{OBJECT_PATH}">
 <interface name="{INTERFACE}">
  <method name="Increment"><arg name="amount" type="u" direction="in"/><arg name="count" type="u" direction="out"/></method>
  <signal name="CountChanged"><arg name="count" type="u"/></signal>
  <property name="Count" type="u" access="read"/>
 </interface>
</node>'''


def main() -> int:
    if sys.argv[1:] != ["--serve"]:
        return 2
    connection = Gio.bus_get_sync(Gio.BusType.SESSION, None)
    request = connection.call_sync("org.freedesktop.DBus", "/org/freedesktop/DBus", "org.freedesktop.DBus",
                                   "RequestName", GLib.Variant("(su)", (BUS_NAME, 4)),
                                   GLib.VariantType.new("(u)"), Gio.DBusCallFlags.NONE, 3000, None)
    if request.unpack()[0] not in (1, 4):
        print("DBUS_LAB_NAME_UNAVAILABLE", flush=True)
        return 3
    node = Gio.DBusNodeInfo.new_for_xml(XML)
    interface_info = node.lookup_interface(INTERFACE)
    state = {"count": 0}

    def method_call(_connection, _sender, _path, _interface, method, parameters, invocation):
        if method != "Increment":
            invocation.return_dbus_error("org.example.ObsidiaP1Lab.Refused", "method not exposed by lab profile")
            return
        amount = parameters.unpack()[0]
        if type(amount) is not int or amount > 10:
            invocation.return_dbus_error("org.example.ObsidiaP1Lab.Invalid", "amount outside bounded lab profile")
            return
        state["count"] += amount
        _connection.emit_signal(None, OBJECT_PATH, INTERFACE, "CountChanged",
                                 GLib.Variant("(u)", (state["count"],)))
        invocation.return_value(GLib.Variant("(u)", (state["count"],)))

    def get_property(_connection, _sender, _path, _interface, name):
        if name != "Count":
            raise KeyError(name)
        return GLib.Variant("u", state["count"])

    connection.register_object(OBJECT_PATH, interface_info, method_call, get_property, None)
    print(f"DBUS_LAB_READY pid={os.getpid()}", flush=True)
    GLib.MainLoop().run()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
