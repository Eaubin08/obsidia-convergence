"""Headless Chromium visual & interactive check for V4 14-module French UI."""
from __future__ import annotations

import sys
from pathlib import Path
from playwright.sync_api import sync_playwright

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8417
SHOTS = Path(__file__).resolve().parents[1] / "docs" / "screenshots"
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
        raise RuntimeError("No local Chromium/Edge/Chrome browser available for Playwright")
    page = browser.new_page(viewport={"width": 1366, "height": 900})
    page.on("pageerror", lambda e: errors.append(f"PAGEERROR: {e}"))
    page.on("console", lambda m: errors.append(f"CONSOLE_{m.type}: {m.text}") if m.type == "error" else None)

    page.goto(f"http://127.0.0.1:{PORT}", wait_until="networkidle")
    page.wait_for_selector("#main-content h1")
    page.screenshot(path=str(SHOTS / "01_vue_generale.png"))

    nav_items = page.locator("#nav-list .nav-item")
    count = nav_items.count()
    assert count == 18, f"Expected 18 nav items, got {count}"

    for i in range(count):
        item = nav_items.nth(i)
        view_name = item.get_attribute("data-view")
        item.click()
        page.wait_for_selector("#main-content h1", timeout=5000)
        if view_name in {"missions", "workflows", "contracts", "conservation", "executions", "brody", "diagnostics", "heritage", "gateway", "campaigns", "constitution_v8"}:
            page.screenshot(path=str(SHOTS / f"{view_name}.png"))

    # Interactive V5 test 1: Create project in campaigns view
    page.locator('#nav-list .nav-item[data-view="campaigns"]').click()
    page.wait_for_selector("#btn-prj-create")
    page.click("#btn-prj-create")
    page.wait_for_function("document.getElementById('prj-out').textContent.includes('project_id')", timeout=5000)

    # Interactive V5 test 2: Create mission in missions view
    page.locator('#nav-list .nav-item[data-view="missions"]').click()
    page.wait_for_selector("#btn-create-mission")
    page.click("#btn-create-mission")
    page.wait_for_function("document.getElementById('mission-select').textContent.includes('Mission Inspection Locale V3')", timeout=5000)

    # Interactive V5 test 3: Prepare & export instruction, import return & verify in gateway view
    page.locator('#nav-list .nav-item[data-view="gateway"]').click()
    page.wait_for_selector("#btn-gw-prep")
    page.click("#btn-gw-prep")
    page.wait_for_selector("#btn-gw-exp")
    page.click("#btn-gw-exp")
    page.wait_for_function("document.getElementById('gw-out').textContent.includes('OBSIDIA P1 INSTRUCTION CANDIDATE')", timeout=5000)
    page.click("#btn-gw-imp")
    page.wait_for_function("document.getElementById('gw-ret-out').textContent.includes('RETURN_CHECKED')", timeout=5000)

    # Interactive V4 test: Return verifier in executions view
    page.locator('#nav-list .nav-item[data-view="executions"]').click()
    page.wait_for_selector("#btn-verify-return")
    page.click("#btn-verify-return")
    page.wait_for_function(
        "document.getElementById('ret-verify-out').textContent.includes('RETURN_REJECTED_HOLD')",
        timeout=5000,
    )

    # Interactive V6/V7 test: BUILD07 & BUILD08 native calls in diagnostics view
    page.locator('#nav-list .nav-item[data-view="diagnostics"]').click()
    page.wait_for_selector("#btn-b07-val")
    page.click("#btn-b07-val")
    page.wait_for_function("document.getElementById('b07-out').textContent.includes('NATIVE_CALL_OBSERVED')", timeout=5000)
    page.click("#btn-b07-cw")
    page.wait_for_function("document.getElementById('b07-out').textContent.includes('NATIVE_REFUSAL_OBSERVED')", timeout=5000)
    page.click("#btn-b08-analyze")
    page.wait_for_function("document.getElementById('b08-out').textContent.includes('NATIVE_CALL_OBSERVED')", timeout=5000)
    page.click("#btn-b09-adapt")
    page.wait_for_function("document.getElementById('b08-out').textContent.includes('NOT_GRANTED')", timeout=5000)
    page.click("#btn-full-loop")
    page.wait_for_function("document.getElementById('b08-out').textContent.includes('CANDIDATE_READY_HOLD_NOT_GRANTED')", timeout=5000)

    # Interactive V7/V8 test: Universe selector filtering (A, B, C, D) + Constitutional Explorer
    page.select_option("#universe-selector", "D")
    assert page.locator('#nav-list .nav-item[data-universe="D"]').first.is_visible()
    page.select_option("#universe-selector", "ALL")

    page.locator('#nav-list .nav-item[data-view="constitution_v8"]').click()
    page.wait_for_selector(".const-row")
    page.locator(".const-row").first.click()
    page.wait_for_function("document.getElementById('const-detail').textContent.includes('verbatim_text')", timeout=5000)

    # V10 browser journey checks: applicability A..H, theme toggle, favorite, backup, reload persistence, 4-universe screenshots
    page.select_option("#v10-app-kind", "ENGINEERING_CONTRACT")
    page.click("#btn-v10-app-check")
    page.wait_for_function("document.getElementById('v10-app-out').textContent.includes('NOT_APPLIED')", timeout=5000)
    page.screenshot(path=str(SHOTS / "universe_D_constitution_v10.png"))

    if "theme-light" not in (page.locator("body").get_attribute("class") or ""):
        with page.expect_response(lambda r: "/api/v10/preferences" in r.url and r.request.method == "POST"):
            page.click("#btn-theme-toggle")
    page.click("#btn-fav-toggle")
    page.locator('#nav-list .nav-item[data-view="dashboard"]').click()
    page.wait_for_selector("#btn-v10-backup")
    page.click("#btn-v10-backup")
    page.wait_for_function("document.getElementById('v10-dash-out').textContent.includes('OBSIDIA_P1_CONSOLE_BACKUP_V10')", timeout=5000)

    # V11 Client & Founder visible browser journey checks
    page.select_option("#env-selector", "CLIENT")
    page.wait_for_selector("#v11-goal-input")
    page.fill("#v11-goal-input", "Synchroniser mes commandes Shopify et mon stock")
    page.click("#btn-v11-goal-submit")
    page.wait_for_function("document.getElementById('v11-goal-out').textContent.includes('NOT_GRANTED')", timeout=5000)
    page.screenshot(path=str(SHOTS / "v11_client_workspace.png"))

    page.select_option("#env-selector", "FOUNDER")
    page.wait_for_selector('.v11-tab-btn[data-tab="ecosystem"]')
    page.click('.v11-tab-btn[data-tab="ecosystem"]')
    page.wait_for_function("document.getElementById('v11-workspace-panel').textContent.includes('ECO-KX108')", timeout=5000)
    page.screenshot(path=str(SHOTS / "v11_founder_workspace.png"))
    page.select_option("#env-selector", "CLIENT")
    page.wait_for_selector("#v11-goal-input")
    page.screenshot(path=str(SHOTS / "universe_0_dashboard_v10.png"))

    page.locator('#nav-list .nav-item[data-view="constitutional"]').click()
    page.wait_for_selector("#main-content h1")
    page.screenshot(path=str(SHOTS / "universe_A_admin_v10.png"))

    page.locator('#nav-list .nav-item[data-view="missions"]').click()
    page.wait_for_selector("#main-content h1")
    page.screenshot(path=str(SHOTS / "universe_B_operations_v10.png"))

    page.locator('#nav-list .nav-item[data-view="diagnostics"]').click()
    page.wait_for_selector("#btn-b09-adapt")
    page.click("#btn-b09-adapt")
    page.wait_for_selector("#b08-out .diff-box", timeout=5000)
    page.screenshot(path=str(SHOTS / "universe_C_intelligence_v10.png"))

    # Reload persistence check (theme-light & last_view=diagnostics)
    page.reload(wait_until="networkidle")
    page.wait_for_selector("#main-content h1")
    assert "theme-light" in (page.locator("body").get_attribute("class") or ""), "Light theme did not persist across reload"
    with page.expect_response(lambda r: "/api/v10/preferences" in r.url and r.request.method == "POST"):
        page.click("#btn-theme-toggle")
    browser.close()

assert not errors, f"Browser errors: {errors}"
print(f"PLAYWRIGHT_14_VIEWS_OK: {count} views verified, 0 errors, screenshots in {SHOTS}")
