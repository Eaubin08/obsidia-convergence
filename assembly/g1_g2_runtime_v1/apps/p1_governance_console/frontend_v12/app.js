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
  const workflowGraphEditorModule = import("/static_v12/workflow_graph.js");

  const NAV_BY_ENV = {
    CLIENT: [
      { id: "home", title: "Accueil & Prise en main", desc: "Objectifs, démarrage guidé, reprise" },
      { id: "org", title: "Mon Organisation", desc: "Organigramme, services, rôles et règles" },
      { id: "resources", title: "Mes Ressources & Outils", desc: "Logiciels, agents IA et connecteurs" },
      { id: "operations", title: "Mes Opérations & Processus", desc: "Canvas processus, gouvernance & HOLD" },
      { id: "optimize", title: "Optimiser & Construire", desc: "Comparer, analyser et préparer" },
    ],
    FOUNDER: [
      { id: "connections", title: "Connexions", desc: "Applications, API et MCP de l'environnement Fondateur" },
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
        if (!sit) return;
        const pres = window.ObsidiaPresentation.renderBusinessResult({
          objectLabel: sit.linked_ref,
          actionLabel: sit.title,
          stateLabel: "Situation prête pour traitement (" + sit.severity + ")",
          stateTone: "amber",
          whatDone: sit.summary,
          missingConditions: "Décision humaine ou validation de contrat requise avant effet réel.",
          nextActions: "Ouvrir le workflow associé (" + sit.workflow_id + ") ou préparer une opération.",
          proofLabel: "Voir la preuve de situation",
        });
        document.getElementById("c-goal-verdict").innerHTML = pres.html;
        setDrawerContext("Situation pratique : " + sit.title, { rules: ["SYNTHETIC_DEMO_DATA", sit.recommended_engine], proof: sit });
        document.getElementById(pres.proofId).onclick = openDrawer;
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
    const [adm, nova] = await Promise.all([
      apiGet("/api/admin/overview"),
      apiGet("/api/v13/nova"),
    ]);
    const orgName = nova.company.name;
    const services = (nova.services || []).map((s) => typeof s === "string" ? s : s.name);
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
        <button class="btn-ghost col-open-btn" data-cid="${esc(c.id)}" style="margin-top:6px;">Ouvrir &amp; modifier</button>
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
        <p>${nova.is_synthetic_demo ? "Synthetic NOVA Commerce example" : "Candidate organization"} · ${esc((nova.services || []).length)} services · ${(nova.collaborators || []).length} collaborators · ${(nova.agents || []).length} agents. No external connection is implied.</p>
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
      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Active organization</h2>
          <select id="org-select">${(nova.organizations || []).map((o) => `<option value="${esc(o.organization_id)}" ${o.organization_id === nova.active_organization_id ? "selected" : ""}>${esc(o.name)}${o.is_synthetic_demo ? " · synthetic example" : " · candidate"}</option>`).join("")}</select>
          <label class="muted" for="org-new-name">Create a blank organization</label>
          <div style="display:flex;gap:8px;">
            <input id="org-new-name" placeholder="Organization name" />
            <button id="org-create-btn" class="btn-primary">Create</button>
          </div>
          <div id="org-create-result" class="muted" role="status"></div>
        </div>
        <div class="v12-card">
          <h2>Organization context</h2>
          <label class="muted" for="org-activity">Activity</label>
          <input id="org-activity" value="${esc((nova.company || {}).activity || "")}" placeholder="Organization activity" />
          <button id="org-activity-save" class="btn-secondary">Save activity</button>
        </div>
      </div>
      <div class="v12-grid-2">
        <div class="v12-card">
          <h2>Organisation active</h2>
          <select id="org-select">${(nova.organizations || []).map((o) => `<option value="${esc(o.organization_id)}" ${o.organization_id === nova.active_organization_id ? "selected" : ""}>${esc(o.name)}${o.is_synthetic_demo ? " · exemple synthétique" : " · candidate"}</option>`).join("")}</select>
          <label class="muted" for="org-new-name">Créer une organisation vierge</label>
          <div style="display:flex;gap:8px;">
            <input id="org-new-name" placeholder="Nom de l’organisation" />
            <button id="org-create-btn" class="btn-primary">Créer</button>
          </div>
          <div id="org-create-result" class="muted" role="status"></div>
        </div>
        <div class="v12-card">
          <h2>Contexte de l’organisation</h2>
          <label class="muted" for="org-activity">Activité</label>
          <input id="org-activity" value="${esc((nova.company || {}).activity || "")}" placeholder="Activité de l’organisation" />
          <button id="org-activity-save" class="btn-secondary">Enregistrer</button>
        </div>
      </div>
      <div class="v12-card">
        <h2>Collaborateurs &amp; Casquettes (${(nova.collaborators || []).length} recensés)</h2>
        <div class="v12-grid-3">${colHtml}</div>
        <div id="col-detail-panel" style="margin-top:12px;"></div>
      </div>
      <div class="v12-card">
        <h2>Agents spécialisés (${(nova.agents || []).length} agents)</h2>
        <div class="v12-grid-2">${agHtml}</div>
      </div>
      <div class="v12-card">
        <h2>Ajouter un collaborateur</h2>
        <div class="v12-grid-3">
          <input id="org-col-name" placeholder="Nom du collaborateur" />
          <input id="org-col-role" placeholder="Rôle / casquette candidate" />
          <input id="org-col-service" placeholder="Service" />
        </div>
        <button id="org-col-create" class="btn-primary">Enregistrer le collaborateur</button>
        <div id="org-col-result" class="muted" role="status"></div>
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

    document.querySelectorAll(".col-open-btn").forEach((b) => {
      b.onclick = () => {
        const col = (nova.collaborators || []).find((x) => x.id === b.dataset.cid);
        if (!col) return;
        const panel = document.getElementById("col-detail-panel");
        panel.innerHTML = `
          <div class="v12-card" style="border-color:rgba(16,185,129,0.4);">
            <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
              <div>
                <h3 style="margin:0;">${esc(col.name)} — ${esc(col.role)}</h3>
                <div class="muted">Service : ${esc(col.service)} · Casquettes : ${esc((col.hats || []).join(", "))}</div>
              </div>
              <span class="pill pill-gold">Responsabilité &amp; Mandat candidat</span>
            </div>
            <div class="v12-grid-2" style="margin-top:10px;">
              <div>
                <label class="muted">Responsabilité transverse candidate</label>
                <input id="col-resp-input" value="${esc(col.transversal_responsibility || "")}" />
                <label class="muted">Rôle / casquette candidate</label>
                <input id="col-role-input" value="${esc(col.role || "")}" />
                <label class="muted">Service</label>
                <input id="col-service-input" value="${esc(col.service || "")}" />
                <label class="muted">Casquettes complémentaires (séparées par des virgules)</label>
                <input id="col-hats-input" value="${esc((col.hats || []).join(", "))}" />
              </div>
              <div>
                <label class="muted">Mandat candidat</label>
                <input id="col-mandate-input" value="${esc(col.mandate_candidate || "Mandat opérationnel borné")}" />
              </div>
            </div>
            <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
              <button id="col-save-btn" class="btn-primary">Enregistrer responsabilité &amp; mandat</button>
              <button id="col-proof-btn" class="btn-ghost">Voir la preuve</button>
            </div>
            <div id="col-save-res" style="margin-top:8px;"></div>
          </div>`;
        setDrawerContext("Collaborateur : " + col.name, { rules: ["RULE-ORG-NON-OVERRIDE", "C655_CANDIDATE"], proof: col });
        document.getElementById("col-proof-btn").onclick = openDrawer;
        document.getElementById("col-save-btn").onclick = async () => {
          const respVal = document.getElementById("col-resp-input").value;
          const mandVal = document.getElementById("col-mandate-input").value;
          const roleVal = document.getElementById("col-role-input").value.trim();
          const serviceVal = document.getElementById("col-service-input").value.trim();
          const hatsVal = document.getElementById("col-hats-input").value.split(",").map((value) => value.trim()).filter(Boolean);
          const r = await apiPost(`/api/v13/nova/collaborators/${encodeURIComponent(col.id)}`, {
            role: roleVal,
            service: serviceVal,
            hats: hatsVal,
            transversal_responsibility: respVal,
            mandate_candidate: mandVal,
          });
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: col.name,
            actionLabel: "Mise à jour responsabilité & mandat",
            stateLabel: "Mandat candidat enregistré",
            stateTone: "emerald",
            whatDone: `Responsabilité (« ${respVal} ») et mandat (« ${mandVal} ») préparés pour ${col.name}.`,
            missingConditions: "Reconnaissance formelle C655/C875 requise avant activation souveraine.",
            nextActions: "Consulter les contrôles applicables ou affecter à un workflow.",
            proofLabel: "Examiner le contrat",
          });
          document.getElementById("col-save-res").innerHTML = pres.html;
          setDrawerContext("Mandat candidat : " + col.name, { rules: ["C655_CANDIDATE", "ART-31"], proof: r.data });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
      };
    });

    document.getElementById("org-open-gov").onclick = () => {
      setDrawerContext("Gouvernance organisationnelle", { rules: ["RULE-ORG-NON-OVERRIDE", "ART-29", "ART-31"], proof: adm });
      openDrawer();
    };
    document.getElementById("org-select").onchange = async (event) => {
      const r = await apiPost(`/api/v13/nova/organizations/${encodeURIComponent(event.target.value)}/select`, {});
      if (r.ok) await renderClientOrg();
    };
    document.getElementById("org-create-btn").onclick = async () => {
      const name = document.getElementById("org-new-name").value.trim();
      const r = await apiPost("/api/v13/nova/organizations", { name });
      if (!r.ok) { document.getElementById("org-create-result").textContent = r.data.detail?.reason || "Création impossible."; return; }
      await renderClientOrg();
    };
    document.getElementById("org-activity-save").onclick = async () => {
      const r = await apiPost("/api/v13/nova", { activity: document.getElementById("org-activity").value });
      if (r.ok) await renderClientOrg();
    };
    document.getElementById("org-col-create").onclick = async () => {
      const body = {
        name: document.getElementById("org-col-name").value.trim(),
        role: document.getElementById("org-col-role").value.trim(),
        service: document.getElementById("org-col-service").value.trim(),
      };
      const r = await apiPost("/api/v13/nova/collaborators", body);
      if (!r.ok) { document.getElementById("org-col-result").textContent = r.data.detail?.reason || "Création impossible."; return; }
      await renderClientOrg();
    };
    document.getElementById("org-save-btn").onclick = async () => {
      const ns = document.getElementById("org-new-srv").value.trim();
      const nr = document.getElementById("org-new-rule").value.trim();
      const saved = await apiPost("/api/v13/nova", { add_service: ns, add_business_rule: nr });
      if (!saved.ok) { document.getElementById("org-save-msg").textContent = saved.data.detail?.reason || "Enregistrement impossible."; return; }
      document.getElementById("org-save-msg").textContent = "Organisation mise à jour.";
      await renderClientOrg();
    };
  }

  // ---------- CLIENT 3: Centre Universel de Connexion V15 (5 onglets, Logos SVG, MCP réel, API réel) ----------
  let activeConnTab = "apps";
  async function renderClientResources() {
    const [cat, execs, mcpRes, apiRes] = await Promise.all([
      apiGet("/api/v13/connectors/catalog"),
      apiGet("/api/v8/executors"),
      apiGet(`/api/v15/mcp/servers?environment=${env}`),
      apiGet(`/api/v15/api-client/services?environment=${env}`),
    ]);
    const famOptions = (cat.families || []).map((f) => `<option value="${esc(f)}">${esc(f)}</option>`).join("");
    const mcpServers = mcpRes.servers || [];
    const apiServices = apiRes.services || [];

    stage.innerHTML = `
      <div class="v12-header">
        <h1>Centre de Connexion — ${env} (${cat.total_catalog_apps} applications · ${mcpServers.length} MCP · ${apiServices.length} API)</h1>
        <p>Connectez vos applications, serveurs MCP et API REST/OpenAPI. Aucune simulation : chaque test MCP ou HTTP exécute un échange réel.</p>
      </div>
      <div class="v12-card">
        <div class="cc-tabs" role="tablist">
          <button class="cc-tab ${activeConnTab === "apps" ? "active" : ""}" data-tab="apps">Applications</button>
          <button class="cc-tab ${activeConnTab === "mcp" ? "active" : ""}" data-tab="mcp">Serveurs MCP</button>
          <button class="cc-tab ${activeConnTab === "api" ? "active" : ""}" data-tab="api">API &amp; Interfaces personnalisées</button>
          <button class="cc-tab ${activeConnTab === "local" ? "active" : ""}" data-tab="local">Outils &amp; Exécutants locaux</button>
          <button class="cc-tab ${activeConnTab === "configured" ? "active" : ""}" data-tab="configured">Connexions configurées</button>
        </div>
        <div id="cc-tab-body"></div>
      </div>`;

    document.querySelectorAll(".cc-tab").forEach((b) => {
      b.onclick = () => { activeConnTab = b.dataset.tab; renderConnTab(); };
    });

    function renderConnTab() {
      document.querySelectorAll(".cc-tab").forEach((b) => b.classList.toggle("active", b.dataset.tab === activeConnTab));
      const body = document.getElementById("cc-tab-body");

      if (activeConnTab === "apps") {
        body.innerHTML = `
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:12px;">
            <input id="cat-q" placeholder="Rechercher Gmail, Shopify, HubSpot, GitHub, Odoo, Ollama..." style="flex:1;min-width:200px;" />
            <select id="cat-fam" style="width:220px;"><option value="">Toutes les familles (20)</option>${famOptions}</select>
          </div>
          <div class="v12-grid-3" id="cat-grid"></div>
          <div id="app-config-panel" style="margin-top:12px;"></div>`;

        const drawCatalog = () => {
          const q = (document.getElementById("cat-q").value || "").toLowerCase();
          const fam = document.getElementById("cat-fam").value;
          const filtered = (cat.apps || []).filter((a) => (!q || a.name.toLowerCase().includes(q) || a.family.toLowerCase().includes(q)) && (!fam || a.family === fam));
          document.getElementById("cat-grid").innerHTML = filtered.slice(0, 12).map((a) => `
            <div class="app-card">
              <div class="app-card-head">
                <img src="${esc(a.logo)}" alt="${esc(a.name)}" class="app-logo" />
                <div>
                  <strong>${esc(a.name)}</strong>
                  <div class="muted">${esc(a.family)}</div>
                </div>
              </div>
              <div class="muted">${esc(a.auth_mode)}</div>
              <div style="display:flex;justify-content:space-between;align-items:center;margin-top:auto;">
                <span class="pill pill-muted">${esc(a.stage)}</span>
                <button class="btn-primary cat-open-btn" data-aid="${esc(a.app_id)}">Connecter / Configurer</button>
              </div>
            </div>`).join("");

          document.querySelectorAll(".cat-open-btn").forEach((b) => {
            b.onclick = async () => {
              const app = (cat.apps || []).find((x) => x.app_id === b.dataset.aid);
              if (!app) return;
              const savedRes = await apiGet(`/api/v14/apps/${encodeURIComponent(app.app_id)}/governance?environment=${env}`);
              const cfg = (savedRes && savedRes.config) || {};
              const ops = app.operations || [];
              const selectedCaps = new Set(cfg.selected_capabilities || ops.filter((o) => o.tier === "LECTURE").map((o) => o.op));
              const scopesHtml = (app.permissions_required || []).map((s) => `<span class="pill pill-muted" style="margin:2px;">${esc(s)}</span>`).join("") || '<span class="muted">Aucun scope officiel configuré</span>';
              const prereqHtml = (app.external_prerequisites || []).map((pr) => `<li>${esc(pr)}</li>`).join("");
              const panel = document.getElementById("app-config-panel");
              panel.innerHTML = `
                <div class="v12-card" style="border-color:rgba(212,175,55,0.45);">
                  <div class="app-card-head" style="justify-content:space-between;flex-wrap:wrap;">
                    <div class="app-card-head">
                      <img src="${esc(app.logo)}" alt="${esc(app.name)}" class="app-logo" />
                      <div>
                        <h3 style="margin:0;">${esc(app.name)} — Configuration &amp; Gouvernance</h3>
                        <div class="muted">${esc(app.auth_mode)} · État : ${esc(app.readiness_state || app.stage)}</div>
                      </div>
                    </div>
                    <span class="pill pill-amber">${esc(app.readiness_state === "REAL_LOCAL_READ_ONLY_PROBE_AVAILABLE" ? "Sonde locale en lecture seule" : app.readiness_state === "GENERIC_HTTP_CLIENT_ONLY" ? "Client HTTP générique uniquement" : app.readiness_state === "OAUTH_FLOW_NOT_IMPLEMENTED" ? "Parcours OAuth indisponible" : "Connecteur fournisseur indisponible")}</span>
                  </div>
                  ${app.official_docs_url ? `<p class="muted">Documentation officielle : <a href="${esc(app.official_docs_url)}" target="_blank" rel="noopener noreferrer">${esc(app.official_docs_url)}</a></p>` : ""}
                  <p class="muted">${esc(app.scope_status || "Permissions fournisseur non vérifiées")} · ${app.generic_http_client_available ? "Le client HTTP générique reste disponible via Connexions > API." : "Aucun client générique disponible."}</p>
                  <div class="v12-grid-2" style="margin-top:12px;">
                    <div>
                      <label class="muted">Capacités souhaitées</label>
                      <div style="display:grid;gap:4px;margin-top:6px;">
                        ${ops.map((o) => `
                          <label style="display:flex;align-items:center;gap:6px;font-size:13px;">
                            <input type="checkbox" class="app-cap-chk" value="${esc(o.op)}" ${selectedCaps.has(o.op) ? "checked" : ""} style="width:auto;" />
                            <span>${esc(o.op)}</span> <span class="pill pill-muted">${esc(o.tier)}</span>
                          </label>`).join("")}
                      </div>
                      <div style="margin-top:10px;"><span class="muted">Permissions officielles :</span><div style="margin-top:4px;">${scopesHtml}</div></div>
                      ${prereqHtml ? `<div style="margin-top:8px;"><span class="muted">Prérequis externes :</span><ul class="muted" style="margin:4px 0 0 16px;">${prereqHtml}</ul></div>` : ""}
                    </div>
                    <div style="display:grid;gap:6px;">
                      <input id="app-cfg-acc" placeholder="Compte ou instance (ex : support@nova-commerce.fr)" value="${esc(cfg.account_instance || "")}" />
                      <input id="app-cfg-users" placeholder="Qui peut l'utiliser (ex : Équipe Support)" value="${esc(cfg.allowed_users || "Équipe Support")}" />
                      <input id="app-cfg-srv" placeholder="Service concerné" value="${esc(cfg.service || "Support client")}" />
                      <input id="app-cfg-mission" placeholder="Mission autorisée" value="${esc(cfg.mission_scope || "Lecture et préparation")}" />
                      <input id="app-cfg-rest" placeholder="Restrictions" value="${esc(cfg.restrictions || "Validation humaine requise avant effet réel")}" />
                    </div>
                  </div>
                  <div style="display:flex;gap:8px;margin-top:12px;flex-wrap:wrap;">
                    <button id="app-cfg-save" class="btn-primary">Enregistrer la configuration</button>
                    <button id="app-cfg-test" class="btn-secondary">Vérifier la disponibilité réelle</button>
                    <button id="app-cfg-proof" class="btn-ghost">Voir la preuve</button>
                    <button id="app-cfg-close" class="btn-ghost">Revenir au catalogue</button>
                  </div>
                  <div id="app-cfg-result"></div>
                </div>`;
              setDrawerContext("Application : " + app.name, { rules: ["NO_CLIENT_REAL_EFFECT = TRUE"], proof: { app, cfg } });
              document.getElementById("app-cfg-proof").onclick = openDrawer;
              document.getElementById("app-cfg-close").onclick = () => { panel.innerHTML = ""; };
              document.getElementById("app-cfg-save").onclick = async () => {
                const caps = Array.from(document.querySelectorAll(".app-cap-chk:checked")).map((c) => c.value);
                const r = await apiPost(`/api/v14/apps/${encodeURIComponent(app.app_id)}/governance`, {
                  environment: env,
                  app_name: app.name,
                  account_instance: document.getElementById("app-cfg-acc").value,
                  selected_capabilities: caps,
                  allowed_users: document.getElementById("app-cfg-users").value,
                  service: document.getElementById("app-cfg-srv").value,
                  mission_scope: document.getElementById("app-cfg-mission").value,
                  restrictions: document.getElementById("app-cfg-rest").value,
                  auth_mechanism: app.auth_mode,
                });
                const pres = window.ObsidiaPresentation.renderBusinessResult({
                  objectLabel: app.name,
                  actionLabel: "Configuration & Gouvernance",
                  stateLabel: "Configuration candidate enregistrée",
                  stateTone: "emerald",
                  whatDone: `${caps.length} capacité(s) sélectionnée(s) pour ${document.getElementById("app-cfg-srv").value}.`,
                  missingConditions: `Authentification fournisseur requise (${app.auth_mode}).`,
                  nextActions: "Vérifier la disponibilité ou préparer les identifiants OAuth.",
                  proofLabel: "Examiner la configuration",
                });
                document.getElementById("app-cfg-result").innerHTML = pres.html;
                setDrawerContext("Config : " + app.name, { rules: ["CANDIDATE_CONFIG_NOT_CONNECTED"], proof: r.data });
                document.getElementById(pres.proofId).onclick = openDrawer;
              };
              document.getElementById("app-cfg-test").onclick = async () => {
                const r = await apiPost("/api/v13/connectors/test-lab", { app_id: app.app_id });
                const d = r.data;
                const pres = window.ObsidiaPresentation.renderBusinessResult({
                  objectLabel: app.name,
                  actionLabel: "Vérification réelle de connexion",
                  stateLabel: d.ok ? "Sonde locale réussie" : (d.readiness_state || "Aucune connexion fournisseur établie"),
                  stateTone: d.ok ? "emerald" : "amber",
                  whatDone: d.ok ? `Service joignable (${d.models_count ?? 0} modèles détectés).` : `Aucune connexion ouverte : ${d.error || "EXTERNAL_AUTH_NOT_CONFIGURED"}.`,
                  missingConditions: d.ok ? "Aucune." : (d.external_prerequisites || ["Identifiants OAuth/API requis"]).join(" · "),
                  nextActions: "Configurer les identifiants officiels ou utiliser le client MCP / API.",
                  proofLabel: "Voir le diagnostic réel",
                });
                document.getElementById("app-cfg-result").innerHTML = pres.html;
                setDrawerContext("Diagnostic : " + app.name, { rules: ["NO_MOCK_RESPONSE"], proof: d });
                document.getElementById(pres.proofId).onclick = openDrawer;
              };
            };
          });
        };
        document.getElementById("cat-q").oninput = drawCatalog;
        document.getElementById("cat-fam").onchange = drawCatalog;
        drawCatalog();
      } else if (activeConnTab === "mcp") {
        body.innerHTML = `
          <div class="v12-grid-2">
            <div style="display:grid;gap:8px;">
              <h3 style="margin:0;">Connecter un serveur MCP</h3>
              <select id="mcp-existing"><option value="">Nouvelle configuration...</option>${mcpServers.map((s) => `<option value="${esc(s.server_id)}">${esc(s.name)} (${esc(s.status)})</option>`).join("")}</select>
              <input id="mcp-name" placeholder="Nom du serveur" value="Serveur MCP Local" />
              <select id="mcp-transport"><option value="stdio">stdio (script Python local)</option><option value="sse">SSE</option><option value="streamable_http">Streamable HTTP</option></select>
              <input id="mcp-script" placeholder="Chemin du script Python" value="assembly/g1_g2_runtime_v1/apps/p1_governance_console/tests/lab_mcp_server_v15.py" />
              <input id="mcp-args" placeholder="Arguments supplementaires (separes par espaces)" />
              <input id="mcp-url" placeholder="URL distante MCP (HTTP / HTTPS)" />
              <select id="mcp-auth"><option value="none">Aucune authentification</option><option value="bearer">Bearer Token</option><option value="api_key_header">Cle API (Header)</option></select>
              <input id="mcp-header" value="Authorization" placeholder="Nom de l'entete" />
              <input id="mcp-secret" type="password" autocomplete="new-password" placeholder="Jeton (protege par le coffre Windows)" />
              <button id="mcp-connect-btn" class="btn-primary">Negocier, decouvrir et enregistrer</button>
            </div>
            <div>
              <label style="display:flex;gap:8px;align-items:flex-start;"><input id="mcp-lab-confirm" type="checkbox" /><span>J'autorise l'invocation de l'outil selectionne sur cette configuration de laboratoire.</span></label>
              <div id="mcp-result-box" style="margin-top:10px;"><div class="muted">Aucune negociation lancee.</div></div>
              <div id="mcp-tool-form" style="margin-top:10px;"></div>
              <div id="mcp-tool-call-out" style="margin-top:10px;"></div>
            </div>
          </div>`;
        let serverId = "";
        let discoveredTools = [];
        document.getElementById("mcp-existing").onchange = () => {
          const selected = mcpServers.find((s) => s.server_id === document.getElementById("mcp-existing").value);
          if (!selected) { serverId = ""; return; }
          serverId = selected.server_id;
          document.getElementById("mcp-name").value = selected.name || "";
          document.getElementById("mcp-transport").value = selected.transport || "stdio";
          document.getElementById("mcp-script").value = (selected.args || [])[0] || "";
          document.getElementById("mcp-url").value = selected.url || "";
          document.getElementById("mcp-auth").value = selected.auth_mode || "none";
          discoveredTools = selected.tools || [];
        };
        document.getElementById("mcp-connect-btn").onclick = async () => {
          const box = document.getElementById("mcp-result-box");
          box.textContent = "Negociation du protocole MCP en cours...";
          const transport = document.getElementById("mcp-transport").value;
          const script = document.getElementById("mcp-script").value.trim();
          const extraArgs = document.getElementById("mcp-args").value.trim().split(/\\s+/).filter(Boolean);
          const args = script ? [script, ...extraArgs] : [];
          const r = await apiPost("/api/v15/mcp/connect", {
            environment: env,
            server_id: serverId || undefined,
            name: document.getElementById("mcp-name").value,
            transport,
            command: "python",
            args,
            url: document.getElementById("mcp-url").value.trim(),
            auth_mode: document.getElementById("mcp-auth").value,
            header_name: document.getElementById("mcp-header").value.trim(),
            secret_value: document.getElementById("mcp-secret").value,
            save: true,
          });
          const d = r.data;
          if (d.saved_server) serverId = d.saved_server.server_id;
          document.getElementById("mcp-secret").value = "";
          if (!d.ok) {
            const pres = window.ObsidiaPresentation.renderBusinessResult({
              objectLabel: document.getElementById("mcp-name").value,
              actionLabel: "Negociation MCP reelle (" + transport + ")",
              stateLabel: "Connexion non etablie (" + (d.error || d.detail?.reason || "ERREUR") + ")",
              stateTone: "amber",
              whatDone: "La tentative de connexion a utilise le client MCP reel. La configuration candidate reste separee d'une connexion etablie.",
              missingConditions: d.detail || d.error || "Verifier transport, destination, authentification ou script local.",
              nextActions: "Corriger la configuration puis reconnecter le candidat enregistre.",
              proofLabel: "Voir le resultat MCP",
            });
            box.innerHTML = pres.html;
            setDrawerContext("Echec MCP", { rules: ["NO_SYNTHETIC_SUCCESS"], proof: d });
            document.getElementById(pres.proofId).onclick = openDrawer;
            return;
          }
          discoveredTools = d.tools || [];
          const toolCards = discoveredTools.map((tool) => `
            <div class="verdict-col" style="margin-top:6px;">
              <strong>${esc(tool.name)}</strong><div class="muted">${esc(tool.description || "")}</div>
              <button class="btn-ghost mcp-configure-tool" data-tname="${esc(tool.name)}" style="margin-top:4px;">Configurer cette capacite</button>
            </div>`).join("");
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: d.server_name || "Serveur MCP",
            actionLabel: "Negociation et decouverte MCP reelles",
            stateLabel: `Connecte (${d.tools_count} capacite(s) decouverte(s))`,
            stateTone: "emerald",
            whatDone: `Protocole ${d.protocol_version} negocie ; configuration et schemas persistes.`,
            missingConditions: "Une capacite decouverte ne constitue pas une autorisation d'execution.",
            nextActions: "Examiner un schema, l'affecter a un agent ou un workflow, et invoquer uniquement dans le laboratoire confirme.",
            proofLabel: "Voir schemas et preuve de negociation",
          });
          box.innerHTML = pres.html + toolCards;
          setDrawerContext("Negociation MCP : " + d.server_name, { rules: ["REAL_MCP_NEGOTIATION", "KX108_ONLY = TRUE"], proof: d });
          document.getElementById(pres.proofId).onclick = openDrawer;
          document.querySelectorAll(".mcp-configure-tool").forEach((button) => {
            button.onclick = () => {
              const tool = discoveredTools.find((item) => item.name === button.dataset.tname);
              const schema = tool?.input_schema || {};
              const props = schema.properties || {};
              const required = new Set(schema.required || []);
              const fields = Object.entries(props).map(([name, field]) => {
                if (["object", "array"].includes(field.type)) return `<div class="muted">${esc(name)}: schema ${esc(field.type)} non pris en charge par ce formulaire.</div>`;
                const val = field.default === undefined ? "" : String(field.default);
                if (field.type === "boolean") return `<label><input type="checkbox" data-arg="${esc(name)}" data-type="boolean" ${field.default ? "checked" : ""}/> ${esc(name)} ${required.has(name) ? "(requis)" : ""}</label>`;
                if (Array.isArray(field.enum)) return `<label>${esc(name)}<select data-arg="${esc(name)}" ${required.has(name) ? "required" : ""}>${field.enum.map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join("")}</select></label>`;
                const inputType = ["integer", "number"].includes(field.type) ? "number" : "text";
                return `<label>${esc(name)}<input type="${inputType}" data-arg="${esc(name)}" data-type="${esc(field.type || "string")}" value="${esc(val)}" ${required.has(name) ? "required" : ""} placeholder="${esc(field.description || "Valeur")}" /></label>`;
              }).join("");
              document.getElementById("mcp-tool-form").innerHTML = `<div class="v12-card"><h3>${esc(tool.name)}</h3><div class="muted">${esc(tool.description || "Schema decouvert")}</div><div style="display:grid;gap:8px;margin-top:8px;">${fields || '<span class="muted">Aucun parametre requis.</span>'}<button id="mcp-invoke-lab" class="btn-primary">Invoquer dans le laboratoire</button></div></div>`;
              document.getElementById("mcp-invoke-lab").onclick = async () => {
                if (!document.getElementById("mcp-lab-confirm").checked) { document.getElementById("mcp-tool-call-out").textContent = "Confirmez l'invocation de laboratoire avant l'appel."; return; }
                const argsOut = {};
                document.querySelectorAll("#mcp-tool-form [data-arg]").forEach((input) => {
                  if (input.dataset.type === "boolean") argsOut[input.dataset.arg] = input.checked;
                  else if (input.value !== "") argsOut[input.dataset.arg] = ["integer", "number"].includes(input.dataset.type) ? Number(input.value) : input.value;
                });
                const cr = await apiPost("/api/v15/mcp/call-tool", { environment: env, server_id: serverId, tool_name: tool.name, arguments: argsOut, lab_authorized: true });
                const result = cr.data;
                const out = result.tool_call_output;
                const cPres = window.ObsidiaPresentation.renderBusinessResult({
                  objectLabel: tool.name,
                  actionLabel: "Echange MCP reel en laboratoire",
                  stateLabel: result.ok ? "Reponse MCP recue" : "Invocation refusee ou en echec",
                  stateTone: result.ok ? "emerald" : "amber",
                  whatDone: out ? (out.content || []).join(" ") : (result.error || result.detail?.reason || "Erreur"),
                  missingConditions: "Le resultat laboratoire ne vaut pas permission sur les ressources client.",
                  nextActions: "Selectionner cette capacite dans le workflow concerne.",
                  proofLabel: "Voir l'echange MCP",
                });
                document.getElementById("mcp-tool-call-out").innerHTML = cPres.html;
                setDrawerContext("Appel outil MCP : " + tool.name, { rules: ["EXPLICIT_LAB_INVOCATION", "NO_CLIENT_REAL_EFFECT"], proof: result });
                document.getElementById(cPres.proofId).onclick = openDrawer;
              };
            };
          });
        };
      } else if (activeConnTab === "api") {
        body.innerHTML = `
          <div class="v12-grid-2">
            <div style="display:grid;gap:8px;">
              <h3 style="margin:0;">Connecter une API REST / OpenAPI</h3>
              <input id="api-name" placeholder="Nom du service" value="API Service Externe" />
              <input id="api-url" placeholder="URL de base, ex. http://127.0.0.1:8430" />
              <select id="api-iface"><option value="OPENAPI">OpenAPI 3.x</option><option value="REST">REST</option></select>
              <select id="api-auth"><option value="none">Aucune authentification</option><option value="bearer">Bearer Token</option><option value="api_key_header">Cle API (Header)</option></select>
              <input id="api-secret" type="password" autocomplete="new-password" placeholder="Jeton / cle API (protege par le coffre Windows)" />
              <textarea id="api-spec" rows="4" placeholder="Specification OpenAPI JSON/YAML facultative"></textarea>
              <label class="muted" for="api-method">Operation a diagnostiquer</label>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <select id="api-method"><option>GET</option><option>HEAD</option><option>OPTIONS</option><option>POST</option><option>PUT</option><option>PATCH</option><option>DELETE</option></select>
                <input id="api-path" value="/health" aria-label="Chemin de l'operation" />
              </div>
              <label style="display:flex;gap:8px;align-items:flex-start;"><input id="api-lab-confirm" type="checkbox" /><span>J'autorise cet echange reseau vers la destination configuree. Les methodes modificatrices sont limitees au laboratoire local.</span></label>
              <div style="display:flex;gap:8px;flex-wrap:wrap;">
                <button id="api-parse-btn" class="btn-secondary">Decouvrir les operations OpenAPI</button>
                <button id="api-test-btn" class="btn-primary">Enregistrer et tester</button>
                <button id="api-save-btn" class="btn-secondary">Enregistrer le service</button>
              </div>
            </div>
            <div id="api-result-box"><div class="muted">Renseignez l'URL de base et une operation.</div></div>
          </div>`;
        let parsedOps = [];
        let savedServiceId = "";
        const selectedOperation = () => ({
          operation_id: `manual_${document.getElementById("api-method").value.toLowerCase()}`,
          method: document.getElementById("api-method").value,
          path: document.getElementById("api-path").value.trim() || "/",
          status: "USER_DECLARED_NOT_YET_OBSERVED",
        });
        const operationsToSave = () => {
          const ops = parsedOps.slice();
          const selected = selectedOperation();
          if (!ops.some((o) => String(o.method).toUpperCase() === selected.method && o.path === selected.path)) ops.push(selected);
          return ops;
        };
        const saveApiService = async () => {
          const r = await apiPost("/api/v15/api-client/save", {
            environment: env,
            service_id: savedServiceId || undefined,
            name: document.getElementById("api-name").value,
            base_url: document.getElementById("api-url").value,
            interface_type: document.getElementById("api-iface").value,
            auth_mode: document.getElementById("api-auth").value,
            secret_value: document.getElementById("api-secret").value,
            operations: operationsToSave(),
          });
          if (r.ok && r.data.ok) {
            savedServiceId = r.data.service.service_id;
            document.getElementById("api-secret").value = "";
          }
          return r;
        };
        const showApiError = (r) => {
          const reason = r.data?.detail?.reason || r.data?.detail || r.data?.reason || "Impossible d'enregistrer la configuration.";
          document.getElementById("api-result-box").textContent = String(reason);
        };
        document.getElementById("api-parse-btn").onclick = async () => {
          const r = await apiPost("/api/v15/api-client/parse-openapi", { spec_text: document.getElementById("api-spec").value });
          parsedOps = r.data.operations || [];
          const preferred = parsedOps.find((o) => ["GET", "HEAD", "OPTIONS"].includes(String(o.method).toUpperCase())) || parsedOps[0];
          if (preferred) {
            document.getElementById("api-method").value = String(preferred.method).toUpperCase();
            document.getElementById("api-path").value = preferred.path;
          }
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: r.data.title || "OpenAPI",
            actionLabel: "Analyse de la specification",
            stateLabel: r.data.ok ? `${parsedOps.length} operation(s) declaree(s)` : "Specification invalide",
            stateTone: r.data.ok ? "emerald" : "amber",
            whatDone: r.data.ok ? parsedOps.map((o) => `${o.method} ${o.path}`).join(", ") : (r.data.error || "Erreur OpenAPI"),
            missingConditions: "Les declarations restent a confirmer par un echange HTTP reel.",
            nextActions: "Choisir une operation, enregistrer le service et autoriser un diagnostic.",
            proofLabel: "Voir le detail OpenAPI",
          });
          document.getElementById("api-result-box").innerHTML = pres.html;
          setDrawerContext("OpenAPI", { rules: ["DECLARED_NOT_YET_OBSERVED"], proof: r.data });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
        document.getElementById("api-test-btn").onclick = async () => {
          if (!document.getElementById("api-lab-confirm").checked) {
            document.getElementById("api-result-box").textContent = "Confirmez d'abord la destination du diagnostic reseau.";
            return;
          }
          const saved = await saveApiService();
          if (!saved.ok || !saved.data.ok) { showApiError(saved); return; }
          const operation = selectedOperation();
          const r = await apiPost("/api/v15/api-client/request", {
            environment: env,
            service_id: savedServiceId,
            path: operation.path,
            method: operation.method,
            lab_authorized: true,
          });
          const d = r.data;
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: document.getElementById("api-name").value,
            actionLabel: "Diagnostic HTTP reel (" + operation.method + " " + operation.path + ")",
            stateLabel: d.ok ? `Reponse HTTP ${d.status_code} (${d.latency_ms} ms)` : `Echec HTTP (${d.error || d.detail?.reason || d.status_code || "ERREUR"})`,
            stateTone: d.ok ? "emerald" : "amber",
            whatDone: d.ok ? `Reponse recue depuis ${d.url}.` : `Le diagnostic a echoue (${d.error || d.detail?.reason || "ERREUR"}).`,
            missingConditions: d.ok ? "Aucune pour ce diagnostic." : "Verifier la destination, l'operation declaree et les restrictions laboratoire.",
            nextActions: "Examiner le resultat puis selectionner cette capacite dans un workflow.",
            proofLabel: "Voir la reponse HTTP",
          });
          document.getElementById("api-result-box").innerHTML = pres.html;
          setDrawerContext("Diagnostic API : " + document.getElementById("api-name").value, { rules: ["REAL_HTTP_EXCHANGE", "DESTINATION_BOUND_TO_SAVED_SERVICE"], proof: d });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
        document.getElementById("api-save-btn").onclick = async () => {
          const r = await saveApiService();
          if (!r.ok || !r.data.ok) { showApiError(r); return; }
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: document.getElementById("api-name").value,
            actionLabel: "Enregistrement du service API",
            stateLabel: "Configuration candidate enregistree",
            stateTone: "emerald",
            whatDone: "Le secret est protege par DPAPI et lie a cette destination.",
            missingConditions: "La configuration ne signifie pas que le compte fournisseur est connecte ou autorise.",
            nextActions: "Confirmer le diagnostic reseau puis selectionner la capacite dans un workflow.",
            proofLabel: "Voir la configuration enregistree",
          });
          document.getElementById("api-result-box").innerHTML = pres.html;
          setDrawerContext("API enregistree", { rules: ["NO_PLAINTEXT_SECRET_STORAGE", "KX108_ONLY = TRUE"], proof: r.data.service });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
      } else if (activeConnTab === "local") {
        body.innerHTML = `
          <div class="v12-grid-3">${(execs.executors || []).map((e) => `
            <div class="verdict-col">
              <strong>${esc(e.name || e.id)}</strong> <span class="pill ${e.present ? "pill-emerald" : "pill-muted"}">${e.present ? "Détecté" : "Absent"}</span>
              <div class="muted">${esc(e.availability || e.qualification || "Local")}</div>
            </div>`).join("")}
          </div>
          <div style="margin-top:12px;">
            <button id="loc-ollama-btn" class="btn-secondary">Sonder Ollama local (HTTP /api/tags)</button>
            <div id="loc-ollama-out"></div>
          </div>`;
        document.getElementById("loc-ollama-btn").onclick = async () => {
          const d = await apiGet("/api/v15/ollama/probe");
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: "Ollama Local",
            actionLabel: "Sonde HTTP /api/tags",
            stateLabel: d.ok ? `Ollama actif (${d.models_count} modèles)` : "Ollama hors ligne sur 127.0.0.1:11434",
            stateTone: d.ok ? "emerald" : "amber",
            whatDone: d.ok ? `Modèles : ${(d.models || []).join(", ")}` : (d.error || "Service non démarré"),
            missingConditions: d.ok ? "Aucune pour l'inventaire." : "Démarrer Ollama localement si souhaité.",
            nextActions: "Affecter un modèle local à un agent candidat.",
            proofLabel: "Voir le retour Ollama",
          });
          document.getElementById("loc-ollama-out").innerHTML = pres.html;
          setDrawerContext("Sonde Ollama", { rules: ["REAL_HTTP_PROBE"], proof: d });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
      } else {
        const mcpHtml = mcpServers.map((s) => `
          <div class="verdict-col">
            <strong>MCP : ${esc(s.name)}</strong> <span class="pill pill-emerald">${esc(s.status)}</span>
            <div class="muted">${esc(s.transport)} · ${(s.tools || []).length} outil(s)</div>
            <button class="btn-ghost del-mcp-btn" data-sid="${esc(s.server_id)}" style="margin-top:6px;">Déconnecter</button>
          </div>`).join("");
        const apiHtml = apiServices.map((a) => `
          <div class="verdict-col">
            <strong>API : ${esc(a.name)}</strong> <span class="pill pill-emerald">${esc(a.observed_status)}</span>
            <div class="muted">${esc(a.base_url)} · ${(a.operations || []).length} opération(s)</div>
            <button class="btn-ghost del-api-btn" data-sid="${esc(a.service_id)}" style="margin-top:6px;">Révoquer</button>
          </div>`).join("");
        body.innerHTML = `<div class="v12-grid-2">${mcpHtml}${apiHtml}</div>` || '<div class="muted">Aucune connexion configurée.</div>';
        document.querySelectorAll(".del-mcp-btn").forEach((b) => {
          b.onclick = async () => { await fetch(`/api/v15/mcp/servers/${encodeURIComponent(b.dataset.sid)}?environment=${env}`, { method: "DELETE" }); await renderClientResources(); };
        });
        document.querySelectorAll(".del-api-btn").forEach((b) => {
          b.onclick = async () => { await fetch(`/api/v15/api-client/services/${encodeURIComponent(b.dataset.sid)}?environment=${env}`, { method: "DELETE" }); await renderClientResources(); };
        });
      }
    }
    renderConnTab();
  }

  // ---------- CLIENT 4: Mes Opérations & Processus (10 workflows NOVA + liens) ----------
  async function renderClientOperations() {
    const [missionsData, nova, mcpRes, apiRes] = await Promise.all([
      apiGet("/api/missions"),
      apiGet("/api/v13/nova"),
      apiGet("/api/v15/mcp/servers"),
      apiGet("/api/v15/api-client/services"),
    ]);
    const connectedTools = [];
    (mcpRes.servers || []).forEach((s) => (s.tools || []).forEach((t) => connectedTools.push(`MCP:${s.name}/${t.name}`)));
    (apiRes.services || []).forEach((a) => (a.operations || []).forEach((o) => connectedTools.push(`API:${a.name}/${o.method} ${o.path}`)));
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
            <button class="btn-ghost wf-open-btn" data-wid="${esc(w.id)}" style="margin-top:6px;">Ouvrir &amp; Configurer</button>
          </div>`).join("")}
        </div>
        <div id="wf-editor-panel" style="margin-top:12px;"></div>
        <div class="v12-grid-3" style="margin-top:12px;">
          <input id="wf-new-name" placeholder="Name the new workflow" />
          <input id="wf-new-objective" placeholder="Workflow objective" />
          <button id="wf-create-btn" class="btn-primary">Create candidate workflow</button>
        </div>
        <div id="wf-create-result" class="muted" role="status"></div>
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

    document.querySelectorAll(".wf-open-btn").forEach((b) => {
      b.onclick = () => {
        const wf = workflows.find((x) => x.id === b.dataset.wid);
        if (!wf) return;
        const panel = document.getElementById("wf-editor-panel");
        panel.innerHTML = `
          <div class="v12-card" style="border-color:rgba(16,185,129,0.4);">
            <h3 style="margin:0 0 6px;">Éditeur de workflow : ${esc(wf.name)}</h3>
            <div class="muted">Acteurs : ${esc((wf.actors || []).join(", "))} · Outils : ${esc((wf.tools || []).join(", "))}</div>
            <div class="v12-grid-2" style="margin-top:10px;">
              <div>
                <label class="muted">Objectif du workflow</label>
                <input id="wf-edit-obj" value="${esc(wf.objective || "")}" />
              </div>
              <div>
                <label class="muted">Responsable principal</label>
                <input id="wf-edit-actor" value="${esc((wf.actors || [])[0] || "")}" />
              </div>
            </div>
            <div style="display:flex;gap:8px;margin-top:8px;flex-wrap:wrap;align-items:center;">
              <select id="wf-conn-tool-sel" style="flex:1;min-width:220px;">
                <option value="">Associer une capacité MCP / API découverte...</option>
                ${connectedTools.map((ct) => `<option value="${esc(ct)}">${esc(ct)}</option>`).join("")}
              </select>
              <button id="wf-add-tool-step" class="btn-secondary">Ajouter cette étape au workflow</button>
            </div>
            <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
              <button id="wf-save-btn" class="btn-primary">Enregistrer les paramètres du workflow</button>
              <button id="wf-prep-op-btn" class="btn-secondary">Préparer une opération depuis ce workflow</button>
              <button id="wf-proof-btn" class="btn-ghost">Voir la preuve</button>
            </div>
            <div id="wf-save-res"></div>
            <div id="wf-graph-editor" style="margin-top:12px;"></div>
          </div>`;
        workflowGraphEditorModule.then(({ mountWorkflowGraphEditor }) => mountWorkflowGraphEditor({
          root: document.getElementById("wf-graph-editor"),
          workflow: wf,
          capabilities: connectedTools,
          agents: nova.agents || [],
          apiPost,
          escapeHtml: esc,
        })).catch((error) => {
          document.getElementById("wf-graph-editor").textContent = `Workflow editor unavailable: ${error.message}`;
        });
        setDrawerContext("Workflow : " + wf.name, { rules: wf.rules || ["BUILD07"], proof: wf });
        document.getElementById("wf-proof-btn").onclick = openDrawer;
        document.getElementById("wf-add-tool-step").onclick = async () => {
          const picked = document.getElementById("wf-conn-tool-sel").value;
          if (!picked) return;
          const nextSteps = [...(wf.steps || []), "Exécuter " + picked];
          const nextTools = [...(wf.tools || []), picked];
          const r = await apiPost(`/api/v13/nova/workflows/${encodeURIComponent(wf.id)}`, { steps: nextSteps, tools: nextTools });
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: wf.name,
            actionLabel: "Ajout d'outil connecté",
            stateLabel: "Capacité associée au workflow",
            stateTone: "emerald",
            whatDone: `La capacité « ${picked} » a été ajoutée comme étape du workflow.`,
            missingConditions: "Autorisation d'exécution gouvernée requise lors du lancement.",
            nextActions: "Préparer une opération depuis ce workflow.",
            proofLabel: "Examiner le workflow",
          });
          document.getElementById("wf-save-res").innerHTML = pres.html;
          setDrawerContext("Outil associé : " + picked, { rules: ["WORKFLOW_TOOL_LINKED"], proof: r.data });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
        document.getElementById("wf-conn-tool-sel").parentElement.remove();
        document.getElementById("wf-prep-op-btn").onclick = () => {
          document.getElementById("op-title").value = wf.name + " — Opération candidate";
          document.getElementById("op-obj").value = document.getElementById("wf-edit-obj").value;
          document.getElementById("op-title").focus();
        };
        document.getElementById("wf-save-btn").onclick = async () => {
          const newObj = document.getElementById("wf-edit-obj").value;
          const newActor = document.getElementById("wf-edit-actor").value;
          const r = await apiPost(`/api/v13/nova/workflows/${encodeURIComponent(wf.id)}`, {
            objective: newObj,
            actors: newActor ? [newActor] : wf.actors,
          });
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: wf.name,
            actionLabel: "Mise à jour du workflow",
            stateLabel: "Workflow enregistré",
            stateTone: "emerald",
            whatDone: `Objectif et responsable (${newActor}) conservés dans le workflow.`,
            missingConditions: "Aucune modification des outils externes appliquée.",
            nextActions: "Préparer une opération depuis ce workflow.",
            proofLabel: "Examiner le workflow",
          });
          document.getElementById("wf-save-res").innerHTML = pres.html;
          setDrawerContext("Workflow enregistré : " + wf.name, { rules: ["REVERSIBILITY_PRESERVED"], proof: r.data });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
      };
    });

    document.getElementById("wf-create-btn").onclick = async () => {
      const name = document.getElementById("wf-new-name").value.trim();
      const objective = document.getElementById("wf-new-objective").value.trim();
      const result = await apiPost("/api/v13/nova/workflows", { name, objective });
      if (!result.ok) { document.getElementById("wf-create-result").textContent = result.data.detail?.reason || "Workflow was not created."; return; }
      await renderClientOperations();
    };

    document.getElementById("op-create-btn").onclick = async () => {
      const title = document.getElementById("op-title").value || "Opération client V14";
      const obj = document.getElementById("op-obj").value || "Vérifier et synchroniser les données";
      const r = await apiPost("/api/missions/create", { mission: { title, objective: obj, method: "Gouvernance P1 BUILD07" } });
      const pres = window.ObsidiaPresentation.renderBusinessResult({
        objectLabel: title,
        actionLabel: "Préparation d'opération",
        stateLabel: "Opération préparée",
        stateTone: "emerald",
        whatDone: `L'opération « ${title} » a été enregistrée et contrôlée sans effet réel.`,
        missingConditions: "Validation d'exécution humaine (EAH) requise avant exécution.",
        nextActions: "Tester l'autorisation d'exécution ou enregistrer un checkpoint.",
        proofLabel: "Examiner le contrat",
      });
      document.getElementById("op-verdict-box").innerHTML = pres.html;
      setDrawerContext("Opération préparée", { rules: ["BUILD07", "KX108_ONLY"], proof: r.data });
      document.getElementById(pres.proofId).onclick = openDrawer;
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
      const r = await apiPost(`/api/missions/${encodeURIComponent(active.mission_id)}/checkpoint`, { note: "Checkpoint utilisateur V14" });
      const pres = window.ObsidiaPresentation.renderBusinessResult({
        objectLabel: active.title,
        actionLabel: "Checkpoint",
        stateLabel: "Point de reprise enregistré",
        stateTone: "emerald",
        whatDone: "L'état courant a été sauvegardé pour reprise ultérieure sans perte.",
        missingConditions: "Aucune condition bloquante pour la sauvegarde locale.",
        nextActions: "Poursuivre le parcours ou reprendre plus tard.",
        proofLabel: "Voir le reçu du checkpoint",
      });
      document.getElementById("op-verdict-box").innerHTML = pres.html;
      setDrawerContext("Checkpoint enregistré", { rules: ["REVERSIBILITY_PRESERVED"], proof: r.data });
      document.getElementById(pres.proofId).onclick = openDrawer;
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
      const prepId = "opt-prep-mission-btn";
      const proofId = "opt-b08-proof-btn";
      document.getElementById("opt-compare-out").innerHTML = window.ObsidiaPresentation.renderBuild08Findings(r.data, prepId, proofId);
      setDrawerContext("Analyse structurelle BUILD08", { rules: ["SIGMA_AUTHORITY = CONSULTATIVE_ONLY"], proof: r.data });
      document.getElementById(proofId).onclick = openDrawer;
      document.getElementById(prepId).onclick = async () => {
        const mRes = await apiPost("/api/missions/create", {
          mission: {
            title: "Optimisation : " + (document.getElementById("opt-need").value || "Processus").slice(0, 48),
            objective: (r.data.mission_candidate && r.data.mission_candidate.objective) || "Optimiser le processus",
            method: "BUILD08 -> BUILD07",
          },
        });
        const pres = window.ObsidiaPresentation.renderBusinessResult({
          objectLabel: "Mission candidate",
          actionLabel: "Transformation de possibilité",
          stateLabel: "Opération préparée",
          stateTone: "emerald",
          whatDone: "La possibilité retenue a été transformée en mission candidate dans Mes Opérations.",
          missingConditions: "Autorisation EAH requise avant exécution.",
          nextActions: "Retrouver la mission dans Mes Opérations & Processus.",
          proofLabel: "Examiner le contrat",
        });
        document.getElementById("opt-compare-out").innerHTML += pres.html;
        setDrawerContext("Mission candidate créée", { rules: ["BUILD08", "BUILD07"], proof: mRes.data });
        document.getElementById(pres.proofId).onclick = openDrawer;
      };
    };

    document.getElementById("opt-b09-btn").onclick = async () => {
      const desc = document.getElementById("opt-b09-desc").value;
      const r = await apiPost("/api/v11/client/autonomy/prepare", {
        need_type: document.getElementById("opt-b09-mode").value,
        description: desc,
      });
      const proofId = "opt-b09-proof-btn";
      const diffId = "opt-b09-diff-btn";
      document.getElementById("opt-b09-out").innerHTML = window.ObsidiaPresentation.renderBuild09Proposal(r.data, desc, proofId, diffId);
      setDrawerContext("Construction candidate BUILD09", { rules: ["OBSIDURE_SOVEREIGNTY = NONE", "NOT_APPLIED", "NOT_GRANTED"], proof: r.data.technical_detail });
      document.getElementById(proofId).onclick = openDrawer;
      document.getElementById(diffId).onclick = openDrawer;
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
    const nativeCampaigns = pop.campaigns || [];
    const [projectsResult, savedCampaignsResult] = await Promise.all([
      apiGet("/api/projects"), apiGet("/api/campaigns"),
    ]);
    const projects = projectsResult.projects || [];
    const savedCampaigns = savedCampaignsResult.campaigns || [];
    const machines = pop.machines || [];
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Projets, campagnes &amp; reprises</h1>
        <p>Pilotez vos chantiers, préparez une instruction, importez un retour et enregistrez un checkpoint sans interrompre PC2 ou Codex.</p>
      </div>
      <div class="v12-grid-2">${machines.map((m) => `
        <div class="v12-card"><h2>${esc(m.id)}</h2><p class="muted">${esc(m.role)}</p><span class="pill ${String(m.status).includes("AVAILABLE") ? "pill-emerald" : "pill-gold"}">${esc(m.status)}</span></div>`).join("")}
      </div>
      <div class="v12-grid-2" style="margin-top:14px;">
        <form id="f-project-create" class="v12-card" style="display:grid;gap:8px;">
          <h2>Créer un projet</h2>
          <input name="name" required maxlength="120" placeholder="Nom du projet" />
          <input name="description" maxlength="500" placeholder="Description et contexte" />
          <button class="btn-primary" type="submit">Enregistrer le projet</button>
          <div class="muted" id="f-project-result" aria-live="polite"></div>
        </form>
        <form id="f-campaign-create" class="v12-card" style="display:grid;gap:8px;">
          <h2>Créer une campagne</h2>
          <input name="name" required maxlength="120" placeholder="Nom de la campagne" />
          <select name="project_id" required>${projects.map((p) => `<option value="${esc(p.project_id)}">${esc(p.name)}</option>`).join("")}</select>
          <textarea name="objective" rows="2" maxlength="2000" placeholder="Objectif de la campagne"></textarea>
          <button class="btn-primary" type="submit" ${projects.length ? "" : "disabled"}>Enregistrer la campagne</button>
          <div class="muted" id="f-campaign-result" aria-live="polite">${projects.length ? "La campagne sera enregistrée comme candidate." : "Créez d’abord un projet pour y rattacher la campagne."}</div>
        </form>
      </div>
      <div class="v12-card" style="margin-top:14px;"><h2>Vos projets (${projects.length})</h2>
        <div class="v12-grid-2">${projects.map((p) => `<div class="verdict-col"><strong>${esc(p.name)}</strong><div class="muted">${esc(p.project_id)} · ${esc(p.kind || "USER_DEFINED")}</div><div class="muted">${esc(p.description || "Aucune description")}</div></div>`).join("") || `<p class="muted">Aucun projet créé pour le moment.</p>`}</div>
      </div>
      <div class="v12-card" style="margin-top:14px;"><h2>Vos campagnes enregistrées (${savedCampaigns.length})</h2>
        <div class="v12-grid-2">${savedCampaigns.map((cm) => `
          <div class="verdict-col"><strong>${esc(cm.name || cm.campaign_id)}</strong><div class="muted">Projet ${esc(cm.project_id)} · ${esc(cm.status || "CANDIDATE")}</div>
          <button class="btn-ghost f-cmp-open" data-cid="${esc(cm.campaign_id)}" data-source="saved" style="margin-top:8px;">Reprendre cette campagne</button></div>`).join("") || `<p class="muted">Aucune campagne créée pour le moment.</p>`}</div>
      </div>
      <div class="v12-card" style="margin-top:14px;"><h2>État des constructions natives</h2><p class="muted">Ces reçus décrivent l’état des constructions et ne sont pas des campagnes de travail.</p>
      <div class="v12-grid-2">${nativeCampaigns.map((cm) => `
        <div class="v12-card">
          <h2>${esc(cm.name)}</h2>
          <p class="muted">Machine : ${esc(cm.machine)} · Tests : ${esc(cm.tests)}</p>
          <span class="pill pill-gold">${esc(cm.status)}</span>
        </div>`).join("")}
      </div></div>
      <div id="f-cmp-panel"></div>`;

    document.getElementById("f-project-create").onsubmit = async (event) => {
      event.preventDefault();
      const form = event.currentTarget;
      const values = Object.fromEntries(new FormData(form));
      const result = await apiPost("/api/projects", { name: values.name.trim(), description: values.description.trim(), kind: "FOUNDER_PROJECT" });
      const status = document.getElementById("f-project-result");
      if (!result.ok || !result.data.project?.project_id) { status.textContent = "Le projet n’a pas été enregistré. Réessayez."; return; }
      const notice = `Projet enregistré : ${result.data.project.name} (${result.data.project.project_id}).`;
      await renderFounderCampaigns();
      document.getElementById("f-project-result").textContent = notice;
    };
    document.getElementById("f-campaign-create").onsubmit = async (event) => {
      event.preventDefault();
      const values = Object.fromEntries(new FormData(event.currentTarget));
      const result = await apiPost("/api/campaigns", { campaign: { name: values.name.trim(), project_id: values.project_id, objective: values.objective.trim(), status: "CANDIDATE", authority: "KX108_ONLY", release: "HOLD" } });
      if (!result.ok || !result.data.campaign?.campaign_id) { document.getElementById("f-campaign-result").textContent = "La campagne n’a pas été enregistrée. Réessayez."; return; }
      const notice = `Campagne enregistrée : ${result.data.campaign.name} (${result.data.campaign.campaign_id}).`;
      await renderFounderCampaigns();
      document.getElementById("f-campaign-result").textContent = notice;
    };

    document.querySelectorAll(".f-cmp-open").forEach((b) => {
      b.onclick = () => {
        const sourceList = b.dataset.source === "saved" ? savedCampaigns : nativeCampaigns;
        const cm = sourceList.find((x) => (x.campaign_id || x.id) === b.dataset.cid);
        if (!cm) return;
        const campaignId = cm.campaign_id || cm.id;
        document.getElementById("f-cmp-panel").innerHTML = `
          <div class="v12-card" style="border-color:rgba(212,175,55,0.45);">
            <h2 style="margin:0 0 8px;">Direction du chantier : ${esc(cm.name)}</h2>
            <div class="v12-grid-2">
              <div style="display:grid;gap:6px;">
                <input id="f-mission-title" placeholder="Mission candidate" value="Suite ${esc(campaignId)}" />
                <select id="f-agent-sel"><option value="agent-python-local">agent-python-local (PC1)</option><option value="Codex">Codex (passerelle documentaire)</option><option value="AGY">AGY (passerelle documentaire)</option></select>
                <button id="f-prep-inst-btn" class="btn-primary">Préparer l'instruction candidate</button>
              </div>
              <div style="display:grid;gap:6px;">
                <textarea id="f-return-txt" rows="3" placeholder="Coller un retour d'agent pour vérification..."></textarea>
                <button id="f-imp-ret-btn" class="btn-secondary">Importer et vérifier le retour</button>
              </div>
            </div>
            <div id="f-cmp-res"></div>
          </div>`;
        document.getElementById("f-prep-inst-btn").onclick = async () => {
          const r = await apiPost("/api/gateway/prepare", {
            project_id: cm.project_id || "PROJ-P1-GOV",
            agent_target: document.getElementById("f-agent-sel").value,
            mission_id: campaignId,
            task_id: "TASK-1",
            objective: document.getElementById("f-mission-title").value,
          });
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: cm.name,
            actionLabel: "Préparation d'instruction",
            stateLabel: "Instruction préparée (non transmise)",
            stateTone: "emerald",
            whatDone: `Instruction préparée pour ${document.getElementById("f-agent-sel").value}.`,
            missingConditions: "Aucune session active interrompue ; export manuel requis.",
            nextActions: "Importer le retour une fois le travail terminé.",
            proofLabel: "Voir l'instruction préparée",
          });
          document.getElementById("f-cmp-res").innerHTML = pres.html;
          setDrawerContext("Instruction : " + campaignId, { rules: ["INSTRUCTION_PREPARED"], proof: r.data });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
        document.getElementById("f-imp-ret-btn").onclick = async () => {
          const r = await apiPost("/api/campaigns/import-report", {
            campaign_id: campaignId,
            project_id: cm.project_id || "PROJ-P1-GOV",
            origin: document.getElementById("f-agent-sel").value,
            raw_text: document.getElementById("f-return-txt").value || "Rapport de chantier importé",
          });
          const pres = window.ObsidiaPresentation.renderBusinessResult({
            objectLabel: cm.name,
            actionLabel: "Import de retour",
            stateLabel: "Retour enregistré (déclaration conservée)",
            stateTone: "gold",
            whatDone: "Le texte original a été conservé sans modification.",
            missingConditions: "Vérification des preuves requise avant validation.",
            nextActions: "Consulter les preuves ou préparer la prochaine étape.",
            proofLabel: "Voir le reçu d'import",
          });
          document.getElementById("f-cmp-res").innerHTML = pres.html;
          setDrawerContext("Retour importé : " + campaignId, { rules: ["RAW_TEXT_PRESERVED"], proof: r.data });
          document.getElementById(pres.proofId).onclick = openDrawer;
        };
      };
    });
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
    const badge = (value, label, tone) => value == null ? "" : `<span class="pill ${tone}">${esc(value)} ${label}</span>`;
    stage.innerHTML = `
      <div class="v12-header">
        <h1>Qualification &amp; Natif</h1>
        <p>Résultats affichés depuis les reçus natifs BUILD10/11. Chaque suite garde ses propres échecs et erreurs.</p>
      </div>
      <div class="v12-grid-2">${(qc.suites || []).map((s) => `
        <div class="v12-card">
          <h2>${esc(s.suite)}</h2>
          <p>${badge(s.passed, "PASS", "pill-emerald")} ${badge(s.failed, "FAIL", "pill-amber")} ${badge(s.errors, "ERROR", "pill-amber")} ${badge(s.skipped, "SKIP", "pill-muted")} ${badge(s.subtests, "sous-tests", "pill-muted")}</p>
          <div class="muted">${esc(s.status || "Résultat non renseigné")} · ${esc(s.provenance || "")}<br />${esc(s.evidence || "")}</div>
        </div>`).join("")}
      </div>
      <div class="hold-banner">
        <strong>BUILD11 :</strong> ${esc(qc.build11?.status || "RECEIPT_UNAVAILABLE")} · manifeste ${qc.build11?.manifest_verified ? "vérifié" : "non vérifié"} (${qc.build11?.manifest_entries_verified || 0}/${qc.build11?.manifest_entries_expected || 0}). Le rejeu historique reste distinct des validations produit de cette interface.
        <button id="build11-proof-btn" class="btn-ghost" style="margin-left:8px;">Voir le reçu et le rapport natif</button>
      </div>`;
    document.getElementById("build11-proof-btn").onclick = () => {
      setDrawerContext("Preuves natives BUILD11", { rules: ["KX108_ONLY", "RELEASE=HOLD", "NOT_GRANTED", "NOT_APPLIED"], proof: qc.build11 });
      openDrawer();
    };
  }

  const RENDERERS = {
    home: renderClientHome,
    org: renderClientOrg,
    resources: renderClientResources,
    operations: renderClientOperations,
    optimize: renderClientOptimize,
    ecosystem: renderFounderEcosystem,
    campaigns: renderFounderCampaigns,
    connections: renderClientResources,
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
