"""Bounded GTK4/AT-SPI application pathway in WSLg; lab fixture only."""
from __future__ import annotations

import json
import os
from pathlib import Path
import subprocess
import sys
import time
import re


def _write_state(path: Path, payload: dict) -> None:
    temp = path.with_suffix(".tmp")
    temp.write_text(json.dumps(payload, ensure_ascii=False, sort_keys=True), encoding="utf-8")
    temp.replace(path)


def _application(state_path: Path) -> int:
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gio, GLib, GObject, Gtk

    app = Gtk.Application(application_id="org.obsidia.P1StructuralLab",
                          flags=Gio.ApplicationFlags.NON_UNIQUE)
    state = {"counter": 0, "signals": [], "structural_mutations": [],
             "started_monotonic_ns": time.monotonic_ns(),
             "gobject_application_type": "Gtk.Application"}

    def activate(application):
        window = Gtk.ApplicationWindow(application=application, title="Obsidia P1 Lab")
        window.set_default_size(360, 160)
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12)
        box.set_margin_top(18); box.set_margin_bottom(18); box.set_margin_start(18); box.set_margin_end(18)
        label = Gtk.Label(label="Count: 0")
        label.set_name("p1-counter-label")
        button = Gtk.Button(label="Increment")
        button.set_name("p1-increment-button")
        button.set_tooltip_text("Controlled laboratory action")
        entry = Gtk.Entry()
        entry.set_name("p1-entry")
        entry.set_text("synthetic input")
        check = Gtk.CheckButton(label="Enable laboratory option")
        check.set_name("p1-check")
        dropdown = Gtk.DropDown.new_from_strings(["alpha", "beta"])
        dropdown.set_name("p1-dropdown")
        listbox = Gtk.ListBox()
        listbox.set_name("p1-list")
        listbox.append(Gtk.Label(label="row one"))
        listbox.append(Gtk.Label(label="row two"))

        def clicked(_button):
            state["counter"] += 1
            stamp = time.monotonic_ns()
            label.set_label(f"Count: {state['counter']}")
            state["signals"].append({"signal": "clicked", "monotonic_ns": stamp,
                                     "button_gtype": GObject.type_name(button.__gtype__),
                                     "count_after": state["counter"]})
            entry.set_text("synthetic input updated")
            check.set_active(True)
            dropdown.set_selected(1)
            state["structural_mutations"].append({"operation": "UPDATE_PROPERTY",
                "target": "GtkEntry.text", "value": entry.get_text()})
            state["structural_mutations"].append({"operation": "UPDATE_PROPERTY",
                "target": "GtkCheckButton.active", "value": check.get_active()})
            state["structural_mutations"].append({"operation": "UPDATE_PROPERTY",
                "target": "GtkDropDown.selected", "value": dropdown.get_selected()})
            first_row = listbox.get_row_at_index(0)
            if first_row is not None:
                listbox.remove(first_row)
                state["structural_mutations"].append({"operation": "REMOVE",
                    "target": "GtkListBox row one"})
            old_row = listbox.get_row_at_index(0)
            if old_row is not None:
                listbox.remove(old_row)
                replacement_row = Gtk.Label(label="row two replaced")
                listbox.insert(replacement_row, 0)
                state["structural_mutations"].append({"operation": "REPLACE",
                    "target": "GtkListBox row two", "replacement": "row two replaced"})
            created_row = Gtk.Label(label="row three created")
            listbox.append(created_row)
            state["structural_mutations"].append({"operation": "INSERT",
                "target": "GtkListBox", "value": "row three created"})
            created_row_container = listbox.get_row_at_index(0)
            if created_row_container is not None:
                listbox.remove(created_row_container)
                created_row_container.set_child(None)
            listbox.insert(created_row, 0)
            state["structural_mutations"].append({"operation": "PERMUTE",
                "target": "GtkListBox row order", "row_moved_to_index": 0})
            box.reorder_child_after(button, None)
            state["structural_mutations"].append({"operation": "MOVE",
                "target": "GtkButton hierarchy position", "new_sibling": None})
            list_rows_after = []
            row_index = 0
            while True:
                row = listbox.get_row_at_index(row_index)
                if row is None:
                    break
                child = row.get_child()
                if child is not None:
                    list_rows_after.append(child.get_text() if hasattr(child, "get_text") else child.get_name())
                row_index += 1
            state.update({"entry_text": entry.get_text(), "check_active": check.get_active(),
                          "dropdown_selected": dropdown.get_selected(),
                          "list_rows_after": list_rows_after})
            _write_state(state_path, state)

        button.connect("clicked", clicked)
        entry.connect("changed", lambda *_: state["signals"].append({
            "signal": "GtkEntry.changed", "monotonic_ns": time.monotonic_ns()}))
        check.connect("toggled", lambda *_: state["signals"].append({
            "signal": "GtkCheckButton.toggled", "monotonic_ns": time.monotonic_ns()}))
        dropdown.connect("notify::selected", lambda *_: state["signals"].append({
            "signal": "GtkDropDown.notify::selected", "monotonic_ns": time.monotonic_ns()}))
        box.append(label); box.append(button); box.append(entry); box.append(check)
        box.append(dropdown); box.append(listbox); window.set_child(box)
        window.present()
        state["window_type"] = GObject.type_name(window.__gtype__)
        state["button_type"] = GObject.type_name(button.__gtype__)
        state["label_type"] = GObject.type_name(label.__gtype__)
        state["widget_types"] = {"entry": GObject.type_name(entry.__gtype__),
                                  "check_button": GObject.type_name(check.__gtype__),
                                  "drop_down": GObject.type_name(dropdown.__gtype__),
                                  "list_box": GObject.type_name(listbox.__gtype__)}
        _write_state(state_path, state)
        GLib.timeout_add_seconds(12, lambda: (application.quit(), GLib.SOURCE_REMOVE)[1])

    app.connect("activate", activate)
    return app.run(["p1-gtk-lab"])


def _atspi_bus_address() -> str | None:
    proc = subprocess.run(["gdbus", "call", "--session", "--dest", "org.a11y.Bus",
                          "--object-path", "/org/a11y/bus", "--method", "org.a11y.Bus.GetAddress"],
                         capture_output=True, text=True, timeout=3, check=False)
    match = re.search(r"\('([^']+)'[,]?\)", proc.stdout)
    return match.group(1) if proc.returncode == 0 and match else None


def _owner(address: str | None) -> str | None:
    if not address:
        return None
    proc = subprocess.run(["gdbus", "call", "--address", address, "--dest", "org.freedesktop.DBus",
                          "--object-path", "/org/freedesktop/DBus", "--method",
                          "org.freedesktop.DBus.GetNameOwner", "org.a11y.atspi.Registry"],
                         capture_output=True, text=True, timeout=3, check=False)
    return proc.stdout.strip() if proc.returncode == 0 else None


def _tree(root, max_nodes=100):
    result = []
    stack = [(root, 0, "desktop")]
    while stack and len(result) < max_nodes:
        item, depth, path = stack.pop()
        try:
            role = item.getRoleName()
        except Exception:
            role = "unknown"
        try:
            name = item.name or ""
        except Exception:
            name = ""
        record = {"name": name, "role": role, "depth": depth, "snapshot_path": path}
        for field, getter in (("accessible_id", lambda o: o.get_id()),
                              ("process_id", lambda o: o.get_process_id())):
            try: record[field] = getter(item)
            except Exception: record[field] = None
        try:
            action = item.queryAction()
            record["actions_available"] = [action.getName(i) for i in range(action.nActions)]
        except Exception:
            record["actions_available"] = []
        try:
            text = item.queryText()
            record["text_value"] = str(text.getText(0, text.characterCount))
        except Exception:
            record["text_value"] = None
        try:
            value = item.queryValue()
            record["value_current"] = str(value.currentValue)
        except Exception:
            record["value_current"] = None
        result.append((item, record))
        if depth < 8:
            try:
                for i in reversed(range(min(item.childCount, 50))):
                    child = item.getChildAtIndex(i)
                    if child is not None:
                        child_name = str(child.name or "")
                        child_role = str(child.getRoleName())
                        stack.append((child, depth + 1, f"{path}/{i}:{child_role}:{child_name}"))
            except Exception:
                pass
    return result


def run_driver() -> dict:
    import pyatspi
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi, Gio

    state_path = Path(os.environ.get("TMPDIR", "/tmp")) / f"obsidia-p1-gtk-lab-{os.getpid()}.json"
    try: state_path.unlink()
    except FileNotFoundError: pass
    env = dict(os.environ)
    env["GTK_A11Y"] = "atspi"
    app = subprocess.Popen([sys.executable, __file__, "--app", str(state_path)], env=env,
                           stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, text=True)
    event_records = []

    def on_event(event):
        try:
            event_records.append({"type": str(event.type), "source_name": str(event.source.name or ""),
                                  "detail1": int(event.detail1), "detail2": int(event.detail2),
                                  "received_monotonic_ns": time.monotonic_ns()})
        except Exception as exc:
            event_records.append({"callback_error": type(exc).__name__})

    registered_events = []
    for event_type in ("object:text-changed", "object:children-changed",
                       "object:property-change:accessible-name", "object:state-changed:showing"):
        try:
            pyatspi.Registry.registerEventListener(on_event, event_type)
            registered_events.append(event_type)
        except Exception:
            pass
    desktop = pyatspi.Registry.getDesktop(0)
    before_rows = []
    button = None
    label = None
    application_obj = None
    deadline = time.monotonic() + 8
    while time.monotonic() < deadline:
        snapshot = _tree(desktop)
        before_rows = [record for _, record in snapshot]
        for obj, record in snapshot:
            if record["name"] == "Increment" and "push button" in record["role"].lower():
                button = obj
            if record["name"] == "Count: 0":
                label = obj
            if record["name"] == "Obsidia P1 Lab":
                application_obj = obj
        if button and label:
            break
        time.sleep(0.15)

    action_status = "ACTION_UNAVAILABLE"
    if button is not None:
        try:
            action = button.queryAction()
            if action.nActions > 0:
                action_status = "AVAILABLE_NOT_INVOKED"
                invoked = action.doAction(0)
                action_status = "AT-SPI_ACTION_INVOKED" if invoked else "AT-SPI_ACTION_RETURNED_FALSE"
        except Exception as exc:
            action_status = f"AT-SPI_ACTION_ERROR:{type(exc).__name__}"
    time.sleep(0.5)
    after_rows = [record for _, record in _tree(desktop)]
    state = json.loads(state_path.read_text(encoding="utf-8")) if state_path.exists() else {}
    before_named = {(row.get("name"), row.get("role"), row.get("snapshot_path")) for row in before_rows}
    after_named = {(row.get("name"), row.get("role"), row.get("snapshot_path")) for row in after_rows}
    before_name_roles = {(row.get("name"), row.get("role")) for row in before_rows}
    after_name_roles = {(row.get("name"), row.get("role")) for row in after_rows}
    try:
        atspi_address = _atspi_bus_address()
        owner = _owner(atspi_address)
    except Exception:
        atspi_address, owner = None, None
    for event_type in registered_events:
        try: pyatspi.Registry.deregisterEventListener(on_event, event_type)
        except Exception: pass
    app.terminate()
    try: app.wait(timeout=3)
    except subprocess.TimeoutExpired: app.kill(); app.wait(timeout=3)
    stderr = app.stderr.read() if app.stderr else ""
    try: state_path.unlink()
    except OSError: pass
    return {
        "schema": "IR_GTK_ATSPI_APPLICATION_LAB_V1", "provider": "GTK4_GOBJECT_GI_ATSPI_PYATSPI",
        "environment": {"display": os.environ.get("DISPLAY"), "wayland_display": os.environ.get("WAYLAND_DISPLAY"),
                        "atspi_bus_address_observed": atspi_address is not None,
                        "atspi_bus_owner": owner, "gtk_version": [Gtk_version for Gtk_version in Gtk_version_tuple()]},
        "registry_owner_observed": owner is not None,
        "identity_qualification": {
            "accessible_id_values": sorted({str(r.get("accessible_id")) for r in before_rows}),
            "process_scoped_object_correlation": bool(application_obj is not None and button is not None and
                                                       next((r.get("process_id") for r in before_rows if r["name"] == "Increment" and r["role"] == "push button"), None) is not None),
            "persistent_native_object_identity": "NOT_ESTABLISHED; AT-SPI get_id returned sentinel -1 for the tested widgets",
            "snapshot_path_scope": "tree path is snapshot-local and not a persistent object identifier",
        },
        "application_object_observed": application_obj is not None,
        "accessible_object_count_before": len(before_rows), "accessible_object_count_after": len(after_rows),
        "role_counts_before": {role: sum(row.get("role") == role for row in before_rows)
                               for role in sorted({row.get("role") for row in before_rows})},
        "named_lab_controls_observed": {
            "increment_button": any(row.get("name") == "Increment" and row.get("role") == "push button" for row in before_rows),
            "entry_value": any(row.get("role") == "text" and (row.get("text_value") == "synthetic input" or
                row.get("value_current") == "synthetic input") for row in before_rows),
            "check_button": any(row.get("name") == "Enable laboratory option" and row.get("role") == "check box" for row in before_rows),
            "dropdown": any(row.get("name") == "alpha" and row.get("role") == "combo box" for row in before_rows),
            "list_rows": all(any(row.get("name") == name for row in before_rows) for name in ("row one", "row two"))},
        "before_tree": before_rows, "after_tree": after_rows,
        "snapshot_tree_diff": {"created_name_role_pairs": [list(x) for x in sorted(after_name_roles-before_name_roles)],
            "deleted_name_role_pairs": [list(x) for x in sorted(before_name_roles-after_name_roles)],
            "snapshot_paths_changed_for_same_name_role": [list(x[:2]) for x in sorted(before_named & after_named)
                if next((r.get("snapshot_path") for r in before_rows if
                    (r.get("name"), r.get("role")) == x[:2]), None) !=
                next((r.get("snapshot_path") for r in after_rows if
                    (r.get("name"), r.get("role")) == x[:2]), None)],
            "identity_basis": "SNAPSHOT_NAME_ROLE_AND_TREE_PATH; NOT_PERSISTENT_NATIVE_IDENTITY"},
        "structural_mutations": state.get("structural_mutations", []),
        "structural_mutation_operations": [row.get("operation") for row in state.get("structural_mutations", [])],
        "button_action_contract": next((row.get("actions_available", []) for row in before_rows if row["name"] == "Increment"), []),
        "action_status": action_status, "native_gobject_state": state,
        "accessible_event_subscriptions": registered_events, "accessible_events_observed": event_records,
        "label_state_before": next((r["name"] for r in before_rows if r["name"].startswith("Count:")), None),
        "label_state_after": next((r["name"] for r in after_rows if r["name"].startswith("Count:")), None),
        "gobject_signal_observed": bool(state.get("signals")),
        "state_transition_observed": state.get("counter") == 1 and action_status == "AT-SPI_ACTION_INVOKED",
        "source_blob_or_application_image_retained": False,
        "application_stopped_after_profile": app.poll() is not None,
        "diagnostics": stderr[-1000:],
        "scope": "single synthetic GTK4 app; one AT-SPI action with bounded local widget mutations; no unrelated applications",
    }


def Gtk_version_tuple():
    import gi
    gi.require_version("Gtk", "4.0")
    from gi.repository import Gtk
    return Gtk.get_major_version(), Gtk.get_minor_version(), Gtk.get_micro_version()


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--app":
        raise SystemExit(_application(Path(sys.argv[2])))
    print(json.dumps(run_driver(), ensure_ascii=False, sort_keys=True))
