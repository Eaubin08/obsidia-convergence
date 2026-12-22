"""Read-only bounded snapshot using the installed native PyAT-SPI binding."""
from __future__ import annotations

import json
import os
import subprocess
import sys
import time


def quiet(callable_, fallback=None):
    try:
        return callable_()
    except Exception:
        return fallback


def registry_owner():
    try:
        p = subprocess.run([
            "gdbus", "call", "--session", "--dest", "org.freedesktop.DBus",
            "--object-path", "/org/freedesktop/DBus", "--method",
            "org.freedesktop.DBus.GetNameOwner", "org.a11y.atspi.Registry"],
            capture_output=True, text=True, timeout=2, check=False)
        return p.stdout.strip() if p.returncode == 0 else None
    except Exception:
        return None


def main():
    max_depth, max_nodes = int(sys.argv[1]), int(sys.argv[2])
    import pyatspi
    import gi
    gi.require_version("Atspi", "2.0")
    from gi.repository import Atspi

    started = time.monotonic_ns()
    desktop = pyatspi.Registry.getDesktop(0)
    remaining = [max_nodes]

    def walk(obj, depth, path):
        if remaining[0] <= 0:
            return None
        remaining[0] -= 1
        name = quiet(lambda: obj.name, "")
        role = quiet(lambda: obj.getRoleName(), "unknown")
        state_set = quiet(lambda: obj.getState(), None)
        state_names = []
        if state_set is not None:
            for state in range(0, 64):
                try:
                    state_enum = pyatspi.state_type(state)
                    if state_set.contains(state_enum):
                        state_names.append(str(state_enum))
                except Exception:
                    continue
        attributes = quiet(lambda: dict(obj.getAttributes()), {}) or {}
        interfaces = {}
        for label, method_name in (("action", "queryAction"), ("text", "queryText"),
                                    ("value", "queryValue"), ("selection", "querySelection"),
                                    ("component", "queryComponent"), ("table", "queryTable")):
            interfaces[label] = quiet(lambda m=method_name: getattr(obj, m)() is not None, False)
        actions = []
        if interfaces["action"]:
            action = quiet(lambda: obj.queryAction(), None)
            count = quiet(lambda: action.nActions, 0) if action else 0
            for i in range(min(count or 0, 64)):
                actions.append({"index": i, "name": quiet(lambda i=i: action.getName(i), ""),
                                "description": quiet(lambda i=i: action.getDescription(i), ""),
                                "key_binding": quiet(lambda i=i: action.getKeyBinding(i), "")})
        relations = []
        for relation in quiet(lambda: obj.getRelationSet(), []) or []:
            rel_type = quiet(lambda r=relation: r.getRelationType(), None)
            count = quiet(lambda r=relation: r.getNTargets(), 0) or 0
            for index in range(min(count, 64)):
                target = quiet(lambda r=relation, i=index: r.getTarget(i), None)
                if target is not None:
                    relations.append({"relation_type": str(rel_type),
                                      "target_role": quiet(lambda t=target: t.getRoleName(), "unknown"),
                                      "target_name": quiet(lambda t=target: t.name, "")})
        node = {"path": path, "name": name, "role": role, "description": quiet(lambda: obj.description, ""),
                "accessible_id": quiet(lambda: obj.get_id(), None),
                "process_id": quiet(lambda: obj.get_process_id(), None),
                "states": sorted(set(state_names)), "attributes": attributes,
                "interfaces": interfaces, "actions_available_not_invoked": actions,
                "relations": relations, "children": []}
        if depth < max_depth:
            count = quiet(lambda: obj.childCount, 0) or 0
            for index in range(min(count, max_nodes)):
                child = quiet(lambda i=index: obj.getChildAtIndex(i), None)
                if child is None:
                    continue
                item = walk(child, depth + 1, f"{path}/{index}")
                if item is not None:
                    node["children"].append(item)
        if interfaces["text"]:
            text = quiet(lambda: obj.queryText(), None)
            if text is not None:
                node["text"] = {"character_count": quiet(lambda: text.characterCount, None),
                                "text": quiet(lambda: text.getText(0, -1), None)}
        if interfaces["value"]:
            value = quiet(lambda: obj.queryValue(), None)
            if value is not None:
                node["value"] = {"current": quiet(lambda: value.currentValue, None),
                                 "minimum": quiet(lambda: value.minimumValue, None),
                                 "maximum": quiet(lambda: value.maximumValue, None)}
        return node

    children = []
    child_count = quiet(lambda: desktop.childCount, 0) or 0
    for index in range(min(child_count, max_nodes)):
        child = quiet(lambda i=index: desktop.getChildAtIndex(i), None)
        if child is not None:
            item = walk(child, 1, f"desktop/{index}")
            if item is not None:
                children.append(item)
    ended = time.monotonic_ns()
    model = {
        "schema": "P1_ATSPI_ACCESSIBILITY_TREE_CANDIDATE_V1",
        "provider": "NATIVE_PYATSPI_AND_GI_ATSPI",
        "environment": {"display": os.environ.get("DISPLAY"),
                        "wayland_display": os.environ.get("WAYLAND_DISPLAY"),
                        "xdg_runtime_dir": os.environ.get("XDG_RUNTIME_DIR"),
                        "atspi_gi_available": True, "pyatspi_available": True},
        "registry_owner_observed": registry_owner(),
        "registry_status": "ACTIVE_OWNER_OBSERVED" if registry_owner() else "NO_ACTIVE_REGISTRY_OWNER",
        "desktop": {"name": quiet(lambda: desktop.name, "main"),
                    "role": quiet(lambda: desktop.getRoleName(), "desktop frame"),
                    "children": children, "child_count_reported": child_count},
        "capture_window": {"started_monotonic_ns": started, "ended_monotonic_ns": ended,
                           "clock": "LINUX_MONOTONIC_NS"},
        "nodes_captured": max_nodes - remaining[0],
        "truncated": remaining[0] <= 0,
        "epistemic_status": "NATIVE_ATSPI_TREE_OBSERVED",
        "actions_invoked": False,
        "events_subscribed": False,
        "event_status": "NOT_CAPTURED",
        "authority": {"decision_authority": "KX108_ONLY", "allowed_to_act": False,
                      "execution_authorized": False, "readonly": True},
    }
    print(json.dumps(model, ensure_ascii=False, sort_keys=True, separators=(",", ":")))


if __name__ == "__main__":
    main()
