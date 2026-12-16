(function () {
  "use strict";

  let currentView = "dashboard";
  let currentProjectId = "PROJ-P1-GOV";
  let currentEnvironment = "CLIENT";
  const contentEl = document.getElementById("main-content");

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function provBadge(cls) {
    if (cls === "REAL_NATIVE" || cls === "READONLY_CONNECTED" || cls === "FUNCTIONALLY_TESTED" || cls === "OPERATIONALLY_QUALIFIED") {
      return '<span class="badge badge-emerald">' + esc(cls) + "</span>";
    }
    if (cls === "SOURCE_DETECTED" || cls === "IMPORT_VERIFIED" || cls === "IMPORTED_FILE") {
      return '<span class="badge badge-gold">' + esc(cls) + "</span>";
    }
    if (cls === "INDICATIVE_UNCONSOLIDATED") return '<span class="badge badge-amber">INDICATIF / NON CONSOLIDÉ</span>';
    if (cls === "NOT_CONNECTED") return '<span class="badge badge-red">NOT_CONNECTED</span>';
    if (cls === "UNKNOWN") return '<span class="badge badge-amber">UNKNOWN</span>';
    return '<span class="badge badge-muted">' + esc(cls || "FIXTURE_LAB") + "</span>";
  }

  async function apiGet(path) {
    const res = await fetch(path);
    if (!res.ok) throw new Error("HTTP " + res.status);
    return res.json();
  }

  async function apiPost(path, body) {
    const res = await fetch(path, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    });
    const data = await res.json();
    return { ok: res.ok, status: res.status, data };
  }

  async function refreshTopBadges() {
    try {
      const [h, cfg, prj] = await Promise.all([apiGet("/api/health"), apiGet("/api/config"), apiGet("/api/projects")]);
      const rtBadge = document.getElementById("badge-runtime");
      rtBadge.textContent = h.runtime_connected ? "RUNTIME NATIF : CONNECTÉ (LECTURE)" : "RUNTIME NATIF : NON RACCORDÉ";
      rtBadge.className = "badge " + (h.runtime_connected ? "badge-emerald" : "badge-red");
      document.getElementById("badge-machine").textContent = "NODE : " + (cfg.machine_role || "LOCAL");
      const sel = document.getElementById("project-selector");
      if (sel && prj.projects) {
        sel.innerHTML = prj.projects.map((p) => `<option value="${esc(p.project_id)}" ${p.project_id === currentProjectId ? "selected" : ""}>${esc(p.name)}</option>`).join("");
        sel.onchange = async () => {
          currentProjectId = sel.value;
          await apiPost("/api/workspace/select-project", { project_id: currentProjectId });
          navigate(currentView);
        };
      }
      const uSel = document.getElementById("universe-selector");
      if (uSel) {
        uSel.onchange = () => {
          const u = uSel.value;
          document.querySelectorAll("#nav-list .nav-item").forEach((el) => {
            const itemU = el.dataset.universe || "ALL";
            el.style.display = u === "ALL" || itemU === "ALL" || itemU === u ? "" : "none";
          });
        };
      }
    } catch (e) {
      document.getElementById("badge-runtime").textContent = "ERREUR CONNEXION API";
    }
  }

  // A — Dashboard global & Supervision Réelle
  async function renderDashboard() {
    const [d, tel, b07, chain, pLvl] = await Promise.all([
      apiGet("/api/dashboard"),
      apiGet("/api/telemetry"),
      apiGet("/api/build07/status"),
      apiGet("/api/build07/authority-chain"),
      apiGet("/api/portability/level"),
    ]);
    const m = d.metrics;
    const snap = tel.snapshot || {};
    const hist = tel.history || [];
    const ramPoints = hist
      .map((h, i) => {
        const x = 10 + i * 12;
        const y = h.ram_percent != null ? Math.max(8, 68 - h.ram_percent * 0.6) : 38;
        return `${x},${y}`;
      })
      .join(" ");

    const chainRows = (chain.components || [])
      .map((c) => `<tr><td><strong>${esc(c.component)}</strong></td><td>${esc(c.classification)}</td><td>${c.executed ? "OUI" : "NON"}</td><td>${esc((c.preconditions_missing || []).join(", ") || "AUCUNE")}</td><td>${esc(c.result)}</td></tr>`)
      .join("");

    const organsRows = d.organs
      .map(
        (o) => `<tr>
          <td><strong>${esc(o.name)}</strong></td>
          <td>${esc(o.family)}</td>
          <td><code>${esc(o.relative_path)}</code></td>
          <td>${provBadge(o.provenance_class)}</td>
          <td><span class="badge ${o.present ? "badge-emerald" : "badge-red"}">${esc(o.status)}</span></td>
        </tr>`
      )
      .join("");

    const v11Banner = currentEnvironment === "CLIENT"
      ? `<div class="panel" style="border-color:var(--border-gold);">
          <div class="section-header" style="margin-bottom:8px;">
            <div>
              <h2 style="color:var(--gold);margin:0;">Mon Espace Client P1 — Gouvernance Universelle (Niveaux 1, 2 & 3)</h2>
              <div class="section-sub">Conservez vos outils existants · P1 gouverne, coordonne, contrôle et prouve sans jamais fabriquer d'autorisation.</div>
            </div>
            <span class="badge badge-gold">ENVIRONNEMENT CLIENT</span>
          </div>
          <div style="display:flex;gap:8px;margin-bottom:10px;flex-wrap:wrap;">
            <input id="v11-goal-input" placeholder="Décrivez votre objectif en langage naturel (ex: Synchroniser mes commandes et mon stock)..." style="flex:1;min-width:260px;" />
            <button id="btn-v11-goal-submit" class="btn-emerald">Préparer l'opération gouvernée</button>
          </div>
          <div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(165px,1fr));gap:8px;margin-bottom:10px;">
            <button class="v11-tile" data-v11-nav="constitutional">Mon organisation</button>
            <button class="v11-tile" data-v11-nav="constitutional">Mes collaborateurs</button>
            <button class="v11-tile" data-v11-tab="connectors">Mes outils & infra (18)</button>
            <button class="v11-tile" data-v11-nav="agents">Mes agents IA</button>
            <button class="v11-tile" data-v11-nav="missions">Mes opérations</button>
            <button class="v11-tile" data-v11-nav="workflows">Mes processus</button>
            <button class="v11-tile" data-v11-nav="constitution_v8">Ma gouvernance</button>
            <button class="v11-tile" data-v11-nav="audit">Mes décisions</button>
            <button class="v11-tile" data-v11-nav="contracts">Mes autorisations</button>
            <button class="v11-tile" data-v11-tab="intelligence">Mes optimisations (N2)</button>
            <button class="v11-tile" data-v11-tab="autonomy">Mes constructions (N3)</button>
            <button class="v11-tile" data-v11-nav="audit">Mes preuves</button>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <button class="v11-tab-btn btn-emerald" data-tab="onboarding">Démarrage guidé (12 étapes)</button>
            <button class="v11-tab-btn" data-tab="connectors">Centre de connexion (18 familles)</button>
            <button class="v11-tab-btn" data-tab="intelligence">Intelligence (BUILD08)</button>
            <button class="v11-tab-btn" data-tab="autonomy">Autonomie Obsidure (BUILD09)</button>
            <button class="v11-tab-btn" data-tab="demos">Démonstrateurs (A–E)</button>
            <button class="v11-tab-btn" data-tab="whitepaper">Livre Blanc (15 capacités)</button>
          </div>
          <div id="v11-workspace-panel"><pre class="mono-box" id="v11-goal-out">Choisissez un atelier ci-dessus ou formulez un objectif pour démarrer.</pre></div>
        </div>`
      : `<div class="panel" style="border-color:var(--border-gold);">
          <div class="section-header" style="margin-bottom:8px;">
            <div>
              <h2 style="color:var(--gold);margin:0;">Espace Fondateur Obsidia — Direction Écosystème & Campagnes</h2>
              <div class="section-sub">Même socle natif P1 · P1, P2, Brody, Obsidure, KX108, Sigma, OS0–OS4, Traducteur universel · Aucune interruption des campagnes actives.</div>
            </div>
            <span class="badge badge-gold">ENVIRONNEMENT FONDATEUR</span>
          </div>
          <div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">
            <button class="v11-tab-btn btn-emerald" data-tab="ecosystem">Écosystème Obsidia</button>
            <button class="v11-tab-btn" data-tab="demos">Démonstrateur F (Multi-chantiers)</button>
            <button class="v11-tab-btn" data-tab="whitepaper">Matrice Livre Blanc (15)</button>
            <button class="v11-tile" data-v11-nav="campaigns">Direction Campagnes</button>
            <button class="v11-tile" data-v11-nav="brody">Réunification (7 états)</button>
            <button class="v11-tile" data-v11-nav="constitution_v8">Constitution (105)</button>
          </div>
          <div id="v11-workspace-panel"><pre class="mono-box" id="v11-goal-out">Sélectionnez un onglet Fondateur ou ouvrez une vue spécialisée.</pre></div>
        </div>`;

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>01 — ${currentEnvironment === "CLIENT" ? "Accueil Client P1" : "Cockpit Fondateur Obsidia"} (${esc(currentProjectId)})</h1>
          <div class="section-sub">Environnement ${esc(currentEnvironment)} · Socle natif commun KX108_ONLY · Aucune autorité frontend</div>
        </div>
        <div style="display:flex;gap:8px;flex-wrap:wrap;">
          <button id="btn-lab-matrix" class="btn-emerald">Tester parcours Lab (Positif / Négatif)</button>
          <button id="btn-dep-closure">Fermeture des dépendances</button>
          <button id="btn-v8-blockers">Matrice Blocages (C132/PRE/EAH/Binder)</button>
        </div>
      </div>
      ${v11Banner}
      <div class="grid-kpi">
        <div class="kpi-card"><div class="kpi-label">Portabilité</div><div class="kpi-value" style="font-size:13px;">${esc(pLvl.active_level)}</div><div class="kpi-note">BUILD07 : ${esc(b07.qualification)}</div></div>
        <div class="kpi-card"><div class="kpi-label">RAM observée</div><div class="kpi-value">${esc(snap.ram ? snap.ram.ram_percent + "%" : "UNKNOWN")}</div><div class="kpi-note">${esc(snap.ram ? snap.ram.source : "UNKNOWN")}</div></div>
        <div class="kpi-card"><div class="kpi-label">CPU observé</div><div class="kpi-value">${esc(snap.cpu ? snap.cpu.percent : "UNKNOWN")}</div><div class="kpi-note">${esc(snap.cpu ? snap.cpu.source : "UNKNOWN")}</div></div>
        <div class="kpi-card"><div class="kpi-label">Processus Console</div><div class="kpi-value">PID ${esc(snap.process ? snap.process.pid : "UNKNOWN")}</div><div class="kpi-note">Uptime ${esc(snap.process ? snap.process.uptime_seconds + "s" : "?")}</div></div>
        <div class="kpi-card"><div class="kpi-label">Registre SQLite</div><div class="kpi-value">${esc(snap.storage ? snap.storage.registry_db_kb + " KB" : "UNKNOWN")}</div><div class="kpi-note">${esc(snap.timestamp ? snap.timestamp.slice(11, 19) + " UTC" : "")}</div></div>
        <div class="kpi-card"><div class="kpi-label">Missions (Act/Susp)</div><div class="kpi-value">${m.missions_active} / ${m.missions_suspended}</div></div>
        <div class="kpi-card"><div class="kpi-label">Agents disponibles</div><div class="kpi-value">${m.agents_available} / ${m.agents_total}</div></div>
        <div class="kpi-card"><div class="kpi-label">Capacités natives</div><div class="kpi-value">${m.capabilities_available} / ${m.capabilities_total}</div></div>
        <div class="kpi-card"><div class="kpi-label">HOLD actifs</div><div class="kpi-value" style="color:#f59e0b;">${m.hold_count}</div><div class="kpi-note">KX108_ONLY</div></div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Courbe temporelle RAM observée</h2>
          <div class="svg-graph-wrap">
            <svg width="420" height="75" viewBox="0 0 420 75">
              <polyline fill="none" stroke="#10b981" stroke-width="2" points="${ramPoints || "10,40 50,40"}" />
            </svg>
          </div>
          <pre class="mono-box" id="lab-matrix-out">Cliquez sur "Tester parcours Lab" ou "Fermeture des dépendances" pour inspection en direct.</pre>
        </div>
        <div class="panel">
          <h2>Chaîne d'autorité BUILD07 (PRE · KX108 · POST · Binder · S22/C655)</h2>
          <div class="notice-box">Chaîne bout-en-bout NON exécutable : autorisation humaine EAH absente.</div>
          <table>
            <thead><tr><th>Composant</th><th>Classification</th><th>Exécuté</th><th>Préconditions manquantes</th><th>Résultat</th></tr></thead>
            <tbody>${chainRows}</tbody>
          </table>
        </div>
      </div>
      <div class="panel">
        <h2>Persistance, Sauvegarde Bornée & Frontières de Sécurité (V10)</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
          <button id="btn-v10-backup" class="btn-emerald">Exporter Sauvegarde Console</button>
          <button id="btn-v10-sec">Contrôler Frontières API</button>
        </div>
        <pre class="mono-box" id="v10-dash-out">Sauvegarde bornée au registre console (aucun secret, aucune campagne externe).</pre>
      </div>`;

    document.getElementById("btn-v10-backup").onclick = async () => {
      const res = await apiGet("/api/v10/backup/export");
      document.getElementById("v10-dash-out").textContent = JSON.stringify({
        schema: res.schema, created_at: res.created_at, backup_sha256: res.backup_sha256,
        bounded_to_console: res.bounded_to_console, secrets_included: res.secrets_included,
      }, null, 2);
    };
    document.getElementById("btn-v10-sec").onclick = async () => {
      const res = await apiGet("/api/v10/security/boundary");
      document.getElementById("v10-dash-out").textContent = JSON.stringify(res, null, 2);
    };

    document.getElementById("btn-lab-matrix").onclick = async () => {
      const res = await apiGet("/api/lab/smoke-matrix");
      document.getElementById("lab-matrix-out").textContent = JSON.stringify(res, null, 2);
    };
    document.getElementById("btn-dep-closure").onclick = async () => {
      const res = await apiGet("/api/dependencies/closure");
      document.getElementById("lab-matrix-out").textContent = JSON.stringify(res, null, 2);
    };
    document.getElementById("btn-v8-blockers").onclick = async () => {
      const res = await apiGet("/api/v8/blockers");
      document.getElementById("lab-matrix-out").textContent = JSON.stringify(res, null, 2);
    };
    wireV11DashboardControls();
  }

  function wireV11DashboardControls() {
    const goalBtn = document.getElementById("btn-v11-goal-submit");
    if (goalBtn) {
      goalBtn.onclick = async () => {
        const txt = document.getElementById("v11-goal-input").value || "Synchroniser mes commandes et mon stock";
        const r = await apiPost("/api/v11/client/goal-intake", { goal_text: txt, project_id: currentProjectId });
        document.getElementById("v11-workspace-panel").innerHTML = `<pre class="mono-box" id="v11-goal-out">${esc(JSON.stringify(r.data, null, 2))}</pre>`;
      };
    }
    document.querySelectorAll(".v11-tile[data-v11-nav]").forEach((btn) => {
      btn.onclick = () => navigate(btn.dataset.v11Nav);
    });
    document.querySelectorAll(".v11-tile[data-v11-tab], .v11-tab-btn").forEach((btn) => {
      btn.onclick = () => loadV11Tab(btn.dataset.v11Tab || btn.dataset.tab);
    });
  }

  async function loadV11Tab(tab) {
    const box = document.getElementById("v11-workspace-panel");
    if (!box) return;
    if (tab === "onboarding") {
      const cur = await apiGet("/api/v11/client/onboarding");
      const p = cur.profile || {};
      box.innerHTML = `
        <div class="grid-2" style="margin-top:8px;">
          <div style="display:grid;gap:6px;">
            <input id="ob-org" placeholder="1. Nom de votre organisation" value="${esc(p.org_name || "")}" />
            <input id="ob-act" placeholder="2. Type d'activité (ex: E-commerce, PME)" value="${esc(p.activity_type || "")}" />
            <input id="ob-obj" placeholder="3. Objectifs principaux" value="${esc(p.objectives || "")}" />
            <input id="ob-srv" placeholder="4. Services (séparés par virgule)" value="${esc((p.services || []).join(", "))}" />
            <input id="ob-col" placeholder="5. Collaborateurs (séparés par virgule)" value="${esc((p.collaborators || []).join(", "))}" />
            <input id="ob-sof" placeholder="6. Logiciels utilisés (ex: Shopify, Odoo)" value="${esc((p.softwares || []).join(", "))}" />
          </div>
          <div style="display:grid;gap:6px;">
            <input id="ob-agt" placeholder="7. Agents IA" value="${esc((p.agents || []).join(", "))}" />
            <input id="ob-res" placeholder="8. Ressources" value="${esc((p.resources || []).join(", "))}" />
            <input id="ob-rul" placeholder="9. Règles métier" value="${esc((p.business_rules || []).join(", "))}" />
            <input id="ob-prm" placeholder="10. Autorisations candidates" value="${esc((p.permissions_draft || []).join(", "))}" />
            <input id="ob-prc" placeholder="11. Premiers processus" value="${esc((p.first_processes || []).join(", "))}" />
            <button id="btn-ob-save" class="btn-emerald">Enregistrer brouillon d'intégration client</button>
          </div>
        </div>
        <pre class="mono-box" id="ob-out" style="margin-top:8px;">${esc(p.state || "Brouillon local prêt (aucune autorisation native accordée).")}</pre>`;
      document.getElementById("btn-ob-save").onclick = async () => {
        const splitCsv = (id) => (document.getElementById(id).value || "").split(",").map((s) => s.trim()).filter(Boolean);
        const r = await apiPost("/api/v11/client/onboarding", {
          org_name: document.getElementById("ob-org").value,
          activity_type: document.getElementById("ob-act").value,
          objectives: document.getElementById("ob-obj").value,
          services: splitCsv("ob-srv"),
          collaborators: splitCsv("ob-col"),
          softwares: splitCsv("ob-sof"),
          agents: splitCsv("ob-agt"),
          resources: splitCsv("ob-res"),
          business_rules: splitCsv("ob-rul"),
          permissions_draft: splitCsv("ob-prm"),
          first_processes: splitCsv("ob-prc"),
        });
        document.getElementById("ob-out").textContent = JSON.stringify(r.data, null, 2);
      };
    } else if (tab === "connectors") {
      const data = await apiGet("/api/v11/client/connectors");
      const rows = (data.families || []).map((f) => `<tr><td><strong>${esc(f.family)}</strong></td><td>${esc((f.examples || []).join(", "))}</td><td><span class="badge badge-muted">${esc(f.status)}</span></td><td>${esc(f.auth_required)}</td></tr>`).join("");
      box.innerHTML = `
        <div style="display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap;">
          <input id="conn-family" placeholder="Famille (ex: E-commerce)" style="width:160px;" />
          <input id="conn-tool" placeholder="Outil (ex: Shopify)" style="width:160px;" />
          <button id="btn-conn-save" class="btn-emerald">Préparer brouillon connecteur</button>
        </div>
        <pre class="mono-box" id="conn-out" style="margin-bottom:8px;">Connexions externes réelles ouvertes : 0 (aucun secret stocké dans la console).</pre>
        <div style="max-height:260px;overflow-y:auto;"><table><thead><tr><th>Famille (18)</th><th>Exemples documentaires</th><th>État réel</th><th>Prérequis</th></tr></thead><tbody>${rows}</tbody></table></div>`;
      document.getElementById("btn-conn-save").onclick = async () => {
        const r = await apiPost("/api/v11/client/connectors/configure", {
          family: document.getElementById("conn-family").value || "E-commerce",
          tool_name: document.getElementById("conn-tool").value || "Shopify",
        });
        document.getElementById("conn-out").textContent = JSON.stringify(r.data, null, 2);
      };
    } else if (tab === "intelligence") {
      box.innerHTML = `
        <div style="display:flex;gap:8px;margin-bottom:8px;">
          <input id="int-prob" value="Mes commandes prennent trop de temps" style="flex:1;" />
          <button id="btn-int-run" class="btn-emerald">Analyser avec BUILD08</button>
        </div>
        <pre class="mono-box" id="int-out">Décrivez un problème organisationnel pour obtenir des constats sourcés BUILD08 (sans gains inventés).</pre>`;
      document.getElementById("btn-int-run").onclick = async () => {
        const r = await apiPost("/api/v11/client/intelligence/analyze", { problem_text: document.getElementById("int-prob").value });
        document.getElementById("int-out").textContent = JSON.stringify(r.data, null, 2);
      };
    } else if (tab === "autonomy") {
      box.innerHTML = `
        <div style="display:flex;gap:8px;margin-bottom:8px;flex-wrap:wrap;">
          <select id="aut-need" style="width:200px;"><option value="OUTIL_MANQUANT">Outil manquant</option><option value="LOGICIEL_A_ADAPTER">Logiciel à adapter</option><option value="PANNE_A_REPARER">Panne à réparer</option></select>
          <input id="aut-desc" value="Créer un connecteur de rapprochement factures" style="flex:1;" />
          <button id="btn-aut-run" class="btn-emerald">Préparer via Obsidure (Labo)</button>
        </div>
        <pre class="mono-box" id="aut-out">Préparation candidate uniquement (NOT_APPLIED, NOT_GRANTED).</pre>`;
      document.getElementById("btn-aut-run").onclick = async () => {
        const r = await apiPost("/api/v11/client/autonomy/prepare", { need_type: document.getElementById("aut-need").value, description: document.getElementById("aut-desc").value });
        document.getElementById("aut-out").textContent = JSON.stringify(r.data, null, 2);
      };
    } else if (tab === "demos") {
      const list = await apiGet("/api/v11/demonstrators");
      const btns = (list.demonstrators || []).map((d) => `<button class="v11-demo-btn" data-did="${esc(d.id)}">${esc(d.id)} — ${esc(d.title)}</button>`).join(" ");
      box.innerHTML = `<div style="display:flex;gap:6px;flex-wrap:wrap;margin-bottom:8px;">${btns}</div><pre class="mono-box" id="demo-out">Démonstrateurs synthétiques du Livre Blanc (jamais présentés comme exploitation client réelle).</pre>`;
      document.querySelectorAll(".v11-demo-btn").forEach((b) => {
        b.onclick = async () => {
          const r = await apiPost("/api/v11/demonstrators/run", { demonstrator_id: b.dataset.did });
          document.getElementById("demo-out").textContent = JSON.stringify(r.data, null, 2);
        };
      });
    } else if (tab === "whitepaper") {
      const wp = await apiGet("/api/v11/white-paper/mapping");
      const rows = (wp.features || []).map((f) => `<tr><td>${f.id}</td><td>${esc(f.level)}</td><td><strong>${esc(f.commercial_feature)}</strong></td><td>${esc(f.native_capability)}</td><td><span class="badge badge-gold">${esc(f.qualification)}</span></td><td>${esc(f.blocker)}</td></tr>`).join("");
      box.innerHTML = `<div style="max-height:300px;overflow-y:auto;"><table><thead><tr><th>#</th><th>Niveau</th><th>Fonctionnalité commerciale</th><th>Capacité native</th><th>Qualification</th><th>Blocage</th></tr></thead><tbody>${rows}</tbody></table></div>`;
    } else if (tab === "ecosystem") {
      const eco = await apiGet("/api/v11/founder/ecosystem");
      const all = [...(eco.seed_items || []), ...(eco.custom_items || [])];
      const rows = all.map((i) => `<tr><td><code>${esc(i.id)}</code></td><td><strong>${esc(i.name)}</strong></td><td>${esc(i.category)}</td><td><span class="badge badge-gold">${esc(i.status)}</span></td><td>${esc(i.authority)}</td></tr>`).join("");
      box.innerHTML = `<table><thead><tr><th>ID</th><th>Élément Obsidia</th><th>Catégorie</th><th>État réel</th><th>Autorité</th></tr></thead><tbody>${rows}</tbody></table>`;
    }
  }

  // B — Direction des missions
  async function renderMissions() {
    const data = await apiGet("/api/missions");
    const missions = data.missions || [];
    const firstId = missions[0] ? missions[0].mission_id : "";
    const options = missions.map((m) => `<option value="${esc(m.mission_id)}">${esc(m.mission_id)} — ${esc(m.title)}</option>`).join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>B — Direction des missions</h1>
          <div class="section-sub">Contrats, versionnement SHA-256 et protection contre l'auto-modification par un agent</div>
        </div>
      </div>
      <div class="panel">
        <label style="font-size:12px;color:#8fa3bf;">Sélectionner une mission :</label>
        <select id="mission-select" style="margin-top:6px;">${options}</select>
      </div>
      <div id="mission-detail"></div>
      <div class="grid-2">
        <div class="panel">
          <h2>Proposer une révision de méthode (Test d'autorité)</h2>
          <div style="display:grid;gap:10px;">
            <input id="prop-actor" value="agent:autonomous-worker" placeholder="Actor ID" />
            <select id="prop-self">
              <option value="true">Auto-modification par l'agent (sans autorisation)</option>
              <option value="false">Modification par autorité compétente</option>
            </select>
            <input id="prop-method" placeholder="Nouvelle méthode proposée..." value="Méthode révisée v2" />
            <input id="prop-reason" placeholder="Motif..." value="Test de garde contractuelle" />
            <button id="btn-propose-method">Soumettre la proposition</button>
            <pre class="mono-box" id="prop-result">En attente...</pre>
          </div>
        </div>
        <div class="panel">
          <h2>Créer une mission candidate (V3) & Checkpoints</h2>
          <div style="display:grid;gap:8px;">
            <input id="new-m-title" placeholder="Titre de la mission candidate" value="Mission Inspection Locale V3" />
            <input id="new-m-obj" placeholder="Objectif..." value="Vérifier la conservation des contrats" />
            <input id="new-m-method" placeholder="Méthode..." value="Phases -> Checkpoints -> KX108_ONLY" />
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="btn-create-mission" class="btn-emerald">Créer mission</button>
              <button id="btn-cp-mission">Sauvegarder Checkpoint</button>
              <button id="btn-resume-mission">Reprendre mission</button>
            </div>
            <pre class="mono-box" id="new-m-out">Prêt.</pre>
          </div>
          <h3 style="margin-top:12px;">Importer un état de mission (JSON)</h3>
          <textarea id="import-mission-json" rows="3">{"mission_id":"MISSION-IMPORT-LAB-01","title":"Mission Importée Portable","status":"ACTIVE","objective":"Validation portabilité PC1/PC2"}</textarea>
          <button id="btn-import-mission" style="margin-top:8px;" class="btn-emerald">Importer l'état de mission</button>
          <pre class="mono-box" id="import-mission-result">Prêt.</pre>
        </div>
      </div>`;

    async function loadMissionDetail(mid) {
      if (!mid) return;
      const d = await apiGet("/api/missions/" + encodeURIComponent(mid));
      const m = d.mission;
      const hist = (d.history || [])
        .map((h) => `<tr><td>v${h.version}</td><td><code>${esc(h.fingerprint_sha256.slice(0, 16))}...</code></td><td>${esc(h.actor_id)}</td><td>${esc(h.change_note)}</td><td>${esc(h.created_at)}</td></tr>`)
        .join("");

      document.getElementById("mission-detail").innerHTML = `
        <div class="panel">
          <h2>${esc(m.title)} ${provBadge(m.provenance_class)}</h2>
          <div class="grid-2">
            <div>
              <p><strong>ID :</strong> <code>${esc(m.mission_id)}</code> (v${m.version})</p>
              <p><strong>Empreinte SHA-256 :</strong> <code>${esc(m.fingerprint_sha256)}</code></p>
              <p><strong>Objectif :</strong> ${esc(m.objective)}</p>
              <p><strong>Finalité :</strong> ${esc(m.finality)}</p>
              <p><strong>Périmètre :</strong> ${esc(m.scope)}</p>
              <p><strong>Méthode :</strong> ${esc(m.method)}</p>
            </div>
            <div>
              <p><strong>Autorités compétentes :</strong> ${esc((m.competent_authorities || []).join(", "))}</p>
              <p><strong>Agents habilités :</strong> ${esc((m.enabled_agents || []).join(", "))}</p>
              <p><strong>Ressources autorisées :</strong> ${esc((m.authorized_resources || []).join(", "))}</p>
              <p><strong>Contraintes :</strong> ${esc((m.constraints || []).join(" | "))}</p>
              <p><strong>Invariants :</strong> ${esc((m.invariants || []).join(" | "))}</p>
              <p><strong>Clôture :</strong> ${esc((m.closure_conditions || []).join(" | "))}</p>
            </div>
          </div>
          <h2 style="margin-top:14px;">Historique des versions</h2>
          <table><thead><tr><th>Version</th><th>Empreinte</th><th>Acteur</th><th>Note</th><th>Date</th></tr></thead><tbody>${hist}</tbody></table>
        </div>`;
    }

    const sel = document.getElementById("mission-select");
    sel.onchange = () => loadMissionDetail(sel.value);
    if (firstId) await loadMissionDetail(firstId);

    document.getElementById("btn-propose-method").onclick = async () => {
      const isSelf = document.getElementById("prop-self").value === "true";
      const res = await apiPost("/api/missions/" + encodeURIComponent(sel.value) + "/propose-method", {
        actor_id: document.getElementById("prop-actor").value,
        is_agent_self_modification: isSelf,
        authorized_by_authority: !isSelf,
        new_method: document.getElementById("prop-method").value,
        reason: document.getElementById("prop-reason").value,
      });
      document.getElementById("prop-result").textContent = JSON.stringify(res.data, null, 2);
      if (res.data.accepted) await loadMissionDetail(sel.value);
    };

    document.getElementById("btn-import-mission").onclick = async () => {
      try {
        const parsed = JSON.parse(document.getElementById("import-mission-json").value);
        const res = await apiPost("/api/missions/import", { mission: parsed });
        document.getElementById("import-mission-result").textContent = JSON.stringify(res.data, null, 2);
        await renderMissions();
      } catch (e) {
        document.getElementById("import-mission-result").textContent = "Erreur JSON: " + e.message;
      }
    };
    document.getElementById("btn-create-mission").onclick = async () => {
      const res = await apiPost("/api/missions/create", {
        mission: {
          title: document.getElementById("new-m-title").value,
          objective: document.getElementById("new-m-obj").value,
          method: document.getElementById("new-m-method").value,
        },
      });
      document.getElementById("new-m-out").textContent = JSON.stringify(res.data, null, 2);
      if (res.ok) await renderMissions();
    };
    document.getElementById("btn-cp-mission").onclick = async () => {
      const res = await apiPost("/api/missions/" + encodeURIComponent(sel.value) + "/checkpoint", { note: "Checkpoint V3 UI" });
      document.getElementById("new-m-out").textContent = JSON.stringify(res.data, null, 2);
    };
    document.getElementById("btn-resume-mission").onclick = async () => {
      const res = await apiPost("/api/missions/" + encodeURIComponent(sel.value) + "/resume", {});
      document.getElementById("new-m-out").textContent = JSON.stringify(res.data, null, 2);
      if (res.ok) await loadMissionDetail(sel.value);
    };
  }

  // C — Orchestration & Gouvernance des agents
  async function renderAgents() {
    const data = await apiGet("/api/agents");
    const chk = (v) => (v ? '<span style="color:#10b981;">✔</span>' : '<span style="color:#64748b;">—</span>');
    const rows = data.agents
      .map(
        (a) => `<tr>
          <td><strong>${esc(a.adapter)}</strong><br><small style="color:#8fa3bf;">${esc(a.identity)}</small></td>
          <td>${provBadge(a.qualification)}<br><small style="color:#8fa3bf;">${esc(a.mandate_provenance || "")}</small></td>
          <td><code>${esc(a.mandate)}</code></td>
          <td>${chk(a.lifecycle.recense)} ${chk(a.lifecycle.installe)} ${chk(a.lifecycle.joignable)} ${chk(a.lifecycle.raccorde)} ${chk(a.lifecycle.qualifie)} ${chk(a.lifecycle.habilite)} ${chk(a.lifecycle.en_execution)}</td>
          <td><span class="badge ${a.state.includes("QUALIF") || a.state === "EN_EXECUTION" || a.state === "JOIGNABLE" ? "badge-emerald" : a.state === "HOLD" ? "badge-amber" : "badge-red"}">${esc(a.state)}</span></td>
          <td>${esc(a.last_checkpoint)}</td>
        </tr>`
      )
      .join("");

    const agentOpts = data.agents.map((a) => `<option value="${esc(a.agent_id)}">${esc(a.adapter)} (${esc(a.state)})</option>`).join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>C — Orchestration & Gouvernance des agents</h1>
          <div class="section-sub">Cycle complet : Recensé · Installé · Joignable · Raccordé · Qualifié · Habilité · En exécution</div>
        </div>
        <span class="badge badge-emerald">CONNEXION PAYANTE REQUISE : NON</span>
      </div>
      <div class="panel" style="overflow-x:auto;">
        <table>
          <thead><tr><th>Agent</th><th>Qualification & Provenance</th><th>Mandat</th><th>R·I·J·Ra·Q·H·E</th><th>État</th><th>Checkpoint</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>
      <div class="panel">
        <h2>Orchestration locale isolée & Substitution d'agent (V3)</h2>
        <div style="display:grid;gap:10px;max-width:680px;">
          <select id="handoff-agent">${agentOpts}</select>
          <input id="handoff-mission" value="MISSION-P1-CONSOLE-PILOTAGE-V1" />
          <input id="handoff-obj" value="Inspection lecture seule et préparation de preuve" />
          <div style="display:flex;gap:8px;flex-wrap:wrap;">
            <button id="btn-prepare-handoff">Préparer enveloppe (HOLD)</button>
            <button id="btn-exec-isolated" class="btn-emerald">Exécuter tâche bornée isolée (avec substitution)</button>
          </div>
          <pre class="mono-box" id="handoff-out">Prêt.</pre>
        </div>
      </div>`;

    document.getElementById("btn-prepare-handoff").onclick = async () => {
      const res = await apiPost("/api/agents/prepare-handoff", {
        agent_id: document.getElementById("handoff-agent").value,
        mission_id: document.getElementById("handoff-mission").value,
        objective: document.getElementById("handoff-obj").value,
      });
      document.getElementById("handoff-out").textContent = JSON.stringify(res.data, null, 2);
    };
    document.getElementById("btn-exec-isolated").onclick = async () => {
      const res = await apiPost("/api/orchestrator/execute-isolated", {
        mission_id: document.getElementById("handoff-mission").value,
        task_id: "T-ISO-V3",
        task_kind: "LOCAL_PROBE",
        preferred_agent: document.getElementById("handoff-agent").value,
        fallback_agent: "agent-python-local",
      });
      document.getElementById("handoff-out").textContent = JSON.stringify(res.data, null, 2);
    };
  }

  // D — Workflows et orchestration
  async function renderWorkflows() {
    const data = await apiGet("/api/workflows");
    const blocks = data.workflows
      .map((wf) => {
        const nodes = wf.planned_nodes || [];
        const width = Math.max(760, nodes.length * 155);
        const svgNodes = nodes
          .map((n, i) => {
            const x = 20 + i * 150;
            const color = n.status.includes("HOLD") || n.status.includes("BLOCKED") ? "#f59e0b" : n.status.includes("DONE") || n.status.includes("READY") ? "#10b981" : "#3b82f6";
            const arrow = i < nodes.length - 1 ? `<line x1="${x + 125}" y1="55" x2="${x + 150}" y2="55" stroke="#d4af37" stroke-width="2" />` : "";
            return `${arrow}
              <rect x="${x}" y="20" width="125" height="70" rx="8" fill="#111a2b" stroke="${color}" stroke-width="2"/>
              <text x="${x + 10}" y="40" fill="#d4af37" font-size="10" font-family="monospace">${esc(n.kind)}</text>
              <text x="${x + 10}" y="58" fill="#e8eef7" font-size="11" font-weight="bold">${esc(n.label.slice(0, 18))}</text>
              <text x="${x + 10}" y="76" fill="${color}" font-size="10">${esc(n.status)}</text>`;
          })
          .join("");

        const traceRows = (wf.executed_trace || [])
          .map((t) => `<tr>
            <td>${t.step}</td>
            <td><code>${esc(t.node_id)}</code></td>
            <td><span class="badge badge-amber">${esc(t.outcome)}</span></td>
            <td>${provBadge(t.provenance_class)}<br><small style="color:#8fa3bf;"><code>${esc(t.provenance_source || "UNKNOWN")}</code> (${esc(t.provenance_mode || "")})</small></td>
            <td>${esc(t.note)}</td>
          </tr>`)
          .join("");

        return `<div class="panel">
          <h2>${esc(wf.name)} ${provBadge(wf.provenance_class)}</h2>
          <div class="svg-graph-wrap">
            <svg width="${width}" height="110" viewBox="0 0 ${width} 110">${svgNodes}</svg>
          </div>
          <div class="grid-2" style="margin-top:12px;">
            <div>
              <h3>Workflow réellement exécuté (Trace)</h3>
              <table><thead><tr><th>Étape</th><th>Nœud</th><th>Verdict</th><th>Provenance explicite</th><th>Détail</th></tr></thead><tbody>${traceRows}</tbody></table>
            </div>
            <div>
              <h3>Exceptions & Reprises</h3>
              <p><strong>Reprises (retries) :</strong> ${wf.retries}</p>
              <p><strong>Exceptions :</strong> ${esc((wf.exceptions || []).join(" | ") || "Aucune")}</p>
            </div>
          </div>
        </div>`;
      })
      .join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>D — Constructeur visuel de Workflows & Orchestration</h1>
          <div class="section-sub">Éditeur interactif de workflows candidats (raccordé IR L2) + distinction prévu vs exécuté</div>
        </div>
      </div>
      <div class="panel">
        <h2>Constructeur interactif de workflow candidat (Non souverain — KX108_ONLY)</h2>
        <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:10px;">
          <input id="wfb-id" value="WF-CANDIDATE-V2" style="max-width:190px;" placeholder="Workflow ID" />
          <input id="wfb-name" value="Chaîne Candidate V2" style="max-width:220px;" placeholder="Nom" />
          <input id="wfb-node-label" value="Validation KX108" style="max-width:190px;" placeholder="Libellé nœud" />
          <select id="wfb-node-kind" style="max-width:160px;">
            <option value="INPUT">INPUT</option>
            <option value="TRANSFORM">TRANSFORM</option>
            <option value="CONDITION">CONDITION</option>
            <option value="PARALLEL">PARALLEL</option>
            <option value="VALIDATION">VALIDATION</option>
            <option value="CHECKPOINT">CHECKPOINT</option>
            <option value="HOLD_LOCAL">HOLD_LOCAL</option>
          </select>
          <button id="btn-wfb-add">+ Ajouter nœud</button>
          <button id="btn-wfb-save" class="btn-emerald">Enregistrer & Valider IR L2</button>
          <button id="btn-wfb-export">Exporter JSON</button>
        </div>
        <div class="svg-graph-wrap" id="wfb-preview"></div>
        <pre class="mono-box" id="wfb-out">Ajoutez des nœuds puis enregistrez le workflow candidat.</pre>
      </div>
      ${blocks}`;

    const builderNodes = [
      { id: "c1", label: "Entrée Source", kind: "INPUT", status: "READY" },
      { id: "c2", label: "Transformation IR", kind: "TRANSFORM", status: "READY" },
      { id: "c3", label: "Garde KX108", kind: "HOLD_LOCAL", status: "HOLD" },
    ];
    function drawBuilder() {
      const w = Math.max(540, builderNodes.length * 155);
      const svg = builderNodes
        .map((n, i) => {
          const x = 16 + i * 150;
          const arrow = i < builderNodes.length - 1 ? `<line x1="${x + 125}" y1="45" x2="${x + 150}" y2="45" stroke="#d4af37" stroke-width="2" />` : "";
          return `${arrow}<rect x="${x}" y="12" width="125" height="66" rx="8" fill="#111a2b" stroke="#10b981" stroke-width="2"/>
            <text x="${x + 8}" y="30" fill="#d4af37" font-size="10" font-family="monospace">${esc(n.kind)}</text>
            <text x="${x + 8}" y="48" fill="#e8eef7" font-size="11">${esc(n.label.slice(0, 17))}</text>
            <text x="${x + 8}" y="66" fill="#8fa3bf" font-size="10">${esc(n.id)}</text>`;
        })
        .join("");
      document.getElementById("wfb-preview").innerHTML = `<svg width="${w}" height="90" viewBox="0 0 ${w} 90">${svg}</svg>`;
    }
    drawBuilder();

    document.getElementById("btn-wfb-add").onclick = () => {
      const idx = builderNodes.length + 1;
      const kind = document.getElementById("wfb-node-kind").value;
      builderNodes.push({
        id: "c" + idx,
        label: document.getElementById("wfb-node-label").value || "Nœud " + idx,
        kind,
        status: kind === "HOLD_LOCAL" ? "HOLD" : "READY",
      });
      drawBuilder();
    };
    document.getElementById("btn-wfb-save").onclick = async () => {
      const edges = builderNodes.slice(0, -1).map((n, i) => ({ from: n.id, to: builderNodes[i + 1].id, condition: "step_ok" }));
      const res = await apiPost("/api/workflows/save", {
        workflow: {
          workflow_id: document.getElementById("wfb-id").value,
          name: document.getElementById("wfb-name").value,
          planned_nodes: builderNodes,
          planned_edges: edges,
        },
      });
      document.getElementById("wfb-out").textContent = JSON.stringify(res.data, null, 2);
    };
    document.getElementById("btn-wfb-export").onclick = () => {
      document.getElementById("wfb-out").textContent = JSON.stringify({ workflow_id: document.getElementById("wfb-id").value, planned_nodes: builderNodes }, null, 2);
    };
  }

  // A1 — Univers Administratif (BUILD01-06 & Constitution)
  async function renderConstitutional() {
    const [adm, c] = await Promise.all([apiGet("/api/admin/overview"), apiGet("/api/constitutional")]);
    const j = c.jurisdiction || {};
    const cm = c.company_model || {};
    const bRows = (adm.build01_06_modules || [])
      .map((m) => `<tr><td><code>${esc(m.build)}</code></td><td>${esc(m.name)}</td><td><code>${esc(m.module)}</code></td><td>${provBadge(m.connection_state)}</td></tr>`)
      .join("");
    const lk = adm.linked_entities || {};
    const actRows = (lk.acteurs || [])
      .map((a) => `<tr><td><code>${esc(a.id)}</code></td><td>${esc(a.name)}</td><td>${esc(a.hat)}</td><td><code>${esc((a.responsibility_ids || []).join(", "))}</code></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>A1 — Univers Administratif (BUILD01–06 & Constitution)</h1>
          <div class="section-sub">Navigation reliée : Organisation → Acteurs → Responsabilités → Autorisations → Preuves</div>
        </div>
        ${provBadge(c.provenance_class)}
      </div>
      <div class="panel">
        <h2>Capacités natives BUILD01–06 raccordées (Lecture seule)</h2>
        <table><thead><tr><th>Build</th><th>Domaine</th><th>Module</th><th>État</th></tr></thead><tbody>${bRows}</tbody></table>
      </div>
      <div class="panel">
        <h2>Fiches reliées : Acteurs, Casquettes & Responsabilités</h2>
        <table><thead><tr><th>ID</th><th>Acteur</th><th>Casquette</th><th>Responsabilités</th></tr></thead><tbody>${actRows}</tbody></table>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Juridictions & Constitution (${esc(j.constitution_ref || "N/A")})</h2>
          <p><strong>Contrat :</strong> <code>${esc(j.contract_id)}</code></p>
          <p><strong>Droits jamais accordés :</strong> ${esc((j.never_granted_rights || []).join(", "))}</p>
          <p><strong>Finalités prohibées (Art. 9) :</strong> ${esc((j.article9_prohibited_finalities || []).join(", "))}</p>
        </div>
        <div class="panel">
          <h2>Casquettes & Company Model C1</h2>
          <p><strong>HOLD Actif :</strong> ${esc(c.hold_states.hold_actif.scope)}</p>
          <p><strong>HOLD Passif :</strong> ${esc(c.hold_states.hold_passif.scope)}</p>
          <p><strong>Company Model C1 :</strong> <code>${esc(cm.schema)}</code></p>
        </div>
      </div>`;
  }

  // F — Traducteur universel
  async function renderTranslator() {
    const t = await apiGet("/api/translator/capabilities");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>F — Traducteur universel (OS Trad / IR / OS Reverse / Kernel)</h1>
          <div class="section-sub">Consommation lecture seule des contrats publiés — campagnes Codex actives préservées</div>
        </div>
        <span class="badge badge-emerald">CAMPAGNES CODEX INTACTES : OUI</span>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Capacités natives détectées</h2>
          <p><strong>IR L2 Schema :</strong> <code>${esc(t.ir_l2.schema)}</code> (Tokens: ${t.ir_l2.tokens_count})</p>
          <p><strong>Réversibilité :</strong> ${t.ir_l2.reversible ? "EXACTE" : "INCONNUE"}</p>
          <p><strong>Kernel Language (Lean4) :</strong> ${esc(t.kernel_language.status)}</p>
          <p><strong>OS Reverse Canon :</strong> ${esc(t.os_reverse.status)}</p>
          <p><strong>Structures supportées :</strong> ${esc((t.supported_structures || []).join(" | "))}</p>
        </div>
        <div class="panel">
          <h2>Inspecteur IR L2 en direct (Lecture seule)</h2>
          <textarea id="ir-input" rows="4">{"metric":"brody_ast_gap","value":35000,"unit":"symbols"}</textarea>
          <button id="btn-ir-inspect" style="margin-top:8px;" class="btn-emerald">Encoder & Vérifier Réversibilité IR L2</button>
          <pre class="mono-box" id="ir-output">Prêt.</pre>
        </div>
      </div>`;

    document.getElementById("btn-ir-inspect").onclick = async () => {
      try {
        const val = JSON.parse(document.getElementById("ir-input").value);
        const res = await apiPost("/api/translator/ir-inspect", { value: val });
        document.getElementById("ir-output").textContent = JSON.stringify(res.data, null, 2);
      } catch (e) {
        document.getElementById("ir-output").textContent = "Erreur JSON: " + e.message;
      }
    };
  }

  // G — Catalogue des capacités
  async function renderCapabilities() {
    const data = await apiGet("/api/capabilities");
    const cat = data.catalogue || [];

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>G — Catalogue des capacités</h1>
          <div class="section-sub">Recherche et filtrage sur les capacités natives et externes recensées</div>
        </div>
      </div>
      <div class="panel" style="display:flex;gap:12px;flex-wrap:wrap;">
        <input id="cap-search" placeholder="Rechercher une capacité, famille ou contrat..." style="max-width:340px;" />
        <select id="cap-filter" style="max-width:220px;">
          <option value="ALL">Toutes disponibilités</option>
          <option value="AVAILABLE">Disponibles uniquement</option>
          <option value="NOT_CONNECTED">Non raccordées</option>
        </select>
      </div>
      <div class="panel">
        <table><thead><tr><th>Capacité</th><th>Famille</th><th>Contrat</th><th>Restrictions</th><th>Qualification</th><th>Disponibilité</th></tr></thead><tbody id="cap-tbody"></tbody></table>
      </div>`;

    function drawTable() {
      const q = document.getElementById("cap-search").value.toLowerCase();
      const f = document.getElementById("cap-filter").value;
      const filtered = cat.filter((c) => {
        const matchQ = (c.name + c.family + c.contract).toLowerCase().includes(q);
        const matchF = f === "ALL" || (f === "AVAILABLE" && c.availability.includes("AVAILABLE")) || (f === "NOT_CONNECTED" && c.availability === "NOT_CONNECTED");
        return matchQ && matchF;
      });
      document.getElementById("cap-tbody").innerHTML = filtered
        .map((c) => `<tr><td><strong>${esc(c.name)}</strong></td><td>${esc(c.family)}</td><td><code>${esc(c.contract)}</code></td><td>${esc(c.restrictions)}</td><td>${provBadge(c.provenance_class)}</td><td>${esc(c.availability)}</td></tr>`)
        .join("");
    }
    document.getElementById("cap-search").oninput = drawTable;
    document.getElementById("cap-filter").onchange = drawTable;
    drawTable();
  }

  // H — Audit et Replay
  async function renderAudit() {
    const data = await apiGet("/api/audit");
    const ops = data.operations || [];
    const rows = ops
      .map(
        (o) => `<tr>
          <td><code>${esc(o.op_id)}</code></td>
          <td>${esc(o.kind)}</td>
          <td>${esc(o.actor_id)}</td>
          <td><span class="badge ${o.status.includes("DENIED") || o.status.includes("HOLD") ? "badge-amber" : "badge-emerald"}">${esc(o.status)}</span></td>
          <td>${provBadge(o.provenance_class)}<br><small style="color:#8fa3bf;"><code>${esc(o.provenance_source || "UNKNOWN")}</code></small></td>
          <td><code>${esc(o.fingerprint_sha256.slice(0, 16))}...</code></td>
          <td><button class="btn-replay" data-op="${esc(o.op_id)}">Rejouer</button></td>
        </tr>`
      )
      .join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>H — Audit et Replay</h1>
          <div class="section-sub">Chaînes causales, empreintes, reçus et calcul Merkle natif (C675 / 4A1)</div>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Calculateur Merkle natif (Lecture seule)</h2>
          <textarea id="merkle-digests" rows="3">${ops.slice(0, 2).map((o) => o.fingerprint_sha256).join("\n")}</textarea>
          <button id="btn-merkle" style="margin-top:8px;" class="btn-emerald">Calculer racine Merkle</button>
          <pre class="mono-box" id="merkle-out">Prêt.</pre>
        </div>
        <div class="panel">
          <h2>Chaîne causale (Replay)</h2>
          <pre class="mono-box" id="replay-out">Cliquez sur "Rejouer" sur une opération.</pre>
        </div>
      </div>
      <div class="panel">
        <h2>Journal des opérations et preuves</h2>
        <table><thead><tr><th>Op ID</th><th>Type</th><th>Acteur</th><th>Statut</th><th>Provenance</th><th>Empreinte</th><th>Action</th></tr></thead><tbody>${rows}</tbody></table>
      </div>`;

    document.querySelectorAll(".btn-replay").forEach((btn) => {
      btn.onclick = async () => {
        const res = await apiGet("/api/audit/replay/" + encodeURIComponent(btn.dataset.op));
        document.getElementById("replay-out").textContent = JSON.stringify(res, null, 2);
      };
    });

    document.getElementById("btn-merkle").onclick = async () => {
      const digests = document.getElementById("merkle-digests").value.split(/\s+/).map((s) => s.trim()).filter(Boolean);
      const res = await apiPost("/api/audit/merkle", { digests });
      document.getElementById("merkle-out").textContent = JSON.stringify(res.data, null, 2);
    };
  }

  // I — Gestion des exceptions
  async function renderExceptions() {
    const data = await apiGet("/api/exceptions");
    const rows = (data.exceptions || [])
      .map(
        (e) => `<tr>
          <td><code>${esc(e.id)}</code></td>
          <td><span class="badge badge-amber">${esc(e.category)}</span></td>
          <td><strong>${esc(e.title)}</strong><br><small style="color:#8fa3bf;">${esc(e.detail)}</small></td>
          <td><code>${esc(e.sovereign_verdict)}</code></td>
          <td>${provBadge(e.provenance_class)}</td>
        </tr>`
      )
      .join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>I — Gestion des exceptions</h1>
          <div class="section-sub">Catégories de présentation distinctes des verdicts souverains KX108</div>
        </div>
      </div>
      <div class="notice-box">${esc(data.notice)}</div>
      <div class="panel">
        <table><thead><tr><th>ID</th><th>Catégorie UI</th><th>Description</th><th>Verdict natif</th><th>Provenance</th></tr></thead><tbody>${rows}</tbody></table>
      </div>`;
  }

  // BRODY — Démonstrateur industriel
  async function renderBrody() {
    const b = await apiGet("/api/brody");
    const metricCards = (b.provisional_metrics || [])
      .map(
        (m) => `<div class="kpi-card">
          <div class="kpi-label">${esc(m.label)}</div>
          <div class="kpi-value" style="font-size:20px;">${esc(m.value)}</div>
          <div style="margin-top:6px;">${provBadge(m.status)}</div>
        </div>`
      )
      .join("");

    const rulesRows = (b.reunification_rules || [])
      .map((r) => `<tr><td><code>${esc(r.code)}</code></td><td>${esc(r.rule)}</td><td><span class="badge badge-gold">${esc(r.enforcement)}</span></td></tr>`)
      .join("");

    const impRows = (b.imported_manifests || [])
      .map((i) => `<tr><td><code>${esc(i.import_id)}</code></td><td>${esc(i.source_format)}</td><td>${i.record_count}</td><td><code>${esc(i.source_path)}</code></td><td><code>${esc(i.fingerprint_sha256.slice(0, 16))}...</code></td></tr>`)
      .join("");

    const decRows = (b.decisions || [])
      .map((d) => `<tr><td><code>${esc(d.decision_id)}</code></td><td>${esc(d.item_ref)}</td><td><span class="badge badge-gold">${esc(d.queue_type)}</span></td><td>${esc(d.decision_category)}</td><td>${esc(d.justification)}</td></tr>`)
      .join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>${esc(b.mission_title)}</h1>
          <div class="section-sub">Exploration de corpus, AST, comparaison de versions, files d'examen & réparations (PC2 préservé)</div>
        </div>
        <span class="badge badge-emerald">PC2 INTERROMPU : NON | FUSION PC1 : NON</span>
      </div>
      <div class="notice-box">${esc(b.provisional_metrics_notice)}</div>
      <div class="grid-kpi">${metricCards}</div>
      <div class="grid-2">
        <div class="panel">
          <h2>Import de manifeste / checkpoint PC2 (JSON, JSONL, CSV, SQLite, Log)</h2>
          <input id="brody-file-path" placeholder="Chemin du fichier autorisé" />
          <button id="btn-brody-import" style="margin-top:10px;" class="btn-emerald">Importer en lecture seule</button>
          <pre class="mono-box" id="brody-import-out">Prêt pour import progressif.</pre>
          <h3 style="margin-top:12px;">Manifestes importés</h3>
          <table><thead><tr><th>ID</th><th>Format</th><th>Éléments</th><th>Source</th><th>Empreinte</th></tr></thead><tbody>${impRows || '<tr><td colspan="5">Aucun import enregistré</td></tr>'}</tbody></table>
        </div>
        <div class="panel">
          <h2>Explorateur AST & Comparaison de versions (Lecture seule)</h2>
          <input id="brody-ast-path" placeholder="Chemin fichier Python A (ex: assembly/g1_g2_runtime_v1/obsidia_ir_l2_v1.py)" />
          <input id="brody-ast-path-b" placeholder="Chemin fichier Python B (optionnel pour comparaison)" style="margin-top:6px;" />
          <div style="display:flex;gap:8px;margin-top:8px;">
            <button id="btn-brody-ast" class="btn-emerald">Explorer symboles AST</button>
            <button id="btn-brody-cmp">Comparer A vs B</button>
          </div>
          <pre class="mono-box" id="brody-ast-out">L'équivalence syntaxique/AST ne prouve jamais l'équivalence fonctionnelle (R05).</pre>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>File commune vs File de réparations & Justification</h2>
          <div style="display:grid;gap:8px;">
            <input id="br-dec-item" placeholder="Référence élément / symbole (ex: core/v1/router.py::route)" />
            <select id="br-dec-queue">
              <option value="COMMON_REVIEW_QUEUE">File commune à examiner</option>
              <option value="SEPARATE_REPAIR_QUEUE">File de réparations distincte (R11)</option>
              <option value="CONSERVATION_CONTRACT">Contrat de conservation fonctionnelle</option>
            </select>
            <select id="br-dec-cat">
              <option value="LOCALIZED_HOLD">HOLD localisé (incertitude)</option>
              <option value="MERGE_CANDIDATE">Candidat de fusion (à valider KX108)</option>
              <option value="KEEP_DISTINCT">Conserver objectifs distincts (R06)</option>
              <option value="DEFERRED_REPAIR">Réparation différée (R10/R11)</option>
            </select>
            <input id="br-dec-just" placeholder="Justification obligatoire..." />
            <button id="btn-br-dec" class="btn-emerald">Enregistrer la qualification (Non souverain)</button>
          </div>
          <table style="margin-top:10px;"><thead><tr><th>ID</th><th>Élément</th><th>File</th><th>Décision</th><th>Justification</th></tr></thead><tbody>${decRows || '<tr><td colspan="5">Aucune décision enregistrée</td></tr>'}</tbody></table>
        </div>
        <div class="panel">
          <h2>Moteur générique de réunification & Matrice de conservation (V3)</h2>
          <button id="btn-run-reunification" class="btn-emerald">Exécuter sur corpus synthétique isolé (sans lancer Brody PC1)</button>
          <pre class="mono-box" id="reunif-out">Aucune perte silencieuse tolérée. L'égalité AST ne prouve jamais l'équivalence comportementale.</pre>
        </div>
        <div class="panel">
          <h2>12 Règles de réunification Brody</h2>
          <table><thead><tr><th>Code</th><th>Règle</th><th>Garde</th></tr></thead><tbody>${rulesRows}</tbody></table>
        </div>
      </div>`;

    document.getElementById("btn-run-reunification").onclick = async () => {
      const res = await apiPost("/api/reunification/run", {});
      document.getElementById("reunif-out").textContent = JSON.stringify(res.data, null, 2);
    };

    document.getElementById("btn-brody-import").onclick = async () => {
      const fp = document.getElementById("brody-file-path").value;
      const res = await apiPost("/api/brody/import", { file_path: fp });
      document.getElementById("brody-import-out").textContent = JSON.stringify(res.data, null, 2);
      if (res.ok) await renderBrody();
    };
    document.getElementById("btn-brody-ast").onclick = async () => {
      const res = await apiPost("/api/brody/ast-inspect", { file_path: document.getElementById("brody-ast-path").value });
      document.getElementById("brody-ast-out").textContent = JSON.stringify(res.data, null, 2);
    };
    document.getElementById("btn-brody-cmp").onclick = async () => {
      const res = await apiPost("/api/brody/compare", {
        path_a: document.getElementById("brody-ast-path").value,
        path_b: document.getElementById("brody-ast-path-b").value,
      });
      document.getElementById("brody-ast-out").textContent = JSON.stringify(res.data, null, 2);
    };
    document.getElementById("btn-br-dec").onclick = async () => {
      const res = await apiPost("/api/brody/decision", {
        item_ref: document.getElementById("br-dec-item").value,
        queue_type: document.getElementById("br-dec-queue").value,
        decision_category: document.getElementById("br-dec-cat").value,
        justification: document.getElementById("br-dec-just").value || "Qualification opérateur",
      });
      if (res.ok) await renderBrody();
    };
  }

  // Config PC1 / PC2
  async function renderConfig() {
    const cfg = await apiGet("/api/config");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>Configuration portable PC1 / PC2</h1>
          <div class="section-sub">Chemins configurables sans dépendance à un utilisateur Windows spécifique</div>
        </div>
      </div>
      <div class="panel">
        <div style="display:grid;gap:10px;max-width:720px;">
          <label>Rôle machine <input id="cfg-role" value="${esc(cfg.machine_role)}" /></label>
          <label>Répertoire des sources <input id="cfg-sources" value="${esc(cfg.paths.sources_dir)}" /></label>
          <label>Répertoire des manifestes <input id="cfg-manifests" value="${esc(cfg.paths.manifests_dir)}" /></label>
          <label>Répertoire des checkpoints <input id="cfg-checkpoints" value="${esc(cfg.paths.checkpoints_dir)}" /></label>
          <label>Base de données SQLite <input id="cfg-db" value="${esc(cfg.paths.database_path)}" /></label>
          <label>URL API native externe (optionnelle) <input id="cfg-api" value="${esc(cfg.native_api.external_api_url)}" /></label>
          <button id="btn-save-cfg" class="btn-emerald" style="max-width:240px;">Enregistrer la configuration</button>
          <pre class="mono-box" id="cfg-out">${esc(JSON.stringify(cfg, null, 2))}</pre>
        </div>
      </div>`;

    document.getElementById("btn-save-cfg").onclick = async () => {
      const res = await apiPost("/api/config", {
        machine_role: document.getElementById("cfg-role").value,
        paths: {
          sources_dir: document.getElementById("cfg-sources").value,
          manifests_dir: document.getElementById("cfg-manifests").value,
          checkpoints_dir: document.getElementById("cfg-checkpoints").value,
          database_path: document.getElementById("cfg-db").value,
        },
        native_api: { external_api_url: document.getElementById("cfg-api").value },
      });
      document.getElementById("cfg-out").textContent = JSON.stringify(res.data, null, 2);
      await refreshTopBadges();
    };
  }

  // 07 — Contrats et contraintes (V4)
  async function renderContracts() {
    const missions = (await apiGet("/api/missions")).missions || [];
    const mid = missions[0] ? missions[0].mission_id : "MISSION-P1-CONSOLE-PILOTAGE-V1";
    const cList = (await apiGet("/api/missions/" + encodeURIComponent(mid) + "/contracts")).contracts || [];
    const rows = cList
      .map((c) => `<tr><td><code>${esc(c.task_id)}</code></td><td>v${c.contract_version}</td><td><code>${esc((c.contract_sha256 || "").slice(0, 16))}...</code></td><td>${esc(c.objective)}</td><td>${esc((c.conservation_requirements || []).join(", "))}</td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>07 — Contrats et contraintes (Indépendants de l'agent)</h1>
          <div class="section-sub">Contrats versionnés immuables après soumission — révisions comparables par SHA-256</div>
        </div>
        <span class="badge badge-emerald">Interface construite</span>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Créer / Réviser un contrat de tâche</h2>
          <div style="display:grid;gap:8px;">
            <input id="ct-mission" value="${esc(mid)}" placeholder="Mission ID" />
            <input id="ct-task" value="T1" placeholder="Task ID" />
            <input id="ct-obj" value="Inspection lecture seule sous contrat immuable" placeholder="Objectif" />
            <select id="ct-unilateral">
              <option value="false">Soumission gouvernée (Opérateur)</option>
              <option value="true">Modification unilatérale par agent (doit être refusée)</option>
            </select>
            <div style="display:flex;gap:8px;">
              <button id="btn-ct-save" class="btn-emerald">Enregistrer révision</button>
              <button id="btn-ct-diff">Comparer 2 dernières révisions</button>
            </div>
            <pre class="mono-box" id="ct-out">Prêt.</pre>
          </div>
        </div>
        <div class="panel">
          <h2>Contrats enregistrés (${esc(mid)})</h2>
          <table><thead><tr><th>Tâche</th><th>Version</th><th>SHA-256</th><th>Objectif</th><th>Conservation</th></tr></thead><tbody>${rows || '<tr><td colspan="5">Aucun contrat de tâche enregistré</td></tr>'}</tbody></table>
        </div>
      </div>`;
    document.getElementById("btn-ct-save").onclick = async () => {
      const res = await apiPost("/api/missions/" + encodeURIComponent(document.getElementById("ct-mission").value) + "/tasks/" + encodeURIComponent(document.getElementById("ct-task").value) + "/contract", {
        objective: document.getElementById("ct-obj").value,
        is_agent_unilateral: document.getElementById("ct-unilateral").value === "true",
      });
      document.getElementById("ct-out").textContent = JSON.stringify(res.data, null, 2);
      if (res.data.ok) await renderContracts();
    };
    document.getElementById("btn-ct-diff").onclick = async () => {
      const m = document.getElementById("ct-mission").value;
      const t = document.getElementById("ct-task").value;
      const res = await apiGet("/api/missions/" + encodeURIComponent(m) + "/contract-diff?task_id=" + encodeURIComponent(t));
      document.getElementById("ct-out").textContent = JSON.stringify(res, null, 2);
    };
  }

  // 09 — Conservation (V4)
  async function renderConservation() {
    const res = await apiPost("/api/reunification/run", {});
    const d = res.data;
    const rows = (d.conservation_matrix || [])
      .map((m) => `<tr><td><code>${esc(m.element_id)}</code></td><td><strong>${esc(m.name)}</strong></td><td>${esc(m.classification)}</td><td><span class="badge ${m.conservation_state === "HOLD_UNRESOLVED" ? "badge-amber" : "badge-emerald"}">${esc(m.conservation_state)}</span></td><td>${m.behavioral_equivalence_proven ? "OUI" : "NON"}</td><td><code>${esc(m.trace_sha256.slice(0, 14))}...</code></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>09 — Matrice de conservation (7 états)</h1>
          <div class="section-sub">${esc(d.counter_equality_not_sufficient_notice)}</div>
        </div>
        <span class="badge badge-emerald">Exécution isolée démontrée</span>
      </div>
      <div class="grid-kpi">
        <div class="kpi-card"><div class="kpi-label">Éléments initiaux</div><div class="kpi-value">${d.initial_count}</div></div>
        <div class="kpi-card"><div class="kpi-label">Éléments tracés</div><div class="kpi-value">${d.accounted_count}</div></div>
        <div class="kpi-card"><div class="kpi-label">Pertes silencieuses</div><div class="kpi-value" style="color:#10b981;">${d.silent_losses.length}</div></div>
        <div class="kpi-card"><div class="kpi-label">HOLD non résolus</div><div class="kpi-value" style="color:#f59e0b;">${d.state_counts.HOLD_UNRESOLVED}</div></div>
      </div>
      <div class="panel">
        <table><thead><tr><th>ID</th><th>Nom</th><th>Classification</th><th>État de conservation</th><th>Équiv. prouvée</th><th>Trace SHA-256</th></tr></thead><tbody>${rows}</tbody></table>
      </div>`;
  }

  // 10 — Exécutions & Vérificateur de retours (V4)
  async function renderExecutions() {
    const evData = await apiGet("/api/executions");
    const rows = (evData.events || [])
      .map((e) => `<tr><td><code>${esc(e.event_id)}</code></td><td>${esc(e.mission_id)} / ${esc(e.task_id)}</td><td><span class="badge badge-gold">${esc(e.stage)}</span></td><td>${esc(e.agent_id)}</td><td>${esc(e.status)}</td><td><code>${esc((e.proof_sha256 || "NONE").slice(0, 14))}</code></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>10 — Supervision des exécutions & Contrôle des retours</h1>
          <div class="section-sub">Aucun état SUCCESS sans preuve SHA-256 correspondante — jamais de contournement KX108</div>
        </div>
        <span class="badge badge-emerald">Interface construite</span>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Vérificateur structuré de retour d'agent</h2>
          <textarea id="ret-verify-json" rows="6">{"delivered_outputs":["structured_result"],"proof_sha256":"","claimed_success":true}</textarea>
          <button id="btn-verify-return" style="margin-top:8px;" class="btn-emerald">Contrôler le retour contre le contrat</button>
          <pre class="mono-box" id="ret-verify-out">Prêt.</pre>
        </div>
        <div class="panel">
          <h2>Événements d'exécution structurés</h2>
          <table><thead><tr><th>ID</th><th>Mission/Tâche</th><th>Étape</th><th>Agent</th><th>Statut</th><th>Preuve</th></tr></thead><tbody>${rows || '<tr><td colspan="6">Aucun événement enregistré</td></tr>'}</tbody></table>
        </div>
      </div>`;
    document.getElementById("btn-verify-return").onclick = async () => {
      const ret = JSON.parse(document.getElementById("ret-verify-json").value);
      const res = await apiPost("/api/executions/verify-return", {
        contract: { task_id: "T1", expected_outputs: ["structured_result", "proof_sha256"], forbidden_scope: ["sovereign_mutation"] },
        agent_return: ret,
      });
      document.getElementById("ret-verify-out").textContent = JSON.stringify(res.data, null, 2);
    };
  }

  // 11 — Checkpoints et reprises & Continuité inter-agents (V4)
  async function renderCheckpoints() {
    const missions = (await apiGet("/api/missions")).missions || [];
    const mid = missions[0] ? missions[0].mission_id : "MISSION-P1-CONSOLE-PILOTAGE-V1";
    const cps = (await apiGet("/api/missions/" + encodeURIComponent(mid) + "/checkpoints")).checkpoints || [];
    const rows = cps.map((c) => `<tr><td><code>${esc(c.checkpoint_id)}</code></td><td>${esc(c.note)}</td><td>${esc(c.actor_id)}</td><td><code>${esc(c.fingerprint_sha256.slice(0, 16))}...</code></td><td>${esc(c.created_at)}</td></tr>`).join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>11 — Checkpoints, reprises & Continuité inter-agents</h1>
          <div class="section-sub">Substitution d'agent sans altération silencieuse du contrat ni perte des preuves précédentes</div>
        </div>
        <span class="badge badge-emerald">Exécution isolée démontrée</span>
      </div>
      <div class="panel">
        <h2>Checkpoints persistants (${esc(mid)})</h2>
        <table><thead><tr><th>Checkpoint</th><th>Note</th><th>Acteur</th><th>Empreinte</th><th>Date</th></tr></thead><tbody>${rows || '<tr><td colspan="5">Aucun checkpoint</td></tr>'}</tbody></table>
      </div>`;
  }

  // 13 — Ressources PC1/PC2 & Fermeture des dépendances (V4)
  async function renderPcResources() {
    const [cfg, dep, brReal] = await Promise.all([
      apiGet("/api/config"),
      apiGet("/api/dependencies/closure"),
      apiGet("/api/brody/real-receipts"),
    ]);
    const depRows = (dep.modules || [])
      .map((m) => `<tr><td><code>${esc(m.module)}</code></td><td>${esc(m.git_state)}</td><td>${esc(m.campaign_ownership)}</td><td>${m.required_for_boot ? "BOOT" : "CAPACITÉ"}</td><td><code>${esc((m.sha256 || "").slice(0, 12))}...</code></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>13 — Ressources PC1/PC2, Reçus Brody & Dépendances</h1>
          <div class="section-sub">Fermeture des 14 dépendances (dont 9 non committées) & état réel des reçus Brody : ${esc(brReal.source_state)}</div>
        </div>
      </div>
      <div class="notice-box">Reçus réels Brody sur PC1 : <strong>${esc(brReal.status)}</strong> — ${esc(brReal.notice || "")}</div>
      <div class="panel">
        <h2>Inventaire des dépendances natives (${dep.uncommitted_in_worktree_count} non committées)</h2>
        <table><thead><tr><th>Module</th><th>État Git</th><th>Campagne</th><th>Portée</th><th>SHA-256</th></tr></thead><tbody>${depRows}</tbody></table>
      </div>`;
  }

  // 14 — Paramètres et diagnostics (V9)
  async function renderDiagnostics() {
    const [codex3, cfg, b08, b09, b10, qual] = await Promise.all([
      apiGet("/api/codex3/registry"),
      apiGet("/api/config"),
      apiGet("/api/build08/slots"),
      apiGet("/api/v8/build09/status"),
      apiGet("/api/v9/build10/status"),
      apiGet("/api/v9/qualification/center"),
    ]);
    const c3Rows = (codex3.capabilities || [])
      .map((c) => `<tr><td><code>${esc(c.id)}</code></td><td><code>${esc(c.owner_module)}</code></td><td>${esc(c.availability_level)}</td><td>${esc(c.connection_state)}</td></tr>`)
      .join("");
    const b08Rows = (b08.slots || [])
      .map((s) => `<tr><td><code>${esc(s.id || s.slot_id)}</code></td><td>${esc(s.module || s.name)}</td><td><span class="badge ${s.status === "IMPLEMENTED_AND_TESTED" ? "badge-emerald" : "badge-muted"}">${esc(s.status)}</span></td></tr>`)
      .join("");
    const qRows = (qual.capabilities_matrix || [])
      .map((q) => `<tr><td><strong>${esc(q.capability)}</strong></td><td>${q.raccordee ? "OUI" : "NON"}</td><td>${q.appel_natif_observe ? "OUI" : "NON"}</td><td>${esc(q.autorisation)}</td><td><span class="badge badge-amber">${esc(q.activation)}</span></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>C5 — Intelligence (B08), Ingénierie (B09), BUILD10 & Qualification</h1>
          <div class="section-sub">BUILD08 : ${esc(b08.overall_status)} · BUILD09 : ${esc(b09.build09_status)} · BUILD10 : ${esc(b10.status)}</div>
        </div>
        <button id="btn-full-loop" class="btn-emerald">Exécuter Boucle Produit Intégrale (V9)</button>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Appels natifs réels BUILD07 (obsidia_product_governed_execution_v1)</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
            <button id="btn-b07-val" class="btn-emerald">Valider contrat natif</button>
            <button id="btn-b07-ins">Évaluer INSPECT (ALLOW)</button>
            <button id="btn-b07-cw">Évaluer CLIENT_WRITE (Refus natif)</button>
          </div>
          <pre class="mono-box" id="b07-out">Prêt pour appel natif BUILD07.</pre>
        </div>
        <div class="panel">
          <h2>Intelligence BUILD08 & Atelier Ingénierie BUILD09 (NOT_APPLIED)</h2>
          <div style="display:flex;gap:8px;flex-wrap:wrap;margin-bottom:8px;">
            <button id="btn-b08-analyze" class="btn-emerald">Analyser structure (B08)</button>
            <button id="btn-b09-adapt">Adaptation AST (B09)</button>
            <button id="btn-b09-repair">Réparation AST (B09)</button>
          </div>
          <pre class="mono-box" id="b08-out">Prêt pour analyse BUILD08 / ingénierie BUILD09.</pre>
        </div>
      </div>
      <div class="panel">
        <h2>Centre de Qualification Produit (Suites non cumulatives · Production : NON QUALIFIÉE)</h2>
        <table><thead><tr><th>Capacité</th><th>Raccordée</th><th>Appel natif</th><th>Autorisation</th><th>Activation</th></tr></thead><tbody>${qRows}</tbody></table>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Registre de convergence Codex 3 (Lecture seule)</h2>
          <table><thead><tr><th>ID</th><th>Module propriétaire</th><th>Niveau réel</th><th>Connexion</th></tr></thead><tbody>${c3Rows}</tbody></table>
        </div>
        <div class="panel">
          <h2>Emplacements extensibles BUILD08 (Non livré)</h2>
          <table><thead><tr><th>Slot</th><th>Capacité future</th><th>État</th></tr></thead><tbody>${b08Rows}</tbody></table>
        </div>
      </div>
      <div class="panel">
        <h2>Configuration portable PC1 / PC2</h2>
        <pre class="mono-box">${esc(JSON.stringify(cfg, null, 2))}</pre>
      </div>`;
    const sampleB07Contract = {
      mission_id: "M-B07-UI", objective: "Inspect UI", scope: ["readonly"], agent: "agent-python-local",
      tools: ["ast"], skills: ["inspect"], resources: ["local"], environment: "PC1",
      source_refs: ["app.js"], effect_policy: "NO_CLIENT_REAL_EFFECT",
    };
    document.getElementById("btn-b07-val").onclick = async () => {
      const r = await apiPost("/api/build07/validate-contract", { contract: sampleB07Contract });
      document.getElementById("b07-out").textContent = JSON.stringify(r.data, null, 2);
    };
    document.getElementById("btn-b07-ins").onclick = async () => {
      const r = await apiPost("/api/build07/evaluate-operation", { operation: "INSPECT", contract: sampleB07Contract });
      document.getElementById("b07-out").textContent = JSON.stringify(r.data, null, 2);
    };
    document.getElementById("btn-b07-cw").onclick = async () => {
      const r = await apiPost("/api/build07/evaluate-operation", { operation: "CLIENT_WRITE", contract: sampleB07Contract });
      document.getElementById("b07-out").textContent = JSON.stringify(r.data, null, 2);
    };
    document.getElementById("btn-b08-analyze").onclick = async () => {
      const r = await apiPost("/api/build08/analyze", {
        model: {
          scope: ["P1_CONSOLE"],
          sources: ["app.js"],
          entities: [{ id: "E1", kind: "TASK" }, { id: "E2", kind: "TASK" }],
          relations: [{ source: "E1", target: "E2" }],
          facts: [{ id: "F1", epistemic_state: "OBSERVED", sources: ["app.js"] }],
        },
      });
      document.getElementById("b08-out").textContent = JSON.stringify(r.data, null, 2);
    };
    document.getElementById("btn-b09-adapt").onclick = async () => {
      const r = await apiPost("/api/v9/build09/engineering-run", { mode: "ADAPTATION" });
      renderB09DiffOutput(r.data);
    };
    document.getElementById("btn-b09-repair").onclick = async () => {
      const r = await apiPost("/api/v9/build09/engineering-run", { mode: "REPAIR" });
      renderB09DiffOutput(r.data);
    };
    function renderB09DiffOutput(d) {
      const box = document.getElementById("b08-out");
      const diffHtml = (d.diff_lines || []).map((ln) => {
        const cls = ln.startsWith("+") ? "diff-add" : (ln.startsWith("-") ? "diff-rem" : "diff-ctx");
        return `<span class="${cls}">${esc(ln)}</span>`;
      }).join("");
      box.innerHTML = `<strong>Mode:</strong> ${esc(d.mode)} · <strong>Autorisation:</strong> ${esc(d.authorization)} · <strong>Patch appliqué:</strong> ${esc(String(d.patch_applied))} · <strong>Conservation:</strong> ${esc(d.conservation_status || "UNKNOWN")}\n` +
        `<strong>Fichiers:</strong> ${esc((d.affected_files || []).join(", "))} · <strong>Ajouts/Suppressions:</strong> +${d.added_count || 0} / -${d.removed_count || 0}\n` +
        `<div class="diff-box" style="margin-top:6px;">${diffHtml || esc(JSON.stringify(d, null, 2))}</div>` +
        `\n<details style="margin-top:6px;"><summary>JSON CandidatePatchSpec complet</summary>${esc(JSON.stringify(d, null, 2))}</details>`;
    }
    document.getElementById("btn-full-loop").onclick = async () => {
      const r = await apiPost("/api/v9/product-loop/run", {});
      document.getElementById("b08-out").textContent = JSON.stringify(r.data, null, 2);
    };
  }

  // 15 — Explorateur de patrimoine & Benchmark 150k (V5)
  async function renderHeritage() {
    const data = await apiGet("/api/heritage?project_id=" + encodeURIComponent(currentProjectId));
    const rows = (data.sources || [])
      .map((s) => `<tr><td><code>${esc(s.source_id)}</code></td><td><strong>${esc(s.name)}</strong></td><td>${esc(s.format)}</td><td>${s.size_bytes} B</td><td><code>${esc((s.sha256 || "").slice(0, 14))}</code></td><td>${provBadge(s.availability)}</td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>15 — Explorateur de patrimoine (${esc(currentProjectId)})</h1>
          <div class="section-sub">Inspection bornée sans exécution ni traversée dangereuse (ZipSlip/hors périmètre refusés)</div>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Inspecter une source locale (Fichier / Répertoire / ZIP)</h2>
          <input id="her-path" placeholder="Chemin autorisé (ex: assembly/g1_g2_runtime_v1/apps/p1_governance_console/docs/REPRISE_V4.md)" />
          <button id="btn-her-inspect" style="margin-top:8px;" class="btn-emerald">Inspecter & Enregistrer</button>
          <pre class="mono-box" id="her-out">Prêt.</pre>
        </div>
        <div class="panel">
          <h2>Benchmark inventaire synthétique 150 000 entrées</h2>
          <div style="display:flex;gap:8px;">
            <input id="her-q150" value="sym_149" placeholder="Filtre..." />
            <button id="btn-her-150k" class="btn-emerald">Mesurer 150k entrées</button>
          </div>
          <pre class="mono-box" id="her-150-out">Ne représente pas 150 000 capacités réelles.</pre>
        </div>
      </div>
      <div class="panel">
        <h2>Sources enregistrées pour ${esc(currentProjectId)}</h2>
        <table><thead><tr><th>ID</th><th>Nom</th><th>Format</th><th>Taille</th><th>SHA-256</th><th>Disponibilité</th></tr></thead><tbody>${rows || '<tr><td colspan="6">Aucune source enregistrée</td></tr>'}</tbody></table>
      </div>`;
    document.getElementById("btn-her-inspect").onclick = async () => {
      const res = await apiPost("/api/heritage/inspect", { path: document.getElementById("her-path").value, project_id: currentProjectId });
      document.getElementById("her-out").textContent = JSON.stringify(res.data, null, 2);
      if (res.ok) await renderHeritage();
    };
    document.getElementById("btn-her-150k").onclick = async () => {
      const q = document.getElementById("her-q150").value;
      const res = await apiGet("/api/heritage/benchmark-150k?q=" + encodeURIComponent(q));
      document.getElementById("her-150-out").textContent = JSON.stringify(res, null, 2);
    };
  }

  // 16 — Passerelle des terminaux et agents externes (V5)
  async function renderGateway() {
    const data = await apiGet("/api/gateway/handoffs?project_id=" + encodeURIComponent(currentProjectId));
    const rows = (data.handoffs || [])
      .map((h) => `<tr><td><code>${esc(h.handoff_id)}</code></td><td>${esc(h.agent_target)}</td><td>${esc(h.mission_id)} / ${esc(h.task_id)}</td><td><span class="badge badge-gold">${esc(h.tracking_state)}</span></td><td><code>${esc((h.instruction_sha256 || "").slice(0, 14))}...</code></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>16 — Passerelle documentaire des terminaux (AGY / Codex / Claude / Hermes)</h1>
          <div class="section-sub">Suivi technique : PREPARED · EXPORTED · EXTERNAL_TRANSMISSION_DECLARED · RETURN_IMPORTED · RETURN_CHECKED · NATIVE_VALIDATION_REQUIRED</div>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Générer une instruction candidate</h2>
          <div style="display:grid;gap:8px;">
            <select id="gw-agent"><option>Codex</option><option>Claude</option><option>Hermes</option><option>AGY</option></select>
            <input id="gw-mission" value="MISSION-P1-CONSOLE-PILOTAGE-V1" />
            <input id="gw-obj" value="Analyser contrat en lecture seule" />
            <div style="display:flex;gap:8px;flex-wrap:wrap;">
              <button id="btn-gw-prep" class="btn-emerald">1. Préparer instruction</button>
              <button id="btn-gw-exp">2. Exporter TXT/JSON</button>
            </div>
            <pre class="mono-box" id="gw-out">Prêt.</pre>
          </div>
        </div>
        <div class="panel">
          <h2>Importer un retour manuel & Comparer</h2>
          <input id="gw-hid" placeholder="Handoff ID (ex: HND-...)" />
          <textarea id="gw-ret-json" rows="4" style="margin-top:6px;">{"delivered_outputs":["structured_result"],"proof_sha256":"","claimed_success":true}</textarea>
          <button id="btn-gw-imp" style="margin-top:8px;" class="btn-emerald">Importer retour & Vérifier omissions</button>
          <pre class="mono-box" id="gw-ret-out">Prêt.</pre>
        </div>
      </div>
      <div class="panel">
        <h2>Historique des instructions (${esc(currentProjectId)})</h2>
        <table><thead><tr><th>ID</th><th>Agent cible</th><th>Mission/Tâche</th><th>État suivi</th><th>Empreinte</th></tr></thead><tbody>${rows || '<tr><td colspan="5">Aucune instruction préparée</td></tr>'}</tbody></table>
      </div>`;
    let lastHid = (data.handoffs && data.handoffs[0]) ? data.handoffs[0].handoff_id : "";
    if (lastHid) document.getElementById("gw-hid").value = lastHid;
    document.getElementById("btn-gw-prep").onclick = async () => {
      const res = await apiPost("/api/gateway/prepare", {
        project_id: currentProjectId,
        mission_id: document.getElementById("gw-mission").value,
        agent_target: document.getElementById("gw-agent").value,
        objective: document.getElementById("gw-obj").value,
      });
      document.getElementById("gw-out").textContent = JSON.stringify(res.data, null, 2);
      if (res.ok) { lastHid = res.data.handoff.handoff_id; await renderGateway(); }
    };
    document.getElementById("btn-gw-exp").onclick = async () => {
      const hid = document.getElementById("gw-hid").value || lastHid;
      if (!hid) return;
      const res = await apiPost("/api/gateway/" + encodeURIComponent(hid) + "/export", {});
      document.getElementById("gw-out").textContent = res.data.txt || JSON.stringify(res.data, null, 2);
    };
    document.getElementById("btn-gw-imp").onclick = async () => {
      const hid = document.getElementById("gw-hid").value;
      const payload = JSON.parse(document.getElementById("gw-ret-json").value);
      const res = await apiPost("/api/gateway/" + encodeURIComponent(hid) + "/import-return", { returned_payload: payload });
      document.getElementById("gw-ret-out").textContent = JSON.stringify(res.data, null, 2);
    };
  }

  // 17 — Direction multicampagnes & Projets (V5)
  async function renderCampaigns() {
    const [cmp, prj, loc, b07] = await Promise.all([
      apiGet("/api/campaigns"),
      apiGet("/api/projects"),
      apiGet("/api/resources/local"),
      apiGet("/api/codex3/build07"),
    ]);
    const cRows = (cmp.campaigns || [])
      .map((c) => `<tr><td><code>${esc(c.campaign_id)}</code></td><td>${esc(c.project_id)}</td><td>${esc(c.executor_declared)}</td><td>${esc(c.branch || "—")}</td><td>${esc(c.declared_status || "DECLARED")}</td><td>${esc(c.verified_status || "UNVERIFIED")}</td></tr>`)
      .join("");
    const rRows = (loc.resources || [])
      .map((r) => `<tr><td><strong>${esc(r.name)}</strong></td><td>${esc(r.interface)}</td><td>${esc(r.version)}</td><td><span class="badge ${r.connection_state === "READONLY_CONNECTED" ? "badge-emerald" : r.connection_state === "SOURCE_DETECTED" ? "badge-amber" : "badge-red"}">${esc(r.visual_badge)}</span></td></tr>`)
      .join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>17 — Direction multicampagnes, Projets & BUILD07</h1>
          <div class="section-sub">Codex 3 BUILD07 : <strong>${esc(b07.build07_status)}</strong> · Résultats déclarés distincts des résultats vérifiés</div>
        </div>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Créer un projet isolé</h2>
          <div style="display:grid;gap:8px;">
            <input id="prj-name" placeholder="Nom du projet" value="Projet Lab Isolé" />
            <input id="prj-desc" placeholder="Description" value="Espace séparé" />
            <button id="btn-prj-create" class="btn-emerald">Créer le projet</button>
            <pre class="mono-box" id="prj-out">Projets actifs : ${(prj.projects || []).length}</pre>
          </div>
        </div>
        <div class="panel">
          <h2>Ressources locales détectées (${esc(loc.machine)})</h2>
          <table><thead><tr><th>Ressource</th><th>Interface</th><th>Version</th><th>État</th></tr></thead><tbody>${rRows}</tbody></table>
        </div>
      </div>
      <div class="panel">
        <h2>Campagnes suivies</h2>
        <table><thead><tr><th>ID</th><th>Projet</th><th>Exécutant</th><th>Branche</th><th>Déclaré</th><th>Vérifié</th></tr></thead><tbody>${cRows || '<tr><td colspan="6">Aucune campagne importée</td></tr>'}</tbody></table>
      </div>`;
    document.getElementById("btn-prj-create").onclick = async () => {
      const res = await apiPost("/api/projects", {
        name: document.getElementById("prj-name").value,
        description: document.getElementById("prj-desc").value,
      });
      document.getElementById("prj-out").textContent = JSON.stringify(res.data, null, 2);
      await refreshTopBadges();
    };
  }

  // D1 — Univers Constitutionnel Intégral P1 (105 entrées + Fermeture V9)
  async function renderConstitutionV8() {
    const [ov, ent, mp, cl, rec] = await Promise.all([
      apiGet("/api/v8/constitution/overview"),
      apiGet("/api/v8/constitution/entries"),
      apiGet("/api/v8/constitution/map"),
      apiGet("/api/v9/constitution/corpus-closure"),
      apiGet("/api/v10/constitution/reconciliation"),
    ]);
    const entries = ent.entries || [];
    const cc = cl.category_counters || {};
    const recRows = (rec.rows || []).map((r) => `<tr><td>${esc(r.label)}</td><td>${esc(r.v9_observed)}</td><td>${esc(r.build10_native === null ? "SOURCE_ABSENTE" : r.build10_native)}</td><td><span class="badge badge-amber">${esc(r.reconciliation_status)}</span></td></tr>`).join("");
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>D1 — Univers Constitutionnel Intégral P1 (${ov.entries_count} entrées)</h1>
          <div class="section-sub">Source : <code>${esc(ov.source_docx)}</code> · Manifeste vérifié : ${ov.manifest_verified ? "OUI" : "NON"} · CONSTITUTION_MUTATION = FALSE</div>
        </div>
        <span class="badge badge-gold">LECTURE SEULE INTÉGRALE</span>
      </div>
      <div class="grid-kpi">
        <div class="kpi-card"><div class="kpi-label">Articles (1–99)</div><div class="kpi-value">${cc.articles_1_to_99}</div></div>
        <div class="kpi-card"><div class="kpi-label">Articles bis–septies</div><div class="kpi-value">${cc.articles_bis_to_septies}</div></div>
        <div class="kpi-card"><div class="kpi-label">Décisions D1–D12</div><div class="kpi-value">${cc.constituent_decisions_d1_d12}</div></div>
        <div class="kpi-card"><div class="kpi-label">Lois / Règles / Invariants</div><div class="kpi-value">${cc.structural_laws} / ${cc.native_rules} / ${cc.invariants}</div></div>
        <div class="kpi-card"><div class="kpi-label">Couches OS0–OS4 / Organes</div><div class="kpi-value">${cc.layers_os0_os4} / ${cc.organs}</div></div>
      </div>
      <div class="panel">
        <h2>Réconciliation Constitutionnelle V9 vs BUILD10 (${esc(rec.reconciliation_mode)})</h2>
        <table><thead><tr><th>Catégorie</th><th>Observé V9</th><th>Natif BUILD10</th><th>Statut</th></tr></thead><tbody>${recRows}</tbody></table>
      </div>
      <div class="panel">
        <h2>Applicabilité Constitutionnelle Transversale (15 entités · Niveaux A–H)</h2>
        <div style="display:flex;gap:8px;align-items:center;margin-bottom:8px;">
          <select id="v10-app-kind" style="width:240px;">
            <option value="MISSION">MISSION</option><option value="OPERATION">OPERATION</option>
            <option value="ENGINEERING_CONTRACT">ENGINEERING_CONTRACT</option><option value="CANDIDATE_PATCH">CANDIDATE_PATCH</option>
            <option value="ORGANIZATION">ORGANIZATION</option><option value="ACTOR">ACTOR</option>
            <option value="MANDATE">MANDATE</option><option value="DELEGATION">DELEGATION</option>
            <option value="RESPONSIBILITY">RESPONSIBILITY</option><option value="TASK">TASK</option>
            <option value="TOOL">TOOL</option><option value="AGENT">AGENT</option>
            <option value="RESOURCE">RESOURCE</option><option value="OPTIMIZATION">OPTIMIZATION</option>
            <option value="PROOF">PROOF</option>
          </select>
          <button id="btn-v10-app-check" class="btn-emerald">Consulter applicabilité</button>
        </div>
        <pre class="mono-box" id="v10-app-out">Sélectionnez un type d'entité pour consulter les dispositions et le niveau A–H observé.</pre>
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Recherche & Liste des ${ov.entries_count} dispositions</h2>
          <input id="const-q" placeholder="Filtrer par article, titre ou texte..." style="margin-bottom:8px;" />
          <div style="max-height:360px;overflow-y:auto;">
            <table><thead><tr><th>ID</th><th>Titre</th><th>Couche</th><th>Statut</th></tr></thead><tbody id="const-tbody"></tbody></table>
          </div>
        </div>
        <div class="panel">
          <h2>Détail verbatim & Rattachement natif</h2>
          <pre class="mono-box" id="const-detail" style="max-height:380px;overflow-y:auto;">Cliquez sur un article pour afficher son texte intégral et son empreinte SHA-256.</pre>
        </div>
      </div>
      <div class="panel">
        <h2>Cartographie Lois, Règles, Invariants & Couches OS0–OS4</h2>
        <pre class="mono-box">${esc(JSON.stringify(mp, null, 2))}</pre>
      </div>`;

    document.getElementById("btn-v10-app-check").onclick = async () => {
      const k = document.getElementById("v10-app-kind").value;
      const d = await apiGet("/api/v10/constitution/applicability?kind=" + encodeURIComponent(k));
      document.getElementById("v10-app-out").textContent = JSON.stringify(d, null, 2);
    };

    function drawEntries() {
      const q = (document.getElementById("const-q").value || "").toLowerCase();
      const filtered = entries.filter((e) => !q || (e.canonical_id + " " + e.title + " " + e.verbatim_text).toLowerCase().includes(q));
      document.getElementById("const-tbody").innerHTML = filtered
        .map((e) => `<tr class="const-row" data-cid="${esc(e.canonical_id)}" style="cursor:pointer;"><td><code>${esc(e.canonical_id)}</code></td><td>${esc(e.title)}</td><td>${esc(e.layer)}</td><td><span class="badge badge-muted">${esc(e.real_status)}</span></td></tr>`)
        .join("");
      document.querySelectorAll(".const-row").forEach((tr) => {
        tr.onclick = async () => {
          const d = await apiGet("/api/v8/constitution/entries/" + encodeURIComponent(tr.dataset.cid));
          document.getElementById("const-detail").textContent = JSON.stringify(d.entry, null, 2);
        };
      });
    }
    document.getElementById("const-q").oninput = drawEntries;
    drawEntries();
  }

  const views = {
    dashboard: renderDashboard,
    missions: renderMissions,
    agents: renderAgents,
    workflows: renderWorkflows,
    constitutional: renderConstitutional,
    constitution_v8: renderConstitutionV8,
    translator: renderTranslator,
    capabilities: renderCapabilities,
    contracts: renderContracts,
    conservation: renderConservation,
    executions: renderExecutions,
    checkpoints: renderCheckpoints,
    audit: renderAudit,
    exceptions: renderExceptions,
    brody: renderBrody,
    pc_resources: renderPcResources,
    diagnostics: renderDiagnostics,
    heritage: renderHeritage,
    gateway: renderGateway,
    campaigns: renderCampaigns,
    config: renderConfig,
  };

  async function navigate(view) {
    currentView = view;
    document.querySelectorAll(".nav-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.view === view);
    });
    const favBtn = document.getElementById("btn-fav-toggle");
    if (favBtn) favBtn.textContent = favorites.has(view) ? "★ Favori (actif)" : "★ Favori";
    recordNavHistory(view);
    contentEl.innerHTML = '<div class="panel">Chargement...</div>';
    try {
      await views[view]();
    } catch (err) {
      contentEl.innerHTML = '<div class="panel"><h2>Erreur</h2><pre class="mono-box">' + esc(err.message) + "</pre></div>";
    }
  }

  document.querySelectorAll(".nav-item").forEach((el) => {
    el.onclick = () => navigate(el.dataset.view);
  });

  document.getElementById("btn-refresh").onclick = () => {
    refreshTopBadges();
    navigate(currentView);
  };

  document.getElementById("btn-test-hold").onclick = async () => {
    const res = await apiPost("/api/governed/execute-attempt", { operation: "WORLD_ACTION" });
    alert("Verdict natif KX108 :\n" + JSON.stringify(res.data.native_verdict, null, 2));
  };

  document.getElementById("global-search").oninput = function (e) {
    const q = (e.target.value || "").toLowerCase();
    document.querySelectorAll("#main-content tbody tr").forEach((tr) => {
      tr.style.display = !q || tr.textContent.toLowerCase().includes(q) ? "" : "none";
    });
  };

  let refreshTimer = null;
  document.getElementById("auto-refresh-toggle").onchange = function (e) {
    if (refreshTimer) { clearInterval(refreshTimer); refreshTimer = null; }
    if (e.target.checked) {
      refreshTimer = setInterval(() => { refreshTopBadges(); navigate(currentView); }, 5000);
    }
  };

  const navHistory = [];
  const favorites = new Set();

  function recordNavHistory(view) {
    if (navHistory[navHistory.length - 1] !== view) navHistory.push(view);
    if (navHistory.length > 15) navHistory.shift();
    const sel = document.getElementById("nav-history-select");
    if (sel) {
      sel.innerHTML = '<option value="">Historique...</option>' + navHistory.slice().reverse().map((v) => `<option value="${esc(v)}">${esc(v)}</option>`).join("");
    }
    apiPost("/api/v10/preferences", { last_view: view, last_project_id: currentProjectId }).catch(() => {});
  }

  document.getElementById("btn-theme-toggle").onclick = () => {
    const isLight = document.body.classList.toggle("theme-light");
    apiPost("/api/v10/preferences", { theme: isLight ? "light" : "dark" }).catch(() => {});
  };

  document.getElementById("btn-fav-toggle").onclick = () => {
    if (favorites.has(currentView)) favorites.delete(currentView); else favorites.add(currentView);
    apiPost("/api/v10/preferences", { favorites_json: Array.from(favorites) }).catch(() => {});
    document.getElementById("btn-fav-toggle").textContent = favorites.has(currentView) ? "★ Favori (actif)" : "★ Favori";
  };

  document.getElementById("nav-history-select").onchange = (e) => {
    if (e.target.value) navigate(e.target.value);
  };

  document.getElementById("env-selector").onchange = async (e) => {
    currentEnvironment = e.target.value;
    await apiPost("/api/v11/environment", { environment_mode: currentEnvironment }).catch(() => {});
    navigate("dashboard");
  };

  refreshTopBadges();
  Promise.all([apiGet("/api/v10/preferences"), apiGet("/api/v11/environment")]).then(([prefRes, envRes]) => {
    const p = (prefRes && prefRes.preferences) || {};
    if (p.theme === "light") document.body.classList.add("theme-light");
    if (p.last_project_id) currentProjectId = p.last_project_id;
    if (envRes && envRes.environment_mode) {
      currentEnvironment = envRes.environment_mode;
      document.getElementById("env-selector").value = currentEnvironment;
    }
    navigate(p.last_view && views[p.last_view] ? p.last_view : "dashboard");
  }).catch(() => navigate("dashboard"));
})();
