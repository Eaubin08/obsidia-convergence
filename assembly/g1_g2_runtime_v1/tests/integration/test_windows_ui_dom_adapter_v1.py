from __future__ import annotations

import sys
import os
import json
import re
import time
import uuid
from pathlib import Path
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

import pytest

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows UI Automation lab")


def test_controlled_browser_dom_and_windows_uia_share_structural_ir():
    from playwright.sync_api import sync_playwright
    from pywinauto import Desktop

    from obsidia_ir_l2_v1 import IR_TOKENS, decode_ir_to_value
    from obsidia_windows_ui_dom_adapter_v1 import (
        capture_browser_accessibility_tree,
        capture_browser_dom,
        capture_browser_dom_event_trace,
        capture_windows_uia_window,
        install_browser_dom_event_observer,
        correlate_windows_uia_dom_candidates,
        build_windows_uia_dom_transition_trace,
        browser_dom_ir_to_html_structure_ir,
    )

    browser = None
    run_id = uuid.uuid4().hex
    title = f"P1 UI Automation Lab {run_id}"
    trace = {"run_id": run_id, "started_utc": datetime.now(timezone.utc).isoformat(),
             "checkpoints": [], "uia_identity": None}
    trace_path = (ROOT.parents[1] / "P1_CONSOLIDATION" / "07_VALIDATION" /
                  "P1_UIA_RUN_TRACES" / f"{run_id}.json")

    def checkpoint(page, name):
        value = page.evaluate("""async (name) => {
          await new Promise(resolve => setTimeout(resolve, 0));
          const events = window.__p1DomEvents || [];
          const targetEvents = events.filter(item => item.target &&
            item.target.id === 'increment');
          return {name, browser_monotonic_ms: performance.now(),
            count_text: document.querySelector('#count')?.textContent ?? null,
            event_count: events.length, target_event_count: targetEvents.length,
            target_events: targetEvents.map(item => ({event_type:item.event_type,
              browser_sequence:item.browser_sequence,
              browser_monotonic_ms:item.browser_monotonic_ms,
              detail:item.detail})),
            mutations: events.filter(item => item.event_type === 'DOM_MUTATION' &&
              item.target && item.target.id === 'count').map(item => ({
                browser_sequence:item.browser_sequence,
                browser_monotonic_ms:item.browser_monotonic_ms,
                detail:item.detail}))};
        }""", name)
        value["host_perf_counter_ns"] = time.perf_counter_ns()
        trace["checkpoints"].append(value)
        return value

    with sync_playwright() as playwright:
        try:
            candidates = sorted((Path(os.environ["LOCALAPPDATA"]) / "ms-playwright").glob(
                "chromium-*/chrome-win64/chrome.exe"))
            if not candidates:
                pytest.fail("PLAYWRIGHT_CHROMIUM_BINARY_NOT_INSTALLED")
            browser = playwright.chromium.launch(executable_path=str(candidates[-1]), headless=False,
                args=["--no-first-run", "--disable-features=msEdgeSidebarV2",
                      "--disable-extensions", "--disable-background-networking",
                      "--disable-component-update"])
            page = browser.new_page()
            page.set_content("""
              <!doctype html><html><head><title>P1 UI Automation Lab</title></head>
              <body><main role="main"><h1>Local counter</h1>
              <button id="increment" aria-label="Increment counter">Increment</button>
              <output id="count" aria-live="polite">0</output></main>
              <script>document.querySelector('#increment').addEventListener('click', () => {
                const output = document.querySelector('#count');
                output.textContent = String(Number(output.textContent) + 1);
              });</script></body></html>
            """.replace("P1 UI Automation Lab", title))
            install_browser_dom_event_observer(page)
            checkpoint(page, "observer_installed")
            dom_before = capture_browser_dom(page, source_ref="lab:dom:before")
            ax_before = capture_browser_accessibility_tree(page, source_ref="lab:ax:before")

            desktop = Desktop(backend="uia")
            window = desktop.window(title_re=rf".*{re.escape(title)}.*")
            window.wait("exists visible enabled", timeout=15)
            window_wrapper = window.wrapper_object()
            window_info = window_wrapper.element_info
            trace["uia_identity"] = {"window_title": getattr(window_info, "name", None),
                "window_handle": getattr(window_info, "handle", None),
                "process_id": getattr(window_info, "process_id", None),
                "class_name": getattr(window_info, "class_name", None)}
            uia_before = capture_windows_uia_window(window.wrapper_object(),
                                                    source_ref="lab:uia:before")
            correspondence = correlate_windows_uia_dom_candidates(uia_before, dom_before)
            trace["uia_dom_correspondence"] = correspondence
            trace["uia_dom_available_identity_fields"] = {
                "window": uia_before["snapshot"]["window"],
                "controls": [{key: item.get(key) for key in (
                    "control_type", "name", "automation_id", "process_id",
                    "native_window_handle", "uia_runtime_id", "rectangle")}
                    for item in uia_before["snapshot"]["controls"]],
                "dom_nodes": []}
            def collect_dom_identities(node):
                trace["uia_dom_available_identity_fields"]["dom_nodes"].append({
                    "tag": node.get("tag"), "attributes": node.get("attributes"),
                    "rect": node.get("rect")})
                for child in node.get("children", []):
                    collect_dom_identities(child)
            collect_dom_identities(dom_before["snapshot"]["root"])
            assert all(item.get("identity_established") is False
                       for item in correspondence["candidates"])
            assert "MATCHING_ATTRIBUTES_DO_NOT_PROVE_SAME_OBJECT" in correspondence["unknowns"]
            button = window.child_window(title="Increment counter", control_type="Button")
            if not button.exists(timeout=5):
                button = window.child_window(title="Increment", control_type="Button")
            button.wait("exists visible enabled", timeout=5)
            button_wrapper = button.wrapper_object()
            button_info = button_wrapper.element_info
            trace["uia_identity"]["button"] = {"name": getattr(button_info, "name", None),
                "automation_id": getattr(button_info, "automation_id", None),
                "process_id": getattr(button_info, "process_id", None),
                "control_type": getattr(button_info, "control_type", None),
                "window_handle": getattr(button_info, "handle", None)}
            try:
                trace["uia_identity"]["button"]["runtime_id"] = list(
                    button_info._element.GetRuntimeId())
            except Exception as exc:
                trace["uia_identity"]["button"]["runtime_id_status"] = type(exc).__name__
            checkpoint(page, "before_uia_invoke")
            invoke_started = time.perf_counter_ns()
            button.invoke()
            invoke_finished = time.perf_counter_ns()
            trace["uia_invoke"] = {"calls": 1, "started_perf_counter_ns": invoke_started,
                                   "finished_perf_counter_ns": invoke_finished,
                                   "method": "Invoke",
                                   "process_id": getattr(button_info, "process_id", None),
                                   "uia_runtime_id": trace["uia_identity"]["button"].get("runtime_id")}
            checkpoint(page, "after_uia_invoke_return")
            page.wait_for_function("document.querySelector('#count').textContent === '1'",
                                   timeout=5000)
            checkpoint(page, "after_wait_observed_one")

            dom_after = capture_browser_dom(page, source_ref="lab:dom:after")
            checkpoint(page, "after_dom_snapshot")
            ax_after = capture_browser_accessibility_tree(page, source_ref="lab:ax:after")
            checkpoint(page, "after_accessibility_snapshot")
            uia_after = capture_windows_uia_window(window.wrapper_object(),
                                                   source_ref="lab:uia:after")
            checkpoint(page, "after_uia_snapshot")
            event_trace = capture_browser_dom_event_trace(
                page, source_ref="lab:dom:events")
            checkpoint(page, "after_event_trace_capture")
            from obsidia_translation_composition_v1 import compose_translation
            reverse_ir=browser_dom_ir_to_html_structure_ir(
                dom_after["ir"],source_ref="lab:dom-to-shared-html-structure")
            reverse_html=compose_translation(source_format="IR_VALUE",target_format="HTML_TEXT",
                source=reverse_ir["ir"],source_ref="lab:shared-html-structure-reverse")
            assert '<button id="increment" aria-label="Increment counter">Increment</button>' in reverse_html["result"]
            assert "<output" in reverse_html["result"] and 'id="count"' in reverse_html["result"]
            assert "1</output>" in reverse_html["result"]
            assert reverse_ir["browser_rendering_performed"] is False
            assert "ORIGINAL_HTML_LEXICAL_FORM_NOT_RECOVERABLE" in reverse_ir["information_loss"]
            transition_trace = build_windows_uia_dom_transition_trace(
                dom_before, dom_after, event_trace, trace["uia_invoke"],
                source_ref="lab:uia-dom-transition")
            trace["transition_trace"] = {"ir_sha256": transition_trace["ir"]["ir_sha256"],
                "verification": transition_trace["verification"],
                "relations_semantic": transition_trace["relations_semantic"],
                "primitives": transition_trace["verification"]["primitives"]}
            event_projection=compose_translation(source_format="IR_TRACE",
                target_format="IR_OPERATIONAL_STRUCTURE",source=event_trace["ir"],
                source_ref="lab:dom-event-operational-projection",context={"execution_scope":"LABORATORY"})

            before_value = decode_ir_to_value(dom_before["ir"])
            after_value = decode_ir_to_value(dom_after["ir"])
            assert before_value["root"]["tag"] == "html"
            assert after_value["root"]["tag"] == "html"
            def find_by_id(node, node_id):
                if node.get("attributes", {}).get("id") == node_id:
                    return node
                for child in node.get("children", []):
                    found = find_by_id(child, node_id)
                    if found is not None:
                        return found
                return None
            assert find_by_id(before_value["root"], "count")["text"] == "0"
            assert find_by_id(after_value["root"], "count")["text"] == "1"
            assert "BROWSER_DOM_PROVIDER_CAPTURE_CLAIM" == dom_after["ir"]["source"]["provenance"]
            assert dom_after["ir"]["source"]["provenance"].endswith("CLAIM")
            assert set(node["primitive"] for node in dom_after["ir"]["nodes"]) <= IR_TOKENS
            assert ax_before["provider"] == "CHROMIUM_CDP_ACCESSIBILITY"
            assert ax_after["snapshot"]["node_count"] >= 1
            assert any(node["role"] == "button" and node["name"] == "Increment counter"
                       for node in ax_before["snapshot"]["nodes"])
            assert uia_before["provider"] == uia_after["provider"] == "WINDOWS_UI_AUTOMATION"
            assert any(item["control_type"] == "Button"
                       for item in uia_after["snapshot"]["controls"])
            assert any("Invoke" in item["available_action_patterns"]
                       for item in uia_after["snapshot"]["controls"]
                       if item["control_type"] == "Button")
            assert "EVENT" in event_trace["verification"]["primitives"]
            assert "TIME" in event_trace["verification"]["primitives"]
            assert {"STATE", "CALL", "RETURN", "EVENT", "TIME", "WRITE"} <= set(
                transition_trace["verification"]["primitives"])
            assert transition_trace["application_effect_claimed"] is False
            assert transition_trace["relations_semantic"] == "NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY"
            projected_trace=event_projection["result"]["native_output"]
            assert projected_trace["primitive_counts"]["EVENT"]>=1
            assert projected_trace["primitive_counts"]["TIME"]>=1
            assert all(item["unit"]=="milliseconds" and
                       item["capture"]=="PLAYWRIGHT_DOM_PERFORMANCE_CLOCK"
                       for item in projected_trace["time_sources"])
            assert projected_trace["relations_semantic"]=="NEXT_IN_CAPTURE_ORDER_NOT_CAUSALITY"
            assert any(item["event_type"] == "click"
                       and item["target"]["id"] == "increment"
                       for item in page.evaluate("() => window.__p1DomEvents"))
            assert event_trace["verification"]["chronology_qualification"] == "ORDER_NOT_QUALIFIED"
            checkpoint(page, "immediately_before_final_assertion")
            assert page.locator("#count").inner_text() == "1"
            trace["outcome"] = "PASS"
        except Exception as exc:
            trace["outcome"] = "FAIL"
            trace["exception"] = {"type": type(exc).__name__, "message": str(exc)}
            if browser is not None:
                try:
                    pages = [p for context in browser.contexts for p in context.pages]
                    if pages:
                        checkpoint(pages[0], "failure_final_snapshot")
                except Exception as capture_exc:
                    trace["failure_capture_error"] = type(capture_exc).__name__
            raise
        finally:
            if browser is not None:
                browser.close()
            trace["finished_utc"] = datetime.now(timezone.utc).isoformat()
            trace_path.parent.mkdir(parents=True, exist_ok=True)
            trace_path.write_text(json.dumps(trace, indent=2, ensure_ascii=False) + "\n",
                                  encoding="utf-8")
