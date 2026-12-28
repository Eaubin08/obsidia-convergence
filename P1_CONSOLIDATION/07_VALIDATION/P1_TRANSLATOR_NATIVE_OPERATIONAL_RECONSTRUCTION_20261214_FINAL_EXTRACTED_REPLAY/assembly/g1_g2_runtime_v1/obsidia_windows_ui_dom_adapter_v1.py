"""Read structural properties from browser DOM/AX and Windows UI Automation.

All outputs are observations or provider claims from an explicitly controlled
local lab. The adapter does not infer a business meaning or authorize action.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse

from obsidia_ir_l2_v1 import encode_value_to_ir
from obsidia_ir_trace_v1 import encode_trace_events, verify_trace_ir


_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_DOM_SCRIPT = r"""() => {
  const maxNodes = 1000;
  let count = 0;
  function walk(el) {
    if (!el || count >= maxNodes) return null;
    count += 1;
    const attrs = {};
    for (const key of ["id", "role", "aria-label", "aria-labelledby", "name",
                       "type", "value", "disabled", "checked", "href"]) {
      if (el.hasAttribute && el.hasAttribute(key)) attrs[key] = el.getAttribute(key);
    }
    const node = {
      node_type: el.nodeType === Node.DOCUMENT_NODE ? "DOCUMENT" : "ELEMENT",
      tag: el.tagName ? el.tagName.toLowerCase() : "#document",
      attributes: attrs,
      text: (el.children && el.children.length) ? "" :
            ((el.textContent || "").trim().slice(0, 256)),
      children: []
    };
    if (el.children) {
      for (const child of el.children) {
        const result = walk(child);
        if (result) node.children.push(result);
        if (count >= maxNodes) break;
      }
    }
    return node;
  }
  return {url: location.href, title: document.title,
          ready_state: document.readyState,
          root: walk(document.documentElement), truncated: count >= maxNodes};
}"""
_INSTALL_EVENT_OBSERVER = r"""() => {
  if (window.__p1DomEvents) return;
  window.__p1DomEvents = [];
  let sequence = 0;
  const record = (eventType, target, detail = {}) => {
    window.__p1DomEvents.push({
      event_type: eventType,
      browser_sequence: sequence++,
      browser_monotonic_ms: performance.now(),
      target: {
        tag: target && target.tagName ? target.tagName.toLowerCase() : null,
        id: target && target.id ? target.id : null,
        role: target && target.getAttribute ? target.getAttribute("role") : null,
        aria_label: target && target.getAttribute ? target.getAttribute("aria-label") : null
      },
      detail
    });
  };
  for (const eventType of ["click", "input", "change", "submit"]) {
    document.addEventListener(eventType, event => record(eventType, event.target, {
      default_prevented: event.defaultPrevented,
      button: typeof event.button === "number" ? event.button : null
    }), true);
  }
  const observer = new MutationObserver(records => {
    for (const item of records) record("DOM_MUTATION", item.target, {
      mutation_type: item.type,
      attribute_name: item.attributeName,
      added_nodes: item.addedNodes ? item.addedNodes.length : 0,
      removed_nodes: item.removedNodes ? item.removedNodes.length : 0
    });
  });
  observer.observe(document.documentElement, {
    subtree: true, childList: true, attributes: true, characterData: true
  });
}"""


def _check_local_page(page: Any) -> None:
    url = urlparse(str(page.url))
    if url.scheme == "about" and url.path == "blank":
        return
    if url.scheme not in {"http", "https"} or (url.hostname or "").lower() not in _LOCAL_HOSTS:
        raise ValueError("UI_DOM_TARGET_NOT_LOCAL_LAB")


def capture_browser_dom(page: Any, *, source_ref: str) -> dict[str, Any]:
    """Use the browser DOM API to capture a bounded tree from a local page."""
    _check_local_page(page)
    snapshot = page.evaluate(_DOM_SCRIPT)
    return {"snapshot": snapshot,
            "ir": encode_value_to_ir(snapshot, source_ref=source_ref,
                media_type="application/vnd.p1.browser-dom+json",
                source_provenance="BROWSER_DOM_PROVIDER_CAPTURE_CLAIM"),
            "provider": "PLAYWRIGHT_BROWSER_DOM",
            "authenticity": "NOT_AUTHENTICATED",
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}


def install_browser_dom_event_observer(page: Any) -> None:
    """Install native DOM event/MutationObserver listeners on a local lab page."""
    _check_local_page(page)
    page.evaluate(_INSTALL_EVENT_OBSERVER)


def capture_browser_dom_event_trace(page: Any, *, source_ref: str) -> dict[str, Any]:
    _check_local_page(page)
    captured = page.evaluate("() => window.__p1DomEvents || []")
    if type(captured) is not list or not captured:
        raise ValueError("BROWSER_DOM_EVENTS_EMPTY")
    events = []
    for index,item in enumerate(captured):
        events.append({"primitive":"EVENT","source_ref":f"{source_ref}#{index}:event",
            "payload":item,"capture":"PLAYWRIGHT_DOM_EVENT_LISTENER","phase":"PHASE_UNKNOWN"})
        if type(item) is dict and type(item.get("browser_sequence")) is int:
            events.append({"primitive":"TIME","source_ref":f"{source_ref}#{index}:browser-clock",
                "payload":{"clock_domain":"BROWSER_PERFORMANCE_MONOTONIC",
                    "value_ms":item.get("browser_monotonic_ms"),"unit":"milliseconds",
                    "event_sequence":item["browser_sequence"]},
                "capture":"PLAYWRIGHT_DOM_PERFORMANCE_CLOCK","phase":"PHASE_UNKNOWN"})
    ir = encode_trace_events(events, source_ref=source_ref,
                             profile="BROWSER_DOM_EVENT_CAPTURE_V1")
    return {"ir": ir, "verification": verify_trace_ir(ir),
            "browser_sequence_observed": True,
            "host_clock_order_qualified": False,
            "authenticity": "NOT_AUTHENTICATED",
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}


def capture_browser_accessibility_tree(page: Any, *, source_ref: str) -> dict[str, Any]:
    """Read Chromium's accessibility tree over the documented CDP interface."""
    _check_local_page(page)
    session = page.context.new_cdp_session(page)
    try:
        result = session.send("Accessibility.getFullAXTree")
    finally:
        session.detach()
    nodes = []
    for node in result.get("nodes", [])[:2000]:
        props = {}
        for item in node.get("properties", []):
            name, value = item.get("name"), item.get("value", {})
            if name in {"disabled", "checked", "focusable", "focused", "selected",
                        "expanded", "required", "invalid", "value"}:
                props[name] = value.get("value") if type(value) is dict else value
        nodes.append({"node_id": str(node.get("nodeId", "")),
                      "role": node.get("role", {}).get("value"),
                      "name": node.get("name", {}).get("value"),
                      "properties": props,
                      "child_ids": [str(child) for child in node.get("childIds", [])]})
    snapshot = {"url": str(page.url), "tree_provider": "CHROMIUM_CDP_ACCESSIBILITY",
                "nodes": nodes, "node_count": len(result.get("nodes", [])),
                "truncated": len(result.get("nodes", [])) > len(nodes)}
    return {"snapshot": snapshot,
            "ir": encode_value_to_ir(snapshot, source_ref=source_ref,
                media_type="application/vnd.p1.browser-accessibility+json",
                source_provenance="BROWSER_DOM_PROVIDER_CAPTURE_CLAIM"),
            "provider": "CHROMIUM_CDP_ACCESSIBILITY",
            "authenticity": "NOT_AUTHENTICATED",
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}


def capture_windows_uia_window(window: Any, *, source_ref: str) -> dict[str, Any]:
    """Read bounded UIA control properties through pywinauto's UIA backend."""
    try:
        from pywinauto.base_wrapper import BaseWrapper
    except ImportError as exc:
        raise RuntimeError("PYWINAUTO_UIA_REQUIRED") from exc
    if not isinstance(window, BaseWrapper):
        raise TypeError("PYWINAUTO_WRAPPER_REQUIRED")
    try:
        element = window.element_info
        controls = []
        for child in window.descendants()[:1000]:
            info = child.element_info
            patterns = []
            element = getattr(info, "_element", None)
            for pattern_id, pattern_name in ((10000, "Invoke"), (10001, "Selection"),
                                             (10002, "Value"), (10005, "ExpandCollapse"),
                                             (10015, "Toggle")):
                try:
                    element.GetCurrentPattern(pattern_id)
                    patterns.append(pattern_name)
                except Exception:
                    continue
            controls.append({
                "control_type": getattr(info, "control_type", None),
                "name": getattr(info, "name", None),
                "automation_id": getattr(info, "automation_id", None),
                "class_name": getattr(info, "class_name", None),
                "enabled": getattr(info, "enabled", None),
                "visible": getattr(info, "visible", None),
                "available_action_patterns": patterns,
                "rectangle": str(getattr(info, "rectangle", "")),
            })
        snapshot = {"window": {"title": getattr(element, "name", None),
                               "control_type": getattr(element, "control_type", None),
                               "automation_id": getattr(element, "automation_id", None),
                               "class_name": getattr(element, "class_name", None)},
                    "controls": controls, "provider": "WINDOWS_UI_AUTOMATION"}
    except Exception as exc:
        raise RuntimeError(f"WINDOWS_UIA_CAPTURE_FAILED:{type(exc).__name__}") from exc
    return {"snapshot": snapshot,
            "ir": encode_value_to_ir(snapshot, source_ref=source_ref,
                media_type="application/vnd.p1.windows-uia+json",
                source_provenance="WINDOWS_UIA_PROVIDER_CAPTURE_CLAIM"),
            "provider": "WINDOWS_UI_AUTOMATION",
            "authenticity": "NOT_AUTHENTICATED",
            "execution_authorized": False,
            "decision_authority": "KX108_ONLY"}


__all__ = ["capture_browser_dom", "capture_browser_accessibility_tree",
           "install_browser_dom_event_observer", "capture_browser_dom_event_trace",
           "capture_windows_uia_window"]
