import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";

export type Tab = { id: string; path: string; title?: string };
type Store = { tabs: Tab[]; active: string; open: (path: string, o?: { newTab?: boolean; title?: string }) => void; activate: (id: string) => void; close: (id: string) => void; closeOthers: (id: string) => void; move: (id: string, before: string) => void; setTitle: (id: string, title: string) => void; duplicate: (id: string) => void; reopen: () => void; recent: Visit[]; mounted: Set<string> };
export type Visit = { path: string; title: string; at: number };

export const TabContext = createContext<{ id: string; active: boolean }>({ id: "main", active: true });
const StoreContext = createContext<Store | null>(null);
export const useTabs = () => { const s = useContext(StoreContext); if (!s) throw new Error("Tabs unavailable"); return s; };

/** Un objet ouvert (session, projet, fichier, fiche) garde son propre onglet ; une rubrique remplace la rubrique affichée. */
const OBJECT = /^\/(session\/|projet\/|chantier\/|fichier\?|ressource\/|chat\?|patrimoine\/ouvrir\/)/;
const newId = () => Math.random().toString(36).slice(2, 10);
const read = <T,>(s: Storage, k: string, d: T): T => { try { return JSON.parse(s.getItem(k) || "") as T; } catch { return d; } };

export function TabsProvider({ space, home, titleOf, address = (p) => p, children }: { space: string; home: string; titleOf: (path: string) => string; address?: (path: string) => string; children: React.ReactNode }) {
  const key = `obsidia.tabs.${space}`;
  const location = useLocation();
  const navigate = useNavigate();
  const here = location.pathname + location.search;
  const [state, setState] = useState<{ tabs: Tab[]; active: string }>(() => {
    const saved = read<{ tabs: Tab[]; active: string } | null>(localStorage, key, null);
    const start = here === "/" ? null : here;
    if (saved?.tabs?.length) return { ...saved, tabs: saved.tabs.map((t) => (address(t.path) === t.path ? t : { id: t.id, path: address(t.path) })) };
    const id = newId();
    return { tabs: [{ id, path: address(start || home) }], active: id };
  });
  const ref = useRef(state); ref.current = state;
  const owner = useRef<Map<string, string>>(new Map(read<[string, string][]>(sessionStorage, `${key}.keys`, [])));
  const mounted = useRef(new Set<string>());
  const [recent, setRecent] = useState<Visit[]>(() => read(localStorage, `${key}.recent`, []));
  const closed = useRef<Tab[]>([]);
  const commit = useCallback((next: { tabs: Tab[]; active: string }) => { ref.current = next; setState(next); try { localStorage.setItem(key, JSON.stringify(next)); } catch { /* ignoré */ } }, [key]);
  const go = useCallback((tab: Tab, replace = false) => navigate(tab.path, { state: { tab: tab.id }, replace }), [navigate]);

  // L'adresse du navigateur fait foi : précédent, suivant, boutons latéraux de la souris et liens passent tous par ici.
  useEffect(() => {
    const { tabs, active } = ref.current;
    const now = address(here); if (now !== here && here !== "/") { navigate(now + location.hash, { state: location.state, replace: true }); return; } // ancienne adresse
    const first = !owner.current.has(location.key) && location.key === "default";
    if (first && here === "/") { const t = tabs.find((x) => x.id === active) || tabs[0]; if (t.path !== "/") { go(t, true); return; } }
    let id = owner.current.get(location.key) || (location.state as { tab?: string } | null)?.tab || "";
    let next = tabs;
    if (!id) {
      const same = tabs.find((t) => t.path === here || (OBJECT.test(here) && location.pathname !== "/fichier" && t.path.split("?")[0] === location.pathname && location.pathname !== "/chat"));
      const current = tabs.find((t) => t.id === active);
      if (same) id = same.id;
      else if (!current || (OBJECT.test(here) !== OBJECT.test(current.path)) || (OBJECT.test(here) && location.pathname !== current.path.split("?")[0])) { id = newId(); const at = tabs.findIndex((t) => t.id === active); next = [...tabs.slice(0, at + 1), { id, path: here }, ...tabs.slice(at + 1)]; }
      else id = active;
    }
    if (!next.some((t) => t.id === id)) next = [...next, { id, path: here }];
    next = next.map((t) => (t.id === id && t.path !== here ? { id, path: here, ...(t.path.split("?")[0] === location.pathname && OBJECT.test(here) && location.pathname !== "/fichier" ? { title: t.title } : {}) } : t));
    owner.current.set(location.key, id);
    try { sessionStorage.setItem(`${key}.keys`, JSON.stringify([...owner.current].slice(-300))); } catch { /* ignoré */ }
    mounted.current.add(id);
    commit({ tabs: next, active: id });
    setRecent((old) => { const v = [{ path: here, title: next.find((t) => t.id === id)?.title || titleOf(here), at: Date.now() / 1000 }, ...old.filter((o) => o.path !== here)].slice(0, 80); try { localStorage.setItem(`${key}.recent`, JSON.stringify(v)); } catch { /* ignoré */ } return v; });
  }, [location.key, here]); // eslint-disable-line react-hooks/exhaustive-deps

  const store = useMemo<Store>(() => ({
    ...state, recent, mounted: mounted.current,
    open: (to, o = {}) => {
      const path = address(to);
      const same = ref.current.tabs.find((t) => t.path === path);
      if (same && !o.newTab) return go(same);
      if (o.newTab) { const t = { id: newId(), path, title: o.title }; commit({ ...ref.current, tabs: [...ref.current.tabs, t] }); go(t); } else navigate(path);
    },
    activate: (id) => { const t = ref.current.tabs.find((x) => x.id === id); if (t && id !== ref.current.active) go(t); },
    close: (id) => {
      const { tabs, active } = ref.current; const i = tabs.findIndex((t) => t.id === id); if (i < 0) return;
      closed.current = [tabs[i], ...closed.current].slice(0, 20); mounted.current.delete(id);
      let rest = tabs.filter((t) => t.id !== id); if (!rest.length) rest = [{ id: newId(), path: home }];
      const next = id === active ? rest[Math.min(i, rest.length - 1)] : null;
      commit({ tabs: rest, active: next ? next.id : active }); if (next) go(next, true);
    },
    closeOthers: (id) => { const t = ref.current.tabs.find((x) => x.id === id); if (t) { mounted.current = new Set([id]); commit({ tabs: [t], active: id }); go(t); } },
    move: (id, before) => { const tabs = [...ref.current.tabs]; const from = tabs.findIndex((t) => t.id === id); const [t] = tabs.splice(from, 1); tabs.splice(tabs.findIndex((x) => x.id === before), 0, t); commit({ ...ref.current, tabs }); },
    setTitle: (id, title) => { if (ref.current.tabs.some((t) => t.id === id && t.title !== title)) commit({ ...ref.current, tabs: ref.current.tabs.map((t) => (t.id === id ? { ...t, title } : t)) }); },
    duplicate: (id) => { const t = ref.current.tabs.find((x) => x.id === id); if (t) { const c = { ...t, id: newId() }; commit({ ...ref.current, tabs: [...ref.current.tabs, c] }); go(c); } },
    reopen: () => { const t = closed.current.shift(); if (t) { commit({ ...ref.current, tabs: [...ref.current.tabs, t] }); go(t); } },
  }), [state, recent, commit, go, navigate, home, address]);
  return <StoreContext.Provider value={store}>{children}</StoreContext.Provider>;
}

/** Nom affiché de l'onglet, donné par l'objet ouvert. */
export function useTabTitle(title?: string) {
  const { id } = useContext(TabContext);
  const { setTitle } = useTabs();
  useEffect(() => { if (title) setTitle(id, title); }, [id, title, setTitle]);
}
