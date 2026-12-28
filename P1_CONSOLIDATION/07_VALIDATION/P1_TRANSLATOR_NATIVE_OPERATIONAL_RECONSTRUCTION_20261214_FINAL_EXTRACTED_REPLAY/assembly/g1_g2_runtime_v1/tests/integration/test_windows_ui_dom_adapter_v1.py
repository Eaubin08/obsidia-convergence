from __future__ import annotations

import sys
import os
from pathlib import Path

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
    )

    browser = None
    with sync_playwright() as playwright:
        try:
            candidates = sorted((Path(os.environ["LOCALAPPDATA"]) / "ms-playwright").glob(
                "chromium-*/chrome-win64/chrome.exe"))
            if not candidates:
                pytest.fail("PLAYWRIGHT_CHROMIUM_BINARY_NOT_INSTALLED")
            browser = playwright.chromium.launch(executable_path=str(candidates[-1]), headless=False,
                args=["--no-first-run", "--disable-features=msEdgeSidebarV2"])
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
            """)
            install_browser_dom_event_observer(page)
            dom_before = capture_browser_dom(page, source_ref="lab:dom:before")
            ax_before = capture_browser_accessibility_tree(page, source_ref="lab:ax:before")

            desktop = Desktop(backend="uia")
            window = desktop.window(title_re=r".*P1 UI Automation Lab.*")
            window.wait("exists visible enabled", timeout=15)
            uia_before = capture_windows_uia_window(window.wrapper_object(),
                                                    source_ref="lab:uia:before")
            button = window.child_window(title="Increment counter", control_type="Button")
            if not button.exists(timeout=5):
                button = window.child_window(title="Increment", control_type="Button")
            button.wait("exists visible enabled", timeout=5)
            button.invoke()
            page.wait_for_function("document.querySelector('#count').textContent === '1'",
                                   timeout=5000)

            dom_after = capture_browser_dom(page, source_ref="lab:dom:after")
            ax_after = capture_browser_accessibility_tree(page, source_ref="lab:ax:after")
            uia_after = capture_windows_uia_window(window.wrapper_object(),
                                                   source_ref="lab:uia:after")
            event_trace = capture_browser_dom_event_trace(
                page, source_ref="lab:dom:events")
            from obsidia_translation_composition_v1 import compose_translation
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
            assert page.locator("#count").inner_text() == "1"
        finally:
            if browser is not None:
                browser.close()
