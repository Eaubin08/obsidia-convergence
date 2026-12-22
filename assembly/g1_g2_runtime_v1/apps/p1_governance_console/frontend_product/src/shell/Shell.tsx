import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { Activity, ArrowLeft, ArrowRight, Bell, BookOpen, Boxes, Brain, Building2, CircleGauge, Code2, Compass, Cpu, FileText, FolderOpen, GraduationCap, History, Layers3, Maximize2, MessageSquare, Network, PanelLeft, PanelRight, Plus, Search, Server, Settings, ShieldCheck, Sparkles, Star, Wrench, X } from "lucide-react";
import { useEnvironment } from "../App";
import { ago, type Any, baseName, get, useStored, why } from "../shared/api";
import { Btn, Modal } from "../shared/ui";
import type { Crumb, Node } from "../workspaces/tree";
import { allNodes, locate } from "../workspaces/tree";
import { founderTree } from "../workspaces/founder/tree";
import { clientTree } from "../workspaces/p1_client/tree";
import { ActionsContext, type AskContext, type LaunchPreset, LiveContext, type LiveData } from "./live";
import { SlotContext } from "./slots";
import { TabContext, TabsProvider, useTabs } from "./tabs";
import { MarksProvider, useMarks } from "./marks";
import { LaunchDialog } from "../features/launch";
import { AskDialog } from "../features/ask";
import { InterventionList } from "../features/interventions";
import { SpaceRoutes } from "./SpaceRoutes";
import { GuideChat } from "../components/GuideChat";
import { DemoBanner } from "../features/client";
import "./shell.css";

const ICONS: Record<string, typeof Cpu> = { direction: CircleGauge, gestion: Boxes, explorateur: FolderOpen, patrimoine: BookOpen, dev: Code2, intelligence: Brain, architecture: Layers3, ressources: Network, infra: Server, gouvernance: ShieldCheck, qualif: GraduationCap, systeme: Cpu, accueil: CircleGauge, discussion: MessageSquare, activites: Activity, interventions: Bell, historique: History, gouverner: Building2, optimiser: Sparkles, construire: Wrench, documents: FileText, favoris: Star, preferences: Settings };
const OBJECTS: Array<[RegExp, (p: string, s: URLSearchParams) => Crumb[]]> = [
  [/^\/session\//, () => [{ label: "Travaux en cours", to: "/travail" }]], [/^\/projet\//, () => [{ label: "Projets et chantiers", to: "/projets" }]], [/^\/ressource\//, () => [{ label: "Ressources", to: "/ressources" }]],
  [/^\/fichier$/, (_, s) => { const f = s.get("chemin") || ""; const d = f.replace(/[\\/][^\\/]*$/, ""); return [{ label: "Fichiers", to: "/fichiers" }, { label: baseName(d), to: `/fichiers?chemin=${encodeURIComponent(d)}` }]; }], [/^\/chat$/, () => [{ label: "Conversation Obsidia", to: "/discussion" }]],
];

export function Shell() {
  const { environment } = useEnvironment();
  const tree = environment === "FOUNDER" ? founderTree : clientTree;
  const titleOf = useCallback((path: string) => { const p = path.split("?")[0]; const s = new URLSearchParams(path.split("?")[1] || ""); return locate(tree, path)?.node.label || LEGACY[p] || (s.get("chemin") ? baseName(s.get("chemin")!) : decodeURIComponent(p.split("/").pop() || "Accueil")); }, [tree]);
  return <TabsProvider key={environment} space={environment} home={environment === "FOUNDER" ? "/bureau" : "/"} titleOf={titleOf}><MarksProvider environment={environment}><Frame tree={tree} titleOf={titleOf} /></MarksProvider></TabsProvider>;
}

function useDrag(width: number, set: (n: number) => void, sign: 1 | -1, min: number, max: number) {
  const clamp = (n: number) => Math.max(min, Math.min(max, n));
  return {
    role: "separator" as const, tabIndex: 0, "aria-orientation": "vertical" as const, "aria-valuenow": width, "aria-valuemin": min, "aria-valuemax": max, className: "ob-grip",
    onKeyDown: (e: React.KeyboardEvent) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); set(clamp(width + (e.key === "ArrowRight" ? 16 : -16) * sign)); } },
    onPointerDown: (e: React.PointerEvent) => { e.preventDefault(); const x = e.clientX; const el = e.currentTarget; el.setPointerCapture(e.pointerId); const move = (m: Event) => set(clamp(width + ((m as PointerEvent).clientX - x) * sign)); const up = () => { el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up); }; el.addEventListener("pointermove", move); el.addEventListener("pointerup", up); },
  };
}

const LEGACY: Record<string, string> = { "/hub": "Tout Obsidia", "/assistant": "Assistant", "/atelier": "Brody", "/projects": "Missions", "/approvals": "Approbations" };
const EMPTY = { action: 0, alert: 0, info: 0, latest: [] };

function Frame({ tree, titleOf }: { tree: Node[]; titleOf: (p: string) => string }) {
  const { environment, setEnvironment } = useEnvironment();
  const founder = environment === "FOUNDER";
  const tabs = useTabs(); const navigate = useNavigate(); const location = useLocation(); const marks = useMarks();
  const [mode, setMode] = useStored<"complet" | "travail" | "immersif">(`obsidia.shell.mode.${environment}`, "complet");
  const [nav, setNav] = useStored<"full" | "rail" | "hidden">(`obsidia.shell.nav.${environment}`, "full");
  const [navW, setNavW] = useStored("obsidia.shell.navW", 246); const [expW, setExpW] = useStored("obsidia.shell.expW", 270); const [insW, setInsW] = useStored("obsidia.shell.insW", 330);
  const [showExp, setShowExp] = useStored("obsidia.shell.exp", true); const [showIns, setShowIns] = useStored("obsidia.shell.ins", true);
  const [open, setOpen] = useStored<Record<string, boolean>>(`obsidia.shell.open.${environment}`, { direction: true, gouverner: true });
  const [panel, setPanel] = useState<"" | "interventions" | "search" | "recent" | "keys">("");
  const [launch, setLaunch] = useState<LaunchPreset | null>(null); const [ask, setAsk] = useState<AskContext | null>(null);
  const [expEl, setExpEl] = useState<HTMLElement | null>(null); const [insEl, setInsEl] = useState<HTMLElement | null>(null);
  const [uses, setUses] = useState({ explorer: 0, inspector: 0 });
  const [live, setLive] = useState<Omit<LiveData, "refresh">>({ sessions: [], interventions: EMPTY, error: "", at: 0 });
  const [turn, setTurn] = useState(0); const refresh = useCallback(() => setTurn((t) => t + 1), []);
  const useSlot = useCallback((s: "explorer" | "inspector", d: number) => setUses((u) => ({ ...u, [s]: u[s] + d })), []);
  const slots = useMemo(() => ({ explorer: expEl, inspector: insEl, use: useSlot }), [expEl, insEl, useSlot]);
  const actions = useMemo(() => ({ launch: (p?: LaunchPreset) => setLaunch(p || {}), ask: (c: AskContext) => setAsk(c) }), []);

  useEffect(() => {
    let on = true, timer = 0;
    const run = async () => {
      try {
        if (founder) { const r = await get<Any>("/api/ws/live"); if (on) setLive({ telemetry: r.telemetry, sessions: r.sessions, interventions: r.interventions, error: "", at: Date.now() }); }
        else { const r = await get<{ items: Any[] }>("/api/client/interventions"); if (on) setLive({ sessions: [], interventions: { action: r.items.filter((i) => i.level === "action").length, alert: 0, info: r.items.filter((i) => i.level === "info").length, latest: r.items }, error: "", at: Date.now() }); }
      } catch (e) { if (on) setLive((l) => ({ ...l, telemetry: undefined, error: why(e) })); }
      if (on) timer = window.setTimeout(run, document.hidden ? 15000 : founder ? 3000 : 15000);
    };
    void run(); return () => { on = false; clearTimeout(timer); };
  }, [founder, turn]);

  // Notifications visibles quand une nouvelle intervention réelle apparaît.
  const known = useRef<Set<string> | null>(null); const [toasts, setToasts] = useState<Any[]>([]);
  useEffect(() => { if (!live.at) return; const ids = live.interventions.latest; if (known.current) { const fresh = ids.filter((i) => i.level !== "info" && !known.current!.has(i.id) && (!i.at || Date.now() / 1000 - i.at < 600)); if (fresh.length) { setToasts((t) => [...fresh, ...t].slice(0, 3)); } } known.current = new Set([...(known.current || []), ...ids.map((i) => i.id as string)]); }, [live.at]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!toasts.length) return; const t = setTimeout(() => setToasts([]), 9000); return () => clearTimeout(t); }, [toasts]);

  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      const k = e.key.toLowerCase();
      if (e.ctrlKey && !e.shiftKey && !e.altKey && k === "k") { e.preventDefault(); setPanel("search"); }
      else if (e.altKey && !e.ctrlKey && !e.shiftKey && (e.key === "ArrowLeft" || e.key === "ArrowRight")) { e.preventDefault(); window.history.go(e.key === "ArrowLeft" ? -1 : 1); }
      else if (e.altKey && !e.ctrlKey && k === "w") { e.preventDefault(); tabs.close(tabs.active); }
      else if (e.altKey && !e.ctrlKey && e.shiftKey && k === "t") { e.preventDefault(); tabs.reopen(); }
      else if (e.altKey && !e.ctrlKey && ["1", "2", "3"].includes(e.key)) { e.preventDefault(); setMode((["complet", "travail", "immersif"] as const)[Number(e.key) - 1]); }
      else if (e.altKey && !e.ctrlKey && k === "i") { e.preventDefault(); setPanel((p) => (p === "interventions" ? "" : "interventions")); }
      else if (e.altKey && !e.ctrlKey && (e.key === "PageDown" || e.key === "PageUp")) { e.preventDefault(); const i = tabs.tabs.findIndex((t) => t.id === tabs.active); const n = tabs.tabs.length; tabs.activate(tabs.tabs[(i + (e.key === "PageDown" ? 1 : n - 1)) % n].id); }
      else if (e.key === "Escape") setPanel("");
    };
    window.addEventListener("keydown", key); return () => window.removeEventListener("keydown", key);
  });

  // Ctrl+clic et clic du milieu ouvrent un lien interne dans un nouvel onglet d'Obsidia.
  const linkTab = (e: React.MouseEvent) => {
    if (!(e.button === 1 || (e.button === 0 && e.ctrlKey))) return;
    const a = (e.target as HTMLElement).closest("a"); const href = a?.getAttribute("href") || "";
    if (href.startsWith("/product/") && !a?.target) { e.preventDefault(); e.stopPropagation(); tabs.open(href.slice("/product".length), { newTab: true }); }
  };

  const path = location.pathname + location.search;
  const found = locate(tree, path);
  const active = tabs.tabs.find((t) => t.id === tabs.active);
  const crumbs: Crumb[] = [{ label: founder ? "Obsidia Fondateur" : "P1 Client", to: founder ? "/bureau" : "/" }];
  if (found) { found.trail.forEach((n) => crumbs.push({ label: n.label, to: n.to || n.children?.find((c) => c.to)?.to })); crumbs.push({ label: found.node.label, to: path }); }
  else { OBJECTS.find(([rx]) => rx.test(location.pathname))?.[1](location.pathname, new URLSearchParams(location.search)).forEach((c) => crumbs.push(c)); crumbs.push({ label: active?.title || titleOf(path), to: path }); }

  const navMode = mode === "complet" ? nav : "hidden";
  const canExp = uses.explorer > 0; const canIns = uses.inspector > 0;
  const expOn = canExp && showExp && mode !== "immersif"; const insOn = canIns && showIns && mode !== "immersif";
  const waiting = live.interventions.action + live.interventions.alert;
  const t = live.telemetry; const running = live.sessions.filter((s) => s.alive);
  const cols = `${navMode === "full" ? `${navW}px 5px` : navMode === "rail" ? "52px 0" : mode === "immersif" && founder ? "56px 0" : "0 0"} ${expOn ? `${expW}px 5px` : "0 0"} minmax(0,1fr) ${insOn ? `5px ${insW}px` : "0 0"}`;
  const gripNav = useDrag(navW, setNavW, 1, 180, 440), gripExp = useDrag(expW, setExpW, 1, 180, 560), gripIns = useDrag(insW, setInsW, -1, 240, 640);

  const renderNode = (n: Node, depth: number): React.ReactNode => {
    const on = found?.node.id === n.id; const inside = !!found?.trail.some((x) => x.id === n.id); const isOpen = open[n.id] ?? inside;
    const Icon = depth === 0 ? ICONS[n.id] || Compass : null;
    return <li key={n.id}><div className={`ob-nav-row d${depth} ${on ? "on" : ""} ${inside ? "in" : ""}`}>
      {n.to ? <Link to={n.to} aria-current={on ? "page" : undefined}>{Icon && <Icon size={16} />}<span>{n.label}</span></Link> : <button type="button" aria-expanded={isOpen} onClick={() => setOpen({ ...open, [n.id]: !isOpen })}>{Icon && <Icon size={16} />}<span>{n.label}</span></button>}
      {n.id === "interventions" && waiting > 0 && <b className="ob-badge">{waiting}</b>}{n.id === "travaux" && running.length > 0 && <b className="ob-badge calm">{running.length}</b>}
      {n.children && <button type="button" className="ob-twist" aria-label={`${isOpen ? "Replier" : "Déplier"} ${n.label}`} aria-expanded={isOpen} onClick={() => setOpen({ ...open, [n.id]: !isOpen })}>{isOpen ? "−" : "+"}</button>}
    </div>{n.children && isOpen && <ul>{n.children.map((c) => renderNode(c, depth + 1))}</ul>}</li>;
  };
  const favorites = marks.items.filter((m) => m.favorite).slice(0, 8);
  const setAll = (v: boolean) => setOpen(Object.fromEntries(allNodes(tree).filter((e) => e.node.children).map((e) => [e.node.id, v])));

  return <LiveContext.Provider value={{ ...live, refresh }}><ActionsContext.Provider value={actions}><SlotContext.Provider value={slots}>
    <div className={`ob ${mode} ${founder ? "founder" : "client"}`} onClickCapture={linkTab} onAuxClickCapture={linkTab} onMouseDownCapture={(e) => { if (e.button === 1 && (e.target as HTMLElement).closest("a")) e.preventDefault(); }}>
      <header className="ob-top">
        <div className="ob-brand" aria-hidden>O<i>.</i></div>
        <select aria-label="Espace" value={environment} onChange={(e) => setEnvironment(e.target.value as "CLIENT" | "FOUNDER")}><option value="FOUNDER">Obsidia Fondateur</option><option value="CLIENT">P1 Client</option></select>
        <div className="ob-group"><Btn kind="quiet" title="Navigation : complète, icônes, masquée" onClick={() => { if (mode !== "complet") setMode("complet"); else setNav(nav === "full" ? "rail" : nav === "rail" ? "hidden" : "full"); }}><PanelLeft size={16} /></Btn><Btn kind="quiet" title="Précédent (Alt+←)" onClick={() => navigate(-1)}><ArrowLeft size={16} /></Btn><Btn kind="quiet" title="Suivant (Alt+→)" onClick={() => navigate(1)}><ArrowRight size={16} /></Btn><Btn kind="quiet" title="Pages récentes" onClick={() => setPanel("recent")}><History size={15} /></Btn></div>
        <nav className="ob-crumbs" aria-label="Fil d’Ariane">{crumbs.map((c, i) => <span key={i}>{i > 0 && <i>/</i>}{i === crumbs.length - 1 ? <strong aria-current="page">{c.label}</strong> : c.to ? <Link to={c.to}>{c.label}</Link> : <span>{c.label}</span>}</span>)}</nav>
        <button type="button" className="ob-search" onClick={() => setPanel("search")}><Search size={14} /><span>Rechercher</span><kbd>Ctrl K</kbd></button>
        {founder && <div className="ob-meters" title={live.error || "Mesures de la machine locale"}><Link to="/systeme/performances">{([["CPU", t?.cpu_percent], ["RAM", t?.memory?.percent], ["GPU", t?.gpu?.observable ? t.gpu.percent : null]] as Array<[string, number | null | undefined]>).map(([k, v]) => <span key={k} className={(v || 0) > 90 ? "hot" : ""}>{k} <b>{v == null ? "?" : `${Math.round(v)} %`}</b></span>)}</Link></div>}
        <div className="ob-group"><Btn kind={panel === "interventions" ? "on" : "quiet"} title="Interventions attendues (Alt+I)" onClick={() => setPanel(panel === "interventions" ? "" : "interventions")}><Bell size={16} />{waiting > 0 && <b className="ob-badge">{waiting}</b>}</Btn>{canExp && mode !== "immersif" && <Btn kind={showExp ? "on" : "quiet"} title="Explorateur contextuel" onClick={() => setShowExp(!showExp)}><FolderOpen size={15} /></Btn>}{canIns && mode !== "immersif" && <Btn kind={showIns ? "on" : "quiet"} title="Inspecteur" onClick={() => setShowIns(!showIns)}><PanelRight size={16} /></Btn>}
          <select className="ob-mode" aria-label="Disposition" title="Disposition (Alt+1, 2, 3)" value={mode} onChange={(e) => setMode(e.target.value as typeof mode)}><option value="complet">Complet</option><option value="travail">Travail</option><option value="immersif">Immersif</option></select>
          <Btn kind="quiet" title="Plein écran" onClick={() => { if (document.fullscreenElement) void document.exitFullscreen(); else void document.documentElement.requestFullscreen(); }}><Maximize2 size={15} /></Btn><Link className="ob-btn quiet" title="Préférences" to="/preferences"><Settings size={15} /></Link></div>
      </header>
      <div className="ob-tabs" role="tablist" aria-label="Onglets ouverts">{tabs.tabs.map((x) => { const label = x.title || titleOf(x.path); const s = live.sessions.find((y) => x.path === `/session/obsidia/${y.id}`); return <div key={x.id} role="tab" tabIndex={0} aria-selected={x.id === tabs.active} className={x.id === tabs.active ? "on" : ""} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", x.id)} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { const id = e.dataTransfer.getData("text/plain"); if (id !== x.id && tabs.tabs.some((y) => y.id === id)) tabs.move(id, x.id); }} onClick={() => tabs.activate(x.id)} onKeyDown={(e) => { if (e.key === "Enter") tabs.activate(x.id); if (e.key === "Delete") tabs.close(x.id); }} onAuxClick={(e) => e.button === 1 && tabs.close(x.id)} onDoubleClick={() => tabs.duplicate(x.id)} title={`${label}\nFermer l’onglet n’arrête pas la session.`}>{s && <span className={`ob-dot ${s.activity}`} />}<span>{label}</span><button type="button" tabIndex={-1} aria-label={`Fermer ${label}`} onClick={(e) => { e.stopPropagation(); tabs.close(x.id); }}><X size={12} /></button></div>; })}
        <Btn kind="quiet" title="Nouvel onglet" onClick={() => tabs.open(founder ? "/bureau" : "/", { newTab: true })}><Plus size={14} /></Btn>{founder && <Btn kind="quiet" onClick={() => setLaunch({})}>Lancer une session</Btn>}</div>
      {!founder && <DemoBanner />}
      <div className="ob-body" style={{ gridTemplateColumns: cols }}>
        <aside className={`ob-nav ${navMode}`} aria-label="Navigation principale">{navMode === "full" && <><div className="ob-nav-tools"><button type="button" onClick={() => setAll(true)}>Tout déplier</button><button type="button" onClick={() => setAll(false)}>Tout replier</button></div><ul>{tree.map((n) => renderNode(n, 0))}</ul>{favorites.length > 0 && <div className="ob-favs"><h3>Favoris</h3>{favorites.map((m) => <Link key={m.ref} to={m.path}>{m.label}</Link>)}</div>}</>}
          {navMode === "rail" && <div className="ob-rail">{tree.map((n) => { const Icon = ICONS[n.id] || Compass; const on = found?.node.id === n.id || found?.trail.some((x) => x.id === n.id); return <Link key={n.id} className={on ? "on" : ""} title={n.label} aria-label={n.label} to={n.to || n.children?.find((c) => c.to)?.to || "/"}><Icon size={18} /></Link>; })}</div>}
          {navMode === "hidden" && mode === "immersif" && founder && <div className="ob-rail sessions" aria-label="Sessions actives">{running.map((s) => <Link key={s.id} to={`/session/obsidia/${s.id}`} title={`${s.title} · ${s.label}`} className={path.startsWith(`/session/obsidia/${s.id}`) ? "on" : ""}><span className={`ob-dot ${s.activity}`} />{s.label.slice(0, 2)}</Link>)}<button type="button" title="Lancer une session" onClick={() => setLaunch({})}><Plus size={16} /></button><button type="button" title="Quitter le mode immersif" onClick={() => setMode("complet")}><Maximize2 size={15} /></button></div>}</aside>
        {navMode === "full" ? <div {...gripNav} aria-label="Largeur de la navigation" /> : <span />}
        <aside className="ob-side" aria-label="Explorateur contextuel" ref={setExpEl} hidden={!expOn} />{expOn && <div {...gripExp} className="ob-grip ob-grip-exp" aria-label="Largeur de l’explorateur" />}
        <main className="ob-main">{tabs.tabs.filter((x) => x.id === tabs.active || tabs.mounted.has(x.id)).map((x) => <TabContext.Provider key={x.id} value={{ id: x.id, active: x.id === tabs.active }}><section className="ob-page" hidden={x.id !== tabs.active}><SpaceRoutes path={x.path} environment={environment} /></section></TabContext.Provider>)}</main>
        {insOn && <div {...gripIns} className="ob-grip ob-grip-ins" aria-label="Largeur de l’inspecteur" />}<aside className="ob-side ins" aria-label="Inspecteur" ref={setInsEl} hidden={!insOn} />
      </div>
      {founder && running.length > 0 && mode !== "immersif" && <div className="ob-tasks" aria-label="Tâches persistantes">{running.map((s) => <Link key={s.id} to={`/session/obsidia/${s.id}`}><span className={`ob-dot ${s.activity}`} /><strong>{s.title}</strong><small>{s.label} · {ACTIVITY[s.activity as string] || s.activity} · depuis {ago(s.created_at).replace("il y a ", "")}</small></Link>)}</div>}
      <footer className="ob-status"><span className={live.error ? "bad" : "ok"}>{live.error ? `Serveur : ${live.error}` : live.at ? "Serveur relié" : "Connexion…"}</span>{founder && <><span>{running.length} session(s) ouverte(s) ici</span><span>{live.interventions.alert} alerte(s)</span></>}<span className="ob-right">{founder ? "KX108 est seule autorité de décision. Exécution réelle : HOLD." : "Aucune action réelle n’est exécutée sans décision de l’autorité."}</span><button type="button" onClick={() => setPanel("keys")}>Raccourcis</button></footer>
      {panel === "interventions" && <aside className="ob-drawer" aria-label="Interventions attendues"><header><h2>Ce qui vous attend</h2><Btn kind="quiet" onClick={() => setPanel("")}>Fermer</Btn></header><InterventionList compact onGo={() => setPanel("")} /></aside>}
      {panel === "search" && <SearchPanel founder={founder} tree={tree} onClose={() => setPanel("")} />}
      {panel === "recent" && <Modal title="Pages récentes" onClose={() => setPanel("")}><ul className="ob-list">{tabs.recent.map((r) => <li key={r.path}><button type="button" onClick={() => { setPanel(""); tabs.open(r.path); }}><strong>{titleOf(r.path)}</strong><small>{ago(r.at)} · {decodeURIComponent(r.path)}</small></button></li>)}</ul></Modal>}
      {panel === "keys" && <Modal title="Raccourcis" onClose={() => setPanel("")}><dl className="ob-props">{[["Rechercher", "Ctrl K"], ["Précédent, suivant", "Alt ← / Alt → ou boutons latéraux de la souris"], ["Onglet suivant, précédent", "Alt Page suivante / Alt Page précédente"], ["Fermer l’onglet", "Alt W ou clic du milieu"], ["Rouvrir un onglet fermé", "Alt Maj T"], ["Ouvrir dans un nouvel onglet", "Ctrl clic ou clic du milieu"], ["Complet, Travail, Immersif", "Alt 1, 2, 3"], ["Interventions", "Alt I"], ["Copier dans le terminal", "Ctrl C avec une sélection"], ["Redimensionner un panneau", "Glisser le bord, ou flèches au clavier"]].map(([a, b]) => <div key={a}><dt>{a}</dt><dd>{b}</dd></div>)}</dl></Modal>}
      {toasts.length > 0 && <div className="ob-toasts" role="status">{toasts.map((x) => <Link key={x.id} to={x.target} onClick={() => setToasts([])}><strong>{x.title}</strong><small>{x.source}</small></Link>)}</div>}
      {launch && <LaunchDialog preset={launch} onClose={() => setLaunch(null)} />}{ask && <AskDialog context={ask} onClose={() => setAsk(null)} />}
      {!founder && <GuideChat environment={environment} page={titleOf(path)} />}
    </div>
  </SlotContext.Provider></ActionsContext.Provider></LiveContext.Provider>;
}
export const ACTIVITY: Record<string, string> = { WORKING: "travaille", WAITING: "vous attend", IDLE: "attend un message", QUIET: "calme", PAUSED: "suspendue", ENDED: "terminée" };

function SearchPanel({ founder, tree, onClose }: { founder: boolean; tree: Node[]; onClose: () => void }) {
  const tabs = useTabs(); const marks = useMarks();
  const [text, setText] = useState(""); const [items, setItems] = useState<Any[]>([]); const [state, setState] = useState(""); const [at, setAt] = useState(0);
  const pages = useMemo(() => { const w = text.trim().toLowerCase(); return w.length < 2 ? [] : allNodes(tree).filter((e) => e.node.to && `${e.node.label} ${e.node.hint || ""} ${e.trail.map((x) => x.label).join(" ")}`.toLowerCase().includes(w)).slice(0, 12).map((e) => ({ kind: "Rubrique", label: e.node.label, detail: e.trail.map((x) => x.label).join(" / "), target: e.node.to })); }, [text, tree]);
  useEffect(() => {
    const w = text.trim(); setAt(0); if (w.length < 2) { setItems([]); setState(""); return; }
    if (!founder) { const l = w.toLowerCase(); setItems(marks.items.filter((m) => m.label.toLowerCase().includes(l)).map((m) => ({ kind: "Favori", label: m.label, detail: "", target: m.path }))); return; }
    let on = true; setState("Recherche…"); const timer = setTimeout(() => { void get<{ items: Any[] }>(`/api/ws/search?q=${encodeURIComponent(w)}`).then((r) => { if (on) { setItems(r.items); setState(""); } }).catch((e) => on && setState(why(e))); }, 280);
    return () => { on = false; clearTimeout(timer); };
  }, [text, founder, marks.items]);
  const all: Any[] = [...pages, ...items];
  const go = (i: Any, e?: { ctrlKey: boolean }) => { onClose(); tabs.open(i.target, { newTab: !!e?.ctrlKey }); };
  return <div className="ob-modal-back" onMouseDown={(e) => e.target === e.currentTarget && onClose()}><section className="ob-palette" role="dialog" aria-modal="true" aria-label="Recherche globale"><input autoFocus type="search" aria-label="Recherche globale" placeholder={founder ? "Projets, sessions, dépôts, ressources, missions, rubriques…" : "Rubriques et favoris…"} value={text} onChange={(e) => setText(e.target.value)} onKeyDown={(e) => { if (e.key === "Escape") onClose(); if (e.key === "ArrowDown") { e.preventDefault(); setAt(Math.min(at + 1, all.length - 1)); } if (e.key === "ArrowUp") { e.preventDefault(); setAt(Math.max(0, at - 1)); } if (e.key === "Enter" && all[at]) go(all[at], e); }} />
    <ul>{all.slice(0, 60).map((i, n) => <li key={n}><button type="button" className={n === at ? "on" : ""} onMouseEnter={() => setAt(n)} onClick={(e) => go(i, e)}><small>{i.kind}</small><strong>{i.label || "Sans titre"}</strong><span>{i.detail}</span></button></li>)}</ul><p>{state || (text.trim().length < 2 ? "Deux caractères au moins. Les fichiers se cherchent depuis l’explorateur." : `${all.length} résultat(s)`)}</p></section></div>;
}
