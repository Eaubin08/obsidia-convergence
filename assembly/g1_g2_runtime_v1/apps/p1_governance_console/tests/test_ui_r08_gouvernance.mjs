import assert from "node:assert/strict";
import { test } from "node:test";
import { dossier, etape, etatsGouvernes, lignes, naturePreuve, natureTrace, phrase } from "../frontend_product/src/lib/gouvernance.ts";
const d = (etat, manques = []) => ({ manques, parcours: [{ id: "decision", etat }] });
test("HOLD n'est jamais montré comme un accord", () => { assert.deepEqual(etape("HOLD"), ["HOLD", "warn"]); assert.equal(dossier("HOLD")[1], "ATTENTE"); assert.match(phrase(d("HOLD")), /Rien n’a été exécuté/); });
test("un état inconnu n'est jamais favorable", () => { assert.deepEqual(etape("NOUVEAU"), ["NOUVEAU", "warn"]); assert.equal(dossier("NOUVEAU")[1], "NON_VERIFIE"); });
test("une panne ne laisse supposer aucune réponse", () => { assert.match(phrase(d("ERREUR")), /Aucune réponse n’est supposée/); assert.match(phrase(d("PERIMEE")), /ne vaut plus/); assert.match(phrase(d("A_FAIRE", ["le périmètre"])), /Il manque le périmètre/); });
test("une simulation ne passe pas pour une preuve native", () => { assert.equal(natureTrace("REAL_NATIVE"), "NATIVE"); for (const p of ["SYNTHETIC_DEMO", "SIMULATED", "LAB_DEMO"]) assert.equal(natureTrace(p), "SIMULATION"); assert.equal(natureTrace("IMPORTED_REPORT"), "RAPPORT"); assert.equal(natureTrace("AUTRE"), "JOURNAL"); assert.equal(naturePreuve(undefined)[0], "Origine non établie"); });
test("huit états indépendants, HOLD bloque sans rien inventer", () => {
  const o = { docs: [{ path: "a\\b.md", present: true }] }; const oui = { oui: true, preuve: "x" }; const c = { nature: "EFFET", etats: { EXISTANTE: oui, TESTEE: oui, RACCORDEE: oui, DISPONIBLE: oui, AUTORISEE: { oui: false, preuve: "KX108" } } };
  const h = etatsGouvernes(o, c, true); assert.equal(Object.keys(h).length, 8); assert.equal(h.BLOQUEE.oui, true); assert.equal(h.AUTORISEE.oui, false); assert.equal(h.CANDIDATE.oui, false);
  assert.equal(etatsGouvernes(o, c, null).BLOQUEE.oui, null); assert.equal(etatsGouvernes({ docs: [] }, { nature: "LECTURE", etats: { EXISTANTE: oui, RACCORDEE: { oui: false } } }, true).CANDIDATE.oui, true); });
test("lignes saisies", () => { assert.deepEqual(lignes(" a \n\nb\na"), ["a", "b"]); });
