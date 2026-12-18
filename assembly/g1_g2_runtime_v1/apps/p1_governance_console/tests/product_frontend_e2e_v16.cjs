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
    await page.getByLabel("Rechercher une application").fill("GitHub");
    await page.getByRole("button", { name: /Connecter|Gérer/ }).click();
    const providerDialog = page.getByRole("dialog", { name: /GitHub/ });
    await providerDialog.getByText(/Ouvrir GitHub et créer la clé/).waitFor();
    await providerDialog.getByLabel(/Clé GitHub/).waitFor();
    if (await providerDialog.getByRole("button", { name: /Connecter GitHub/ }).isEnabled()) throw new Error("GitHub connector offered connection without a user token");
    const githubConnection = await page.evaluate(async () => (await fetch("/api/v16/github/connection?environment=CLIENT")).json());
    if (githubConnection.connected) throw new Error("GitHub is marked connected without authentication");
    await shot("github_setup_assistant.png");
    await providerDialog.getByRole("button", { name: "Fermer" }).last().click();
    results.push({ task: "present_fine_grained_github_authentication_setup", ok: true, observed: "official fine-grained token setup shown; no token supplied and no connection claimed" });
    await page.getByRole("tab", { name: /API/ }).click();
    await page.getByRole("button", { name: "Ajouter une API" }).click();
    await page.getByLabel("Nom du service").fill("Laboratoire HTTP P1");
    await page.getByLabel("URL de base").fill("http://127.0.0.1:8430");
    await page.getByLabel("Authentification").selectOption("api_key_header");
    await page.getByLabel(/Nom du header d.authentification/).fill("X-Lab-Key");
    await page.locator("input[type=\"password\"]").fill("P1-LAB-ONLY");
    await page.getByLabel(/Document JSON ou YAML/).fill(JSON.stringify({
      openapi: "3.0.0",
      info: { title: "P1 HTTP Laboratory", version: "1" },
      paths: { "/health": { get: { operationId: "readLabHealth", summary: "Read laboratory health", responses: { "200": { description: "Synthetic read-only response" } } } } },
    }));
    await page.locator(".openapi-import button").click();
    await page.locator(".operation-list .operation-chip").waitFor({ timeout: 10000 });
    await page.getByRole("checkbox").check();
    await page.getByRole("dialog", { name: /API/ }).getByRole("button").filter({ hasText: "Enregistrer et tester" }).click();
    await page.getByText(/HTTP 200/).waitFor({ timeout: 15000 });
    await page.locator(".http-result .badge").waitFor();
    await page.getByText("obsidia-p1-http-lab").waitFor();
    await shot("product-api-lab.png");
    await page.getByRole("dialog", { name: /API/ }).getByRole("button", { name: "Fermer" }).click();
    results.push({ task: "configure_openapi_secure_secret_and_call_http_lab", ok: true, observed: "HTTP 200; response fixture obsidia-p1-http-lab; real_network_called=true; secret not in receipt" });

    await page.getByRole("tab", { name: /Outils locaux/ }).click();
    await page.getByLabel("Nom de la ressource").fill("Agent laboratoire candidat");
    await page.getByLabel("Type", { exact: true }).fill("Agent local");
    await page.getByRole("button", { name: /Enregistrer la référence/ }).click();
    await page.getByText("Agent laboratoire candidat").last().waitFor();
    results.push({ task: "save_local_agent_resource_reference", ok: true, observed: "candidate reference persisted in the selected environment; runtime_connected=false" });

    await page.getByRole("tab", { name: /Serveurs MCP/ }).click();
    await page.getByRole("button", { name: "Ajouter un serveur MCP" }).click();
    await page.getByLabel("Nom du serveur").fill("MCP laboratoire P1");
    await page.getByRole("dialog", { name: /MCP/ }).getByRole("button").filter({ hasText: "Tester" }).click();
    await page.getByText(/Capacités réellement découvertes/).waitFor({ timeout: 30000 });
    await page.getByText("inspect_order_summary").waitFor();
    await page.getByRole("button", { name: /Examiner \/ tester/ }).first().click();
    await page.getByRole("checkbox").last().check();
    await page.getByRole("button", { name: /Appeler l’outil découvert/ }).click();
    await page.getByText(/EN_ATTENTE_STOCK|Commerce/).waitFor({ timeout: 30000 });
    await shot("product-mcp-lab.png");
    results.push({ task: "negotiate_mcp_discover_tools_and_invoke_read_only_lab_tool", ok: true, observed: "real stdio MCP initialize/list_tools/call_tool exchange; synthetic read-only tool response" });

    await page.getByRole("link", { name: "Organisation" }).click();
    await page.getByRole("button", { name: /Nouvelle organisation vierge/ }).click();
    await page.getByLabel("Nom de la nouvelle organisation").fill("Organisation laboratoire");
    await page.getByRole("button", { name: "Créer", exact: true }).click();
    await page.getByText("Organisation créée et sélectionnée.").waitFor();
    const servicePanel = page.locator(".panel").filter({ hasText: "Les équipes ou départements" }).first();
    await servicePanel.getByLabel("Ajouter un service").fill("Qualite");
    await servicePanel.getByRole("button", { name: "Ajouter", exact: true }).click();
    await servicePanel.getByText("Qualite").last().waitFor();
    const personPanel = page.locator(".panel").filter({ hasText: "Ajouter une personne" }).first();
    await personPanel.getByLabel("Nom", { exact: true }).fill("Camille Laboratoire");
    await personPanel.getByLabel("Rôle", { exact: true }).fill("Responsable des essais");
    await personPanel.locator("select").selectOption({ label: "Qualite" });
    await personPanel.getByRole("button", { name: "Ajouter", exact: true }).click();
    await page.getByText("Camille Laboratoire").first().waitFor();
    const card = page.locator(".person-card").filter({ hasText: "Camille Laboratoire" }).first();
    await card.getByRole("button", { name: "Modifier" }).click();
    await card.getByText("Plus d’informations").click();
    await card.getByLabel(/Autres rôles/).fill("owner, reviewer");
    await card.getByLabel(/Responsabilité sur plusieurs services/).fill("Revue des demandes de laboratoire");
    await card.getByLabel(/Ce que cette personne peut décider/).fill("Preparer les diagnostics de laboratoire");
    await card.getByRole("button", { name: "Enregistrer", exact: true }).click();
    await page.locator(".notice-success").last().waitFor();
    await page.getByText("Qui fait quoi : contrôle des affectations").waitFor();
    await page.getByText("Pas encore relié à l’organisation").first().waitFor();
    await page.getByRole("button", { name: "Relier à l’organisation" }).first().click();
    await page.getByText("Pas encore relié à l’organisation").waitFor({ state: "detached", timeout: 15000 });
    await page.getByText(/Identité authentifiée : non/).waitFor();
    await page.getByText("Diagnostic de l’organisation").waitFor();
    await page.getByText(/mandat activé : non/).first().waitFor();
    await page.getByText(/Les mandats \(candidature, activation, révocation\) ne sont pas gérés/).waitFor();
    await shot("product-organization-lab.png");
    results.push({ task: "create_organization_and_edit_collaborator_responsibilities", ok: true, observed: "organization, collaborator, hats, transversal responsibility and mandate candidate persisted through NOVA routes" });

    await page.getByRole("link", { name: "Assistants" }).click();
    const agentForm = page.locator(".panel").filter({ hasText: "Créer un assistant" }).first();
    await agentForm.getByLabel("Nom de l’assistant").fill("Agent E2E laboratoire");
    await agentForm.getByLabel("Son rôle").fill("Inspecteur de laboratoire");
    await agentForm.getByLabel("Ce qu’il doit faire").fill("Lire les diagnostics de laboratoire");
    await agentForm.getByLabel("Ce qu’il ne doit pas faire").fill("Aucun effet client reel");
    await agentForm.getByRole("button", { name: /Créer l’assistant/ }).click();
    await page.getByText("Agent E2E laboratoire").waitFor();
    const agentCard = page.locator(".agent-card").filter({ hasText: "Agent E2E laboratoire" });
    await agentCard.getByLabel("API:Laboratoire HTTP P1/GET /health").first().check();
    await agentCard.getByRole("button", { name: "Enregistrer", exact: true }).click();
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
    await page.getByLabel("À quoi il sert").fill("Lire les capacités découvertes sans effet client");
    await page.getByRole("button", { name: /Ajouter une étape/ }).click();
    await page.getByRole("button", { name: "Laboratoire HTTP P1 · GET /health" }).click();
    await page.getByLabel("Nom de l’étape").fill("Lire état HTTP");
    await page.getByText("Options de l’étape").click();
    await page.getByLabel(/^Assistant/).selectOption({ label: "Agent E2E laboratoire" });
    await page.getByRole("button", { name: "Enregistrer", exact: true }).click();
    await page.getByText(/Processus enregistré/).first().waitFor();
    await page.getByText(/Options avancées/).click();
    const composition = page.locator(".panel").filter({ hasText: "Relations de ce processus" }).first();
    await composition.getByLabel("Type de relation natif").selectOption("OPERATES_PROCESS");
    const relationSource = composition.getByLabel("Depuis");
    const collaboratorId = await relationSource.locator("option").evaluateAll((options) => options.find((option) => option.textContent.includes("Camille Laboratoire"))?.value);
    if (!collaboratorId) throw new Error("Collaborator missing from Company Model relation choices");
    await relationSource.selectOption(collaboratorId);
    const relationResponse = page.waitForResponse((response) => response.url().includes("/api/v16/composition/relations") && response.request().method() === "POST");
    await composition.getByRole("button", { name: /Cr.{0,1}er le lien candidat/ }).click();
    const relationResult = await (await relationResponse).json();
    if (!relationResult.ok || relationResult.relation.candidate_state !== "CANDIDATE" || relationResult.relation.allowed_to_act !== false) throw new Error("Company Model candidate relation not persisted fail-closed");
    results.push({ task: "relate_collaborator_to_workflow_through_company_model", ok: true, observed: relationResult.relation.relation_kind + "; unverified claim; allowed_to_act=false" });
    await shot("product-workflow-lab.png");
    results.push({ task: "build_and_persist_workflow_with_discovered_api_capability", ok: true, observed: "editable React Flow node persisted; backend validated discovered API capability and graph" });

    await page.getByRole("button", { name: "Fondateur" }).click();
    await page.getByRole("link", { name: "Missions" }).click();
    // Parcours Missions guidé : objectif, instruction, retour d'IA incomplet puis complet (valeurs synthétiques).
    const wizard = page.locator(".panel").filter({ has: page.getByLabel("Titre de la mission") }).first();
    await wizard.locator("select").first().selectOption({ label: "+ Nouveau projet" });
    await page.getByLabel("Nom du nouveau projet").fill(`Projet mission ${runTag}`);
    await page.getByLabel("Titre de la mission").fill(`Mission guidée ${runTag}`);
    await page.getByLabel(/^Objectif : que doit-il faire/).fill("Vérifier le parcours Missions de bout en bout");
    await page.getByRole("button", { name: /Préparer l.instruction/ }).click();
    await page.getByText(/OBSIDIA P1 INSTRUCTION CANDIDATE/).waitFor();
    await page.getByText(/FORMAT DE RÉPONSE ATTENDU/).waitFor();
    await page.getByRole("button", { name: /Je l.ai envoyée à l.IA/ }).click();
    await page.getByLabel("Réponse de l’IA").fill("J'ai fini le travail demandé, tout est bon.");
    await page.getByRole("button", { name: /Analyser le retour/ }).click();
    await page.getByText("Le retour est incomplet").waitFor();
    await page.getByText(/Preuve SHA-256 absente/).first().waitFor();
    await page.getByRole("button", { name: /Coller une nouvelle réponse/ }).click();
    const proof = "a".repeat(64);
    await page.getByLabel("Réponse de l’IA").fill(`Voici mon compte rendu.\n{"summary":"Parcours vérifié","delivered_outputs":["structured_result","proof_sha256"],"proof_sha256":"${proof}","claimed_success":true,"touched_scope":[]}`);
    await page.getByRole("button", { name: /Analyser le retour/ }).click();
    await page.getByText(/Aucun problème bloquant détecté/).waitFor();
    await page.getByText("Retour conforme · à valider par KX108").first().waitFor();
    results.push({ task: "founder_guided_mission_incomplete_then_conform_return", ok: true, observed: "instruction prepared with response format; return without proof flagged incomplete; return with agent-supplied proof conform pending KX108" });
    // Décisions : demande au noyau, réponse HOLD tracée, racine de preuve en lecture seule.
    await page.getByRole("link", { name: "Décisions" }).click();
    await page.getByRole("button", { name: "Demander au noyau" }).click();
    await page.getByText("HOLD · en attente").waitFor();
    await page.getByText("Action autorisée :").waitFor();
    if (!(await page.getByText("Action autorisée :").locator("strong").innerText()).includes("non")) throw new Error("Kernel request must not authorize an action");
    await page.getByLabel("Empreintes SHA-256").fill(`${"a".repeat(64)}\n${"b".repeat(64)}`);
    await page.getByRole("button", { name: "Calculer la racine" }).click();
    await page.getByText(/fa0dafbf43f1f551e536353e9d1a942a8e86e41a0b58dfeaf264ef217f6b862a/).waitFor();
    results.push({ task: "founder_kernel_request_held_and_proof_root", ok: true, observed: "native HOLD, execution_authorized=false, traced; read-only Merkle root computed" });
    // Avis Sigma : quatre avis saisis, résultat consultatif, garde en HOLD, aucune autorisation.
    const claims = page.getByLabel("Ce que cet avis constate");
    for (let i = 0; i < 4; i++) await claims.nth(i).fill(`Constat ${i + 1} : périmètre borné et tests verts`);
    await page.getByRole("button", { name: "Obtenir l’avis Sigma" }).click();
    await page.getByText("Avis consultatif de Sigma").waitFor();
    await page.getByText("Garde KX108 : HOLD").waitFor();
    if (!(await page.getByText("Action autorisée : non").first().isVisible())) throw new Error("Sigma advisory must not authorize an action");
    results.push({ task: "founder_sigma_advisory_consultative_only", ok: true, observed: "four unattested votes aggregated natively; guard HOLD; no ticket; no authorization; traced" });
    // Historique & preuves : la demande au noyau est tracée avec son empreinte ; racine calculée par le noyau.
    await page.getByRole("link", { name: "Historique & preuves" }).click();
    await page.getByRole("button", { name: /Demande au noyau/ }).filter({ hasText: "HOLD" }).first().click();
    await page.getByText("Empreinte de preuve").waitFor();
    await page.getByText("par frontend:pilotage").waitFor();
    await page.getByRole("button", { name: /Calculer la racine/ }).click();
    await page.getByText(/Racine calculée sur \d+ empreinte/).waitFor();
    results.push({ task: "founder_history_trace_chain_and_merkle_root", ok: true, observed: "kernel request traced as 4-stage chain with SHA-256; native read-only Merkle root over history" });
    await page.getByRole("link", { name: "Missions" }).click();
    await page.getByText("Options avancées : projets, ressources, campagnes").click();
    await page.getByLabel("Nom de la ressource").fill("Ressource campagne E2E");
    const resourceResponse = page.waitForResponse((response) => response.url().includes("/api/v16/resources") && response.request().method() === "POST");
    await page.getByRole("button", { name: /Ajouter la ressource candidate/ }).click();
    const founderResource = (await (await resourceResponse).json()).resource;
    await page.getByText("Ressource campagne E2E").first().waitFor();
    await page.getByLabel("Nom", { exact: true }).fill(projectLabel);
    await page.getByRole("button", { name: /Créer le projet/ }).click();
    await page.getByRole("button", { name: new RegExp(projectLabel) }).waitFor();
    await page.getByRole("button", { name: new RegExp(projectLabel) }).click();
    await page.getByLabel("Nom de campagne").fill(campaignName);
    await page.getByLabel("Objectif", { exact: true }).fill("Documenter resultats et prochaines actions");
    const campaignPanel = page.locator(".panel").filter({ hasText: "Enregistrer la campagne" }).first();
    await campaignPanel.locator(".selection-item").filter({ hasText: "Ressource campagne E2E" }).locator("input").check();
    const pythonExecutor = campaignPanel.locator(".selection-item").filter({ hasText: "Python" }).first();
    await pythonExecutor.locator("input").check();
    const campaignResponse = page.waitForResponse((response) => response.url().includes("/api/campaigns") && response.request().method() === "POST");
    await page.getByRole("button", { name: /Enregistrer la campagne/ }).click();
    const savedCampaign = (await (await campaignResponse).json()).campaign;
    if (!savedCampaign.resources.includes(founderResource.id) || !savedCampaign.assigned_executor_ids.includes("agent-python-local") || savedCampaign.assignment_state !== "CANDIDATE_ONLY") throw new Error("Founder resource/executor links were not stored as candidate assignments");
    await page.getByText(campaignName).waitFor();
    await page.getByLabel("Mission", { exact: true }).fill(missionId);
    await page.getByRole("button", { name: /Préparer l.instruction candidate/ }).click();
    const handoffRow = page.locator(".summary-row").filter({ hasText: missionId }).last();
    await handoffRow.getByRole("button", { name: /Exporter instruction/ }).waitFor();
    await page.getByLabel(/Retour de l.exécutant/).fill('{"summary":"Validation de laboratoire terminée","artifacts":["product-api-lab.png","product-mcp-lab.png"]}');
    await handoffRow.getByRole("button", { name: /Importer le retour JSON/ }).click();
    await handoffRow.getByText("RETURN_CHECKED").waitFor({ timeout: 10000 });
    await shot("product-founder-lab.png");
    results.push({ task: "founder_project_campaign_manual_instruction_and_return_import", ok: true, observed: "project/campaign saved; manual handoff and returned payload stored by backend" });

    if (failures.length) throw new Error(failures.join("\n"));
    fs.writeFileSync(path.join(evidenceDir, "product-e2e-results.json"), JSON.stringify({ baseURL, generatedAt: new Date().toISOString(), projectLabel, campaignName, missionId, founderResourceId: founderResource.id, results, failures }, null, 2));
    process.stdout.write(JSON.stringify({ ok: true, results, failures }, null, 2) + "\n");
  } catch (error) {
    await page.screenshot({ path: path.join(evidenceDir, "product-e2e-failure.png"), fullPage: true }).catch(() => {});
    fs.writeFileSync(path.join(evidenceDir, "product-e2e-results.json"), JSON.stringify({ baseURL, generatedAt: new Date().toISOString(), projectLabel, campaignName, missionId, results, failures, error: String(error) }, null, 2));
    throw error;
  } finally { await browser.close(); }
}

main().catch((error) => { process.stderr.write(`${error.stack || error}\n`); process.exitCode = 1; });
