(function () {
  "use strict";

  let currentView = "dashboard";
  const contentEl = document.getElementById("main-content");

  function esc(val) {
    return String(val ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function provBadge(cls) {
    if (cls === "REAL_NATIVE") return '<span class="badge badge-emerald">REAL_NATIVE</span>';
    if (cls === "INDICATIVE_UNCONSOLIDATED") return '<span class="badge badge-amber">INDICATIF / NON CONSOLIDÉ</span>';
    if (cls === "NOT_CONNECTED") return '<span class="badge badge-red">NON RACCORDÉ</span>';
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
      const [h, cfg] = await Promise.all([apiGet("/api/health"), apiGet("/api/config")]);
      const rtBadge = document.getElementById("badge-runtime");
      rtBadge.textContent = h.runtime_connected ? "RUNTIME NATIF : CONNECTÉ (LECTURE)" : "RUNTIME NATIF : NON RACCORDÉ";
      rtBadge.className = "badge " + (h.runtime_connected ? "badge-emerald" : "badge-red");
      document.getElementById("badge-machine").textContent = "NODE : " + (cfg.machine_role || "LOCAL");
    } catch (e) {
      document.getElementById("badge-runtime").textContent = "ERREUR CONNEXION API";
    }
  }

  // A — Dashboard global
  async function renderDashboard() {
    const d = await apiGet("/api/dashboard");
    const m = d.metrics;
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

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>A — Dashboard global de gouvernance</h1>
          <div class="section-sub">Supervision temps réel raccordée en lecture aux organes natifs G1/G2</div>
        </div>
      </div>
      <div class="grid-kpi">
        <div class="kpi-card"><div class="kpi-label">Missions actives</div><div class="kpi-value">${m.missions_active}</div><div class="kpi-note">Dont Brody PC2</div></div>
        <div class="kpi-card"><div class="kpi-label">Missions terminées</div><div class="kpi-value">${m.missions_completed}</div></div>
        <div class="kpi-card"><div class="kpi-label">Missions suspendues</div><div class="kpi-value">${m.missions_suspended}</div></div>
        <div class="kpi-card"><div class="kpi-label">Agents disponibles</div><div class="kpi-value">${m.agents_available} / ${m.agents_total}</div></div>
        <div class="kpi-card"><div class="kpi-label">Capacités natives</div><div class="kpi-value">${m.capabilities_available} / ${m.capabilities_total}</div></div>
        <div class="kpi-card"><div class="kpi-label">Opérations proposées</div><div class="kpi-value">${m.operations_proposed}</div></div>
        <div class="kpi-card"><div class="kpi-label">Opérations autorisées</div><div class="kpi-value">${m.operations_authorized}</div><div class="kpi-note">KX108_ONLY</div></div>
        <div class="kpi-card"><div class="kpi-label">Opérations exécutées</div><div class="kpi-value">${m.operations_executed}</div></div>
        <div class="kpi-card"><div class="kpi-label">HOLD actifs</div><div class="kpi-value" style="color:#f59e0b;">${m.hold_count}</div></div>
        <div class="kpi-card"><div class="kpi-label">Régressions</div><div class="kpi-value">${m.regressions}</div></div>
        <div class="kpi-card"><div class="kpi-label">Preuves enregistrées</div><div class="kpi-value">${m.proofs_count}</div></div>
        <div class="kpi-card"><div class="kpi-label">Ressources</div><div class="kpi-value" style="font-size:14px;">${esc(m.resource_consumption)}</div></div>
      </div>
      <div class="panel">
        <h2>État réel des organes natifs (Section 3)</h2>
        <table>
          <thead><tr><th>Organe</th><th>Famille</th><th>Chemin / Contrat</th><th>Provenance</th><th>Disponibilité</th></tr></thead>
          <tbody>${organsRows}</tbody>
        </table>
      </div>`;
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
          <h2>Importer un état de mission (JSON)</h2>
          <textarea id="import-mission-json" rows="6">{"mission_id":"MISSION-IMPORT-LAB-01","title":"Mission Importée Portable","status":"ACTIVE","objective":"Validation portabilité PC1/PC2"}</textarea>
          <button id="btn-import-mission" style="margin-top:10px;" class="btn-emerald">Importer l'état de mission</button>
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
  }

  // C — Gouvernance des agents
  async function renderAgents() {
    const data = await apiGet("/api/agents");
    const rows = data.agents
      .map(
        (a) => `<tr>
          <td><strong>${esc(a.adapter)}</strong><br><small style="color:#8fa3bf;">${esc(a.identity)}</small></td>
          <td>${esc(a.function)}</td>
          <td><code>${esc(a.mandate)}</code></td>
          <td>${esc((a.habilitations || []).join(", ") || "AUCUNE")}</td>
          <td>${esc((a.capabilities || []).join(", ") || "AUCUNE")}</td>
          <td><code>${esc(a.assigned_mission)}</code></td>
          <td><span class="badge ${a.state.includes("AVAILABLE") || a.state === "ACTIVE" ? "badge-emerald" : a.state === "HOLD" ? "badge-amber" : "badge-red"}">${esc(a.state)}</span></td>
          <td>P:${a.proposals} / E:${a.executions} / X:${a.exceptions}</td>
          <td>${esc(a.last_checkpoint)}</td>
        </tr>`
      )
      .join("");

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>C — Gouvernance des agents</h1>
          <div class="section-sub">Adaptateurs agnostiques (AGY, Codex, Claude, Hermes, Ollama, Qwen, PowerShell, Python, MCP, Obsidia, Exécuteurs)</div>
        </div>
        <span class="badge badge-emerald">CONNEXION PAYANTE REQUISE : NON</span>
      </div>
      <div class="panel" style="overflow-x:auto;">
        <table>
          <thead><tr><th>Agent / Adaptateur</th><th>Fonction</th><th>Mandat</th><th>Habilitations</th><th>Capacités</th><th>Mission</th><th>État</th><th>Prop/Exec/Exc</th><th>Dernier Checkpoint</th></tr></thead>
          <tbody>${rows}</tbody>
        </table>
      </div>`;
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
          <h1>D — Workflows et orchestration</h1>
          <div class="section-sub">Distinction explicite entre workflow prévu (graphe) et workflow réellement exécuté (trace)</div>
        </div>
      </div>${blocks}`;
  }

  // E — Gouvernance constitutionnelle
  async function renderConstitutional() {
    const c = await apiGet("/api/constitutional");
    const j = c.jurisdiction || {};
    const cm = c.company_model || {};
    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>E — Gouvernance constitutionnelle</h1>
          <div class="section-sub">Mécanismes natifs lus sans simulation de nouvelles autorités</div>
        </div>
        ${provBadge(c.provenance_class)}
      </div>
      <div class="grid-2">
        <div class="panel">
          <h2>Juridictions & Constitution (${esc(j.constitution_ref || "N/A")})</h2>
          <p><strong>Contrat :</strong> <code>${esc(j.contract_id)}</code></p>
          <p><strong>Droits jamais accordés :</strong> ${esc((j.never_granted_rights || []).join(", "))}</p>
          <p><strong>Finalités prohibées (Art. 9) :</strong> ${esc((j.article9_prohibited_finalities || []).join(", "))}</p>
          <p><strong>Classes d'information :</strong> ${esc((j.info_classes || []).join(", "))}</p>
          <p><strong>Transitions gouvernées :</strong> ${esc((j.transition_kinds || []).join(", "))}</p>
        </div>
        <div class="panel">
          <h2>Casquettes individuelles & organisationnelles</h2>
          <p><strong>Individuelles :</strong> ${(c.hats_model.individual_hats || []).map((h) => esc(h.label)).join(" | ")}</p>
          <p><strong>Organisationnelles :</strong> ${(c.hats_model.organizational_hats || []).map((h) => esc(h.label)).join(" | ")}</p>
          <p><strong>HOLD Actif :</strong> ${esc(c.hold_states.hold_actif.scope)}</p>
          <p><strong>HOLD Passif :</strong> ${esc(c.hold_states.hold_passif.scope)}</p>
          <p><strong>Company Model C1 :</strong> <code>${esc(cm.schema)}</code> (${esc((cm.kinds || []).join(", "))})</p>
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

    contentEl.innerHTML = `
      <div class="section-header">
        <div>
          <h1>${esc(b.mission_title)}</h1>
          <div class="section-sub">Démonstrateur industriel — aucune fusion lancée depuis PC1, campagne PC2 préservée</div>
        </div>
        <span class="badge badge-emerald">PC2 INTERROMPU : NON | FUSION PC1 : NON</span>
      </div>
      <div class="notice-box">${esc(b.provisional_metrics_notice)}</div>
      <div class="grid-kpi">${metricCards}</div>
      <div class="grid-2">
        <div class="panel">
          <h2>Import de manifeste / checkpoint PC2 (JSON, JSONL, CSV, SQLite, Log)</h2>
          <input id="brody-file-path" placeholder="Chemin du fichier autorisé (ex: ./data/manifests/brody_sample.json)" />
          <button id="btn-brody-import" style="margin-top:10px;" class="btn-emerald">Importer en lecture seule</button>
          <pre class="mono-box" id="brody-import-out">Prêt pour import progressif.</pre>
          <h3 style="margin-top:12px;">Manifestes importés</h3>
          <table><thead><tr><th>ID</th><th>Format</th><th>Éléments</th><th>Source</th><th>Empreinte</th></tr></thead><tbody>${impRows || '<tr><td colspan="5">Aucun import enregistré</td></tr>'}</tbody></table>
        </div>
        <div class="panel">
          <h2>12 Règles de réunification Brody</h2>
          <table><thead><tr><th>Code</th><th>Règle</th><th>Garde</th></tr></thead><tbody>${rulesRows}</tbody></table>
        </div>
      </div>`;

    document.getElementById("btn-brody-import").onclick = async () => {
      const fp = document.getElementById("brody-file-path").value;
      const res = await apiPost("/api/brody/import", { file_path: fp });
      document.getElementById("brody-import-out").textContent = JSON.stringify(res.data, null, 2);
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

  const views = {
    dashboard: renderDashboard,
    missions: renderMissions,
    agents: renderAgents,
    workflows: renderWorkflows,
    constitutional: renderConstitutional,
    translator: renderTranslator,
    capabilities: renderCapabilities,
    audit: renderAudit,
    exceptions: renderExceptions,
    brody: renderBrody,
    config: renderConfig,
  };

  async function navigate(view) {
    currentView = view;
    document.querySelectorAll(".nav-item").forEach((el) => {
      el.classList.toggle("active", el.dataset.view === view);
    });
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

  refreshTopBadges();
  navigate("dashboard");
})();
