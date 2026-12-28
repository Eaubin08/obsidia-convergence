"""Read structural properties from browser DOM/AX and Windows UI Automation.

All outputs are observations or provider claims from an explicitly controlled
local lab. The adapter does not infer a business meaning or authorize action.
"""
from __future__ import annotations

from typing import Any
from urllib.parse import urlparse
import time

from obsidia_ir_l2_v1 import decode_ir_to_value, encode_value_to_ir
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
        rect: el.getBoundingClientRect ? (() => { const r=el.getBoundingClientRect();
          return {x:r.x,y:r.y,width:r.width,height:r.height}; })() : null,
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
        root_info = window.element_info
        root_runtime_id = None
        root_element = getattr(root_info, "_element", None)
        try:
            root_runtime_id = list(root_element.GetRuntimeId()) if root_element is not None else None
        except Exception:
            pass
        controls = []
        for child in window.descendants()[:1000]:
            info = child.element_info
            patterns = []
            control_element = getattr(info, "_element", None)
            for pattern_id, pattern_name in ((10000, "Invoke"), (10001, "Selection"),
                                             (10002, "Value"), (10005, "ExpandCollapse"),
                                             (10015, "Toggle")):
                try:
                    control_element.GetCurrentPattern(pattern_id)
                    patterns.append(pattern_name)
                except Exception:
                    continue
            runtime_id = None
            try:
                runtime_id = list(control_element.GetRuntimeId()) if control_element is not None else None
            except Exception:
                pass
            rect = getattr(info, "rectangle", None)
            controls.append({
                "control_type": getattr(info, "control_type", None),
                "name": getattr(info, "name", None),
                "automation_id": getattr(info, "automation_id", None),
                "process_id": getattr(info, "process_id", None),
                "native_window_handle": getattr(info, "handle", None),
                "uia_runtime_id": runtime_id,
                "class_name": getattr(info, "class_name", None),
                "enabled": getattr(info, "enabled", None),
                "visible": getattr(info, "visible", None),
                "available_action_patterns": patterns,
                "rectangle": ({"left": rect.left, "top": rect.top, "right": rect.right,
                               "bottom": rect.bottom} if rect is not None else None),
            })
        snapshot = {"window": {"title": getattr(root_info, "name", None),
                               "process_id": getattr(root_info, "process_id", None),
                               "native_window_handle": getattr(root_info, "handle", None),
                               "uia_runtime_id": root_runtime_id,
                               "control_type": getattr(root_info, "control_type", None),
                               "automation_id": getattr(root_info, "automation_id", None),
                               "class_name": getattr(root_info, "class_name", None)},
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


def correlate_windows_uia_dom_candidates(uia_capture: Any, dom_capture: Any) -> dict[str, Any]:
    """Return conservative cross-provider candidates, never object identity claims.

    A candidate requires matching process identity, automation-id/DOM-id,
    compatible native control/tag type, and an exact accessible label match.
    UIA RuntimeIds are retained as provider-local identity only and are not
    equated with DOM node identities.
    """
    if type(uia_capture) is not dict or type(dom_capture) is not dict:
        raise TypeError("UIA_DOM_CAPTURE_OBJECTS_REQUIRED")
    uia = uia_capture.get("snapshot")
    dom = dom_capture.get("snapshot")
    if type(uia) is not dict or type(dom) is not dict or type(dom.get("root")) is not dict:
        raise ValueError("UIA_DOM_SNAPSHOTS_REQUIRED")
    window_pid = uia.get("window", {}).get("process_id")
    elements: list[dict[str, Any]] = []
    def walk(node: dict[str, Any]) -> None:
        elements.append(node)
        for child in node.get("children", []):
            if type(child) is dict:
                walk(child)
    walk(dom["root"])
    role_tags = {"Button": {"button"}, "Edit": {"input", "textarea"},
                 "CheckBox": {"input"}, "ComboBox": {"select"}}
    candidates = []
    for control in uia.get("controls", []):
        automation_id = control.get("automation_id")
        pid = control.get("process_id")
        allowed_tags = role_tags.get(control.get("control_type"), set())
        if not automation_id or pid is None or pid != window_pid or not allowed_tags:
            continue
        for node in elements:
            attrs = node.get("attributes", {})
            if (attrs.get("id") != automation_id or node.get("tag") not in allowed_tags or
                    attrs.get("aria-label") != control.get("name")):
                continue
            candidates.append({"uia_process_id": pid,
                "uia_window_handle": uia.get("window", {}).get("native_window_handle"),
                "uia_runtime_id": control.get("uia_runtime_id"),
                "uia_automation_id": automation_id,
                "uia_control_type": control.get("control_type"),
                "dom_element_id": attrs.get("id"), "dom_tag": node.get("tag"),
                "dom_aria_label": attrs.get("aria-label"),
                "relation": "CROSS_PROVIDER_OBJECT_CORRESPONDENCE_CANDIDATE",
                "evidence": ["SAME_PROCESS_ID", "AUTOMATION_ID_EQUALS_DOM_ID",
                    "CONTROL_TYPE_COMPATIBLE_WITH_DOM_TAG", "ACCESSIBLE_LABEL_EXACT_MATCH"],
                "identity_established": False,
                "runtime_id_equivalence_claimed": False})
    return {"schema": "P1_UIA_DOM_CORRESPONDENCE_CANDIDATES_V1",
        "status": "CANDIDATE_MATCHES" if candidates else "NO_MATCH_ESTABLISHED",
        "candidates": candidates,
        "unknowns": ["UIA_RUNTIME_ID_IS_PROVIDER_LOCAL", "MATCHING_ATTRIBUTES_DO_NOT_PROVE_SAME_OBJECT",
                     "BROWSER_ACCESSIBILITY_MAPPING_NOT_EXPOSED_BY_THIS_ADAPTER"],
        "execution_authorized": False, "allowed_to_act": False,
        "decision_authority": "KX108_ONLY"}


def build_windows_uia_dom_transition_trace(before_dom: Any, after_dom: Any,
        event_trace: Any, invoke_receipt: Any, *, source_ref: str) -> dict[str, Any]:
    """Compose observed browser states/events with one recorded UIA client call.

    UIA invocation, DOM event observation, browser clock and state snapshots
    retain separate provenance. The resulting capture order is not causality.
    """
    from obsidia_ir_trace_v1 import encode_trace_events, verify_trace_ir
    if type(source_ref) is not str or not source_ref.strip():
        raise ValueError("UIA_DOM_TRANSITION_SOURCE_REF_REQUIRED")
    if type(invoke_receipt) is not dict or invoke_receipt.get("calls") != 1 or \
            type(invoke_receipt.get("started_perf_counter_ns")) is not int or \
            type(invoke_receipt.get("finished_perf_counter_ns")) is not int or \
            invoke_receipt["finished_perf_counter_ns"] < invoke_receipt["started_perf_counter_ns"] or \
            invoke_receipt.get("method") != "Invoke" or \
            type(invoke_receipt.get("process_id")) is not int:
        raise ValueError("UIA_INVOKE_RECEIPT_INVALID")
    before_value = decode_ir_to_value(before_dom.get("ir") if type(before_dom) is dict else None)
    after_value = decode_ir_to_value(after_dom.get("ir") if type(after_dom) is dict else None)
    if (type(before_dom) is not dict or type(after_dom) is not dict or
            before_dom.get("provider") != "PLAYWRIGHT_BROWSER_DOM" or
            after_dom.get("provider") != "PLAYWRIGHT_BROWSER_DOM" or
            type(before_value) is not dict or type(after_value) is not dict):
        raise ValueError("BROWSER_DOM_STATE_CAPTURE_INVALID")
    event_ir = event_trace.get("ir") if type(event_trace) is dict else None
    verification = verify_trace_ir(event_ir)
    if event_ir.get("profile") != "BROWSER_DOM_EVENT_CAPTURE_V1":
        raise ValueError("BROWSER_DOM_EVENT_TRACE_PROFILE_INVALID")
    host_started = invoke_receipt["started_perf_counter_ns"]
    host_finished = invoke_receipt["finished_perf_counter_ns"]
    events = [
        {"primitive": "STATE", "source_ref": f"{source_ref}#before",
         "payload": {"provider": "PLAYWRIGHT_BROWSER_DOM",
             "snapshot_sha256": before_dom["ir"].get("ir_sha256"),
             "state_marker": "BROWSER_DOM_SNAPSHOT_BEFORE_UIA_CALL"},
         "capture": "PLAYWRIGHT_DOM_STATE_SNAPSHOT", "phase": "PHASE_UNKNOWN"},
        {"primitive": "CALL", "source_ref": f"{source_ref}#uia-invoke",
         "payload": {"provider": "WINDOWS_UI_AUTOMATION", "method": "Invoke",
             "process_id": invoke_receipt["process_id"],
             "uia_runtime_id": invoke_receipt.get("uia_runtime_id"),
             "call_started_perf_counter_ns": host_started,
             "call_returned_perf_counter_ns": host_finished,
             "application_effect_claimed": False},
         "capture": "WINDOWS_UIA_INVOKE_CALL", "phase": "PHASE_UNKNOWN"},
    ]
    for row in event_ir.get("events", []):
        if row.get("primitive") == "EVENT":
            events.append({"primitive": "EVENT", "source_ref": row["source_ref"],
                "payload": row["payload"], "capture": row["capture"],
                "phase": row.get("phase", "PHASE_UNKNOWN")})
            if (row.get("payload", {}).get("event_type") == "DOM_MUTATION" and
                    row.get("payload", {}).get("target", {}).get("id")):
                events.append({"primitive": "WRITE", "source_ref": row["source_ref"]+"#mutation",
                    "payload": {"target_id": row["payload"]["target"]["id"],
                        "mutation_type": row["payload"].get("detail", {}).get("mutation_type"),
                        "added_nodes": row["payload"].get("detail", {}).get("added_nodes"),
                        "removed_nodes": row["payload"].get("detail", {}).get("removed_nodes"),
                        "write_semantics": "DOM_MUTATION_OBSERVED; APPLICATION_INTENT_UNKNOWN"},
                    "capture": "PLAYWRIGHT_DOM_MUTATION_OBSERVER", "phase": "PHASE_UNKNOWN"})
        elif row.get("primitive") == "TIME":
            events.append({"primitive": "TIME", "source_ref": row["source_ref"],
                "payload": row["payload"], "capture": row["capture"],
                "phase": row.get("phase", "PHASE_UNKNOWN")})
    events.extend([
        {"primitive": "RETURN", "source_ref": f"{source_ref}#uia-method-return",
         "payload": {"module": "pywinauto", "qualname": "BaseWrapper.invoke",
             "return_value": None, "result_semantics": "LOCAL_UIA_METHOD_RETURNED; APPLICATION_RESULT_NOT_ASSERTED"},
         "capture": "CALLER_RESULT_CAPTURE", "phase": "PHASE_UNKNOWN"},
        {"primitive": "STATE", "source_ref": f"{source_ref}#after",
         "payload": {"provider": "PLAYWRIGHT_BROWSER_DOM",
             "snapshot_sha256": after_dom["ir"].get("ir_sha256"),
             "state_marker": "BROWSER_DOM_SNAPSHOT_AFTER_UIA_CALL"},
         "capture": "PLAYWRIGHT_DOM_STATE_SNAPSHOT", "phase": "PHASE_UNKNOWN"},
    ])
    trace = encode_trace_events(events, source_ref=source_ref,
        profile="BROWSER_DOM_EVENT_CAPTURE_V1")
    result = verify_trace_ir(trace)
    return {"ir": trace, "verification": result,
        "component_event_trace_verification": verification,
        "composition_status": "PROVENANCE_PRESERVED_CANDIDATE_COMPOSITION",
        "relations_semantic": "NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY",
        "application_effect_claimed": False,
        "execution_authorized": False, "allowed_to_act": False,
        "decision_authority": "KX108_ONLY"}


def browser_dom_ir_to_html_structure_ir(browser_dom_ir: Any, *, source_ref: str) -> dict[str, Any]:
    """Bridge observed DOM nodes to the shared HTML DOM serializer contract.

    Geometry, node type, browser state, styles, and browser behavior are not
    serialized. This is a structure projection from captured DOM nodes, not
    restoration of original source bytes or rendered appearance.
    """
    if type(source_ref) is not str or not source_ref.strip():
        raise ValueError("BROWSER_DOM_REVERSE_SOURCE_REF_REQUIRED")
    captured = decode_ir_to_value(browser_dom_ir)
    if type(captured) is not dict or type(captured.get("root")) is not dict:
        raise ValueError("BROWSER_DOM_IR_ROOT_REQUIRED")
    def convert(node: Any) -> dict[str, Any]:
        if (type(node) is not dict or type(node.get("tag")) is not str or
                type(node.get("attributes")) is not dict or type(node.get("children")) is not list):
            raise ValueError("BROWSER_DOM_NODE_STRUCTURE_INVALID")
        if any(type(k) is not str or type(v) is not str for k,v in node["attributes"].items()):
            raise ValueError("BROWSER_DOM_ATTRIBUTE_INVALID")
        text = node.get("text", "")
        if type(text) is not str:
            raise ValueError("BROWSER_DOM_TEXT_INVALID")
        return {"tag":node["tag"],"attributes":node["attributes"],"text":text,
            "children":[convert(child) for child in node["children"]]}
    projected = {"tree":convert(captured["root"]),
        "source_browser_provider": "PLAYWRIGHT_BROWSER_DOM",
        "source_snapshot_sha256": browser_dom_ir.get("ir_sha256") if type(browser_dom_ir) is dict else None}
    ir=encode_value_to_ir(projected,source_ref=source_ref,
        media_type="application/vnd.p1.html-dom-structure+json",
        source_provenance="BROWSER_DOM_PROVIDER_CAPTURE_CLAIM")
    return {"representation":"IR_VALUE","ir":ir,
        "projection_status":"STRUCTURE_PROJECTED_FOR_SHARED_HTML_SERIALIZER",
        "source_original_used":False,"browser_rendering_performed":False,
        "information_loss":["DOM_GEOMETRY_NOT_SERIALIZED","NODE_TYPE_METADATA_NOT_SERIALIZED",
            "STYLESHEET_AND_CSSOM_NOT_CAPTURED_BY_THIS_DOM_SNAPSHOT",
            "ORIGINAL_HTML_LEXICAL_FORM_NOT_RECOVERABLE"],
        "execution_authorized":False,"allowed_to_act":False,"decision_authority":"KX108_ONLY"}


__all__ = ["capture_browser_dom", "capture_browser_accessibility_tree",
           "install_browser_dom_event_observer", "capture_browser_dom_event_trace",
           "capture_windows_uia_window", "correlate_windows_uia_dom_candidates",
           "build_windows_uia_dom_transition_trace", "browser_dom_ir_to_html_structure_ir"]
