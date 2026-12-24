import { createContext, useContext, useEffect, useMemo, useRef, useSyncExternalStore } from "react";
import { Router, UNSAFE_LocationContext as LocationContext, type Navigator } from "react-router-dom";
import { cleDe } from "../lib/contexte";
import { type Contexte, type Espace, type Magasin, type Onglet, ouLancer, type Visite } from "./espaces";

/** Surface où une page est affichée : un onglet central ou un panneau. `durable` : son état survit à la fermeture d'Obsidia. */
export const TabContext = createContext<{ id: string; active: boolean; durable: boolean }>({ id: "", active: true, durable: false });
/** Espace auquel appartient une surface. Une page n'agit que sur son propre espace, même quand un autre est affiché. */
export const EspaceContext = createContext<{ magasin: Magasin; id: string } | null>(null);
const useIci = () => { const c = useContext(EspaceContext); if (!c) throw new Error("Espace de travail indisponible"); return c; };
export const useMagasin = () => useIci().magasin;
export function useEspace(): Espace { const { magasin, id } = useIci(); return useSyncExternalStore(magasin.abonner, () => magasin.get(id)); }
export const useOrdre = () => { const { magasin } = useIci(); return useSyncExternalStore(magasin.abonner, magasin.ordre); };

/** Pour une vue qui résume tous les espaces : elle se redessine quand l'un d'eux change, même s'il n'est pas affiché. */
export const useTousEspaces = () => { const { magasin } = useIci(); useSyncExternalStore(magasin.abonner, magasin.tour); return magasin; };

type Store = { tabs: Onglet[]; active: string; open: (path: string, o?: { newTab?: boolean; title?: string }) => void; activate: (id: string) => void; close: (id: string) => void; closeOthers: (id: string) => void; move: (id: string, before: string) => void; setTitle: (id: string, title: string) => void; duplicate: (id: string) => void; reopen: () => void; recent: Visite[] };
/** Onglets de l'espace où se trouve la page. Depuis un panneau, `open` reste dans le panneau ; depuis un onglet quitté entre-temps, il ouvre sans prendre la place. */
export function useTabs(): Store {
  const { magasin, id } = useIci(); const { id: source } = useContext(TabContext); const e = useEspace();
  const ops = useMemo(() => { const o = magasin.onglets; return { open: (path: string, x: { newTab?: boolean; title?: string } = {}) => magasin.naviguer(id, source, path, { nouvel: x.newTab, titre: x.title }), activate: (t: string) => o.activer(id, t), close: (t: string) => o.fermer(id, t), closeOthers: (t: string) => o.seul(id, t), move: (t: string, b: string) => o.deplacer(id, t, b), setTitle: (t: string, n: string) => o.nommer(id, t, n), duplicate: (t: string) => o.doubler(id, t), reopen: () => o.rouvrir(id) }; }, [magasin, id, source]);
  return { tabs: e.tabs, active: e.active, recent: magasin.recents(), ...ops };
}
/** Nom affiché de l'onglet ou du panneau, donné par l'objet ouvert. */
export function useTabTitle(title?: string) { const { magasin, id } = useIci(); const { id: t } = useContext(TabContext); useEffect(() => { if (title && t) magasin.onglets.nommer(id, t, title); }, [magasin, id, t, title]); }
/** Une page affichée dans un panneau précise ce qu'elle montre vraiment. Dans un onglet, l'adresse suffit. */
export function useContextePanneau(x: Partial<Contexte> | undefined) { const { magasin, id } = useIci(); const { id: t } = useContext(TabContext); const cle = JSON.stringify(x || null); useEffect(() => { if (x) magasin.panneaux.contexte(id, t, { ...x, vue_le: Date.now() / 1000 }); }, [magasin, id, t, cle]); } // eslint-disable-line react-hooks/exhaustive-deps
/** Ouvre une adresse à côté du travail, dans l'espace de la surface qui le demande. Chaque fichier a son panneau. */
export function useACote() { const { magasin, id } = useIci(); return (path: string, titre: string, ctx: Partial<Contexte> = {}) => magasin.panneaux.ouvrir(id, { outil: "page", cle: cleDe(path), titre, path, ctx: { ressource: path, objet: titre, ...ctx } }); }
/** Dossier par défaut d'un nouveau terminal : celui qu'on regarde, sinon celui de l'espace. Jamais celui d'un autre espace. */
export function useCwd() { return ouLancer(useEspace()); }

const BASE = "/product";
const adresse = (to: unknown) => { const t = typeof to === "string" ? to : `${(to as { pathname?: string }).pathname || ""}${(to as { search?: string }).search || ""}`; return (t.startsWith(BASE) ? t.slice(BASE.length) : t).replace(/#.*$/, "") || "/"; };
/** Routeur propre à une surface : un lien, une redirection ou une réponse tardive n'agissent que sur elle. */
export function Routeur({ path, aller, reculer, children }: { path: string; aller: (path: string, remplacer: boolean) => void; reculer: (n: number) => void; children: React.ReactNode }) {
  const f = useRef({ aller, reculer }); f.current = { aller, reculer };
  const navigator = useMemo<Navigator>(() => ({ createHref: (to) => (typeof to === "string" ? to : `${to.pathname || ""}${to.search || ""}${to.hash || ""}`), push: (to) => f.current.aller(adresse(to), false), replace: (to) => f.current.aller(adresse(to), true), go: (n) => f.current.reculer(n) }), []);
  const [pathname, search = ""] = path.split("?"); const location = useMemo(() => ({ pathname: `${BASE}${pathname === "/" ? "" : pathname}` || "/", search: search ? `?${search}` : "", hash: "", state: null, key: path }), [path]); // eslint-disable-line react-hooks/exhaustive-deps
  return <LocationContext.Provider value={null as never}><Router basename={BASE} navigator={navigator} location={location}>{children}</Router></LocationContext.Provider>;
}

// ---- Positions de lecture : rangées avec la surface, par adresse. ----
type Positions = Record<string, Record<string, number>>;
const lieu = (racine: HTMLElement, el: HTMLElement) => { const p: string[] = []; for (let x = el; x !== racine; x = x.parentElement!) { if (!x.parentElement) return null; p.unshift(String([...x.parentElement.children].indexOf(x))); } return p.join("."); };
const trouve = (racine: HTMLElement, k: string) => (k ? k.split(".").reduce<Element | undefined>((e, i) => e?.children[Number(i)], racine) : racine) as HTMLElement | undefined;
export function useDefilement(box: React.RefObject<HTMLElement | null>, id: string, path: string, durable: boolean, visible: boolean) {
  const cle = `obsidia.view.${id}.@lecture`; const quitte = useRef("");
  useEffect(() => {
    const el = box.current; if (!el || !visible) return; const range = durable ? localStorage : sessionStorage; const lire = (): Positions => { try { return JSON.parse(range.getItem(cle) || "{}"); } catch { return {}; } };
    const but = lire()[path]; const autre = quitte.current.split("?")[0] !== path.split("?")[0]; if (autre && quitte.current) el.scrollTop = 0; quitte.current = path;
    let rendre = !!but && Object.values(but).some((n) => n > 0); let tours = 0, calme = 0, attente = 0; const vus: Record<string, number> = { ...but };
    // Le contenu arrive après la page : on repose la position jusqu'à ce qu'elle tienne, et on lâche au premier geste.
    const tour = () => { let bon = true; for (const [k, n] of Object.entries(but)) { const x = trouve(el, k); if (!x) { bon = false; continue; } if (Math.abs(x.scrollTop - n) > 2) { x.scrollTop = n; if (Math.abs(x.scrollTop - n) > 2) bon = false; } } calme = bon ? calme + 1 : 0; if (calme > 4 || ++tours > 160) fin(); }; const pose = rendre ? window.setInterval(tour, 60) : 0;
    const fin = () => { rendre = false; clearInterval(pose); }; if (rendre) tour();
    const garder = () => { attente = 0; const t = lire(); const n = Object.fromEntries(Object.entries(vus).filter(([, v]) => v > 0)); delete t[path]; const l = Object.entries(t).slice(-19); try { range.setItem(cle, JSON.stringify(Object.fromEntries(Object.keys(n).length ? [...l, [path, n]] : l))); } catch { /* stockage plein */ } };
    const bouge = (e: Event) => { const x = e.target as HTMLElement; if (rendre || !(x instanceof HTMLElement) || x.closest(".xterm") || !el.offsetParent) return; const k = lieu(el, x); if (k == null) return; vus[k] = x.scrollTop; if (!attente) attente = window.setTimeout(garder, 300); };
    el.addEventListener("scroll", bouge, true); const gestes = ["wheel", "pointerdown", "keydown"]; gestes.forEach((g) => el.addEventListener(g, fin, { passive: true }));
    return () => { fin(); if (attente) { clearTimeout(attente); garder(); } el.removeEventListener("scroll", bouge, true); gestes.forEach((g) => el.removeEventListener(g, fin)); };
  }, [box, cle, path, durable, visible]);
}
