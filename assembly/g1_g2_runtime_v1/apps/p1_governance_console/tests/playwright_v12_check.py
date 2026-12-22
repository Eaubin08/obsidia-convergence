"""Headless browser validation for V12 clean-sheet dual-environment UI (/v12)."""
from __future__ import annotations

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8421
SHOTS = Path(__file__).resolve().parents[1] / "docs" / "screenshots_v12"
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
    page.wait_for_selector("#v12-nav .v12-nav-item")
    assert page.locator("#v12-nav .v12-nav-item").count() == 5

    # Ensure CLIENT environment is active and settled
    with page.expect_response(lambda r: "/api/workspace/resume-summary" in r.url):
        page.click("#v12-env-client")
    page.wait_for_selector("#c-ob-org", timeout=5000)

    # 1. Client onboarding & natural goal
    page.fill("#c-ob-org", "Maison Obsidia Test")
    page.click("#c-ob-save")
    page.wait_for_function("document.getElementById('c-ob-status').textContent.includes('Maison Obsidia Test')", timeout=5000)
    page.fill("#c-goal-input", "Synchroniser mes commandes et ma facturation")
    page.click("#c-goal-btn")
    page.wait_for_selector("#c-goal-verdict .hold-banner", timeout=5000)
    page.screenshot(path=str(SHOTS / "01_client_home.png"))

    # 2. Organization interactive SVG chart
    page.click('#v12-nav .v12-nav-item[data-view="org"]')
    page.wait_for_selector("svg")
    page.screenshot(path=str(SHOTS / "02_client_org.png"))

    # 3. Resources & Universal Connection Center (catalog search, governance, lab test, custom tool)
    with page.expect_response(lambda r: "/api/v8/executors" in r.url):
        page.click('#v12-nav .v12-nav-item[data-view="resources"]')
    page.wait_for_selector("#cat-q")
    page.fill("#cat-q", "Shopify")
    page.locator(".cat-lab-btn").first.click()
    page.wait_for_selector("#v12-drawer.open", timeout=5000)
    page.click("#v12-drawer-close")
    page.wait_for_selector("#res-add-btn")
    page.fill("#res-tool", "Shopify Test")
    with page.expect_response(lambda r: "/api/v8/executors" in r.url):
        page.click("#res-add-btn")
    page.wait_for_function("document.getElementById('v12-stage').textContent.includes('Shopify Test')", timeout=5000)
    page.screenshot(path=str(SHOTS / "03_client_resources.png"))

    # 4 & 5. Operations, Process Canvas, 3-state verdict & HOLD
    page.click('#v12-nav .v12-nav-item[data-view="operations"]')
    page.wait_for_selector("#op-eval-btn")
    page.click("#op-eval-btn")
    page.wait_for_selector("#op-verdict-box .hold-banner", timeout=5000)
    page.screenshot(path=str(SHOTS / "04_client_operations.png"))

    # 6, 7 & 8. 4-way strategy compare, BUILD09 candidate, Governance & Proof drawer
    page.click('#v12-nav .v12-nav-item[data-view="optimize"]')
    page.wait_for_selector("#opt-compare-btn")
    page.click("#opt-compare-btn")
    page.wait_for_function("document.getElementById('opt-compare-out').textContent.includes('Réutiliser')", timeout=5000)
    page.wait_for_timeout(150)
    page.locator("#opt-b09-btn").click()
    page.wait_for_selector("#opt-b09-out .hold-banner", timeout=5000)
    page.screenshot(path=str(SHOTS / "05_client_optimize.png"))

    page.click("#v12-btn-drawer")
    page.wait_for_selector("#v12-drawer.open", timeout=5000)
    page.click("#v12-drawer-close")

    # 9. Founder environment & 5 workspaces
    page.click("#v12-env-founder")
    page.wait_for_selector("#f-eco-add", timeout=5000)
    assert page.locator("#v12-nav .v12-nav-item").count() == 5
    page.screenshot(path=str(SHOTS / "06_founder_ecosystem.png"))

    for v in ("campaigns", "reunification", "governance", "qualification"):
        page.click(f'#v12-nav .v12-nav-item[data-view="{v}"]')
        page.wait_for_selector("#v12-stage h1", timeout=5000)
        if v == "governance":
            page.click("#fg-b10-link")
            page.wait_for_function("document.getElementById('fg-b10-out').textContent.includes('CANDIDATE_LINKAGE_ONLY')", timeout=5000)
    page.screenshot(path=str(SHOTS / "07_founder_qualification.png"))

    # 10. Resume & restore CLIENT mode
    page.click("#v12-btn-resume")
    page.wait_for_selector("#v12-stage h1", timeout=5000)
    page.click("#v12-env-client")
    page.wait_for_selector("#c-goal-input", timeout=5000)
    browser.close()

assert not errors, f"Browser errors: {errors}"
print(f"PLAYWRIGHT_V12_OK: 10 journeys verified, 0 errors, screenshots in {SHOTS}")
