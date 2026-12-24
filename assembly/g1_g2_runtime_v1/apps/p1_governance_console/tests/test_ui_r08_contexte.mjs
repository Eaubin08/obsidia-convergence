import assert from "node:assert/strict";
import { test } from "node:test";
import { cleDe, lignes, portee, prendre, transmis } from "../frontend_product/src/lib/contexte.ts";
import { creer } from "../frontend_product/src/shell/espaces.ts";
const e = { id: "b", nom: "Brody", projet: { id: "brody", nom: "Brody" } };
const memoire = () => { const m = new Map(); return { getItem: (k) => m.get(k) ?? null, setItem: (k, v) => void m.set(k, String(v)), removeItem: (k) => void m.delete(k), key: (i) => [...m.keys()][i] ?? null, get length() { return m.size; } }; };
test("un outil ne reçoit que ce qu'il utilise", () => {
  const c = prendre("git", e, { dossier: "C:\\b", fichiers: ["C:\\b\\secret.md"], session: "s1", lie: true }); assert.equal(c.dossier, "C:\\b"); assert.equal(c.fichiers, undefined); assert.equal(c.session, undefined);
  const s = prendre("sigma", e, { dossier: "C:\\b", lie: false }); assert.equal(s.dossier, undefined); assert.equal(s.projet, undefined); assert.equal(portee(s), "Vue générale");
});
test("ce qui n'est pas connu n'est pas écrit", () => { const l = lignes(prendre("git", e, { dossier: "C:\\b", lie: true })).map((x) => x[0]); assert.ok(l.includes("Dossier")); assert.ok(!l.includes("Dépôt")); assert.ok(!l.includes("Branche")); });
test("deux fichiers ou deux dépôts n'ont jamais le même panneau", () => { assert.notEqual(cleDe("/fichier?chemin=C%3A%5Ca"), cleDe("/fichier?chemin=C%3A%5Cb")); assert.notEqual(cleDe("/git?repo=C%3A%5Ca"), cleDe("/git?repo=C%3A%5Cb")); assert.equal(cleDe("/git?repo=C%3A%5Ca&vue=commits"), cleDe("/git?repo=c%3A%5CA%5C")); });
test("un texte transmis ne contient que ce qui a été gardé", () => { const t = transmis("Relis", { label: "x", paths: ["C:\\a.md"] }); assert.ok(t.includes("C:\\a.md")); assert.ok(!t.includes("Dossier")); });
test("une branche apprise tard va au bon panneau, et à lui seul", () => {
  const m = creer({ cle: "FOUNDER", accueil: "/accueil", multi: true, memoire: memoire() }); const B = m.ouvrir({ nom: "Brody" }), P = m.ouvrir({ nom: "P1" }); const pb = m.panneaux.ouvrir(B, { outil: "git", cle: "b", titre: "Git", path: "/git?dossier=b" }), pp = m.panneaux.ouvrir(P, { outil: "git", cle: "p", titre: "Git", path: "/git?dossier=p" });
  m.panneaux.contexte(B, pb, { depot: "C:\\b", branche: "x138" }); assert.equal(m.get(P).panneaux.find((x) => x.id === pp).ctx.branche, undefined); assert.equal(m.get(B).panneaux[0].ctx.branche, "x138"); assert.equal(m.ordre().actif, P);
  m.panneaux.fermer(B, pb); const avant = JSON.stringify(m.get(P)); m.panneaux.contexte(B, pb, { branche: "tard" }); m.panneaux.contexte(P, pb, { branche: "tard" }); assert.equal(m.get(B).panneaux.length, 0); assert.equal(JSON.stringify(m.get(P)), avant);
});
test("deux fichiers épinglés restent ensemble, et la disposition revient", () => {
  const m = creer({ cle: "FOUNDER", accueil: "/accueil", multi: true, memoire: memoire() }); const B = m.ouvrir({ nom: "Brody" }); const o = (n) => m.panneaux.ouvrir(B, { outil: "page", cle: cleDe(`/fichier?chemin=${n}`), titre: n, path: `/fichier?chemin=${n}` });
  const a = o("a"); m.panneaux.epingler(B, a); const b = o("b"); assert.deepEqual(m.get(B).panneaux.map((p) => p.id), [a, b]); m.panneaux.taille(B, "droite", 640); m.panneaux.reduire(B, "droite"); assert.equal(m.get(B).reduit.droite, true); m.panneaux.precedente(B); assert.equal(m.get(B).reduit.droite, false); m.panneaux.fermer(B, b); m.panneaux.precedente(B); assert.equal(m.get(B).panneaux.length, 2); assert.equal(m.get(B).taille.droite, 640);
});
