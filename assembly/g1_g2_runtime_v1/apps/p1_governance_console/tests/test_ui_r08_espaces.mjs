// Modèle des espaces de travail, essayé seul : `node --test tests/test_ui_r08_espaces.mjs`.
import test from "node:test";
import assert from "node:assert/strict";
import { creer, feuilles, ouLancer } from "../frontend_product/src/shell/espaces.ts";

const memoire = (init = {}) => { const d = new Map(Object.entries(init)); return { d, getItem: (k) => d.get(k) ?? null, setItem: (k, v) => void d.set(k, String(v)), removeItem: (k) => void d.delete(k), key: (i) => [...d.keys()][i] ?? null, get length() { return d.size; } }; };
const neuf = (m = memoire(), x = {}) => creer({ cle: "FOUNDER", accueil: "/accueil", multi: true, memoire: m, ...x });
const ici = (m, id) => { const e = m.get(id); return e.tabs.find((t) => t.id === e.active).path; };
const photo = (m, id) => structuredClone({ ...m.get(id), vu_le: 0 });
const quatre = (m) => [["Brody", "C:\\t\\brody"], ["P1", "C:\\t\\p1"], ["Universal World Graph", "C:\\t\\uwg"], ["World Physique Éducation", "C:\\t\\wp"]].map(([nom, dossier]) => m.ouvrir({ nom, dossier, path: `/carte/${dossier.slice(5)}` }));

test("scénario obligatoire : quatre chantiers, retour exact à Brody", () => {
  const m = neuf(); const [B, P, U, W] = quatre(m); [B, P, U, W].forEach((id, i) => { m.terminaux.ajouter(id, `s${i}`); });
  m.activer(B); m.naviguer(B, "", "/fichiers?chemin=C%3A%5Ct%5Cbrody"); m.editer(B, (e) => ({ ...e, choix: { label: "a", chemins: ["a"] } })); const avant = photo(m, B);
  const git = m.panneaux.ouvrir(B, { outil: "git", titre: "Git", path: "/git?repo=brody", ctx: { lie: true, dossier: "C:\\t\\brody" } }); assert.equal(ici(m, B), "/fichiers?chemin=C%3A%5Ct%5Cbrody"); const avecGit = photo(m, B);
  m.activer(P); m.panneaux.ouvrir(P, { outil: "preuves", titre: "Preuves", path: "/p1/historique" }); m.activer(U); m.naviguer(U, "", "/stack/graphe"); m.activer(B); assert.deepEqual(photo(m, B), avecGit);
  m.panneaux.ouvrir(B, { outil: "notification", titre: "P1", path: "/session/obsidia/s1", zone: "bas" }); assert.equal(m.ordre().actif, B); assert.equal(ici(m, B), avant.tabs.find((t) => t.id === avant.active).path);
  m.panneaux.precedente(B); assert.deepEqual(photo(m, B).panneaux, avecGit.panneaux); m.panneaux.fermer(B, git); const fin = photo(m, B); for (const k of ["tabs", "active", "hist", "pos", "dock", "sessions", "choix", "dossier"]) assert.deepEqual(fin[k], avant[k], k);
});
test("arrière et avant : un historique par espace", () => {
  const m = neuf(); const [B, P] = quatre(m); m.naviguer(B, "", "/a"); m.naviguer(P, "", "/x"); m.naviguer(B, "", "/b"); m.naviguer(P, "", "/y");
  assert.equal(m.aller(B, -1), true); assert.equal(ici(m, B), "/a"); assert.equal(ici(m, P), "/y"); m.aller(P, -1); assert.equal(ici(m, P), "/x"); assert.equal(ici(m, B), "/a"); m.aller(B, 1); assert.equal(ici(m, B), "/b"); assert.equal(m.aller(B, 1), false);
});
test("réponse tardive : elle rejoint son espace, sans changer l'espace affiché", () => {
  const m = neuf(); const [B, P] = quatre(m); m.activer(B); const source = m.get(B).active; m.activer(P); const p = photo(m, P);
  m.terminaux.ajouter(B, "tard"); m.naviguer(B, source, "/session/obsidia/tard"); assert.equal(m.ordre().actif, P); assert.deepEqual(photo(m, P), p); assert.ok(m.get(B).sessions.includes("tard"));
});
test("réponse tardive d'un onglet quitté : ouverte derrière, sans prendre la place", () => {
  const m = neuf(); const [B] = quatre(m); const source = m.get(B).active; m.naviguer(B, "", "/fichiers"); const la = m.get(B).active; assert.notEqual(la, source); m.naviguer(B, source, "/session/obsidia/z"); assert.equal(m.get(B).active, la); assert.ok(m.get(B).tabs.some((t) => t.path === "/session/obsidia/z"));
  const n = m.get(B).tabs.length; m.onglets.fermer(B, source); m.naviguer(B, source, "/perdu"); assert.equal(m.get(B).tabs.length, n - 1); assert.equal(m.get(B).active, la);
});
test("panneau : liens internes, contexte figé, épingle, disposition précédente", () => {
  const m = neuf(); const [B] = quatre(m); const c = ici(m, B); const g = m.panneaux.ouvrir(B, { outil: "git", titre: "Git", path: "/git?repo=b", ctx: { dossier: "C:\\t\\brody", lie: true } });
  m.naviguer(B, g, "/fichiers?chemin=x"); assert.equal(ici(m, B), c); assert.equal(m.get(B).panneaux[0].at, 1); m.editer(B, (e) => ({ ...e, dossier: "C:\\autre" })); assert.equal(m.get(B).panneaux[0].ctx.dossier, "C:\\t\\brody"); m.aller(B, -1, g); assert.equal(m.get(B).panneaux[0].at, 0); assert.equal(ici(m, B), c);
  m.panneaux.ouvrir(B, { outil: "doc", titre: "Doc", path: "/documentation" }); assert.deepEqual(m.get(B).panneaux.map((p) => p.outil), ["doc"]); m.panneaux.precedente(B); assert.deepEqual(m.get(B).panneaux.map((p) => p.outil), ["git"]);
  m.panneaux.epingler(B, g); m.panneaux.ouvrir(B, { outil: "doc", titre: "Doc", path: "/documentation" }); assert.equal(m.get(B).panneaux.length, 2); m.panneaux.agrandir(B, g); assert.equal(m.get(B).grand, g); m.panneaux.agrandir(B, g); assert.equal(m.get(B).grand, "");
  for (let i = 0; i < 40; i++) m.naviguer(B, g, `/r${i}`); const p = m.get(B).panneaux.find((x) => x.id === g); assert.equal(p.h.length, 30); assert.equal(p.h[p.at], "/r39");
});
test("un panneau devient un onglet avec ses brouillons, et l'inverse", () => {
  const s = memoire(); const m = neuf(s); const [B] = quatre(m); const g = m.panneaux.ouvrir(B, { outil: "brody", titre: "Brody", path: "/stack/brody" }); s.setItem(`obsidia.view.${g}.talk`, '"bonjour"'); m.panneaux.enOnglet(B, g); const t = m.get(B).active; assert.equal(ici(m, B), "/stack/brody"); assert.equal(s.getItem(`obsidia.view.${t}.talk`), '"bonjour"'); assert.equal(m.get(B).panneaux.length, 0);
  m.panneaux.depuisOnglet(B, t); assert.equal(m.get(B).panneaux[0].h[0], "/stack/brody"); assert.equal(s.getItem(`obsidia.view.${m.get(B).panneaux[0].id}.talk`), '"bonjour"'); assert.notEqual(ici(m, B), "/stack/brody");
});
test("redémarrage : tout revient, l'état orphelin est nettoyé, un enregistrement abîmé n'empêche rien", () => {
  const s = memoire(); const m = neuf(s); const [B, P] = quatre(m); m.terminaux.ajouter(B, "s1"); m.terminaux.ajouter(B, "s2", "h", "s1"); const g = m.panneaux.ouvrir(B, { outil: "git", titre: "Git", path: "/git" }); s.setItem(`obsidia.view.${g}.q`, '"x"'); s.setItem("obsidia.view.zzz.q", '"x"'); m.fermer(P); m.activer(B); m.enregistrer();
  const n = neuf(s); assert.equal(n.ordre().actif, B); assert.deepEqual(n.get(B).tabs, m.get(B).tabs); assert.deepEqual(n.get(B).dock.tabs, m.get(B).dock.tabs); assert.deepEqual(n.get(B).panneaux, JSON.parse(JSON.stringify(m.get(B).panneaux))); assert.deepEqual(n.ordre().fermes, [P]); assert.equal(s.getItem(`obsidia.view.${g}.q`), '"x"'); assert.equal(s.getItem("obsidia.view.zzz.q"), null);
  s.setItem(`obsidia.espace.${B}`, "{abîmé"); const x = neuf(s); assert.ok(x.ordre().ouverts.length >= 1); s.setItem("obsidia.espaces.FOUNDER", "???"); const y = neuf(s); assert.ok(y.ordre().ouverts.includes(P));
});
test("reprise de R06 : onglets et terminaux deviennent « Général », l'original reste", () => {
  const vieux = JSON.stringify({ tabs: [{ id: "a", path: "/projet/k" }, { id: "b", path: "/git" }], active: "b" }); const s = memoire({ "obsidia.tabs.FOUNDER": vieux, "obsidia.dock": JSON.stringify({ tabs: [{ id: "t1", root: { s: "s1" } }], active: "t1", open: true, height: 240 }) });
  const m = neuf(s, { adresse: (p) => p.replace("/projet/", "/chantier/") }); const e = m.get("general"); assert.equal(e.nom, "Général"); assert.deepEqual(e.tabs.map((t) => t.path), ["/chantier/k", "/git"]); assert.equal(e.active, "b"); assert.deepEqual(e.sessions, ["s1"]); assert.equal(e.dock.height, 240); m.enregistrer(); assert.equal(s.getItem("obsidia.tabs.FOUNDER"), vieux);
});
test("fermer un espace n'oublie rien ; oublier est un autre geste", () => {
  const s = memoire(); const m = neuf(s); const [B] = quatre(m); m.terminaux.ajouter(B, "s1"); const e = photo(m, B); m.fermer(B); assert.ok(!m.ordre().ouverts.includes(B)); assert.equal(m.proprietaire("s1").id, B); m.activer(B); assert.deepEqual(photo(m, B), e); m.oublier(B); assert.ok(m.existe(B)); m.fermer(B); m.oublier(B); assert.ok(!m.existe(B)); m.naviguer(B, "", "/x"); assert.ok(!m.existe(B));
  for (const id of m.ordre().ouverts.slice(1)) m.fermer(id); m.fermer(m.ordre().ouverts[0]); assert.equal(m.ordre().ouverts.length, 1);
});
test("un événement est rattaché à l'espace qui a lancé la session, sinon au dossier le plus précis", () => {
  const m = neuf(); const [B, P] = quatre(m); m.terminaux.ajouter(P, "s9"); m.terminaux.ajouter(B, "s9"); assert.equal(m.proprietaire("s9").id, P); assert.deepEqual(feuilles(m.get(B).dock.tabs[0].root), ["s9"]); assert.equal(m.concerne({ session_id: "s9", cwd: "C:\\t\\brody" }).id, P); assert.equal(m.concerne({ cwd: "c:/t/brody/src" }).id, B); assert.equal(m.concerne({ cwd: "C:\\t\\brody2" }), undefined);
});
test("un objet garde son onglet, une rubrique remplace la rubrique", () => {
  const m = neuf(); const id = "general"; m.naviguer(id, "", "/projets"); assert.equal(m.get(id).tabs.length, 1); m.naviguer(id, "", "/carte/brody"); m.naviguer(id, "", "/carte/p1"); assert.equal(m.get(id).tabs.length, 3); m.naviguer(id, "", "/carte/brody"); assert.equal(m.get(id).tabs.length, 3); m.naviguer(id, "", "/projets"); assert.equal(m.get(id).tabs.length, 3);
  const t = m.get(id).active; m.onglets.fermer(id, t); assert.equal(m.get(id).tabs.length, 2); m.onglets.rouvrir(id); assert.equal(m.get(id).active, t);
});
test("Client : un seul espace, sans reprise des terminaux", () => { const m = creer({ cle: "CLIENT", accueil: "/", multi: false, memoire: memoire({ "obsidia.dock": '{"tabs":[{"id":"t","root":{"s":"s1"}}]}' }) }); assert.equal(m.get("x").id, "client"); assert.deepEqual(m.get("client").dock.tabs, []); m.fermer("client"); assert.deepEqual(m.ordre().ouverts, ["client"]); });
test("un terminal s'ouvre dans le dossier de son espace, dès la création", () => {
  const m = neuf(); const v = "C:\\t\\vue"; const u = `/fichiers?chemin=${encodeURIComponent("C:\\t\\brody")}`; const A = m.ouvrir({ nom: "A", dossier: "C:\\t\\brody", path: u }); const B = m.ouvrir({ nom: "B", dossier: "C:\\t\\p1", path: "/projets" });
  assert.equal(ouLancer(m.get(A)), "C:\\t\\brody"); assert.equal(ouLancer(m.get(B)), "C:\\t\\p1"); m.naviguer(B, "", `/fichiers?chemin=${encodeURIComponent(v)}`); assert.equal(ouLancer(m.get(B)), v); m.naviguer(B, "", "/projets"); assert.equal(ouLancer(m.get(B)), "C:\\t\\p1"); assert.equal(ouLancer(m.get(A)), "C:\\t\\brody");
});
