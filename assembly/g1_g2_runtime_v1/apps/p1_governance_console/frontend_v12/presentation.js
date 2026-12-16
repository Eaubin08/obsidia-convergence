/* Functional Presentation Layer V14:
 * Translates native backend results into plain business states without deciding,
 * granting authority, or displaying raw JSON in ordinary flows.
 */
(function () {
  "use strict";

  function esc(v) {
    return String(v ?? "").replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  }

  function renderBusinessResult(opts) {
    const toneClass = opts.stateTone === "emerald" ? "pill-emerald" : (opts.stateTone === "gold" ? "pill-gold" : "pill-amber");
    const proofId = "proof-btn-" + Math.random().toString(36).slice(2, 8);
    const html = `
      <div class="v12-card" style="border-color:rgba(16,185,129,0.35);margin-top:10px;">
        <div style="display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap;">
          <div>
            <div class="muted">${esc(opts.objectLabel || "Objet")} · ${esc(opts.actionLabel || "Action")}</div>
            <h3 style="margin:2px 0;">${esc(opts.stateLabel || "Opération préparée")}</h3>
          </div>
          <span class="pill ${toneClass}">${esc(opts.stateLabel || "HOLD")}</span>
        </div>
        <div class="v12-grid-3" style="margin-top:10px;">
          <div class="verdict-col">
            <h3>Ce qui a été fait</h3>
            <div>${esc(opts.whatDone || "Vérification de structure effectuée.")}</div>
          </div>
          <div class="verdict-col">
            <h3>Limites &amp; Conditions manquantes</h3>
            <div>${esc(opts.missingConditions || "Autorisation humaine (EAH) requise pour effet réel.")}</div>
          </div>
          <div class="verdict-col">
            <h3>Prochaine action possible</h3>
            <div>${esc(opts.nextActions || "Compléter les informations ou enregistrer le brouillon.")}</div>
          </div>
        </div>
        ${opts.limitations ? `<div class="hold-banner"><strong>Précision :</strong> ${esc(opts.limitations)}</div>` : ""}
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
          <button class="btn-ghost" id="${proofId}">${esc(opts.proofLabel || "Voir la preuve")}</button>
        </div>
      </div>`;
    return { html, proofId };
  }

  function renderBuild08Findings(data, onPrepareId, proofId) {
    const a = (data && data.build08_analysis) || {};
    const cand = (data && data.mission_candidate) || {};
    return `
      <div class="v12-card" style="margin-top:10px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div>
            <div class="muted">Intelligence organisationnelle (avis consultatif, sans gain inventé)</div>
            <h3 style="margin:2px 0;">Constats sur : ${esc(data.problem_text || "Processus analysé")}</h3>
          </div>
          <span class="pill pill-gold">Avis consultatif</span>
        </div>
        <div class="v12-grid-2" style="margin-top:10px;">
          <div class="verdict-col">
            <h3>Problème &amp; Causes documentées</h3>
            <p style="margin:4px 0;">Périmètre examiné : ${(a.scope || ["Processus"]).map(esc).join(", ")}.</p>
            <div class="muted">Statut natif : ${esc(a.classification || "Constats observés")}</div>
          </div>
          <div class="verdict-col">
            <h3>Possibilité &amp; Éléments protégés</h3>
            <p style="margin:4px 0;">Mission candidate proposée : <strong>${esc(cand.objective || "Optimisation ciblée")}</strong></p>
            <div class="muted">Aucune modification automatique appliquée aux outils existants.</div>
          </div>
        </div>
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
          <button class="btn-primary" id="${onPrepareId}">Préparer cette mission candidate</button>
          <button class="btn-ghost" id="${proofId}">Voir la preuve d'analyse</button>
        </div>
      </div>`;
  }

  function renderBuild09Proposal(data, desc, proofId, diffId) {
    const tech = (data && data.technical_detail) || {};
    return `
      <div class="v12-card" style="margin-top:10px;">
        <div style="display:flex;justify-content:space-between;align-items:center;flex-wrap:wrap;gap:8px;">
          <div>
            <div class="muted">Ingénierie candidate (Obsidure · laboratoire isolé)</div>
            <h3 style="margin:2px 0;">Proposition : ${esc(desc || data.need_type)}</h3>
          </div>
          <span class="pill pill-amber">Non appliquée · Autorisation requise</span>
        </div>
        <div class="v12-grid-3" style="margin-top:10px;">
          <div class="verdict-col">
            <h3>Sources concernées</h3>
            <div>${esc((tech.affected_files || ["Module candidat en mémoire"]).join(", "))}</div>
          </div>
          <div class="verdict-col">
            <h3>Éléments préservés</h3>
            <div>Fonctions existantes protégées (${esc((tech.protected_functions || ["existant"]).join(", "))})</div>
          </div>
          <div class="verdict-col">
            <h3>État &amp; Conditions</h3>
            <div>Proposition prête en laboratoire. Validation humaine (EAH) requise avant toute intégration.</div>
          </div>
        </div>
        <div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap;">
          <button class="btn-ghost" id="${diffId}">Examiner le différentiel technique</button>
          <button class="btn-ghost" id="${proofId}">Voir la preuve</button>
        </div>
      </div>`;
  }

  window.ObsidiaPresentation = {
    renderBusinessResult,
    renderBuild08Findings,
    renderBuild09Proposal,
  };
})();
