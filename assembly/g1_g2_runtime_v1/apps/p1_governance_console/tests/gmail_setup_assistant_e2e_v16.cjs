const { chromium } = require("../frontend_product/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");
const baseURL = process.env.P1_PRODUCT_URL || "http://127.0.0.1:8415/product/";
const evidenceDir = process.env.P1_PRODUCT_EVIDENCE || path.resolve(__dirname, "../../../../../docs/product-engineering/evidence/screenshots/gmail_vertical");
fs.mkdirSync(evidenceDir, { recursive: true });
(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
  try {
    await page.goto(baseURL, { waitUntil: "networkidle" });
    await page.getByRole("link", { name: "Connexions" }).click();
    await page.getByLabel("Rechercher une application").fill("Gmail");
    await page.getByRole("button", { name: /Connecter|Gérer/ }).click();
    const dialog = page.getByRole("dialog", { name: /Gmail/ });
    await dialog.getByText(/Google Cloud/).first().waitFor();
    await dialog.getByLabel("ID client OAuth Google").waitFor();
    await dialog.getByLabel(/Secret client OAuth/).waitFor();
    await dialog.getByRole("button", { name: /Continuer vers Google/ }).waitFor({ state: "hidden" });
    await page.screenshot({ path: path.join(evidenceDir, "gmail_setup_assistant.png"), fullPage: true });
    const connection = await page.evaluate(async () => (await fetch("/api/v16/gmail/connection?environment=CLIENT")).json());
    const caps = await page.evaluate(async () => (await fetch("/api/v16/gmail/capabilities?environment=CLIENT")).json());
    if (connection.connected || connection.client_secret_configured || caps.capabilities.length !== 0) throw new Error("Gmail incorrectly marked connected before OAuth consent");
    const result = { ok: true, setup_assistant_visible: true, exact_redirect_uri_shown: (await dialog.locator("code").innerText()).includes("/api/v16/gmail/oauth/callback"), no_secret_configured: !connection.client_secret_configured, no_account_authenticated: !connection.connected, capabilities_before_consent: caps.capabilities.length, external_authentication_performed: false };
    fs.writeFileSync(path.join(evidenceDir, "gmail_setup_assistant_result.json"), JSON.stringify(result, null, 2));
    process.stdout.write(JSON.stringify(result, null, 2) + "\n");
  } finally { await browser.close(); }
})().catch(error => { console.error(error.stack || error); process.exitCode = 1; });
