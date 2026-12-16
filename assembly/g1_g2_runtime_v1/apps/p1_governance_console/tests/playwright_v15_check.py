"""Headless browser validation for V15 real MCP, real HTTP/OpenAPI, Gmail, Workflow & Reload persistence."""
from __future__ import annotations

import json
import sys
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8410
SHOTS = Path(__file__).resolve().parents[1] / "docs" / "screenshots_v15"
SHOTS.mkdir(parents=True, exist_ok=True)
errors: list[str] = []


class LabApiHandler(BaseHTTPRequestHandler):
    def do_GET(self):
        if self.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "LAB_HTTP_OK"}).encode())
            return
        self.send_response(404)
        self.end_headers()

    def log_message(self, format, *args):
        pass


lab_srv = HTTPServer(("127.0.0.1", 0), LabApiHandler)
lab_port = lab_srv.server_address[1]
threading.Thread(target=lab_srv.serve_forever, daemon=True).start()

try:
    with sync_playwright() as p:
        browser = None
        for ch in ("msedge", "chrome", None):
            try:
                browser = p.chromium.launch(headless=True, channel=ch) if ch else p.chromium.launch(headless=True)
                break
            except Exception:
                continue
        if browser is None:
            raise RuntimeError("No local Chromium/Edge/Chrome browser available")

        page = browser.new_page(viewport={"width": 1366, "height": 900})
        page.on("pageerror", lambda e: errors.append(f"PAGEERROR: {e}"))
        page.on("console", lambda m: errors.append(f"CONSOLE_{m.type}: {m.text}") if m.type == "error" else None)

        page.goto(f"http://127.0.0.1:{PORT}/v12", wait_until="networkidle")
        print("STEP 1: /v12 loaded", flush=True)
        with page.expect_response(lambda r: "/api/workspace/resume-summary" in r.url):
            page.click("#v12-env-client")
        page.wait_for_selector("#c-ob-org", timeout=5000)

        # Open Connection Center
        print("STEP 2: Opening Connection Center", flush=True)
        with page.expect_response(lambda r: "/api/v15/api-client/services" in r.url):
            page.click('#v12-nav .v12-nav-item[data-view="resources"]')
        page.wait_for_selector("#cat-grid .app-logo", timeout=5000)
        page.screenshot(path=str(SHOTS / "01_apps_logos.png"))

        # Parcours 3: Gmail official config & real auth readiness
        page.fill("#cat-q", "Gmail")
        page.locator(".cat-open-btn").first.click()
        page.wait_for_selector("#app-cfg-test", timeout=5000)
        page.click("#app-cfg-test")
        page.wait_for_function("document.getElementById('app-cfg-result').textContent.includes('Authentification externe requise')", timeout=5000)
        page.screenshot(path=str(SHOTS / "02_gmail_auth_readiness.png"))

        # Parcours 1: Real MCP server connection & tool discovery
        print("STEP 3: Testing MCP connect", flush=True)
        page.click('.cc-tab[data-tab="mcp"]')
        page.wait_for_selector("#mcp-connect-btn", timeout=5000)
        page.click("#mcp-connect-btn")
        page.wait_for_function("document.getElementById('mcp-result-box').textContent.includes('inspect_order_summary')", timeout=15000)
        page.screenshot(path=str(SHOTS / "03_mcp_real_discovery.png"))

        # Parcours 2: Real HTTP / OpenAPI client + link to workflow
        print("STEP 4: Testing API real HTTP", flush=True)
        page.click('.cc-tab[data-tab="api"]')
        page.wait_for_selector("#api-url", timeout=5000)
        page.fill("#api-url", f"http://127.0.0.1:{lab_port}")
        page.fill("#api-spec", json.dumps({"openapi": "3.0.0", "info": {"title": "Lab HTTP", "version": "1.0"}, "paths": {"/health": {"get": {"summary": "Health"}}}}))
        page.click("#api-parse-btn")
        page.wait_for_function("document.getElementById('api-result-box').textContent.includes('GET /health')", timeout=5000)
        page.click("#api-test-btn")
        page.wait_for_function("document.getElementById('api-result-box').textContent.includes('HTTP 200')", timeout=5000)
        page.click("#api-save-btn")
        page.wait_for_function("document.getElementById('api-result-box').textContent.includes('Service API enregistré')", timeout=5000)
        page.screenshot(path=str(SHOTS / "04_api_real_http.png"))

        # Link discovered MCP/API tool inside Workflows
        page.click('#v12-nav .v12-nav-item[data-view="operations"]')
        page.wait_for_selector(".wf-open-btn", timeout=5000)
        page.locator(".wf-open-btn").first.click()
        page.wait_for_selector("#wf-conn-tool-sel", timeout=5000)
        assert page.locator("#wf-conn-tool-sel option").count() >= 2, "Discovered MCP/API tools missing in workflow!"
        page.screenshot(path=str(SHOTS / "05_workflow_connected_tools.png"))

        # Parcours 4: Founder workspace
        page.click("#v12-env-founder")
        page.wait_for_selector("#f-eco-add", timeout=5000)

        # Parcours 5: Reload persistence check -> Configured connections still present
        print("STEP 5: Reload persistence", flush=True)
        page.reload(wait_until="networkidle")
        with page.expect_response(lambda r: "/api/workspace/resume-summary" in r.url):
            page.click("#v12-env-client")
        with page.expect_response(lambda r: "/api/v15/api-client/services" in r.url):
            page.click('#v12-nav .v12-nav-item[data-view="resources"]')
        page.click('.cc-tab[data-tab="configured"]')
        page.wait_for_function("document.getElementById('cc-tab-body').textContent.includes('API Service Externe')", timeout=5000)
        browser.close()
finally:
    lab_srv.shutdown()
    lab_srv.server_close()

assert not errors, f"Browser errors: {errors}"
print(f"PLAYWRIGHT_V15_OK: 5 real connectivity journeys verified, 0 errors, screenshots in {SHOTS}")
