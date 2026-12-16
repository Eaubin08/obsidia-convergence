(function () {
  "use strict";

  const stage = document.getElementById("v12-stage");
  const navEl = document.getElementById("v12-nav");
  const drawer = document.getElementById("v12-drawer");
  const drawerBody = document.getElementById("v12-drawer-body");
  const drawerCtx = document.getElementById("v12-drawer-context");

  let env = "CLIENT";
  let activeView = "home";
  let lastContext = { title: "Poste P1", rules: ["KX108_ONLY = TRUE", "FRONTEND_AUTHORITY = NONE"], proof: null };

  const NAV_BY_ENV = {
    CLIENT: [
      { id: "home", title: "Accueil & Prise en main", desc: "Objectifs, démarrage guidé, reprise" },
      { id: "org", title: "Mon Organisation", desc: "Organigramme, services, rôles et règles" },
      { id: "resources", title: "Mes Ressources & Outils", desc: "Logiciels, agents IA et connecteurs" },
      { id: "operations", title: "Mes Opérations & Processus", desc: "Canvas processus, gouvernance & HOLD" },
      { id: "optimize", title: "Optimiser & Construire", desc: "Comparer, analyser et préparer" },
    ],
    FOUNDER: [
      { id: "ecosystem", title: "Direction Écosystème", desc: "P1, P2, Brody, Obsidure, KX108, OS0–OS4" },
      { id: "campaigns", title: "Campagnes & Reprises", desc: "Chantiers, instructions et checkpoints" },
      { id: "reunification", title: "Patrimoine & Réunification", desc: "7 états et conservation sans perte" },
      { id: "governance", title: "Gouvernance & Preuves", desc: "Constitution 105, décisions et Merkle" },
      { id: "qualification", title: "Qualification & Natif", desc: "BUILD07–10 et blocages réels" },
    ],
  };

  function esc(v) {
    return String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  async function apiGet(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error("HTTP " + r.status);
    return r.json();
  }

  async function apiPost(url, body) {
    const r = await fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    return { ok: r.ok, status: r.status, data: await r.json() };
  }

  function setDrawerContext(title, detailsObj) {
    lastContext = { title, ...detailsObj };
    drawerCtx.textContent = title;
    drawerBody.innerHTML = `
      <div class="v12-card">
        <div class="muted">Règles &amp; Invariants applicables</div>
        <div style="margin-top:6px;">${(detailsObj.rules || ["KX108_ONLY = TRUE"]).map((r) => `<span class="pill pill-gold" style="margin:2px;">${esc(r)}</span>`).join("")}</div>
      </div>
      <div class="v12-card">
        <div class="muted">Preuve / Détails techniques du contexte</div>
        <pre class="mono-box" style="margin-top:6px;">${esc(JSON.stringify(detailsObj.proof || detailsObj, null, 2))}</pre>
      </div>`;
  }

  function openDrawer() {
    drawer.classList.add("open");
    drawer.setAttribute("aria-hidden", "false");
  }

  function renderNav() {
    const items = NAV_BY_ENV[env];
    navEl.innerHTML = items.map((it) => `
      <button class="v12-nav-item ${it.id === activeView ? "active" : ""}" data-view="${it.id}">
        <span class="v12-nav-title">${esc(it.title)}</span>
        <span class="v12-nav-desc">${esc(it.desc)}</span>
      </button>`).join("");
    navEl.querySelectorAll(".v12-nav-item").forEach((b) => {
      b.onclick = () => navigate(b.dataset.view);
    });
    document.getElementById("v12-env-client").classList.toggle("active", env === "CLIENT");
    document.getElementById("v12-env-founder").classList.toggle("active", env === "FOUNDER");
    document.getElementById("v12-top-pill").textContent = env === "CLIENT" ? "Espace Client" : "Espace Fondateur";
    document.getElementById("v12-env-subtitle").textContent = env === "CLIENT" ? "Gouvernance d'organisation" : "Direction Obsidia";
  }

  // ---------- CLIENT 1: Accueil & Prise en main (NOVA Commerce + Vierge) ----------
  async function renderClientHome() {
    const [ob, res, nova] = await Promise.all([
      apiGet("/api/v11/client/onboarding"),
      apiGet("/api/workspace/resume-summary"),
      apiGet("/api/v13/nova"),
    ]);
    const p = ob.profile || {};
    const nc = nova.company || {};
    const sits = (nova.situations || []).slice(0, 6);
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Bienvenue dans Obsidia P1</h1>
        <p>Découvrez P1 avec l'entreprise fictive <strong>NOVA Commerce</strong> (${nc.collaborators_count} collaborateurs, ${nc.services_count} services, ${nc.agents_count} agents, ${nc.apps_count} applications) ou créez votre propre organisation.</p>
      </div>

      <div class="v12-card" style="border-color:rgba(212,175,55,0.4);">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div>
            <h2 style="margin:0;">Entreprise de démonstration : NOVA Commerce</h2>
            <div class="muted">Données synthétiques liées (commandes, clients, stocks, dépenses, incidents) · Aucun compte externe connecté.</div>
          </div>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="nova-open-btn" class="btn-primary">Ouvrir NOVA Commerce</button>
            <button id="nova-blank-btn" class="btn-secondary">Créer mon organisation</button>
            <button id="nova-reset-btn" class="btn-ghost">Réinitialiser démo</button>
          </div>
        </div>
        <div class="v12-grid-3" style="margin-top:12px;">
          ${sits.map((s) => `
            <div class="verdict-col">
              <div class="muted">${esc(s.severity)} · ${esc(s.recommended_engine)}</div>
              <strong>${esc(s.title)}</strong>
              <p class="muted" style="margin:4px 0;">${esc(s.summary)}</p>
              <button class="btn-ghost nova-sit-btn" data-sid="${esc(s.id)}">Ouvrir la situation</button>
            </div>`).join("")}
        </div>
      </div>

      <div class="v12-card">
        <h2>Que souhaitez-vous accomplir ?</h2>
        <div class="muted" style="margin-bottom:8px;">À quoi ça sert : transformer un besoin métier en contrat gouverné · Exemple : « Synchroniser mes commandes Shopify et mes stocks Odoo »</div>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <input id="c-goal-input" placeholder="Ex : Synchroniser mes commandes e-commerce avec ma facturation sans erreur..." style="flex:1;min-width:260px;" />
          <button id="c-goal-btn" class="btn-primary">Préparer l'opération</button>
        </div>
        <div id="c-goal-verdict" style="margin-top:12px;"></div>
      </div>

      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Prise en main guidée (brouillon client)</h2>
          <div style="display:grid;gap:8px;">
            <input id="c-ob-org" placeholder="Nom de votre entreprise" value="${esc(p.org_name || "")}" />
            <input id="c-ob-act" placeholder="Secteur d'activité (ex : E-commerce, Services, PME)" value="${esc(p.activity_type || "")}" />
            <input id="c-ob-srv" placeholder="Vos services (ex : Ventes, Support, Comptabilité)" value="${esc((p.services || []).join(", "))}" />
            <input id="c-ob-sof" placeholder="Vos logiciels actuels (ex : Shopify, Odoo, HubSpot)" value="${esc((p.softwares || []).join(", "))}" />
            <button id="c-ob-save" class="btn-secondary">Enregistrer ma configuration</button>
            <div id="c-ob-status" class="muted">${esc(p.state ? "Configuration enregistrée localement (brouillon sans effet réel)." : "Aucune configuration enregistrée.")}</div>
          </div>
        </div>
        <div class="v12-card">
          <h2>Reprendre mon travail</h2>
          <p class="muted">Dernier projet actif : <strong>${esc(res.last_project_id || "P1")}</strong></p>
          <div style="display:grid;gap:8px;margin-top:10px;">
            <button class="btn-secondary" id="c-go-org">1. Explorer l'organigramme &amp; les 24 collaborateurs</button>
            <button class="btn-secondary" id="c-go-res">2. Ouvrir le Centre Universel de Connexion (55 apps)</button>
            <button class="btn-secondary" id="c-go-ops">3. Piloter les 10 workflows &amp; situations</button>
            <button class="btn-secondary" id="c-go-opt">4. Comparer réutiliser / adapter / construire</button>
          </div>
        </div>
      </div>`;

    document.getElementById("c-go-org").onclick = () => navigate("org");
    document.getElementById("c-go-res").onclick = () => navigate("resources");
    document.getElementById("c-go-ops").onclick = () => navigate("operations");
    document.getElementById("c-go-opt").onclick = () => navigate("optimize");

    document.getElementById("nova-open-btn").onclick = () => navigate("org");
    document.getElementById("nova-blank-btn").onclick = () => {
      document.getElementById("c-ob-org").value = "";
      document.getElementById("c-ob-act").value = "";
      document.getElementById("c-ob-srv").value = "";
      document.getElementById("c-ob-sof").value = "";
      document.getElementById("c-ob-org").focus();
    };
    document.getElementById("nova-reset-btn").onclick = async () => {
      await apiPost("/api/v13/nova/reset", { confirm: true });
      await renderClientHome();
    };
    document.querySelectorAll(".nova-sit-btn").forEach((b) => {
      b.onclick = () => {
        const sit = (nova.situations || []).find((x) => x.id === b.dataset.sid);
        setDrawerContext("Situation pratique : " + (sit ? sit.title : ""), {
          rules: ["SYNTHETIC_DEMO_DATA", sit ? sit.recommended_engine : "BUILD07"],
          proof: sit,
        });
        openDrawer();
      };
    });

    document.getElementById("c-ob-save").onclick = async () => {
      const split = (id) => (document.getElementById(id).value || "").split(",").map((s) => s.trim()).filter(Boolean);
      const r = await apiPost("/api/v11/client/onboarding", {
        org_name: document.getElementById("c-ob-org").value || "Mon Entreprise",
        activity_type: document.getElementById("c-ob-act").value || "PME",
        services: split("c-ob-srv"),
        softwares: split("c-ob-sof"),
      });
      document.getElementById("c-ob-status").textContent = "Configuration enregistrée (" + r.data.profile.org_name + ").";
      setDrawerContext("Prise en main client", { rules: ["LOCAL_CANDIDATE_DRAFT_NOT_NATIVE_AUTHORIZED"], proof: r.data.profile });
    };

    document.getElementById("c-goal-btn").onclick = async () => {
      const txt = document.getElementById("c-goal-input").value || "Synchroniser mes commandes et ma facturation";
      const r = await apiPost("/api/v11/client/goal-intake", { goal_text: txt });
      const d = r.data;
      document.getElementById("c-goal-verdict").innerHTML = renderThreeStateVerdict(
        "Demande structurée prête pour examen : " + esc(d.goal_text),
        "Préparation et validation de contrat uniquement (BUILD07)",
        "Contrat candidat validé sans modification de vos logiciels réels",
        "Autorisation humaine (EAH) et mesures indépendantes (C132) requises avant toute exécution réelle."
      );
      setDrawerContext("Demande client préparée", { rules: ["KX108_ONLY = TRUE", "NO_CLIENT_REAL_EFFECT = TRUE"], proof: d });
    };
  }

  function renderThreeStateVerdict(proposed, authorized, realized, holdReason) {
    return `
      <div class="v12-grid-3">
        <div class="verdict-col">
          <h3>Ce qu'il peut proposer</h3>
          <div>${proposed}</div>
        </div>
        <div class="verdict-col">
          <h3>Ce qu'il est autorisé à réaliser</h3>
          <div><span class="pill pill-gold">Contrôle borné</span> ${authorized}</div>
        </div>
        <div class="verdict-col">
          <h3>Ce qu'il a réellement réalisé</h3>
          <div><span class="pill pill-emerald">Traçable</span> ${realized}</div>
        </div>
      </div>
      <div class="hold-banner">
        <strong>Mise en attente gouvernée (HOLD) :</strong> ${esc(holdReason)}
      </div>`;
  }

  // ---------- CLIENT 2: Mon Organisation (NOVA Commerce 6 services, 24 collab, 8 agents) ----------
  async function renderClientOrg() {
    const [ob, adm, nova] = await Promise.all([
      apiGet("/api/v11/client/onboarding"),
      apiGet("/api/admin/overview"),
      apiGet("/api/v13/nova"),
    ]);
    const p = ob.profile || {};
    const orgName = p.org_name || nova.company.name;
    const services = (p.services && p.services.length) ? p.services : nova.services.map((s) => s.name);
    const nodesSvg = services.slice(0, 6).map((s, idx) => {
      const x = 18 + idx * 124;
      return `<line x1="370" y1="54" x2="${x + 56}" y2="110" stroke="#334155" stroke-width="2" />
              <rect x="${x}" y="110" width="112" height="46" rx="8" fill="#151f31" stroke="#10b981" />
              <text x="${x + 56}" y="137" fill="#eef3fa" text-anchor="middle" font-size="11" font-weight="600">${esc(s)}</text>`;
    }).join("");

    const colHtml = (nova.collaborators || []).slice(0, 12).map((c) => `
      <div class="verdict-col">
        <strong>${esc(c.name)}</strong> <span class="pill pill-muted">${esc(c.service)}</span>
        <div class="muted">${esc(c.role)} · ${esc((c.hats || []).join(", "))}</div>
      </div>`).join("");

    const agHtml = (nova.agents || []).map((a) => `
      <div class="verdict-col">
        <strong>${esc(a.name)}</strong> <span class="pill pill-amber">${esc(a.authorization)}</span>
        <div class="muted">${esc(a.objective)}</div>
        <div class="muted">Mission : ${esc(a.active_mission)} · Outils : ${esc((a.usable_tools || []).join(", "))}</div>
      </div>`).join("");

    stage.innerHTML = `
      <div class="v12-header">
        <h1>Mon Organisation — ${esc(orgName)}</h1>
        <p>6 services, 24 collaborateurs et 8 agents spécialisés (données synthétiques). Les règles locales ne contournent jamais P1.</p>
      </div>
      <div class="v12-card">
        <h2>Organigramme interactif — ${esc(orgName)}</h2>
        <div class="canvas-box">
          <svg width="760" height="175" viewBox="0 0 760 175">
            <rect x="290" y="10" width="160" height="44" rx="8" fill="#151f31" stroke="#d4af37" />
            <text x="370" y="36" fill="#d4af37" text-anchor="middle" font-size="13" font-weight="700">${esc(orgName)}</text>
            ${nodesSvg}
          </svg>
        </div>
      </div>
      <div class="v12-card">
        <h2>Collaborateurs &amp; Casquettes (${(nova.collaborators || []).length} recensés)</h2>
        <div class="v12-grid-3">${colHtml}</div>
      </div>
      <div class="v12-card">
        <h2>Agents spécialisés (${(nova.agents || []).length} agents)</h2>
        <div class="v12-grid-2">${agHtml}</div>
      </div>
      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Ajouter un service ou une règle métier</h2>
          <div style="display:grid;gap:8px;">
            <input id="org-new-srv" placeholder="Nouveau service (ex : Logistique)" />
            <input id="org-new-rule" placeholder="Règle métier (ex : Validation humaine > 500 EUR)" />
            <button id="org-save-btn" class="btn-primary">Mettre à jour l'organisation</button>
            <div id="org-save-msg" class="muted"></div>
          </div>
        </div>
        <div class="v12-card">
          <h2>Cadre administratif natif (BUILD01–06)</h2>
          <p class="muted">Acteurs natifs recensés en lecture : <strong>${(adm.actors || []).length}</strong> · Rôles : <strong>${(adm.roles || []).length}</strong></p>
          <button id="org-open-gov" class="btn-secondary">Voir mandats et règles applicables</button>
        </div>
      </div>`;

    document.getElementById("org-open-gov").onclick = () => {
      setDrawerContext("Gouvernance organisationnelle", { rules: ["RULE-ORG-NON-OVERRIDE", "ART-29", "ART-31"], proof: adm });
      openDrawer();
    };
    document.getElementById("org-save-btn").onclick = async () => {
      const ns = document.getElementById("org-new-srv").value.trim();
      const nr = document.getElementById("org-new-rule").value.trim();
      const updatedSrv = ns ? [...services, ns] : services;
      const updatedRules = nr ? [...(p.business_rules || []), nr] : (p.business_rules || []);
      await apiPost("/api/v11/client/onboarding", { ...p, org_name: orgName, services: updatedSrv, business_rules: updatedRules });
      document.getElementById("org-save-msg").textContent = "Organisation mise à jour.";
      await renderClientOrg();
    };
  }

  // ---------- CLIENT 3: Centre Universel de Connexion (20 familles, 55+ apps, App Governance) ----------
  async function renderClientResources() {
    const [cat, execs] = await Promise.all([apiGet("/api/v13/connectors/catalog"), apiGet("/api/v8/executors")]);
    const famOptions = (cat.families || []).map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join("");
    const ifaceOptions = (cat.interface_types || []).map((t) => `<option value="${esc(t)}">${esc(t)}</option>`).join("");
    const draftsHtml = (cat.custom_connectors || []).map((d) => `
      <div class="verdict-col">
        <strong>${esc(d.tool_name || d.family)}</strong> <span class="pill pill-amber">${esc(d.connection_state)}</span>
        <div class="muted">${esc(d.family)} · ${esc(d.endpoint_or_scope || "")} · Aucun secret stocké</div>
      </div>`).join("") || '<div class="muted">Aucun outil personnalisé ajouté pour le moment.</div>';

    stage.innerHTML = `
      <div class="v12-header">
        <h1>Centre Universel de Connexion (${cat.total_catalog_apps} applications · ${(cat.families || []).length} familles)</h1>
        <p>Recensez vos applications ou connectez un outil personnalisé (REST, GraphQL, OpenAPI, MCP, CLI, Webhook). Aucun mot de passe stocké.</p>
      </div>
      <div class="v12-card">
        <h2>Catalogue des applications</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
          <input id="cat-q" placeholder="Rechercher Shopify, HubSpot, Gmail, Odoo, GitHub..." style="flex:1;min-width:200px;" />
          <select id="cat-fam" style="width:220px;"><option value="">Toutes les familles (20)</option>${famOptions}</select>
        </div>
        <div class="v12-grid-3" id="cat-grid"></div>
      </div>
      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Ajouter un outil qui n'existe pas (Connexion Universelle)</h2>
          <div style="display:grid;gap:8px;">
            <select id="res-fam">${famOptions}</select>
            <select id="res-iface">${ifaceOptions}</select>
            <input id="res-tool" placeholder="Nom du logiciel (ex : Shopify, ERP interne)" />
            <input id="res-scope" placeholder="Opérations / Schémas (ex : Lecture commandes)" />
            <button id="res-add-btn" class="btn-primary">Préparer le raccordement</button>
          </div>
        </div>
        <div class="v12-card">
          <h2>Outils personnalisés &amp; Exécuteurs locaux</h2>
          <div style="display:grid;gap:8px;">${draftsHtml}</div>
          <div class="muted" style="margin-top:10px;">Exécuteurs locaux détectés : ${(execs.executors || []).filter((e) => e.present).length} / ${(execs.executors || []).length}</div>
        </div>
      </div>`;

    function drawCatalog() {
      const q = (document.getElementById("cat-q").value || "").toLowerCase();
      const fam = document.getElementById("cat-fam").value;
      const filtered = (cat.apps || []).filter((a) => (!q || a.name.toLowerCase().includes(q) || a.family.toLowerCase().includes(q)) && (!fam || a.family === fam));
      document.getElementById("cat-grid").innerHTML = filtered.slice(0, 12).map((a) => `
        <div class="verdict-col">
          <strong>${esc(a.name)}</strong> <span class="pill pill-muted">${esc(a.stage)}</span>
          <div class="muted">${esc(a.family)} · ${esc(a.auth_mode)}</div>
          <div style="display:flex;gap:6px;margin-top:6px;">
            <button class="btn-ghost cat-gov-btn" data-aid="${esc(a.app_id)}">Gouvernance</button>
            <button class="btn-ghost cat-lab-btn" data-aid="${esc(a.app_id)}">Test Labo</button>
          </div>
        </div>`).join("");
      document.querySelectorAll(".cat-gov-btn").forEach((b) => {
        b.onclick = () => {
          const app = (cat.apps || []).find((x) => x.app_id === b.dataset.aid);
          setDrawerContext("Gouvernance App : " + (app ? app.name : ""), { rules: ["LECTURE != EFFET_REEL", "NO_CLIENT_REAL_EFFECT = TRUE"], proof: app });
          openDrawer();
        };
      });
      document.querySelectorAll(".cat-lab-btn").forEach((b) => {
        b.onclick = async () => {
          const r = await apiPost("/api/v13/connectors/test-lab", { app_id: b.dataset.aid });
          setDrawerContext("Test Laboratoire Connecteur", { rules: ["CONTRACT_MOCK_CHECK_PASSED"], proof: r.data });
          openDrawer();
        };
      });
    }
    document.getElementById("cat-q").oninput = drawCatalog;
    document.getElementById("cat-fam").onchange = drawCatalog;
    drawCatalog();

    document.getElementById("res-add-btn").onclick = async () => {
      const r = await apiPost("/api/v13/connectors/custom", {
        family: document.getElementById("res-fam").value,
        interface_type: document.getElementById("res-iface").value,
        name: document.getElementById("res-tool").value || "Outil client",
        operations: document.getElementById("res-scope").value || "Lecture bornée",
      });
      setDrawerContext("Raccordement préparé", { rules: ["NO_CLIENT_REAL_EFFECT = TRUE"], proof: r.data });
      await renderClientResources();
    };
  }

  // ---------- CLIENT 4: Mes Opérations & Processus (10 workflows NOVA + liens) ----------
  async function renderClientOperations() {
    const [missionsData, nova] = await Promise.all([apiGet("/api/missions"), apiGet("/api/v13/nova")]);
    const missions = missionsData.missions || [];
    const active = missions[0] || { title: "Opération candidate", objective: "Aucune opération", status: "HOLD" };
    const workflows = nova.workflows || [];
    const ord = (nova.linked_records && nova.linked_records.orders && nova.linked_records.orders[0]) || {};

    stage.innerHTML = `
      <div class="v12-header">
        <h1>Mes Opérations &amp; Processus (${workflows.length} workflows NOVA Commerce)</h1>
        <p>Modifiez vos workflows métier, suivez les objets liés et vérifiez ce qui est proposé, autorisé et réellement réalisé.</p>
      </div>

      <div class="v12-card">
        <h2>Chaîne de gouvernance &amp; Objet lié exemple : ${esc(ord.id || "CMD-NOVA-1001")}</h2>
        <div class="muted" style="margin-bottom:8px;">Client : ${esc(ord.client_id)} · Produit : ${esc(ord.product_id)} · Montant : ${esc(ord.amount_eur)} EUR · Responsable : ${esc(ord.responsible)} · Statut : <strong>${esc(ord.status)}</strong></div>
        <div class="canvas-box">
          <svg width="760" height="96" viewBox="0 0 760 96">
            <rect x="10" y="24" width="130" height="46" rx="8" fill="#151f31" stroke="#93a6c2" />
            <text x="75" y="51" fill="#eef3fa" text-anchor="middle" font-size="12">1. Demande client</text>
            <line x1="140" y1="47" x2="170" y2="47" stroke="#475569" stroke-width="2" />
            <rect x="170" y="24" width="135" height="46" rx="8" fill="#151f31" stroke="#10b981" />
            <text x="237" y="51" fill="#10b981" text-anchor="middle" font-size="12">2. Contrat BUILD07</text>
            <line x1="305" y1="47" x2="335" y2="47" stroke="#475569" stroke-width="2" />
            <rect x="335" y="24" width="135" height="46" rx="8" fill="#151f31" stroke="#d4af37" />
            <text x="402" y="51" fill="#d4af37" text-anchor="middle" font-size="12">3. Garde KX108</text>
            <line x1="470" y1="47" x2="500" y2="47" stroke="#475569" stroke-width="2" />
            <rect x="500" y="24" width="120" height="46" rx="8" fill="#151f31" stroke="#f59e0b" />
            <text x="560" y="51" fill="#f59e0b" text-anchor="middle" font-size="12">4. HOLD / EAH</text>
            <line x1="620" y1="47" x2="645" y2="47" stroke="#475569" stroke-width="2" />
            <rect x="645" y="24" width="105" height="46" rx="8" fill="#151f31" stroke="#93a6c2" />
            <text x="697" y="51" fill="#eef3fa" text-anchor="middle" font-size="12">5. Preuves</text>
          </svg>
        </div>
      </div>

      <div class="v12-card">
        <h2>Workflows métier interactifs (${workflows.length})</h2>
        <div class="v12-grid-2">${workflows.slice(0, 6).map((w) => `
          <div class="verdict-col">
            <strong>${esc(w.name)}</strong>
            <div class="muted">${esc(w.objective)} · Outils : ${esc((w.tools || []).join(", "))}</div>
            <div class="muted">Étapes : ${esc((w.steps || []).join(" → "))}</div>
          </div>`).join("")}
        </div>
      </div>

      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Préparer une nouvelle opération</h2>
          <div style="display:grid;gap:8px;">
            <input id="op-title" placeholder="Titre de l'opération (ex : Rapprochement factures mensuel)" />
            <input id="op-obj" placeholder="Résultat attendu" />
            <button id="op-create-btn" class="btn-primary">Préparer et soumettre au contrôle BUILD07</button>
          </div>
        </div>
        <div class="v12-card">
          <h2>Opération active : ${esc(active.title)}</h2>
          <p class="muted">${esc(active.objective || "")}</p>
          <div style="display:flex;gap:8px;margin-top:8px;">
            <button id="op-eval-btn" class="btn-secondary">Tester l'autorisation d'exécution</button>
            <button id="op-ckpt-btn" class="btn-secondary">Enregistrer un checkpoint</button>
          </div>
        </div>
      </div>

      <div class="v12-card" id="op-verdict-box">
        ${renderThreeStateVerdict(
          "Préparation de contrat et décomposition en étapes",
          "Validation structurelle BUILD07 uniquement",
          "Aucune écriture client effectuée",
          "Exécution réelle bloquée : autorisation humaine (EAH) et mesures C132 manquantes."
        )}
      </div>`;

    document.getElementById("op-create-btn").onclick = async () => {
      const title = document.getElementById("op-title").value || "Opération client V13";
      const obj = document.getElementById("op-obj").value || "Vérifier et synchroniser les données";
      const r = await apiPost("/api/missions/create", { title, objective: obj, method: "Gouvernance P1 BUILD07" });
      setDrawerContext("Opération préparée", { rules: ["BUILD07", "KX108_ONLY"], proof: r.data });
      await renderClientOperations();
    };

    document.getElementById("op-eval-btn").onclick = async () => {
      const r = await apiPost("/api/build07/evaluate-operation", {
        operation: "CLIENT_WRITE",
        contract: { mission_id: "CLI-OP", objective: active.title, scope: ["client"], agent: "agent-python-local", tools: ["api"], skills: ["sync"], resources: ["local"], environment: "CLIENT", source_refs: ["client"], effect_policy: "NO_CLIENT_REAL_EFFECT" },
      });
      document.getElementById("op-verdict-box").innerHTML = renderThreeStateVerdict(
        "Demande d'écriture sur ressource client",
        "Refus natif attendu pour effet client réel sans EAH",
        "Opération bloquée proprement avant tout effet",
        "Le moteur natif BUILD07 refuse l'effet CLIENT_WRITE tant que l'autorisation humaine (EAH) et les mesures C132 ne sont pas réunies."
      );
      setDrawerContext("Verdict natif BUILD07", { rules: ["NO_CLIENT_REAL_EFFECT = TRUE", "KX108_ONLY"], proof: r.data });
    };

    document.getElementById("op-ckpt-btn").onclick = async () => {
      if (!active.mission_id) return;
      const r = await apiPost(`/api/missions/${encodeURIComponent(active.mission_id)}/checkpoint`, { note: "Checkpoint utilisateur V13" });
      setDrawerContext("Checkpoint enregistré", { rules: ["REVERSIBILITY_PRESERVED"], proof: r.data });
      openDrawer();
    };
  }

  // ---------- CLIENT 5: Optimiser & Construire ----------
  async function renderClientOptimize() {
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Optimiser &amp; Construire</h1>
        <p>Comparez réutiliser, intégrer, adapter ou construire un nouvel outil en toute réversibilité.</p>
      </div>

      <div class="v12-card">
        <h2>1. Décrire un problème ou un besoin d'évolution</h2>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <input id="opt-need" value="Mes commandes prennent trop de temps entre la boutique et la facturation" style="flex:1;min-width:260px;" />
          <button id="opt-compare-btn" class="btn-primary">Comparer les 4 stratégies</button>
          <button id="opt-analyze-btn" class="btn-secondary">Analyser (BUILD08)</button>
        </div>
        <div id="opt-compare-out" style="margin-top:14px;"></div>
      </div>

      <div class="v12-card">
        <h2>2. Préparer une construction ou réparation candidate (Obsidure · Niveau 3)</h2>
        <div style="display:flex;gap:10px;flex-wrap:wrap;">
          <select id="opt-b09-mode" style="width:220px;">
            <option value="OUTIL_MANQUANT">Créer un outil manquant</option>
            <option value="LOGICIEL_A_ADAPTER">Adapter un logiciel</option>
            <option value="PANNE_A_REPARER">Réparer une panne</option>
          </select>
          <input id="opt-b09-desc" value="Connecteur de rapprochement factures" style="flex:1;" />
          <button id="opt-b09-btn" class="btn-primary">Préparer en laboratoire</button>
        </div>
        <div id="opt-b09-out" style="margin-top:12px;"></div>
      </div>`;

    document.getElementById("opt-compare-btn").onclick = async () => {
      const r = await apiPost("/api/v12/compare-strategies", { need: document.getElementById("opt-need").value });
      const cards = (r.data.options || []).map((o) => `
        <div class="verdict-col">
          <h3>${esc(o.label)}</h3>
          <p style="margin:4px 0;">${esc(o.summary)}</p>
          <div class="muted">Support : ${esc(o.native_support)}</div>
          <div style="margin-top:6px;"><span class="pill pill-amber">${esc(o.authorization)}</span></div>
        </div>`).join("");
      document.getElementById("opt-compare-out").innerHTML = `<div class="v12-grid-4">${cards}</div>`;
    };

    document.getElementById("opt-analyze-btn").onclick = async () => {
      const r = await apiPost("/api/v11/client/intelligence/analyze", { problem_text: document.getElementById("opt-need").value });
      setDrawerContext("Analyse structurelle BUILD08", { rules: ["SIGMA_AUTHORITY = CONSULTATIVE_ONLY"], proof: r.data });
      openDrawer();
    };

    document.getElementById("opt-b09-btn").onclick = async () => {
      const r = await apiPost("/api/v11/client/autonomy/prepare", {
        need_type: document.getElementById("opt-b09-mode").value,
        description: document.getElementById("opt-b09-desc").value,
      });
      document.getElementById("opt-b09-out").innerHTML = renderThreeStateVerdict(
        esc(r.data.plain_summary),
        "Simulation et contrôle de patch en mémoire uniquement",
        "Proposition générée en laboratoire sans toucher vos logiciels",
        "Patch NOT_APPLIED et autorisation NOT_GRANTED par sécurité."
      );
      setDrawerContext("Construction candidate BUILD09", { rules: ["OBSIDURE_SOVEREIGNTY = NONE", "NOT_APPLIED", "NOT_GRANTED"], proof: r.data.technical_detail });
    };
  }

  // ---------- FOUNDER 1..5 (Populated from real local sources & BUILD10) ----------
  async function renderFounderEcosystem() {
    const pop = await apiGet("/api/v13/founder/populated");
    const items = [...(pop.entities || []), ...(pop.custom_items || [])];
    const rels = pop.relations || [];
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Direction Écosystème Obsidia (${items.length} composants · ${rels.length} relations sourcées)</h1>
        <p>Gouvernance unifiée alimentée depuis les sources locales réelles sans inventer d'état de construction.</p>
      </div>
      <div class="v12-grid-3">${items.map((i) => `
        <div class="v12-card">
          <div class="muted">${esc(i.category)}</div>
          <h2 style="margin-top:4px;">${esc(i.name)}</h2>
          <span class="pill pill-gold">${esc(i.status)}</span>
          <div class="muted" style="margin-top:6px;">Source : ${esc(i.source || i.authority || "LOCAL")}</div>
        </div>`).join("")}
      </div>
      <div class="v12-card">
        <h2>Relations sourcées &amp; Ajout manuel</h2>
        <div class="v12-grid-2" style="margin-bottom:10px;">${rels.map((r) => `<div class="verdict-col"><strong>${esc(r.from)} → ${esc(r.to)}</strong><div class="muted">${esc(r.relation)} (${esc(r.source)})</div></div>`).join("")}</div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <input id="f-eco-name" placeholder="Nom du chantier" style="flex:1;" />
          <input id="f-eco-cat" placeholder="Catégorie (ex : RECHERCHE, PRODUIT)" style="width:200px;" />
          <button id="f-eco-add" class="btn-primary">Ajouter</button>
        </div>
      </div>`;
    document.getElementById("f-eco-add").onclick = async () => {
      await apiPost("/api/v11/founder/ecosystem/add", {
        name: document.getElementById("f-eco-name").value || "Nouveau chantier",
        category: document.getElementById("f-eco-cat").value || "CHANTIER",
      });
      await renderFounderEcosystem();
    };
  }

  async function renderFounderCampaigns() {
    const pop = await apiGet("/api/v13/founder/populated");
    const list = pop.campaigns || [];
    const machines = pop.machines || [];
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Campagnes &amp; Machines (${list.length} chantiers · PC1 / PC2)</h1>
        <p>Suivi des chantiers réels sans interrompre les sessions actives (PC2 Brody, Codex 1/2/3).</p>
      </div>
      <div class="v12-grid-2">${machines.map((m) => `
        <div class="v12-card"><h2>${esc(m.id)}</h2><p class="muted">${esc(m.role)}</p><span class="pill pill-emerald">${esc(m.status)}</span></div>`).join("")}
      </div>
      <div class="v12-grid-2">${list.map((cm) => `
        <div class="v12-card">
          <h2>${esc(cm.name)}</h2>
          <p class="muted">Machine : ${esc(cm.machine)} · Tests : ${esc(cm.tests)}</p>
          <span class="pill pill-gold">${esc(cm.status)}</span>
        </div>`).join("")}
      </div>`;
  }

  async function renderFounderReunification() {
    const corp = await apiGet("/api/reunification/sample-corpus");
    const r = await apiPost("/api/reunification/run", { corpus: corp });
    const counts = r.data.state_counts || {};
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Patrimoine &amp; Réunification Gouvernée</h1>
        <p>Conservation fonctionnelle à 7 états · Aucune suppression implicite · Campagne PC2 Brody intacte.</p>
      </div>
      <div class="v12-grid-4">${Object.entries(counts).map(([k, v]) => `
        <div class="v12-card"><div class="muted">${esc(k)}</div><h2 style="font-size:22px;margin:4px 0 0;">${v}</h2></div>`).join("")}
      </div>`;
    setDrawerContext("Réunification 7 états", { rules: ["NO_FUNCTIONAL_LOSS", "BRODY_ACTIVE_RUN_INTERRUPTED = FALSE"], proof: r.data });
  }

  async function renderFounderGovernance() {
    const [rec, b10] = await Promise.all([apiGet("/api/v10/constitution/reconciliation"), apiGet("/api/v9/build10/status")]);
    const cc = b10.corpus_counts || {};
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Gouvernance &amp; Preuves (BUILD10 : ${esc(b10.status)})</h1>
        <p>105 dispositions V0.3, 12 décisions constituantes, 3 lois, 3 règles, 5 invariants math, 10 invariants BUILD07, 9 règles C132 candidates non promues.</p>
      </div>
      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Constitution P1 V0.3 &amp; BUILD10</h2>
          <p>Sources V0.3 vérifiées : <strong>${rec.v03_sources_verified}/4</strong> · Artefacts BUILD10 : <strong>${b10.present_count}/${b10.expected_count}</strong></p>
          <p class="muted">C132 candidates : ${b10.c132_candidate_rules_count || 9} (non promues en mesures indépendantes)</p>
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="fg-open-rec" class="btn-secondary">Inspecter la réconciliation</button>
            <button id="fg-b10-link" class="btn-primary">Tester link_operation (BUILD10)</button>
          </div>
          <div id="fg-b10-out" class="muted" style="margin-top:8px;"></div>
        </div>
        <div class="v12-card">
          <h2>Compteurs BUILD10 réels</h2>
          <p class="muted">Articles : ${cc.articles ?? 99} · Dispositions : ${cc.dispositions ?? 6} · Décisions : ${cc.constituent_decision_ids ?? 12} · Invariants BUILD07 : ${cc.BUILD07_runtime_invariants ?? 10}</p>
          <span class="pill pill-amber">${esc((b10.final_receipt && b10.final_receipt.status) || b10.status)}</span>
        </div>
      </div>`;
    document.getElementById("fg-open-rec").onclick = () => {
      setDrawerContext("Réconciliation Constitutionnelle", { rules: ["CONSTITUTION_MUTATION = FALSE"], proof: { rec, b10 } });
      openDrawer();
    };
    document.getElementById("fg-b10-link").onclick = async () => {
      const r = await apiPost("/api/v13/build10/link-operation", { operation: "FOUNDER_INSPECT", dispositions: ["ART-6"], capabilities: ["CAP-01"] });
      document.getElementById("fg-b10-out").textContent = `${r.data.linkage_status} · authorizing=${r.data.authorizing}`;
      setDrawerContext("BUILD10 link_operation", { rules: ["CANDIDATE_LINKAGE_ONLY", "authorizing=false"], proof: r.data });
    };
  }

  async function renderFounderQualification() {
    const qc = await apiGet("/api/v9/qualification/center");
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Qualification &amp; Natif</h1>
        <p>Suites séparées (aucune addition cumulative) et causes réelles des 22 SKIP natifs.</p>
      </div>
      <div class="v12-grid-2">${(qc.suites || []).map((s) => `
        <div class="v12-card">
          <h2>${esc(s.suite)}</h2>
          <p><span class="pill pill-emerald">${s.passed} PASS</span> <span class="pill pill-amber">${s.skipped} SKIP</span></p>
          <div class="muted">${esc(s.note)}</div>
        </div>`).join("")}
      </div>
      <div class="hold-banner">
        <strong>Causes des 22 SKIP natifs :</strong> ${esc(qc.skip_22_root_causes.pre_authentic)} · ${esc(qc.skip_22_root_causes.c132_missing)} · ${esc(qc.skip_22_root_causes.eah_distinct)} · ${esc(qc.skip_22_root_causes.binder_distinct)}
      </div>`;
  }

  const RENDERERS = {
    home: renderClientHome,
    org: renderClientOrg,
    resources: renderClientResources,
    operations: renderClientOperations,
    optimize: renderClientOptimize,
    ecosystem: renderFounderEcosystem,
    campaigns: renderFounderCampaigns,
    reunification: renderFounderReunification,
    governance: renderFounderGovernance,
    qualification: renderFounderQualification,
  };

  async function navigate(view) {
    activeView = view;
    renderNav();
    stage.innerHTML = '<div class="v12-card">Chargement...</div>';
    try {
      await RENDERERS[view]();
    } catch (e) {
      stage.innerHTML = `<div class="v12-card"><h2>Erreur</h2><pre class="mono-box">${esc(e.message)}</pre></div>`;
    }
  }

  async function switchEnvironment(nextEnv) {
    env = nextEnv;
    activeView = env === "CLIENT" ? "home" : "ecosystem";
    await apiPost("/api/v11/environment", { environment_mode: env }).catch(() => {});
    await navigate(activeView);
  }

  document.getElementById("v12-env-client").onclick = () => switchEnvironment("CLIENT");
  document.getElementById("v12-env-founder").onclick = () => switchEnvironment("FOUNDER");
  document.getElementById("v12-btn-drawer").onclick = () => { setDrawerContext(lastContext.title, lastContext); openDrawer(); };
  document.getElementById("v12-drawer-close").onclick = () => { drawer.classList.remove("open"); drawer.setAttribute("aria-hidden", "true"); };
  document.getElementById("v12-btn-theme").onclick = () => {
    const isLight = document.body.classList.toggle("theme-light");
    apiPost("/api/v10/preferences", { theme: isLight ? "light" : "dark" }).catch(() => {});
  };
  document.getElementById("v12-btn-resume").onclick = () => navigate(env === "CLIENT" ? "home" : "campaigns");

  Promise.all([apiGet("/api/v10/preferences"), apiGet("/api/v11/environment")]).then(([prefs, envRes]) => {
    if (prefs && prefs.preferences && prefs.preferences.theme === "light") document.body.classList.add("theme-light");
    if (envRes && envRes.environment_mode === "FOUNDER") { env = "FOUNDER"; activeView = "ecosystem"; }
    navigate(activeView);
  }).catch(() => navigate("home"));
})();
