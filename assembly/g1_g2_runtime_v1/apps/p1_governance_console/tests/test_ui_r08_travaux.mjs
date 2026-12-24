// États du travail : données fabriquées, aucune session réelle. Lancer : node tests/test_ui_r08_travaux.mjs
import test from "node:test"; import assert from "node:assert/strict";
import { ancienne, bilan, derniere, maitrise, motDe, natureDe, preuveDe, references, reprise, situation } from "../frontend_product/src/lib/travaux.ts";
const a = (x) => ({ key: "k", tool: "claude", label: "Claude Code", agent: true, id: "n1", alive: false, etat: "INCONNU", etat_base: "OUTIL", level: "IDENTIFIE", target: "/session/claude/n1", cwd: "C:\\x", ...x });
const tous = new Set(["claude", "codex"]);

test("un programme détecté n’est jamais présenté comme actif", () => { const d = a({ outside: true, alive: true, etat: "TRAVAILLE", target: "", etat_base: "PROCESSUS" }); assert.equal(situation(d), "DETECTE"); assert.equal(maitrise(d), "NON_PILOTABLE"); assert.equal(reprise(d, tous).classe, "INDISPONIBLE"); });
test("un mot inconnu ou absent donne « inconnu »", () => { assert.equal(situation(a({ etat: "NOUVEAU_MOT" })), "INCONNU"); assert.equal(situation(a({ etat: undefined })), "INCONNU"); assert.equal(preuveDe({}), "Source non précisée"); });
test("les huit distinctions demandées", () => {
  assert.deepEqual(["ATTEND", "TRAVAILLE", "OUVERT", "REPRENDRE", "TERMINE", "INCONNU"].map((etat) => situation(a({ etat }))), ["ATTENTE", "ACTIF", "OUVERT", "FERME", "TERMINE", "INCONNU"]);
  assert.equal(maitrise(a({ etat: "OUVERT", alive: true, level: "PILOTABLE" })), "PILOTABLE"); assert.equal(maitrise(a({ etat: "OUVERT", alive: true })), "NON_PILOTABLE"); assert.equal(maitrise(a({ etat: "TERMINE" })), "", "sans objet pour un programme arrêté");
});
test("une attente vieille de trois jours n’est plus une attente d’aujourd’hui", () => { const v = a({ etat: "EXAMINER", live_kind: "background", live_id: "x", resume: true }); assert.ok(ancienne(v)); assert.equal(situation(v), "INCONNU"); assert.equal(motDe(v), "Attente ancienne"); assert.equal(reprise(v, tous).classe, "HISTORIQUE"); });
test("une erreur se dit, et se relit", () => { const f = a({ etat: "EXAMINER", terminal: "t1", failed: true }); assert.equal(situation(f), "TERMINE"); assert.equal(motDe(f), "Terminé en erreur"); assert.equal(reprise(f, tous).classe, "HISTORIQUE"); });
test("reprise : cinq classes distinctes", () => {
  assert.deepEqual(reprise(a({ alive: true, terminal: "t1", etat: "OUVERT" }), tous), { classe: "VIVANTE", ici: true, pourquoi: "Terminal tenu par Obsidia" });
  assert.equal(reprise(a({ alive: true, etat: "TRAVAILLE", resume: true }), tous).ici, false, "ouverte ailleurs : vivante, mais pas d’ici"); assert.equal(reprise(a({ alive: true, etat: "OUVERT", live_kind: "background", live_id: "z" }), tous).ici, true);
  assert.equal(reprise(a({ etat: "REPRENDRE", resume: true }), tous).classe, "RECONNECTABLE"); assert.equal(reprise(a({ etat: "REPRENDRE", resume: false }), tous).classe, "HISTORIQUE");
  assert.equal(reprise(a({ etat: "REPRENDRE", resume: true }), new Set(["codex"])).classe, "HISTORIQUE", "outil absent"); assert.equal(reprise(a({ etat: "REPRENDRE", resume: true }), undefined).classe, "RECONNECTABLE", "liste d’outils pas encore lue : on ne conclut pas à une absence");
  assert.equal(reprise(a({ etat: "INCONNU", resume: true }), tous).classe, "HISTORIQUE", "peut-être ouverte ailleurs : pas de reprise proposée d’office");
});
test("sessions d’un espace : vivante, à reprendre, à relire, introuvable, non lue", () => {
  const agents = [a({ key: "c", id: "conv", etat: "REPRENDRE", resume: true, obsidia: ["t2", "t2b"] })]; const ici = [{ id: "t1", alive: true }, { id: "t2", alive: false }, { id: "t2b", alive: false }, { id: "t3", alive: false }];
  const l = references(["t1", "t2", "t2b", "t3", "t4"], ici, agents, tous); assert.deepEqual(l.map((r) => r.classe), ["VIVANTE", "RECONNECTABLE", "HISTORIQUE", "REFERENCE"], "deux terminaux de la même conversation ne font qu’une ligne");
  assert.equal(bilan(l), "1 session vivante, 1 à reprendre, 1 à relire, 1 introuvable"); assert.equal(bilan([]), "");
  assert.deepEqual(references(["t9"], undefined, [], tous).map((r) => r.classe), ["INDISPONIBLE"], "gestionnaire muet : on ne dit pas « introuvable »"); assert.equal(bilan(references(["t1", "x"], [{ id: "t1", alive: true }, { id: "x", alive: true }], [])), "2 sessions vivantes");
});
test("où j’en étais : dernière page qui n’est pas l’accueil", () => {
  const e = { tabs: [{ id: "1", path: "/accueil" }, { id: "2", path: "/fichiers?chemin=C", title: "C" }], active: "1", hist: [{ t: "2", p: "/fichiers?chemin=C" }, { t: "9", p: "/git" }, { t: "1", p: "/accueil" }], pos: 2 };
  assert.deepEqual(derniere(e), { tab: "2", path: "/fichiers?chemin=C", title: "C" }, "un onglet fermé entre-temps est sauté"); assert.equal(derniere({ tabs: [{ id: "1", path: "/accueil" }], active: "1", hist: [], pos: 0 }), undefined);
});
test("chaque demande a une nature, aucune n’est une autorisation", () => { assert.deepEqual(["PERMISSION_OUTIL", "REPONSE_ATTENDUE", "OPERATION_HOLD", "ECHEC_SESSION", "CONNEXIONS_FACULTATIVES"].map((kind) => natureDe({ kind, level: kind === "CONNEXIONS_FACULTATIVES" || kind === "REPONSE_ATTENDUE" ? "info" : "action" })), ["DEMANDE", "RECEPTION", "DECISION", "BLOCAGE", "INFORMATION"]); assert.equal(natureDe({ kind: "INCONNU_AU_BATAILLON", level: "info" }), "INFORMATION"); });
