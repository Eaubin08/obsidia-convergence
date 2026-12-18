const { chromium } = require("../frontend_product/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");
const baseURL = process.env.P1_PRODUCT_URL || "http://127.0.0.1:8415/product/";
const evidenceDir = process.env.P1_PRODUCT_EVIDENCE || path.resolve(__dirname, "../../../../../docs/product-engineering/evidence/screenshots/gmail_vertical");
fs.mkdirSync(evidenceDir, { recursive: true });
(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1100 } });
  await page.addInitScript(() => localStorage.setItem("obsidia.product.menu", "classic"));
  try {
    await page.goto(baseURL, { waitUntil: "networkidle" });
    await page.getByRole("link", { name: "Connexions" }).click();
    await page.getByLabel("Rechercher une application").fill("Gmail");
    await page.getByRole("button", { name: /Connecter|Gérer/ }).click();
    const dialog = page.getByRole("dialog", { name: /Gmail/ });
    await dialog.getByText(/Activer l’API Gmail/).waitFor();
    await dialog.getByText("Choisir le fichier JSON").waitFor();
    if (await dialog.getByRole("button", { name: /Continuer avec Google/ }).isEnabled()) throw new Error("Google consent offered before any client configuration");
    await page.screenshot({ path: path.join(evidenceDir, "gmail_setup_assistant.png"), fullPage: true });
    const connection = await page.evaluate(async () => (await fetch("/api/v16/gmail/connection?environment=CLIENT")).json());
    const caps = await page.evaluate(async () => (await fetch("/api/v16/gmail/capabilities?environment=CLIENT")).json());
    if (connection.connected || connection.client_secret_configured || caps.capabilities.length !== 0) throw new Error("Gmail incorrectly marked connected before OAuth consent");
    const result = { ok: true, setup_assistant_visible: true, exact_redirect_uri_shown: (await dialog.locator("code").innerText()).includes("/api/v16/gmail/oauth/callback"), no_secret_configured: !connection.client_secret_configured, no_account_authenticated: !connection.connected, capabilities_before_consent: caps.capabilities.length, external_authentication_performed: false };
    fs.writeFileSync(path.join(evidenceDir, "gmail_setup_assistant_result.json"), JSON.stringify(result, null, 2));
    // Import d'un fichier Google synthétique : enregistrement automatique, aucun compte connecté.
    const synthetic = { web: { client_id: "synthetic-e2e-000.apps.googleusercontent.com", client_secret: "SYNTHETIC-SECRET-E2E-0000000000", redirect_uris: [] } };
    await dialog.locator('input[type="file"]').setInputFiles({ name: "client_secret_synthetic.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(synthetic)) });
    await dialog.getByText("Fichier Google enregistré").first().waitFor({ timeout: 15000 });
    await dialog.getByRole("button", { name: /Continuer avec Google/ }).waitFor();
    if (!(await dialog.getByRole("button", { name: /Continuer avec Google/ }).isEnabled())) throw new Error("Continue button stayed disabled after a valid import");
    const after = await page.evaluate(async () => (await fetch("/api/v16/gmail/connection?environment=CLIENT")).json());
    if (!after.configured || !after.client_secret_configured || after.connected) throw new Error("Imported config not persisted fail-closed");
    if (JSON.stringify(after).includes("SYNTHETIC-SECRET-E2E")) throw new Error("Secret leaked to the browser");
    await page.screenshot({ path: path.join(evidenceDir, "gmail_import_result.png"), fullPage: true });
    result.synthetic_import_saved_without_connecting = true;
    // Remplacement par un autre client Google (nouveau projet) tant que rien n'est connecté.
    await dialog.getByRole("button", { name: "Remplacer par un autre fichier" }).click();
    const second = { web: { client_id: "synthetic-e2e-111.apps.googleusercontent.com", client_secret: "SYNTHETIC-SECRET-E2E-1111111111", redirect_uris: [] } };
    await dialog.locator('input[type="file"]').setInputFiles({ name: "client_secret_synthetic_2.json", mimeType: "application/json", buffer: Buffer.from(JSON.stringify(second)) });
    await dialog.getByText("Fichier Google enregistré").first().waitFor({ timeout: 15000 });
    const replaced = await page.evaluate(async () => (await fetch("/api/v16/gmail/connection?environment=CLIENT")).json());
    if (replaced.client_id !== "synthetic-e2e-111.apps.googleusercontent.com" || replaced.connected) throw new Error("Google client was not replaced");
    result.synthetic_client_replaced = true;
    process.stdout.write(JSON.stringify(result, null, 2) + "\n");
  } finally { await browser.close(); }
})().catch(error => { console.error(error.stack || error); process.exitCode = 1; });
