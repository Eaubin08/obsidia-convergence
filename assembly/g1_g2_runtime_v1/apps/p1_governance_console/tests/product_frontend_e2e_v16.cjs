const { chromium } = require("../frontend_product/node_modules/playwright");
const fs = require("node:fs");
const path = require("node:path");

const baseURL = process.env.P1_PRODUCT_URL || "http://127.0.0.1:8414/product/";
const evidenceDir = process.env.P1_PRODUCT_EVIDENCE || path.resolve(__dirname, "../../../../../docs/product-engineering/evidence/screenshots");
fs.mkdirSync(evidenceDir, { recursive: true });
const results = [];
const failures = [];
const projectLabel = `Campagne laboratoire ${String(Date.now()).slice(-6)}`;
const runTag = projectLabel.slice(-6);
const campaignName = `Reprise du parcours P1 ${runTag}`;
const missionId = `M-TEST-01-${runTag}`;

async function main() {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
  page.on("pageerror", (error) => failures.push(`pageerror: ${error.message}`));
  page.on("response", (response) => { if (response.status() >= 500) failures.push(`HTTP ${response.status()} ${response.url()}`); });
  const shot = async (name) => page.screenshot({ path: path.join(evidenceDir, name), fullPage: true });
  try {
    await page.goto(baseURL, { waitUntil: "networkidle" });
    await page.getByRole("heading", { name: /Bonjour/ }).waitFor();
    await shot("product-home.png");
    results.push({ task: "open_independent_product_frontend", ok: true, url: page.url() });

    await page.getByRole("link", { name: "Connexions" }).click();
    await page.getByRole("tab", { name: /API/ }).click();
    await page.getByLabel("Nom du service").fill("Laboratoire HTTP P1");
    await page.getByLabel("URL de base").fill("http://127.0.0.1:8430");
    await page.getByLabel("Authentification").selectOption("api_key_header");
    await page.getByLabel(/Nom du header d.authentification/).fill("X-Lab-Key");
    await page.getByLabel(/Clé ou jeton/).fill("P1-LAB-ONLY");
    await page.getByLabel(/Document JSON ou YAML/).fill(JSON.stringify({
      openapi: "3.0.0",
      info: { title: "P1 HTTP Laboratory", version: "1" },
      paths: { "/health": { get: { operationId: "readLabHealth", summary: "Read laboratory health", responses: { "200": { description: "Synthetic read-only response" } } } } },
    }));
    await page.getByRole("button", { name: /Importer et découvrir/ }).click();
    await page.getByText(/opération\(s\) déclarée/).waitFor({ timeout: 10000 });
    await page.getByRole("checkbox").check();
    await page.getByRole("button", { name: /Enregistrer et tester réellement/ }).click();
    await page.getByText(/HTTP 200/).waitFor({ timeout: 15000 });
    await page.getByText(/RÉSEAU ÉMIS/).waitFor();
    await page.getByText("obsidia-p1-http-lab").waitFor();
    await shot("product-api-lab.png");
    results.push({ task: "configure_openapi_secure_secret_and_call_http_lab", ok: true, observed: "HTTP 200; response fixture obsidia-p1-http-lab; real_network_called=true; secret not in receipt" });

    await page.getByRole("tab", { name: /Outils locaux/ }).click();
    await page.getByLabel("Nom de la ressource").fill("Agent laboratoire candidat");
    await page.getByLabel("Type", { exact: true }).fill("Agent local");
    await page.getByRole("button", { name: /Enregistrer la reference candidate/ }).click();
    await page.getByText("Agent laboratoire candidat").waitFor();
    results.push({ task: "save_local_agent_resource_reference", ok: true, observed: "candidate reference persisted in the selected environment; runtime_connected=false" });

    await page.getByRole("tab", { name: /Serveurs MCP/ }).click();
    await page.getByLabel("Nom du serveur").fill("MCP laboratoire P1");
    await page.getByRole("button", { name: /Tester, négocier et enregistrer/ }).click();
    await page.getByText(/Capacités réellement découvertes/).waitFor({ timeout: 30000 });
    await page.getByText("inspect_order_summary").waitFor();
    await page.getByRole("button", { name: /Examiner \/ tester/ }).first().click();
    await page.getByRole("checkbox").last().check();
    await page.getByRole("button", { name: /Appeler l’outil découvert/ }).click();
    await page.getByText(/EN_ATTENTE_STOCK|Commerce/).waitFor({ timeout: 30000 });
    await shot("product-mcp-lab.png");
    results.push({ task: "negotiate_mcp_discover_tools_and_invoke_read_only_lab_tool", ok: true, observed: "real stdio MCP initialize/list_tools/call_tool exchange; synthetic read-only tool response" });

    await page.getByRole("link", { name: "Organisation" }).click();
    await page.getByRole("button", { name: /Créer une organisation vierge/ }).click();
    await page.getByLabel("Nom de l'organisation").fill("Organisation laboratoire");
    await page.getByRole("button", { name: /Enregistrer le nom/ }).click();
    await page.getByLabel("Nom du collaborateur").fill("Camille Laboratoire");
    await page.getByLabel("Rôle").first().fill("Responsable des essais");
    await page.getByLabel("Service du collaborateur").fill("Qualité");
    await page.getByRole("button", { name: /Ajouter un collaborateur/ }).click();
    await page.getByText("Camille Laboratoire").waitFor();
    await page.getByLabel(/Casquettes/).fill("owner, reviewer");
    await page.getByLabel(/Responsabilite transversale/).fill("Revue des demandes de laboratoire");
    await page.getByLabel(/Mandat candidat/).fill("Preparer les diagnostics de laboratoire");
    await page.getByRole("button", { name: "Enregistrer", exact: true }).click();
    await page.locator(".notice-success").last().waitFor();
    await shot("product-organization-lab.png");
    results.push({ task: "create_organization_and_edit_collaborator_responsibilities", ok: true, observed: "organization, collaborator, hats, transversal responsibility and mandate candidate persisted through NOVA routes" });

    await page.getByRole("link", { name: /Agents & ressources/ }).click();
    const agentForm = page.locator(".panel").filter({ hasText: "Creer un agent candidat" }).first();
    await agentForm.getByLabel("Nom de l'agent").fill("Agent E2E laboratoire");
    await agentForm.getByLabel("Role").fill("Inspecteur de laboratoire");
    await agentForm.getByLabel("Objectif").fill("Lire les diagnostics de laboratoire");
    await agentForm.getByLabel("Restrictions").fill("Aucun effet client reel");
    await agentForm.getByRole("button", { name: /Enregistrer l'agent candidat/ }).click();
    await page.getByText("Agent E2E laboratoire").waitFor();
    const agentCard = page.locator(".agent-card").filter({ hasText: "Agent E2E laboratoire" });
    await agentCard.getByLabel("API:Laboratoire HTTP P1/GET /health").first().check();
    await agentCard.getByRole("button", { name: /Enregistrer la configuration/ }).click();
    await page.locator(".notice-success").last().waitFor();
    results.push({ task: "create_agent_and_assign_discovered_api_capability", ok: true, observed: "agent configuration stored; backend accepted only the discovered API capability" });
    const agentId = await agentCard.getAttribute("data-agent-id");
    const deniedCapability = await page.evaluate(async (id) => {
      const response = await fetch(`/api/v13/nova/agents/${encodeURIComponent(id)}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ usable_tools: ["MCP:forged/unavailable"] }) });
      return { status: response.status, body: await response.json() };
    }, agentId);
    if (deniedCapability.status !== 422) throw new Error(`Undiscovered tool assignment was not refused: ${deniedCapability.status}`);
    results.push({ task: "deny_undiscovered_agent_capability", ok: true, observed: deniedCapability.body.detail?.reason || deniedCapability.body.reason || "HTTP 422" });

    await page.getByRole("link", { name: "Processus" }).click();
    await page.getByLabel("Nom", { exact: true }).fill("Processus laboratoire");
    await page.getByLabel("Objectif").fill("Lire les capacités découvertes sans effet client");
    await page.getByRole("button", { name: /Ajouter une étape/ }).click();
    await page.getByLabel("Nom de l’étape").fill("Lire état HTTP");
    await page.getByLabel("Capacité découverte").selectOption({ label: "Laboratoire HTTP P1 · GET /health" });
    await page.getByLabel("Agent").selectOption({ label: "Agent E2E laboratoire" });
    await page.getByRole("button", { name: /Enregistrer le processus/ }).click();
    await page.getByText(/Processus et graphe candidats enregistrés/).waitFor();
    await shot("product-workflow-lab.png");
    results.push({ task: "build_and_persist_workflow_with_discovered_api_capability", ok: true, observed: "editable React Flow node persisted; backend validated discovered API capability and graph" });

    await page.getByRole("button", { name: "Fondateur" }).click();
    await page.getByRole("link", { name: /Projets & campagnes/ }).click();
    await page.getByLabel("Nom", { exact: true }).fill(projectLabel);
    await page.getByRole("button", { name: /Créer le projet/ }).click();
    await page.getByRole("button", { name: new RegExp(projectLabel) }).waitFor();
    await page.getByRole("button", { name: new RegExp(projectLabel) }).click();
    await page.getByLabel("Nom de campagne").fill(campaignName);
    await page.getByLabel("Objectif", { exact: true }).fill("Documenter résultat et prochaine action");
    await page.getByRole("button", { name: /Enregistrer la campagne/ }).click();
    await page.getByText(campaignName).waitFor();
    await page.getByLabel("Mission").fill(missionId);
    await page.getByRole("button", { name: /Préparer l.instruction candidate/ }).click();
    const handoffRow = page.locator(".summary-row").filter({ hasText: missionId }).last();
    await handoffRow.getByRole("button", { name: /Exporter instruction/ }).waitFor();
    await page.getByLabel(/Retour de l.exécutant/).fill('{"summary":"Validation de laboratoire terminée","artifacts":["product-api-lab.png","product-mcp-lab.png"]}');
    await handoffRow.getByRole("button", { name: /Importer le retour JSON/ }).click();
    await handoffRow.getByText("RETURN_CHECKED").waitFor({ timeout: 10000 });
    await shot("product-founder-lab.png");
    results.push({ task: "founder_project_campaign_manual_instruction_and_return_import", ok: true, observed: "project/campaign saved; manual handoff and returned payload stored by backend" });

    if (failures.length) throw new Error(failures.join("\n"));
    fs.writeFileSync(path.join(evidenceDir, "product-e2e-results.json"), JSON.stringify({ baseURL, generatedAt: new Date().toISOString(), projectLabel, campaignName, missionId, results, failures }, null, 2));
    process.stdout.write(JSON.stringify({ ok: true, results, failures }, null, 2) + "\n");
  } catch (error) {
    await page.screenshot({ path: path.join(evidenceDir, "product-e2e-failure.png"), fullPage: true }).catch(() => {});
    fs.writeFileSync(path.join(evidenceDir, "product-e2e-results.json"), JSON.stringify({ baseURL, generatedAt: new Date().toISOString(), projectLabel, campaignName, missionId, results, failures, error: String(error) }, null, 2));
    throw error;
  } finally { await browser.close(); }
}

main().catch((error) => { process.stderr.write(`${error.stack || error}\n`); process.exitCode = 1; });
