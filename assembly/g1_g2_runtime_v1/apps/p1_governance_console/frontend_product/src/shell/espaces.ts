/** Espaces de travail : le modèle, sans React ni réseau, pour être essayé seul.
 *  A. état global : `Ordre` (espaces ouverts, fermés, actif). B. état d'un espace : `Espace`. C. sélection courante : `Espace.choix`.
 *  D. contexte d'un panneau : `Panneau.ctx`, figé à l'ouverture. E. les sessions vivent dans le moteur local : un espace n'en garde que les identifiants.
 *  Toute opération nomme l'espace qu'elle modifie. Aucune ne lit « l'espace courant » : une réponse tardive ne peut donc pas changer de chantier. */

import type { Contexte } from "../lib/contexte";
export type { Contexte };
export type Onglet = { id: string; path: string; title?: string };
export type Volet = { s: string } | { d: "h" | "v"; a: Volet; b: Volet; r: number };
export type Terminaux = { tabs: Array<{ id: string; root: Volet }>; active: string; open: boolean; height: number; focused: string; max: string };
export type Zone = "droite" | "bas";
export type Panneau = { id: string; outil: string; titre: string; h: string[]; at: number; ctx: Contexte; zone: Zone; epingle: boolean };
export type Disposition = { panneaux: Panneau[]; vu: Record<Zone, string>; reduit: Record<Zone, boolean>; grand: string; terminaux: boolean };
export type Projet = { id: string; nom: string; to: string };
export type Choix = { label: string; chemins: string[] };
export type Espace = Omit<Disposition, "terminaux"> & {
  id: string; nom: string; projet?: Projet; dossier: string; tabs: Onglet[]; active: string; hist: Array<{ t: string; p: string }>; pos: number; closed: Onglet[];
  dock: Terminaux; sessions: string[]; taille: Record<Zone, number>; avant: Disposition[]; choix?: Choix; dernier: string; gardes: string[];
  mode: "complet" | "travail" | "immersif"; expW: number; insW: number; exp: boolean; ins: boolean; ne: number; vu_le: number;
};
export type Ordre = { ouverts: string[]; fermes: string[]; actif: string };
export type Visite = { path: string; title: string; at: number };
export type Memoire = { getItem(k: string): string | null; setItem(k: string, v: string): void; removeItem(k: string): void; key(i: number): string | null; readonly length: number };
export type Options = { cle: string; accueil: string; multi: boolean; adresse?: (p: string) => string; titre?: (p: string) => string; memoire: Memoire };

/** Un objet ouvert (session, projet, fichier, fiche) garde son propre onglet ; une rubrique remplace la rubrique affichée. */
const OBJET = /^\/(session\/|projet\/|carte\/|chantier\/|fichier\?|ressource\/|chat\?|patrimoine\/ouvrir\/)/;
const nu = (p: string) => p.split("?")[0];
export const neuf = () => Math.random().toString(36).slice(2, 10).padEnd(8, "0");
const court = (s: string) => { let h = 5381; for (let i = 0; i < s.length; i++) h = ((h * 33) ^ s.charCodeAt(i)) >>> 0; return h.toString(36); };
export const feuilles = (p: Volet): string[] => ("s" in p ? [p.s] : [...feuilles(p.a), ...feuilles(p.b)]);
const sans = (p: Volet, sid: string): Volet | null => { if ("s" in p) return p.s === sid ? null : p; const a = sans(p.a, sid), b = sans(p.b, sid); return a && b ? { ...p, a, b } : a || b; };
const coupe = (p: Volet, pres: string, sid: string, d: "h" | "v"): Volet => ("s" in p ? (p.s === pres ? { d, a: p, b: { s: sid }, r: 50 } : p) : { ...p, a: coupe(p.a, pres, sid, d), b: coupe(p.b, pres, sid, d) });
const part = (p: Volet, cle: string, r: number): Volet => ("s" in p ? p : `${feuilles(p.a)[0]}|${feuilles(p.b)[0]}` === cle ? { ...p, r } : { ...p, a: part(p.a, cle, r), b: part(p.b, cle, r) });
const retire = (l: Terminaux, sid: string): Terminaux => { const tabs = l.tabs.map((t) => ({ ...t, root: sans(t.root, sid) })).filter((t): t is { id: string; root: Volet } => !!t.root); return { ...l, tabs, active: tabs.some((t) => t.id === l.active) ? l.active : tabs[tabs.length - 1]?.id || "" }; };
const meme = (a: string, b: string) => a.replace(/[\\/]+$/, "").toLowerCase() === b.replace(/[\\/]+$/, "").toLowerCase();
export const dans = (chemin: string, dossier: string) => { const n = (x: string) => x.replace(/\//g, "\\").replace(/\\+$/, "").toLowerCase(); const a = n(chemin), b = n(dossier); return !!b && (a === b || a.startsWith(`${b}\\`)); };
const avance = (p: Panneau, path: string): Panneau => { const h = [...p.h.slice(0, p.at + 1), path].slice(-30); return { ...p, h, at: h.length - 1 }; };
const disposition = (e: Espace): Disposition => ({ panneaux: e.panneaux, vu: e.vu, reduit: e.reduit, grand: e.grand, terminaux: e.dock.open });
const VUE = "obsidia.view.";

export function vierge(id: string, nom: string, chemin: string, x: Partial<Espace> = {}): Espace {
  const t = neuf(); const now = Date.now() / 1000;
  return { id, nom, dossier: "", tabs: [{ id: t, path: chemin }], active: t, hist: [{ t, p: chemin }], pos: 0, closed: [], dock: { tabs: [], active: "", open: false, height: 300, focused: "", max: "" }, sessions: [], panneaux: [], vu: { droite: "", bas: "" }, reduit: { droite: false, bas: false }, grand: "", taille: { droite: 520, bas: 300 }, avant: [], dernier: "", gardes: [], mode: "complet", expW: 270, insW: 330, exp: true, ins: true, ne: now, vu_le: now, ...x };
}

export type Magasin = ReturnType<typeof creer>;
export function creer(o: Options) {
  const m = o.memoire; const adresse = o.adresse || ((p: string) => p); const titre = o.titre || nu;
  const lire = <T,>(k: string, d: T): T => { try { const v = m.getItem(k); return v ? (JSON.parse(v) as T) : d; } catch { return d; } };
  const ecrire = (k: string, v: unknown) => { try { m.setItem(k, JSON.stringify(v)); } catch { /* stockage plein */ } };
  const K = (id: string) => `obsidia.espace.${id}`; const KO = `obsidia.espaces.${o.cle}`; const premier = o.multi ? "general" : "client";
  const tous = new Map<string, Espace>(); let ordre: Ordre; const oreilles = new Set<() => void>(); const sales = new Set<string>(); let ordreSale = false; let minuteur: ReturnType<typeof setTimeout> | undefined; let recents = lire<Visite[]>(`obsidia.tabs.${o.cle}.recent`, []);

  /** Un enregistrement abîmé ou incomplet ne doit jamais empêcher l'ouverture : ce qui manque reprend sa valeur neuve. */
  const sain = (id: string): Espace | null => {
    const e = lire<Partial<Espace> | null>(K(id), null); if (!e || !Array.isArray(e.tabs)) return null; const v = vierge(id, e.nom || "Espace", o.accueil);
    const tabs = e.tabs.filter((t) => t && t.id && typeof t.path === "string").map((t) => ({ ...t, path: adresse(t.path) })); if (!tabs.length) return { ...v, nom: e.nom || v.nom, projet: e.projet, dossier: e.dossier || "" };
    const active = tabs.some((t) => t.id === e.active) ? e.active! : tabs[0].id; const hist = Array.isArray(e.hist) && e.hist.length ? e.hist : [{ t: active, p: tabs.find((t) => t.id === active)!.path }];
    const panneaux = (e.panneaux || []).filter((p) => p && p.id && p.h?.length && p.ctx);
    return { ...v, ...e, id, tabs, active, hist, pos: Math.max(0, Math.min(e.pos ?? hist.length - 1, hist.length - 1)), panneaux, vu: { ...v.vu, ...e.vu }, reduit: { ...v.reduit, ...e.reduit }, taille: { ...v.taille, ...e.taille }, dock: { ...v.dock, ...e.dock, max: "" }, grand: panneaux.some((p) => p.id === e.grand) ? e.grand! : "" };
  };
  /** Première ouverture : les onglets et les terminaux de la version précédente deviennent l'espace « Général ». L'ancien enregistrement reste en place. */
  const reprise = (): Espace => {
    const old = lire<{ tabs: Onglet[]; active: string } | null>(`obsidia.tabs.${o.cle}`, null); const e = vierge(premier, o.multi ? "Général" : "P1 Client", o.accueil);
    if (old?.tabs?.length) { e.tabs = old.tabs.map((t) => ({ ...t, path: adresse(t.path) })); e.active = e.tabs.some((t) => t.id === old.active) ? old.active : e.tabs[0].id; e.hist = [{ t: e.active, p: e.tabs.find((t) => t.id === e.active)!.path }]; }
    if (o.multi) { const d = lire<Partial<Terminaux> | null>("obsidia.dock", null); if (d?.tabs) { e.dock = { ...e.dock, ...d, focused: "", max: "" }; e.sessions = e.dock.tabs.flatMap((t) => feuilles(t.root)); } e.dernier = lire<string[]>("obsidia.files.recent", [])[0] || ""; }
    e.expW = lire("obsidia.shell.expW", 270); e.insW = lire("obsidia.shell.insW", 330); e.exp = lire("obsidia.shell.exp", true); e.ins = lire("obsidia.shell.ins", true); e.mode = lire(`obsidia.shell.mode.${o.cle}`, "complet" as const); return e;
  };
  {
    let lu = lire<Ordre | null>(KO, null);
    // Liste perdue ou illisible : les espaces enregistrés un par un sont retrouvés au lieu d'être oubliés.
    if (o.multi && !Array.isArray(lu?.ouverts)) { const l = Array.from({ length: m.length }, (_, i) => m.key(i) || "").filter((k) => k.startsWith("obsidia.espace.") && k !== K("client")).map((k) => k.slice(15)); lu = { ouverts: l, fermes: [], actif: "" }; ordreSale = l.length > 0; }
    const ouverts = (lu?.ouverts || []).filter((id) => { const e = sain(id); if (e) tous.set(id, e); return !!e; }); const fermes = (lu?.fermes || []).filter((id) => { const e = sain(id); if (e) tous.set(id, e); return !!e; });
    if (!ouverts.length) { const e = tous.get(premier) || reprise(); tous.set(e.id, e); ouverts.push(e.id); sales.add(e.id); ordreSale = true; }
    ordre = { ouverts, fermes: fermes.filter((x) => !ouverts.includes(x)), actif: ouverts.includes(lu?.actif || "") ? lu!.actif : ouverts[0] };
  }
  const enregistrer = () => { clearTimeout(minuteur); minuteur = undefined; for (const id of sales) { const e = tous.get(id); if (e) ecrire(K(id), e); } sales.clear(); if (ordreSale) { ecrire(KO, ordre); ordreSale = false; } };
  let tour = 0; const dire = () => { tour++; if (minuteur === undefined) minuteur = setTimeout(enregistrer, 250); oreilles.forEach((f) => f()); };
  const get = (id: string) => tous.get(id) || tous.get(ordre.actif)!;
  /** Seul endroit où un espace change. Un espace inconnu (oublié entre-temps) est ignoré : l'action ne retombe pas sur un autre. */
  const editer = (id: string, f: (e: Espace) => Espace) => { const e = tous.get(id); if (!e) return; const n = f(e); if (n === e) return; tous.set(id, n); sales.add(id); dire(); };
  const ranger = (f: (x: Ordre) => Ordre) => { ordre = f(ordre); ordreSale = true; dire(); };

  const visite = (path: string, t?: string) => { recents = [{ path, title: t || titre(path), at: Date.now() / 1000 }, ...recents.filter((r) => r.path !== path)].slice(0, 80); ecrire(`obsidia.tabs.${o.cle}.recent`, recents); };
  const marque = (e: Espace, t: string, p: string): Espace => { const top = e.hist[e.pos]; const dossier = /^\/fichiers\?/.test(p) ? new URLSearchParams(p.split("?")[1]).get("chemin") : ""; const n = dossier ? { ...e, dernier: dossier } : e; if (top && top.t === t && top.p === p) return n; const hist = [...e.hist.slice(0, e.pos + 1), { t, p }].slice(-80); return { ...n, hist, pos: hist.length - 1 }; };
  const montrer = (e: Espace, id: string): Espace => { const t = e.tabs.find((x) => x.id === id); return t ? marque({ ...e, active: id }, id, t.path) : e; };
  const change = (t: Onglet, path: string): Onglet => (t.path === path ? t : { id: t.id, path, ...(nu(t.path) === nu(path) && OBJET.test(path) && nu(path) !== "/fichier" ? { title: t.title } : {}) });

  /** `source` : l'onglet ou le panneau d'où vient la demande ; vide pour le menu et la recherche. */
  const naviguer = (id: string, source: string, vers: string, x: { remplacer?: boolean; nouvel?: boolean; titre?: string } = {}) => {
    const path = adresse(vers);
    editer(id, (e) => {
      const p = e.panneaux.find((y) => y.id === source);
      if (p && !x.nouvel) return { ...e, panneaux: e.panneaux.map((y) => (y !== p || y.h[y.at] === path ? y : x.remplacer ? { ...y, h: y.h.map((z, i) => (i === y.at ? path : z)) } : avance(y, path))) };
      const ici = !source || !!p || source === e.active; const cur = e.tabs.find((t) => t.id === (p ? e.active : source || e.active)); if (source && !p && !cur) return e; // onglet fermé entre-temps : la réponse est perdue pour l'écran, jamais détournée
      if (x.remplacer && cur) { const tabs = e.tabs.map((t) => (t === cur ? change(t, path) : t)); return { ...e, tabs, hist: e.hist.map((h, i) => ((ici && i === e.pos) || (h.t === cur.id && h.p === cur.path) ? { t: cur.id, p: path } : h)) }; }
      const pareil = !x.nouvel && e.tabs.find((t) => t.path === path || (OBJET.test(path) && !["/fichier", "/chat"].includes(nu(path)) && nu(t.path) === nu(path)));
      if (pareil) { const n = { ...e, tabs: e.tabs.map((t) => (t === pareil ? change(t, path) : t)) }; return ici ? montrer(n, pareil.id) : n; }
      const separe = x.nouvel || !cur || OBJET.test(path) !== OBJET.test(cur.path) || (OBJET.test(path) && nu(path) !== nu(cur.path));
      if (separe) { const t: Onglet = { id: neuf(), path, title: x.titre }; const i = cur ? e.tabs.indexOf(cur) : e.tabs.length - 1; const n = { ...e, tabs: [...e.tabs.slice(0, i + 1), t, ...e.tabs.slice(i + 1)] }; return ici ? montrer(n, t.id) : n; }
      const n = { ...e, tabs: e.tabs.map((t) => (t === cur ? change(t, path) : t)) }; return ici ? montrer(n, cur!.id) : n;
    });
    if (!tous.get(id)?.panneaux.some((y) => y.id === source)) visite(path);
  };
  /** Recule ou avance dans l'historique de cet espace seulement. Répond « non » quand il n'y a plus rien. */
  const aller = (id: string, pas: number, source = "") => {
    const e = tous.get(id); if (!e) return false; const p = e.panneaux.find((y) => y.id === source);
    if (p) { const at = Math.max(0, Math.min(p.h.length - 1, p.at + pas)); if (at === p.at) return false; editer(id, (x) => ({ ...x, panneaux: x.panneaux.map((y) => (y.id === source ? { ...y, at } : y)) })); return true; }
    const pos = Math.max(0, Math.min(e.hist.length - 1, e.pos + pas)); if (pos === e.pos) return false; const h = e.hist[pos];
    editer(id, (x) => ({ ...x, pos, active: h.t, tabs: x.tabs.some((t) => t.id === h.t) ? x.tabs.map((t) => (t.id === h.t ? change(t, h.p) : t)) : [...x.tabs, { id: h.t, path: h.p }] })); return true;
  };
  const onglets = {
    activer: (id: string, t: string) => editer(id, (e) => (e.active === t ? e : montrer(e, t))),
    fermer: (id: string, t: string) => editer(id, (e) => { const i = e.tabs.findIndex((x) => x.id === t); if (i < 0) return e; const seul = e.tabs.length === 1; const tabs = seul ? [{ id: neuf(), path: o.accueil }] : e.tabs.filter((x) => x.id !== t); const n = { ...e, tabs, closed: [e.tabs[i], ...e.closed].slice(0, 20) }; return e.active === t ? montrer(n, tabs[Math.min(i, tabs.length - 1)].id) : n; }),
    seul: (id: string, t: string) => editer(id, (e) => { const k = e.tabs.find((x) => x.id === t); return k ? montrer({ ...e, tabs: [k], closed: [...e.tabs.filter((x) => x !== k), ...e.closed].slice(0, 20) }, t) : e; }),
    deplacer: (id: string, t: string, avant: string) => editer(id, (e) => { const k = e.tabs.find((x) => x.id === t); if (!k || t === avant) return e; const l = e.tabs.filter((x) => x !== k); const i = l.findIndex((x) => x.id === avant); if (i < 0) return e; l.splice(i, 0, k); return { ...e, tabs: l }; }),
    nommer: (id: string, t: string, title: string) => editer(id, (e) => { if (e.panneaux.some((p) => p.id === t)) return e.panneaux.some((p) => p.id === t && p.titre !== title) ? { ...e, panneaux: e.panneaux.map((p) => (p.id === t ? { ...p, titre: title } : p)) } : e; return e.tabs.some((x) => x.id === t && x.title !== title) ? { ...e, tabs: e.tabs.map((x) => (x.id === t ? { ...x, title } : x)) } : e; }),
    doubler: (id: string, t: string) => { const c = neuf(); copier(t, c); editer(id, (e) => { const k = e.tabs.find((x) => x.id === t); return k ? montrer({ ...e, tabs: [...e.tabs, { ...k, id: c }] }, c) : e; }); },
    rouvrir: (id: string) => editer(id, (e) => { const [t, ...closed] = e.closed; return t ? montrer({ ...e, closed, tabs: e.tabs.some((x) => x.id === t.id) ? e.tabs : [...e.tabs, t] }, t.id) : e; }),
  };

  // ---- Panneaux : ils s'ajoutent au travail de leur espace et ne changent jamais son onglet central. ----
  const retenir = (e: Espace): Espace => ({ ...e, avant: [disposition(e), ...e.avant].slice(0, 10) });
  const panneaux = {
    ouvrir: (id: string, d: { outil: string; cle?: string; titre: string; path: string; ctx?: Partial<Contexte>; zone?: Zone }) => {
      const pid = `p${court(`${id}|${d.outil}|${d.cle || ""}`)}`; const path = adresse(d.path);
      editer(id, (e0) => {
        const e = retenir(e0); const zone = d.zone || e.panneaux.find((p) => p.id === pid)?.zone || "droite"; const ancien = e.panneaux.find((p) => p.id === pid);
        const p: Panneau = ancien ? { ...(ancien.h[ancien.at] === path ? ancien : avance(ancien, path)), zone, ctx: { ...ancien.ctx, ...d.ctx } } : { id: pid, outil: d.outil, titre: d.titre, h: [path], at: 0, zone, epingle: false, ctx: { espace: id, nom: e.nom, lie: false, pris_le: Date.now() / 1000, ...d.ctx } };
        // Un panneau non épinglé laisse sa place au suivant. Ce qu'il contenait est conservé et revient avec lui.
        return { ...e, panneaux: [...e.panneaux.filter((x) => x.id !== pid && (x.zone !== zone || x.epingle)), p], vu: { ...e.vu, [zone]: pid }, reduit: { ...e.reduit, [zone]: false }, grand: "", gardes: [pid, ...e.gardes.filter((x) => x !== pid)].slice(0, 40) };
      });
      return pid;
    },
    fermer: (id: string, pid: string) => editer(id, (e0) => { const p = e0.panneaux.find((x) => x.id === pid); if (!p) return e0; const e = retenir(e0); const l = e.panneaux.filter((x) => x.id !== pid); const autres = l.filter((x) => x.zone === p.zone); return { ...e, panneaux: l, vu: { ...e.vu, [p.zone]: e.vu[p.zone] === pid ? autres[autres.length - 1]?.id || "" : e.vu[p.zone] }, grand: e.grand === pid ? "" : e.grand }; }),
    voir: (id: string, pid: string) => editer(id, (e) => { const p = e.panneaux.find((x) => x.id === pid); return p ? { ...e, vu: { ...e.vu, [p.zone]: pid }, reduit: { ...e.reduit, [p.zone]: false } } : e; }),
    epingler: (id: string, pid: string) => editer(id, (e) => ({ ...e, panneaux: e.panneaux.map((p) => (p.id === pid ? { ...p, epingle: !p.epingle } : p)) })),
    reduire: (id: string, zone: Zone, v = true) => editer(id, (e) => (e.reduit[zone] === v ? e : { ...retenir(e), reduit: { ...e.reduit, [zone]: v }, grand: "" })),
    agrandir: (id: string, pid: string) => editer(id, (e) => ({ ...(e.grand === pid ? e : retenir(e)), grand: e.grand === pid ? "" : pid })),
    deplacer: (id: string, pid: string, zone: Zone) => editer(id, (e0) => { const e = retenir(e0); const p = e.panneaux.find((x) => x.id === pid); if (!p || p.zone === zone) return e0; const reste = e.panneaux.filter((x) => x.id !== pid && x.zone === p.zone); return { ...e, grand: "", panneaux: [...e.panneaux.filter((x) => x.id !== pid && (x.zone !== zone || x.epingle)), { ...p, zone }], vu: { ...e.vu, [p.zone]: reste[reste.length - 1]?.id || "", [zone]: pid }, reduit: { ...e.reduit, [zone]: false } }; }),
    /** Précise ce qu'un panneau montre réellement (dépôt, branche). Un panneau fermé entre-temps est ignoré, aucun autre ne reçoit l'information. */
    contexte: (id: string, pid: string, x: Partial<Contexte>) => editer(id, (e) => { const p = e.panneaux.find((y) => y.id === pid); if (!p || Object.entries(x).every(([k, v]) => k === "vue_le" || (p.ctx as Record<string, unknown>)[k] === v)) return e; return { ...e, panneaux: e.panneaux.map((y) => (y === p ? { ...p, ctx: { ...p.ctx, ...x } } : y)) }; }),
    taille: (id: string, zone: Zone, n: number) => editer(id, (e) => ({ ...e, taille: { ...e.taille, [zone]: n } })),
    /** Devient un onglet central du même espace, avec ses brouillons et ses réglages. */
    enOnglet: (id: string, pid: string) => { const t = neuf(); copier(pid, t); editer(id, (e0) => { const p = e0.panneaux.find((x) => x.id === pid); if (!p) return e0; const e = retenir(e0); const l = e.panneaux.filter((x) => x.id !== pid); const autres = l.filter((x) => x.zone === p.zone); return montrer({ ...e, panneaux: l, grand: "", vu: { ...e.vu, [p.zone]: autres[autres.length - 1]?.id || "" }, tabs: [...e.tabs, { id: t, path: p.h[p.at], title: p.titre }] }, t); }); },
    /** Chemin inverse : l'onglet passe à côté, et l'onglet voisin prend le centre. */
    depuisOnglet: (id: string, t: string) => { const e = tous.get(id); const k = e?.tabs.find((x) => x.id === t); if (!e || !k || e.tabs.length < 2) return; const pid = `p${court(`${id}|page|${nu(k.path) === "/fichier" ? k.path : nu(k.path)}`)}`; copier(t, pid); panneaux.ouvrir(id, { outil: "page", cle: nu(k.path) === "/fichier" ? k.path : nu(k.path), titre: k.title || titre(k.path), path: k.path }); onglets.fermer(id, t); },
    precedente: (id: string) => editer(id, (e) => { const [d, ...avant] = e.avant; return d ? { ...e, avant, panneaux: d.panneaux, vu: d.vu, reduit: d.reduit, grand: d.grand, dock: { ...e.dock, open: d.terminaux } } : e; }),
  };

  // ---- Terminaux : seulement des identifiants. Fermer un volet n'arrête jamais un processus. ----
  const dock = (id: string, f: (l: Terminaux) => Terminaux) => editer(id, (e) => { const l = f(e.dock); return l === e.dock ? e : { ...e, dock: l }; });
  const proprietaire = (sid: string) => [...tous.values()].find((e) => e.sessions.includes(sid));
  const terminaux = {
    ajouter: (id: string, sid: string, ou: "tab" | "h" | "v" = "tab", pres = "") => editer(id, (e) => {
      const l = retire(e.dock, sid); const hote = l.tabs.find((t) => feuilles(t.root).includes(pres)) || l.tabs.find((t) => t.id === l.active); const base = { ...l, open: true, focused: sid, max: "" }; const autre = proprietaire(sid);
      const sessions = !autre ? [...e.sessions, sid] : e.sessions;
      if (ou !== "tab" && hote) { const a = feuilles(hote.root).includes(pres) ? pres : feuilles(hote.root).slice(-1)[0]; return { ...e, sessions, dock: { ...base, active: hote.id, tabs: l.tabs.map((t) => (t.id === hote.id ? { ...t, root: coupe(t.root, a, sid, ou) } : t)) } }; }
      return { ...e, sessions, dock: { ...base, active: `t${sid}`, tabs: [...l.tabs, { id: `t${sid}`, root: { s: sid } }] } };
    }),
    cacher: (id: string, sid: string) => dock(id, (l) => ({ ...retire(l, sid), max: "" })), activer: (id: string, t: string) => dock(id, (l) => ({ ...l, active: t, open: true, max: "" })), montrer: (id: string, open: boolean) => dock(id, (l) => ({ ...l, open })), hauteur: (id: string, height: number) => dock(id, (l) => ({ ...l, height })),
    part: (id: string, cle: string, r: number) => dock(id, (l) => ({ ...l, tabs: l.tabs.map((t) => ({ ...t, root: part(t.root, cle, Math.max(12, Math.min(88, r))) })) })), choisir: (id: string, focused: string) => dock(id, (l) => (l.focused === focused ? l : { ...l, focused })), agrandir: (id: string, max: string) => dock(id, (l) => ({ ...l, max })),
    afficher: (id: string, sid: string) => { const t = get(id).dock.tabs.find((x) => feuilles(x.root).includes(sid)); if (t) dock(id, (l) => ({ ...l, active: t.id, open: true, focused: sid, max: "" })); else terminaux.ajouter(id, sid); },
    oublier: (sid: string) => { for (const e of [...tous.values()]) if (e.sessions.includes(sid) || e.dock.tabs.some((t) => feuilles(t.root).includes(sid))) editer(e.id, (x) => ({ ...x, sessions: x.sessions.filter((s) => s !== sid), dock: retire(x.dock, sid) })); },
  };

  // ---- Les espaces eux-mêmes ----
  const ouvrir = (x: { nom: string; projet?: Projet; dossier?: string; path?: string; activer?: boolean }) => { const id = neuf(); const e = vierge(id, x.nom, adresse(x.path || o.accueil), { projet: x.projet, dossier: x.dossier || "" }); tous.set(id, e); sales.add(id); ranger((l) => ({ ...l, ouverts: [...l.ouverts, id], actif: x.activer === false ? l.actif : id })); return id; };
  const activer = (id: string) => { if (id === ordre.actif || !tous.has(id)) return; if (!ordre.ouverts.includes(id)) ranger((l) => ({ ...l, ouverts: [...l.ouverts, id], fermes: l.fermes.filter((x) => x !== id) })); editer(id, (e) => ({ ...e, vu_le: Date.now() / 1000 })); ranger((l) => ({ ...l, actif: id })); };
  /** Fermer range l'espace tel quel. Ses sessions continuent et il se rouvre à l'identique. */
  const fermer = (id: string) => { if (!ordre.ouverts.includes(id) || ordre.ouverts.length < 2) return; ranger((l) => { const i = l.ouverts.indexOf(id); const ouverts = l.ouverts.filter((x) => x !== id); return { ouverts, fermes: [id, ...l.fermes].slice(0, 30), actif: l.actif === id ? ouverts[Math.min(i, ouverts.length - 1)] : l.actif }; }); };
  const oublier = (id: string) => { if (ordre.ouverts.includes(id)) return; const e = tous.get(id); tous.delete(id); sales.delete(id); m.removeItem(K(id)); if (e) effacer((v) => ids(e).has(v)); ranger((l) => ({ ...l, fermes: l.fermes.filter((x) => x !== id) })); };
  const deplacer = (id: string, avant: string) => ranger((l) => { if (id === avant || !l.ouverts.includes(id) || !l.ouverts.includes(avant)) return l; const x = l.ouverts.filter((y) => y !== id); x.splice(x.indexOf(avant), 0, id); return { ...l, ouverts: x }; });

  // ---- État des vues (filtres, brouillons, positions), rangé par onglet ou panneau. ----
  const ids = (e: Espace) => new Set([...e.tabs, ...e.closed].map((t) => t.id).concat(e.hist.map((h) => h.t), e.gardes, e.panneaux.map((p) => p.id), e.avant.flatMap((d) => d.panneaux.map((p) => p.id))));
  const cles = () => Array.from({ length: m.length }, (_, i) => m.key(i) || "").filter((k) => k.startsWith(VUE));
  function copier(de: string, vers: string) { for (const k of cles()) if (k.startsWith(`${VUE}${de}.`)) { const v = m.getItem(k); if (v != null) try { m.setItem(`${VUE}${vers}.${k.slice(VUE.length + de.length + 1)}`, v); } catch { /* stockage plein */ } } }
  const effacer = (f: (id: string) => boolean) => { for (const k of cles()) if (f(k.slice(VUE.length).split(".")[0])) m.removeItem(k); };
  if (o.multi) { const connus = new Set([...tous.values()].flatMap((e) => [...ids(e)])); effacer((v) => !connus.has(v)); }

  return {
    abonner: (f: () => void) => { oreilles.add(f); return () => { oreilles.delete(f); }; }, get, existe: (id: string) => tous.has(id), ordre: () => ordre, /** Change à chaque modification d'un espace, quel qu'il soit. */ tour: () => tour, recents: () => recents, tous: () => [...tous.values()], enregistrer, editer, naviguer, aller, onglets, panneaux, terminaux, proprietaire, ouvrir, activer, fermer, oublier, deplacer,
    /** Une autre fenêtre a enregistré un espace que celle-ci n'affiche pas : on reprend sa version. */
    relire: (cle: string | null) => { const id = cle?.startsWith("obsidia.espace.") ? cle.slice(15) : ""; if (id && id !== ordre.actif && tous.has(id) && !sales.has(id)) { const e = sain(id); if (e) { tous.set(id, e); oreilles.forEach((f) => f()); } } },
    /** Espace concerné par un événement : celui qui a lancé la session, sinon celui dont le dossier contient le lieu de l'événement. */
    concerne: (x: { session_id?: string; terminal?: string; cwd?: string }) => proprietaire(x.session_id || x.terminal || "") || (x.cwd ? ordre.ouverts.map((id) => tous.get(id)!).filter((e) => e.dossier && dans(x.cwd!, e.dossier)).sort((a, b) => b.dossier.length - a.dossier.length)[0] : undefined),
    duProjet: (pid: string) => [...ordre.ouverts, ...ordre.fermes].map((id) => tous.get(id)!).find((e) => e?.projet?.id === pid), memeDossier: meme,
  };
}
/** Dossier où un nouveau terminal s'ouvre : celui de l'explorateur affiché, sinon celui de l'espace, sinon le dernier dossier vu dans cet espace. */
export function ouLancer(e: Espace): string { const [p, x = ""] = (e.tabs.find((t) => t.id === e.active)?.path || "").split("?"); return (p === "/fichiers" && new URLSearchParams(x).get("chemin")) || e.dossier || e.dernier; }
