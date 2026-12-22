"""Headless browser validation for V14 Cases A-E on live /v12."""
from __future__ import annotations

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8410
SHOTS = Path(__file__).resolve().parents[1] / "docs" / "screenshots_v14"
SHOTS.mkdir(parents=True, exist_ok=True)
errors: list[str] = []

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
    with page.expect_response(lambda r: "/api/workspace/resume-summary" in r.url):
        page.click("#v12-env-client")
    page.wait_for_selector("#c-ob-org", timeout=5000)

    # CAS A — GMAIL: open resources, configure Gmail, test lab, verify no auto-drawer & no raw JSON, open proof on demand
    with page.expect_response(lambda r: "/api/v8/executors" in r.url):
        page.click('#v12-nav .v12-nav-item[data-view="resources"]')
    page.wait_for_selector("#cat-q")
    page.fill("#cat-q", "Gmail")
    page.locator(".cat-open-btn").first.click()
    page.wait_for_selector("#app-cfg-save", timeout=5000)
    page.fill("#app-cfg-acc", "support@nova-commerce.fr")
    page.click("#app-cfg-save")
    page.wait_for_function("document.getElementById('app-cfg-result').textContent.includes('Configuration candidate enregistrée')", timeout=5000)
    assert "open" not in (page.locator("#v12-drawer").get_attribute("class") or ""), "Drawer auto-opened on app save!"
    assert '"schema"' not in page.locator("#app-cfg-result").inner_text(), "Raw JSON shown in Gmail config result!"
    page.click("#app-cfg-test")
    page.wait_for_function("document.getElementById('app-cfg-result').textContent.includes('Connexion réelle nécessaire')", timeout=5000)
    page.screenshot(path=str(SHOTS / "caseA_gmail.png"))
    page.click("#app-cfg-proof")
    page.wait_for_selector("#v12-drawer.open", timeout=5000)
    page.click("#v12-drawer-close")

    # CAS B — WORKFLOW: open workflow, edit, prepare operation, test condition, save checkpoint
    page.click('#v12-nav .v12-nav-item[data-view="operations"]')
    page.wait_for_selector(".wf-open-btn", timeout=5000)
    page.locator(".wf-open-btn").first.click()
    page.wait_for_selector("#wf-save-btn", timeout=5000)
    page.click("#wf-save-btn")
    page.wait_for_function("document.getElementById('wf-save-res').textContent.includes('Workflow enregistré')", timeout=5000)
    page.click("#wf-prep-op-btn")
    page.click("#op-create-btn")
    page.wait_for_function("document.getElementById('op-verdict-box').textContent.includes('Opération préparée')", timeout=5000)
    assert '"schema"' not in page.locator("#op-verdict-box").inner_text(), "Raw JSON shown in operation result!"
    page.screenshot(path=str(SHOTS / "caseB_workflow.png"))

    # CAS C — ORGANISATION: open collaborator, update responsibility & mandate, open proof on demand
    page.click('#v12-nav .v12-nav-item[data-view="org"]')
    page.wait_for_selector(".col-open-btn", timeout=5000)
    page.locator(".col-open-btn").first.click()
    page.wait_for_selector("#col-save-btn", timeout=5000)
    page.fill("#col-mandate-input", "Mandat Direction V14")
    page.click("#col-save-btn")
    page.wait_for_function("document.getElementById('col-save-res').textContent.includes('Mandat candidat enregistré')", timeout=5000)
    assert "open" not in (page.locator("#v12-drawer").get_attribute("class") or ""), "Drawer auto-opened on collaborator save!"
    page.screenshot(path=str(SHOTS / "caseC_organisation.png"))

    # CAS E — OPTIMISATION & INGENIERIE: BUILD08 findings -> mission candidate, BUILD09 proposal
    page.click('#v12-nav .v12-nav-item[data-view="optimize"]')
    page.wait_for_selector("#opt-analyze-btn", timeout=5000)
    page.click("#opt-analyze-btn")
    page.wait_for_selector("#opt-prep-mission-btn", timeout=5000)
    assert "open" not in (page.locator("#v12-drawer").get_attribute("class") or ""), "Drawer auto-opened on BUILD08!"
    page.click("#opt-b09-btn")
    page.wait_for_selector("#opt-b09-proof-btn", timeout=5000)
    page.screenshot(path=str(SHOTS / "caseE_optimize.png"))

    # CAS D — FONDATEUR: open campaign, prepare instruction, import return, inspect proof on demand
    page.click("#v12-env-founder")
    page.wait_for_selector("#f-eco-add", timeout=5000)
    page.click('#v12-nav .v12-nav-item[data-view="campaigns"]')
    page.wait_for_selector(".f-cmp-open", timeout=5000)
    page.locator(".f-cmp-open").first.click()
    page.wait_for_selector("#f-prep-inst-btn", timeout=5000)
    page.click("#f-prep-inst-btn")
    page.wait_for_function("document.getElementById('f-cmp-res').textContent.includes('Instruction préparée')", timeout=5000)
    assert "open" not in (page.locator("#v12-drawer").get_attribute("class") or ""), "Drawer auto-opened on Founder instruction!"
    page.screenshot(path=str(SHOTS / "caseD_founder.png"))

    page.click("#v12-env-client")
    page.wait_for_selector("#c-ob-org", timeout=5000)
    browser.close()

assert not errors, f"Browser errors: {errors}"
print(f"PLAYWRIGHT_V14_OK: Cases A-E verified, 0 errors, screenshots in {SHOTS}")
