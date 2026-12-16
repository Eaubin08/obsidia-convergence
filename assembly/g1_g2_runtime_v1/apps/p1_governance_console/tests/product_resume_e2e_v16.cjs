const { chromium } = require("../frontend_product/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");
const baseURL = process.env.P1_PRODUCT_URL || "http://127.0.0.1:8414/product/";
const evidenceDir = process.env.P1_PRODUCT_EVIDENCE || path.resolve(__dirname, "../../../../../docs/product-engineering/evidence/screenshots");
const priorRun = JSON.parse(fs.readFileSync(path.join(evidenceDir, "product-e2e-results.json"), "utf8"));
fs.mkdirSync(evidenceDir, { recursive: true });
async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  const errors = [];
  page.on("pageerror", (error) => errors.push(error.message));
  try {
    await page.goto(baseURL, { waitUntil: "networkidle" });
    await page.getByRole("link", { name: "Connexions" }).click();
    await page.getByRole("tab", { name: "Mes connexions" }).click();
    await page.getByText("Laboratoire HTTP P1").first().waitFor();
    await page.getByText("MCP laboratoire P1").first().waitFor();
    await page.getByRole("tab", { name: /Outils locaux/ }).click();
    await page.getByText("Agent laboratoire candidat").waitFor();
    await page.getByRole("button", { name: "Fondateur" }).click();
    await page.getByText("Agent laboratoire candidat").waitFor({ state: "detached" });
    await page.getByRole("tab", { name: "Mes connexions" }).click();
    if (await page.getByText("Laboratoire HTTP P1").count()) throw new Error("Client API configuration leaked into Founder scope");
    if (await page.getByText("MCP laboratoire P1").count()) throw new Error("Client MCP configuration leaked into Founder scope");
    await page.getByRole("button", { name: "Client" }).click();
    await page.getByRole("link", { name: /Agents & ressources/ }).click();
    await page.getByText("Agent E2E laboratoire").waitFor();
    const assigned = page.getByLabel("API:Laboratoire HTTP P1/GET /health");
    if (!(await assigned.last().isChecked())) throw new Error("Agent API capability assignment was not restored");
    await page.getByRole("link", { name: "Processus" }).click();
    await page.getByLabel("Processus enregistré").selectOption({ label: "Processus laboratoire" });
    await page.getByLabel("Nom", { exact: true }).waitFor();
    await page.getByLabel("Nom", { exact: true }).inputValue().then((value) => { if (value !== "Processus laboratoire") throw new Error("Workflow name was not restored"); });
    await page.getByText("Lire état HTTP").first().waitFor();
    if (!(await page.getByLabel("Agent").inputValue())) throw new Error("Workflow agent assignment was not restored");
    await page.getByRole("link", { name: "Organisation" }).click();
    await page.getByText("Camille Laboratoire").waitFor();
    await page.getByRole("button", { name: "Fondateur" }).click();
    await page.getByRole("link", { name: /Projets & campagnes/ }).click();
    await page.getByText(priorRun.projectLabel).first().waitFor();
    await page.getByText(priorRun.campaignName).waitFor();
    await page.getByText(priorRun.missionId).first().waitFor();
    await page.screenshot({ path: path.join(evidenceDir, "product-restart-resume.png"), fullPage: true });
    if (errors.length) throw new Error(errors.join("\n"));
    const result = { ok: true, baseURL, afterBackendRestart: true, checks: ["saved API", "saved MCP", "client resource reference", "Client/Fondateur environment isolation", "agent and capability assignment", "workflow graph and agent assignment", "organization collaborator mandate candidate", "founder project", "campaign", "manual handoff return"], errors };
    fs.writeFileSync(path.join(evidenceDir, "product-e2e-resume-results.json"), JSON.stringify(result, null, 2));
    process.stdout.write(JSON.stringify(result, null, 2) + "\n");
  } catch (error) {
    await page.screenshot({ path: path.join(evidenceDir, "product-resume-failure.png"), fullPage: true }).catch(() => {});
    fs.writeFileSync(path.join(evidenceDir, "product-e2e-resume-results.json"), JSON.stringify({ ok: false, error: String(error), errors }, null, 2));
    throw error;
  } finally { await browser.close(); }
}
main().catch((error) => { process.stderr.write(`${error.stack || error}\n`); process.exitCode = 1; });
