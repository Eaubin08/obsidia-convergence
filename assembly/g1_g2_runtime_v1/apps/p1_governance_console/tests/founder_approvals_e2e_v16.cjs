// Approbations du Fondateur : page, demande, confirmation réelle au terminal (CLI), mauvais code refusé.
const { chromium } = require("../frontend_product/node_modules/playwright");
const { spawnSync } = require("node:child_process");
const path = require("node:path");

const base = process.env.P1_BASE || "http://localhost:8445";
const cli = path.resolve(__dirname, "../cli/obsidia_p1.py");
const results = [];
const tag = String(Date.now()).slice(-5);
const missionTitle = `Brancher Brody ${tag}`;

function terminal(args, input) {
  return spawnSync("python", ["-B", "-I", cli, "--url", base, "--espace", "fondateur", ...args], { input, encoding: "utf-8", env: { ...process.env, PYTHONIOENCODING: "utf-8" } });
}

(async () => {
  const browser = await chromium.launch({ headless: true });
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 } });
  const failures = [];
  page.on("pageerror", (e) => failures.push(`pageerror: ${e.message}`));
  page.on("response", (r) => { if (r.status() >= 500) failures.push(`HTTP ${r.status()} ${r.url()}`); });
  await page.addInitScript(() => localStorage.setItem("obsidia.product.environment", "FOUNDER"));
  try {
    await page.goto(`${base}/product/`, { waitUntil: "networkidle" });
    // Nouveau menu : trois groupes, l'atelier est replié, Approbations est un onglet de « Travailler avec une IA ».
    for (const label of ["TRAVAILLER", "CONTRÔLER", "ATELIER"]) await page.getByText(label, { exact: false }).first().waitFor();
    for (const name of ["Mon organisation", "Mes outils", "Mes processus", "Travailler avec une IA", "Décisions"]) await page.getByRole("link", { name }).first().waitFor();
    if (await page.getByRole("link", { name: "Pilotage de l’organisation" }).isVisible()) throw new Error("l'atelier doit être replié");
    await page.getByRole("link", { name: "Travailler avec une IA" }).click();
    await page.getByRole("link", { name: "Approbations", exact: true }).click();
    await page.getByText("À quoi sert cette page ?").first().waitFor();
    await page.getByRole("heading", { name: "Qui approuve" }).waitFor();
    if (await page.getByLabel("Votre nom").isVisible()) {
      await page.getByLabel("Votre nom").fill("Fondateur de test");
      await page.getByRole("button", { name: "Me déclarer Fondateur" }).click();
    }
    await page.getByText("Fondateur de test").first().waitFor();
    results.push({ task: "founder_declared_in_organization", ok: true });

    await page.getByLabel("Objet (une phrase)").fill("Autoriser un essai de test");
    await page.getByRole("button", { name: "Créer la demande" }).click();
    const item = page.locator("[data-approval-id]").first();
    await item.waitFor();
    const id = await item.getAttribute("data-approval-id");
    await item.getByText(`obsidia approuver ${id}`).waitFor();
    if ((await page.content()).match(/APPROUVER [0-9A-F]{6}/)) throw new Error("le code de confirmation ne doit jamais apparaître dans la page");
    results.push({ task: "request_created_terminal_command_shown_without_code", ok: true, id });

    const wrong = terminal(["approuver", id], "APPROUVER 000000\n");
    if (wrong.status === 0 || !/refus/i.test(wrong.stderr)) throw new Error(`mauvais code non refusé: ${wrong.stdout} ${wrong.stderr}`);
    results.push({ task: "terminal_wrong_code_refused", ok: true });

    const challenge = await (await fetch(`${base}/api/v16/approvals/${id}/challenge?environment=FOUNDER`)).json();
    const good = terminal(["approuver", id], `APPROUVER ${challenge.nonce}\n`);
    if (good.status !== 0 || !/CONFIRMED/.test(good.stdout)) throw new Error(`confirmation échouée: ${good.stdout} ${good.stderr}`);
    await page.reload({ waitUntil: "networkidle" });
    await page.getByText(/Historique des demandes/).click();
    await page.locator(`[data-approval-id="${id}"]`).getByText("Approuvée").waitFor();
    results.push({ task: "terminal_confirmation_reflected_in_page", ok: true });

    await page.getByRole("button", { name: "Revenir à l’ancien menu" }).click();
    for (const name of ["Organisation", "Connexions", "Processus", "Assistants", "Missions", "Décisions", "Approbations"]) await page.getByRole("link", { name, exact: true }).first().waitFor();
    await page.getByRole("button", { name: "Essayer le nouveau menu" }).click();
    await page.getByRole("link", { name: "Mes outils" }).waitFor();
    results.push({ task: "menu_toggle_classic_and_new", ok: true });

    // Missions du projet : créer, avancer d'une colonne, voir le compte sur l'Accueil.
    await page.getByRole("link", { name: "Travailler avec une IA" }).click();
    await page.getByRole("link", { name: "Missions", exact: true }).click();
    await page.getByRole("button", { name: "Nouvelle mission" }).first().click();
    await page.getByLabel("Titre de la mission").fill(missionTitle);
    await page.getByLabel("Qui s’en occupe (facultatif)").fill("moi");
    await page.getByRole("button", { name: "Ajouter", exact: true }).click();
    const todo = page.getByRole("region", { name: "À faire" });
    await todo.getByText(missionTitle).waitFor();
    await todo.getByRole("button", { name: "Avancer" }).click();
    await page.getByRole("region", { name: "En cours" }).getByText(missionTitle).waitFor();
    await page.getByRole("link", { name: "Accueil" }).click();
    await page.getByText("Où j’en suis").waitFor();
    await page.getByText(missionTitle).first().waitFor();
    results.push({ task: "project_mission_created_moved_and_shown_on_home", ok: true });

    // Mes assistants : entrée propre au menu, modèle en un clic, fenêtre « Gérer ».
    await page.getByRole("link", { name: "Mes assistants" }).click();
    await page.getByRole("button", { name: "Créer", exact: true }).first().click();
    await page.getByRole("dialog").getByText(/Gérer :/).waitFor();
    await page.getByRole("button", { name: "Fermer", exact: true }).click();
    await page.locator("[data-agent-id]").first().getByText("Aucun outil autorisé").waitFor();
    results.push({ task: "assistants_own_menu_template_one_click_manage_dialog", ok: true });

    // Décisions : trois cartes, réponse HOLD, aucune autorisation.
    await page.getByRole("link", { name: "Décisions" }).click();
    await page.getByRole("button", { name: "Demander au noyau" }).nth(2).click();
    await page.getByText("HOLD · en attente").waitFor();
    results.push({ task: "decisions_cards_world_action_held", ok: true });

    // Le guide : s'ouvre, propose les parcours, affiche les étapes avec un lien ; sans modèle les parcours restent utilisables.
    await page.getByRole("button", { name: "Ouvrir le guide" }).click();
    await page.getByText("Je veux connecter GitHub").click();
    await page.getByText("Aller à Mes outils").click();
    await page.getByRole("heading", { name: /Centre de connexion|Connexions|Mes outils/ }).first().waitFor();
    await page.getByRole("button", { name: "Fermer le guide" }).click();
    await page.getByRole("button", { name: "Ouvrir le guide" }).waitFor();
    results.push({ task: "guide_opens_shows_hardcoded_journey_and_closes", ok: true });
  } catch (e) { failures.push(String(e && e.message || e)); }
  await browser.close();
  console.log(JSON.stringify({ results, failures }, null, 2));
  process.exit(failures.length ? 1 : 0);
})();
