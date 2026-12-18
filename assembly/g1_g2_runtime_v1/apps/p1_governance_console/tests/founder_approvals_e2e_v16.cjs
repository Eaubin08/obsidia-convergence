// Approbations du Fondateur : page, demande, confirmation réelle au terminal (CLI), mauvais code refusé.
const { chromium } = require("../frontend_product/node_modules/playwright");
const { spawnSync } = require("node:child_process");
const path = require("node:path");

const base = process.env.P1_BASE || "http://localhost:8445";
const cli = path.resolve(__dirname, "../cli/obsidia_p1.py");
const results = [];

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
    await page.getByRole("link", { name: "Approbations" }).click();
    await page.getByText("À quoi sert cette page ?").first().waitFor();
    await page.getByLabel("Votre nom").fill("Fondateur de test");
    await page.getByRole("button", { name: "Me déclarer Fondateur" }).click();
    await page.getByText("Fondateur de test").waitFor();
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
    await page.locator(`[data-approval-id="${id}"]`).getByText("Approuvée").waitFor();
    results.push({ task: "terminal_confirmation_reflected_in_page", ok: true });
  } catch (e) { failures.push(String(e && e.message || e)); }
  await browser.close();
  console.log(JSON.stringify({ results, failures }, null, 2));
  process.exit(failures.length ? 1 : 0);
})();
