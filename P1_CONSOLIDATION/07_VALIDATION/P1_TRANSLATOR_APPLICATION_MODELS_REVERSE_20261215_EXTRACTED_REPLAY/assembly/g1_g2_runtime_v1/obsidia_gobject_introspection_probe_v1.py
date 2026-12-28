"""Read GIRepository object/interface metadata in the existing Ubuntu WSL image.

No constructors or methods from the inspected namespace are called.
"""
from __future__ import annotations

import importlib
import json
import sys


ALLOWED_NAMESPACES = {"GLib", "GObject", "Gio", "GModule"}


def _callable_info(info):
    args = []
    for arg in info.get_arguments():
        type_info = arg.get_type()
        args.append({"name": arg.get_name(), "direction": int(arg.get_direction()),
                     "type_tag": int(type_info.get_tag()), "may_be_null": bool(arg.may_be_null())})
    return {"name": info.get_name(), "symbol": info.get_symbol(), "arguments": args,
            "return_type_tag": int(info.get_return_type().get_tag()),
            "can_throw_gerror": bool(info.can_throw_gerror()), "deprecated": bool(info.is_deprecated()),
            "member_invoked": False}


def describe_namespace(namespace: str, *, max_types: int = 256, max_members: int = 256):
    if namespace not in ALLOWED_NAMESPACES:
        raise ValueError("GI_NAMESPACE_NOT_ALLOWLISTED")
    if not 1 <= max_types <= 1024 or not 1 <= max_members <= 1024:
        raise ValueError("GI_LIMIT_INVALID")
    import gi
    gi.require_version(namespace, "2.0")
    module = importlib.import_module("gi.repository." + namespace)
    types = []
    functions = []
    for name in sorted(vars(module)):
        value = getattr(module, name)
        info = getattr(value, "__info__", None)
        if info is None:
            continue
        if hasattr(info, "get_methods"):
            if len(types) >= max_types:
                continue
            methods = [_callable_info(m) for m in info.get_methods()[:max_members]]
            properties = []
            if hasattr(info, "get_properties"):
                for prop in info.get_properties()[:max_members]:
                    flags = int(prop.get_flags()) if hasattr(prop, "get_flags") else None
                    properties.append({"name": prop.get_name(), "type_tag": int(prop.get_type().get_tag()),
                                       "flags": flags, "access_interpretation": "NOT_DECODED"})
            signals = []
            if hasattr(info, "get_signals"):
                signals = [{"name": s.get_name(), "return_type_tag": int(s.get_return_type().get_tag()),
                            "argument_count": len(s.get_arguments())} for s in info.get_signals()[:max_members]]
            types.append({"name": name, "namespace": namespace, "info_type": type(info).__name__,
                          "g_type_name": info.get_type_name() if hasattr(info, "get_type_name") else None,
                          "methods": methods, "properties": properties, "signals": signals})
        elif hasattr(info, "get_arguments") and hasattr(info, "get_return_type"):
            if len(functions) < max_members:
                functions.append(_callable_info(info))
    return {"schema": "P1_GOBJECT_INTROSPECTION_CANDIDATE_V1", "namespace": namespace,
            "library_version": getattr(module, "MAJOR_VERSION", None), "types": types,
            "top_level_functions": functions, "status": "GI_TYPELIB_METADATA_READ",
            "constructors_called": False, "members_invoked": False,
            "epistemic_status": "LOCAL_GI_METADATA_DECLARATION"}


if __name__ == "__main__":
    try:
        print(json.dumps(describe_namespace(sys.argv[1] if len(sys.argv) > 1 else "Gio"), sort_keys=True))
    except Exception as exc:
        print(json.dumps({"error": type(exc).__name__, "detail": str(exc)[:300]}))
        raise SystemExit(2)
