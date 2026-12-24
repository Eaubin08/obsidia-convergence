import { useCallback, useEffect, useMemo, useRef, useState, useSyncExternalStore } from "react";
import { Link } from "react-router-dom";
import { ArrowLeft, ArrowRight, Bell, BookOpen, Bot, Boxes, Brain, Building2, ChevronDown, ChevronRight, CircleGauge, Compass, Cpu, Database, FileText, FlaskConical, GraduationCap, FolderOpen, GitMerge, History, Landmark, Inbox, Layers3, Maximize2, MessageSquare, Network, PanelLeft, PanelRightOpen, Plus, Scale, Search, Server, Settings, ShieldCheck, SlidersHorizontal, Sparkles, SquareTerminal, Star, Target, Workflow, Wrench, X } from "lucide-react";
import { useEnvironment } from "../App";
import { ago, type Any, baseName, get, post, useStored, why } from "../shared/api";
import { SearchPanel } from "../features/search";
import { founderAddress } from "../workspaces/founder/adresses";
import { Btn, Modal, Note, Tiroir } from "../shared/ui";
import type { Crumb, Node } from "../workspaces/tree";
import { locate } from "../workspaces/tree";
import { founderGroups, founderNav, founderTree, navOf, spaceOf } from "../workspaces/founder/tree";
import { clientMore, clientTree } from "../workspaces/p1_client/tree";
import { ActionsContext, type AskContext, type Kind, type LaunchPreset, LiveContext, type LiveData, useLive } from "./live";
import { CHANNEL, DetachedTerminal, TermSpace, useDock } from "./dock";
import { type Item, MenuProvider, useMenu } from "../shared/menu";
import { lite, runtime, rust } from "../shared/runtime";
import { SlotContext } from "./slots";
import { creer, type Espace, type Magasin, type Onglet, type Panneau, type Zone } from "./espaces";
import { EspaceContext, Routeur, TabContext, useCwd, useDefilement, useEspace, useMagasin, useOrdre, useTabs } from "./tabs";
import { PagePanneau, panneauVu, ZonePanneaux } from "./cote";
import { cleDe } from "../lib/contexte";
import { type Depart, EspaceDialog, lieuDe, PuceDepot, useOutils } from "../features/espace";
import { MarksProvider, useMarks } from "./marks";
import { LaunchDialog } from "../features/launch";
import { AskDialog } from "../features/ask";
import { InterventionList } from "../features/traiter";
import { GuidePanel } from "../features/guide";
import { UI, useVersion } from "../features/version";
import { SpaceRoutes } from "./SpaceRoutes";
import { GuideChat } from "../components/GuideChat";
import { DemoBanner } from "../features/client";
import "./shell.css";

const ICONS: Record<string, typeof Cpu> = { accueil: CircleGauge, projets: Boxes, agents: Bot, traiter: Inbox, ordinateur: FolderOpen, terminaux: SquareTerminal, ressources: Network, machines: Server, brody: Brain, memoire: Database, education: GraduationCap, construction: Wrench, architecture: Layers3, obsidia: Layers3, convergence: GitMerge, patrimoine: Landmark, recherche: FlaskConical, p1: ShieldCheck, parametres: Settings, organisation: Building2, operations: ShieldCheck, missions: Target, processus: Workflow, assistants: Bot, ia: Sparkles, outils: Network, interventions: Inbox, decisions: Scale, optimiser: Sparkles, construire: Wrench, documents: FileText, discussion: MessageSquare, favoris: Star, preferences: Settings };
const OBJECTS: Array<[RegExp, (p: string, s: URLSearchParams) => Crumb[]]> = [
  [/^\/(session|chat)(\/|$)/, () => [{ label: "Au travail", to: "/travail" }]], [/^\/(projet|carte|chantier)\//, () => [{ label: "Projets et chantiers", to: "/projets" }]], [/^\/ressource\//, () => [{ label: "Ressources", to: "/ressources" }]],
  [/^\/fichier$/, (_, s) => { const f = s.get("chemin") || ""; const d = f.replace(/[\\/][^\\/]*$/, ""); return [{ label: "Explorateur", to: "/fichiers" }, { label: baseName(d), to: `/fichiers?chemin=${encodeURIComponent(d)}` }]; }],
  [/^\/fichiers$/, () => [{ label: "Explorateur", to: "/fichiers" }]], [/^\/stack\/capacites\//, () => [{ label: "Construction, Obsidure", to: "/stack/organe/construction" }, { label: "Capacités natives", to: "/stack/capacites" }]], [/^\/stack\/arbres\//, () => [{ label: "Intelligence, Brody", to: "/stack/organe/brody" }, { label: "34 arbres cognitifs", to: "/stack/arbres" }]], [/^\/p1\/fiches\//, () => [{ label: "P1 Gouvernance", to: "/p1" }, { label: "Organisation", to: "/p1/organisation" }]], [/^\/p1\/registres\//, () => [{ label: "P1 Gouvernance", to: "/p1" }, { label: "Registres", to: "/p1/registres" }]],
];

export function Shell() {
  const { environment } = useEnvironment();
  const tree = environment === "FOUNDER" ? founderTree : clientTree;
  const titleOf = useCallback((path: string) => { const p = path.split("?")[0]; const s = new URLSearchParams(path.split("?")[1] || ""); return founderNav.find((n) => environment === "FOUNDER" && n.to === path)?.label || locate(environment === "FOUNDER" ? tree : [...tree, ...clientMore], path)?.node.label || LEGACY[p] || (s.get("chemin") ? baseName(s.get("chemin")!) : decodeURIComponent(p.split("/").pop() || "Accueil")); }, [tree]);
  // Quel moteur sert la page ? Sans hôte Rust, l'interface retire ce qui dépend de lui au lieu de le simuler.
  const [ready, setReady] = useState(environment !== "FOUNDER");
  useEffect(() => { if (environment === "FOUNDER") void get<Any>("/api/ws/host").then((h) => { runtime.engine = h.engine === "rust" ? "rust" : "python"; }).catch(() => { runtime.engine = "python"; }).finally(() => setReady(true)); }, [environment]);
  const alone = /\/detache\/([^/]+)$/.exec(window.location.pathname);
  if (!ready) return <div className="ob-gate"><p>Ouverture…</p></div>;
  if (alone && environment === "FOUNDER") return <DetachedTerminal sid={alone[1]} />;
  return <Bureau key={environment} titleOf={titleOf}><MarksProvider environment={environment}><MenuProvider><Frame tree={tree} titleOf={titleOf} /></MenuProvider></MarksProvider></Bureau>;
}

/** Ouvre le magasin des espaces et donne à la coque l'espace affiché. Côté Client il n'y en a qu'un, sans panneaux. */
function Bureau({ titleOf, children }: { titleOf: (p: string) => string; children: React.ReactNode }) {
  const { environment } = useEnvironment(); const multi = environment === "FOUNDER"; const titre = useRef(titleOf); titre.current = titleOf;
  const [m] = useState(() => { const x = creer({ cle: environment, multi, accueil: multi ? "/accueil" : "/", adresse: multi ? founderAddress : undefined, titre: (p) => titre.current(p), memoire: localStorage }); const ici = window.location.pathname.replace(/^\/product/, "") + window.location.search; const e = x.get(x.ordre().actif); if (ici && ici !== "/" && ici !== e.tabs.find((t) => t.id === e.active)?.path) x.naviguer(e.id, "", ici); return x; });
  const actif = useSyncExternalStore(m.abonner, () => m.ordre().actif); const e = useSyncExternalStore(m.abonner, () => m.get(actif)); const path = e.tabs.find((t) => t.id === e.active)!.path;
  useEffect(() => { const save = () => m.enregistrer(); const lu = (x: StorageEvent) => m.relire(x.key); addEventListener("pagehide", save); document.addEventListener("visibilitychange", save); addEventListener("storage", lu); return () => { save(); removeEventListener("pagehide", save); document.removeEventListener("visibilitychange", save); removeEventListener("storage", lu); }; }, [m]);
  // L'adresse du navigateur suit l'espace affiché. Précédent et suivant du navigateur ou de la souris agissent sur l'historique de cet espace.
  const n = useRef(0); const url = `/product${path === "/" ? "/" : path}`;
  useEffect(() => { const st = window.history.state as { n?: number } | null; if (st?.n == null) window.history.replaceState({ n: n.current }, "", url); else if (window.location.pathname + window.location.search !== new URL(url, window.location.origin).pathname + new URL(url, window.location.origin).search) { n.current = st.n + 1; window.history.pushState({ n: n.current }, "", url); } else n.current = st.n; }, [url]);
  useEffect(() => { const f = (x: PopStateEvent) => { const id = m.ordre().actif; const st = x.state as { n?: number } | null; if (st?.n != null) { m.aller(id, st.n < n.current ? -1 : 1); n.current = st.n; const y = m.get(id); window.history.replaceState({ n: st.n }, "", `/product${y.tabs.find((t) => t.id === y.active)!.path}`); } else { m.naviguer(id, "", window.location.pathname.replace(/^\/product/, "") + window.location.search || "/"); const y = m.get(id); n.current += 1; window.history.replaceState({ n: n.current }, "", `/product${y.tabs.find((t) => t.id === y.active)!.path}`); /* même si la page était déjà affichée, une ancienne adresse prend sa forme actuelle */ } }; addEventListener("popstate", f); return () => removeEventListener("popstate", f); }, [m]);
  useEffect(() => { if (!multi) return; const c = new BroadcastChannel(CHANNEL); c.onmessage = (x) => { const sid = x.data?.attach; if (sid) m.terminaux.ajouter(m.proprietaire(sid)?.id || m.ordre().actif, sid); }; return () => c.close(); }, [m, multi]);
  const ctx = useMemo(() => ({ magasin: m, id: actif }), [m, actif]);
  return <EspaceContext.Provider value={ctx}><Routeur path={path} aller={(to, remplacer) => m.naviguer(m.ordre().actif, "", to, { remplacer })} reculer={(k) => void m.aller(m.ordre().actif, k)}>{children}</Routeur></EspaceContext.Provider>;
}

/** Pages gardées prêtes, tous espaces confondus. Au-delà, la plus ancienne est retirée de la mémoire : elle se rouvre avec son état. Une page où l'on a écrit est retirée en dernier. */
const PRETES = 7, PLAFOND = 16;
type Montee = { e: Espace; o?: Onglet; p?: Panneau; id: string; visible: boolean };
function useMontees(e: Espace, m: Magasin, saisies: Set<string>): Montee[] {
  const l = useRef<string[]>([]); const vus = new Set([e.active, ...(["droite", "bas"] as Zone[]).filter((z) => !e.reduit[z]).map((z) => panneauVu(e, z)?.id || "").filter(Boolean)]); const o = m.ordre().ouverts;
  const tous = new Map<string, Montee>(); for (const id of o) { const x = m.get(id); for (const t of x.tabs) tous.set(t.id, { e: x, o: t, id: t.id, visible: x === e && vus.has(t.id) }); for (const p of x.panneaux) tous.set(p.id, { e: x, p, id: p.id, visible: x === e && vus.has(p.id) }); }
  const ordre = [...vus, ...l.current.filter((id) => !vus.has(id) && tous.has(id))].filter((id) => tous.has(id)); const max = lite() ? 0 : PRETES; let n = 0;
  l.current = ordre.filter((id, i) => vus.has(id) || (i < PLAFOND && (saisies.has(id) || ++n <= max))); return l.current.map((id) => tous.get(id)!).sort((a, b) => (a.id < b.id ? -1 : 1));
}
function PageOnglet({ t, visible, guide }: { t: Onglet; visible: boolean; guide: () => void }) {
  const { magasin: m, id } = { magasin: useMagasin(), id: useEspace().id }; const { environment } = useEnvironment(); const durable = environment === "FOUNDER"; const box = useRef<HTMLElement>(null); useDefilement(box, t.id, t.path, durable, visible); const tab = useMemo(() => ({ id: t.id, active: visible, durable }), [t.id, visible, durable]);
  return <TabContext.Provider value={tab}><Routeur path={t.path} aller={(to, remplacer) => m.naviguer(id, t.id, to, { remplacer })} reculer={(k) => void m.aller(id, k)}><section className="ob-page" ref={box} hidden={!visible} data-surface={t.id}><SpaceRoutes path={t.path} environment={environment} guide={guide} /></section></Routeur></TabContext.Provider>;
}
/** Une notification se lit à côté : ses liens ouvrent un panneau dans l'espace affiché, sans changer de chantier ni d'onglet. */
function Escale({ titleOf, children }: { titleOf: (p: string) => string; children: React.ReactNode }) {
  const m = useMagasin(); const e = useEspace(); const { environment } = useEnvironment(); if (environment !== "FOUNDER") return <>{children}</>;
  const vers = (to: string) => { const s = /^\/session\/[^/]+\/([^/?]+)/.exec(to)?.[1]; const d = s && m.concerne({ session_id: s }); m.panneaux.ouvrir(e.id, { outil: "notification", titre: titleOf(to), path: to, ctx: { objet: d ? `Notification de « ${d.nom} »` : "Notification", lie: false } }); };
  return <Routeur path="/notification" aller={vers} reculer={() => undefined}>{children}</Routeur>;
}

function useDrag(width: number, set: (n: number) => void, sign: 1 | -1, min: number, max: number) {
  const clamp = (n: number) => Math.max(min, Math.min(max, n));
  return {
    role: "separator" as const, tabIndex: 0, "aria-orientation": "vertical" as const, "aria-valuenow": width, "aria-valuemin": min, "aria-valuemax": max, className: "ob-grip",
    onKeyDown: (e: React.KeyboardEvent) => { if (e.key === "ArrowLeft" || e.key === "ArrowRight") { e.preventDefault(); set(clamp(width + (e.key === "ArrowRight" ? 16 : -16) * sign)); } },
    onPointerDown: (e: React.PointerEvent) => { e.preventDefault(); const x = e.clientX; const el = e.currentTarget; el.setPointerCapture(e.pointerId); const move = (m: Event) => set(clamp(width + ((m as PointerEvent).clientX - x) * sign)); const up = () => { el.removeEventListener("pointermove", move); el.removeEventListener("pointerup", up); }; el.addEventListener("pointermove", move); el.addEventListener("pointerup", up); },
  };
}

const LEGACY: Record<string, string> = { "/espace/sessions": "Sessions de cet espace", "/relais": "Relais", "/assistants": "Assistants", "/documentation": "Documentation", "/git": "Git", "/tests": "Tests", "/chat": "Conversation avec un modèle", "/p1/organigramme": "Organigramme", "/client/historique": "Historique" };
const EMPTY = { action: 0, alert: 0, info: 0, latest: [] };

/** Composant à part : ses gestes viennent de `ActionsContext` et de `LiveContext`, que `Frame` fournit et ne peut donc pas lire lui-même. */
function BoutonCote({ erreur }: { erreur: (t: string) => void }) { const outils = useOutils(); const menu = useMenu(); const e = useEspace(); const d = lieuDe(e, useLive().sessions).dossier; return <Btn title={`Ouvrir un outil à côté${d ? `, pour ${d}` : ""}`} onClick={(ev) => menu(ev, outils(erreur))}><PanelRightOpen size={14} /> À côté</Btn>; }

function Frame({ tree, titleOf }: { tree: Node[]; titleOf: (p: string) => string }) {
  const { environment, setEnvironment } = useEnvironment();
  const founder = environment === "FOUNDER";
  const ver = useVersion(); const tabs = useTabs(); const marks = useMarks(); const m = useMagasin(); const e = useEspace(); const ordre = useOrdre();
  const active = e.tabs.find((t) => t.id === e.active)!; const path = active.path; const [pathname, recherche = ""] = path.split("?");
  // La disposition appartient à l’espace ; la largeur du menu, commune à tous, reste une préférence générale.
  const mode = e.mode; const pose = (x: Partial<Espace>) => m.editer(e.id, (y) => ({ ...y, ...x })); const setMode = (v: Espace["mode"]) => pose({ mode: v });
  const [nav, setNav] = useStored<"full" | "rail" | "hidden">(`obsidia.shell.nav.${environment}`, "full");
  const [navW, setNavW] = useStored("obsidia.shell.navW", 246); const { expW, insW, exp: showExp, ins: showIns } = e; const [organes, setOrganes] = useStored("obsidia.shell.organes", false); const [regler, setRegler] = useState<Depart | null>(null); const [avis, setAvis] = useState<{ text: string; id?: string } | null>(null);
  const [panel, setPanel] = useState<"" | "interventions" | "search" | "recent" | "keys" | "guide" | "chat">("");
  const [launch, setLaunch] = useState<{ p: LaunchPreset; espace: string } | null>(null); const [ask, setAsk] = useState<{ c: AskContext; espace: string } | null>(null);
  const [expEl, setExpEl] = useState<HTMLElement | null>(null); const [insEl, setInsEl] = useState<HTMLElement | null>(null);
  const [uses, setUses] = useState({ explorer: 0, inspector: 0 });
  const [live, setLive] = useState<Pick<LiveData, "telemetry" | "sessions" | "interventions" | "p1" | "error" | "at">>({ sessions: [], interventions: EMPTY, error: "", at: 0 }); const [kinds, setKinds] = useState<Kind[]>([]); const dock = useDock(); const menu = useMenu();
  const watched = useRef(new Map<string, Set<() => void>>()); const socket = useRef<WebSocket | null>(null);
  const [turn, setTurn] = useState(0); const refresh = useCallback(() => { if (!founder || !rust()) setTurn((t) => t + 1); }, [founder]); // l’hôte Rust pousse lui-même les changements
  const useSlot = useCallback((s: "explorer" | "inspector", d: number) => setUses((u) => ({ ...u, [s]: u[s] + d })), []);
  const slots = useMemo(() => ({ explorer: expEl, inspector: insEl, use: useSlot }), [expEl, insEl, useSlot]);
  const label = useRef<Kind[]>([]); label.current = kinds; const [quickErr, setQuickErr] = useState(""); const enReprise = useRef(new Set<string>());
  const actions = useMemo(() => ({ launch: (p: LaunchPreset | undefined, espace: string) => setLaunch({ p: { ...(m.get(espace).dossier && p?.cwd === undefined ? { cwd: m.get(espace).dossier } : {}), ...p }, espace }), ask: (c: AskContext, espace: string) => setAsk({ c, espace }),
    quick: (kind: string, cwd: string, p: (LaunchPreset & { where?: "tab" | "h" | "v"; near?: string }) | undefined, espace: string) => { const { where, near, ...rest } = p || {}; setQuickErr(""); const conv = rest.resume || ""; if (conv && enReprise.current.has(conv)) return; enReprise.current.add(conv); void post<Any>("/api/ws/sessions", { ...rest, kind, cwd, title: rest.title || `${label.current.find((k) => k.id === kind)?.label || kind}${cwd ? ` · ${baseName(cwd)}` : ""}` }).then((r) => { refresh(); m.terminaux.ajouter(espace, r.id, where, near); }).catch(async (e) => {
      // La conversation est déjà ouverte dans Obsidia : on la montre là où elle est, on n’en ouvre pas une seconde.
      const deja = (e as Error).message === "SESSION_ALREADY_OPEN_HERE" && (await get<Any>("/api/ws/sessions").catch(() => null))?.here.find((s: Any) => s.alive && s.native_id === conv); if (!deja) { setQuickErr(why(e)); return; } const chez = m.proprietaire(deja.id)?.id || espace; m.terminaux.afficher(chez, deja.id); if (chez !== espace) m.activer(chez);
    }).finally(() => enReprise.current.delete(conv)); } }), [refresh, m]);
  const reloadKinds = useCallback(() => { if (founder) void get<{ kinds: Kind[] }>(rust() ? "/api/ws/tools" : "/api/ws/sessions").then((r) => setKinds(r.kinds)).catch(() => undefined); }, [founder]); useEffect(reloadKinds, [reloadKinds]);
  const announce = useCallback(() => { if (socket.current?.readyState === 1) socket.current.send(JSON.stringify({ watch: [...watched.current.keys()], every: document.hidden ? 20000 : lite() ? 10000 : 3000 })); }, []);
  const watch = useCallback((p: string, fn: () => void) => { const m = watched.current; const s = m.get(p) || new Set(); s.add(fn); m.set(p, s); announce(); return () => { s.delete(fn); if (!s.size) m.delete(p); announce(); }; }, [announce]);

  useEffect(() => {
    let on = true, timer = 0, tries = 0;
    // Hôte Rust : l'état est poussé par le serveur. Ancien serveur Python : relevé répété, comme avant.
    if (founder && rust()) {
      const open = () => { const w = new WebSocket(`${window.location.protocol === "https:" ? "wss" : "ws"}://${window.location.host}/api/ws/events`); socket.current = w; w.onopen = () => { tries = 0; announce(); }; w.onmessage = (e) => { const m = JSON.parse(e.data as string); if (m.t === "live") setLive({ telemetry: m.d.telemetry, sessions: m.d.sessions, interventions: m.d.interventions, p1: m.d.p1, error: "", at: Date.now() }); else if (m.t === "fs") for (const [p, fns] of watched.current) if (p.replace(/[\\/]+$/, "").toLowerCase() === String(m.p).replace(/[\\/]+$/, "").toLowerCase()) fns.forEach((f) => f()); }; w.onclose = () => { if (!on) return; setLive((l) => ({ ...l, telemetry: undefined, error: "le gestionnaire local ne répond pas, reconnexion…" })); timer = window.setTimeout(open, Math.min(8000, 400 * 2 ** tries++)); }; };
      open(); document.addEventListener("visibilitychange", announce); return () => { on = false; clearTimeout(timer); document.removeEventListener("visibilitychange", announce); socket.current?.close(); };
    }
    const run = async () => {
      try {
        if (founder) { const r = await get<Any>("/api/ws/live"); if (on) setLive({ telemetry: r.telemetry, sessions: r.sessions, interventions: r.interventions, error: "", at: Date.now() }); }
        else { const r = await get<{ items: Any[] }>("/api/client/interventions"); if (on) setLive({ sessions: [], interventions: { action: r.items.filter((i) => i.level === "action").length, alert: 0, info: r.items.filter((i) => i.level === "info").length, latest: r.items }, error: "", at: Date.now() }); }
      } catch (e) { if (on) setLive((l) => ({ ...l, telemetry: undefined, error: why(e) })); }
      if (on) timer = window.setTimeout(run, document.hidden ? 15000 : founder ? 3000 : 15000);
    };
    void run(); return () => { on = false; clearTimeout(timer); };
  }, [founder, turn, announce]);

  // Notifications visibles quand une nouvelle intervention réelle apparaît.
  const known = useRef<Set<string> | null>(null); const [toasts, setToasts] = useState<Any[]>([]);
  useEffect(() => { if (!live.at) return; const ids = live.interventions.latest; if (known.current) { const fresh = ids.filter((i) => i.level !== "info" && !known.current!.has(i.id) && (!i.at || Date.now() / 1000 - i.at < 600)); if (fresh.length) { setToasts((t) => [...fresh, ...t].slice(0, 3)); } } known.current = new Set([...(known.current || []), ...ids.map((i) => i.id as string)]); }, [live.at]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { if (!toasts.length) return; const t = setTimeout(() => setToasts([]), 9000); return () => clearTimeout(t); }, [toasts]);

  useEffect(() => {
    const key = (ev: KeyboardEvent) => {
      const ici = m.ordre().actif; const k = ev.key.toLowerCase();
      if (ev.ctrlKey && !ev.shiftKey && !ev.altKey && k === "k") { ev.preventDefault(); setPanel("search"); }
      else if (founder && ev.ctrlKey && !ev.shiftKey && !ev.altKey && k === "j") { ev.preventDefault(); dock.setOpen(!dock.open); }
      else if (ev.altKey && !ev.ctrlKey && !ev.shiftKey && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) { ev.preventDefault(); m.aller(ici, ev.key === "ArrowLeft" ? -1 : 1); }
      else if (founder && ev.altKey && !ev.ctrlKey && ev.shiftKey && (ev.key === "ArrowLeft" || ev.key === "ArrowRight")) { ev.preventDefault(); const l = m.ordre().ouverts; m.activer(l[(l.indexOf(ici) + (ev.key === "ArrowRight" ? 1 : l.length - 1)) % l.length]); }
      else if (founder && ev.altKey && !ev.ctrlKey && ev.shiftKey && k === "n") { ev.preventDefault(); setRegler({}); }
      else if (founder && ev.altKey && !ev.ctrlKey && ev.shiftKey && k === "d") { ev.preventDefault(); m.panneaux.precedente(ici); }
      else if (ev.altKey && !ev.ctrlKey && k === "w") { ev.preventDefault(); tabs.close(tabs.active); }
      else if (ev.altKey && !ev.ctrlKey && ev.shiftKey && k === "t") { ev.preventDefault(); tabs.reopen(); }
      else if (ev.altKey && !ev.ctrlKey && ["1", "2", "3"].includes(ev.key)) { ev.preventDefault(); setMode((["complet", "travail", "immersif"] as const)[Number(ev.key) - 1]); }
      else if (ev.altKey && !ev.ctrlKey && k === "i") { ev.preventDefault(); setPanel((p) => (p === "interventions" ? "" : "interventions")); }
      else if (ev.altKey && !ev.ctrlKey && (ev.key === "PageDown" || ev.key === "PageUp")) { ev.preventDefault(); const i = tabs.tabs.findIndex((t) => t.id === tabs.active); const n = tabs.tabs.length; tabs.activate(tabs.tabs[(i + (ev.key === "PageDown" ? 1 : n - 1)) % n].id); }
      else if (ev.key === "F1") { ev.preventDefault(); setPanel((p) => (p === "guide" ? "" : "guide")); }
      else if (ev.key === "Escape") setPanel("");
    };
    window.addEventListener("keydown", key); return () => window.removeEventListener("keydown", key);
  });

  // Ctrl+clic et clic du milieu : nouvel onglet de l'espace d'où vient le lien. Alt+clic : à côté. Clic droit : toutes les possibilités.
  const lien = (ev: React.MouseEvent) => { const a = (ev.target as HTMLElement).closest("a"); const href = a?.getAttribute("href") || ""; return href.startsWith("/product/") && !a?.target ? { to: href.slice("/product".length), nom: (a!.querySelector("strong")?.textContent || a!.textContent || "").trim().slice(0, 60) } : null; };
  const aCote = (l: { to: string; nom: string }) => void m.panneaux.ouvrir(e.id, { outil: "page", cle: cleDe(l.to), titre: l.nom || titleOf(l.to), path: l.to, ctx: { ressource: l.to, objet: l.nom || titleOf(l.to), origine: self } });
  const linkTab = (ev: React.MouseEvent) => {
    if (!(ev.button === 1 || (ev.button === 0 && (ev.ctrlKey || (ev.altKey && founder))))) return;
    const l = lien(ev); if (!l) return; ev.preventDefault(); ev.stopPropagation(); if (ev.altKey) aCote(l); else tabs.open(l.to, { newTab: true });
  };
  const menuLien = (ev: React.MouseEvent) => { const l = lien(ev); if (!founder || ev.defaultPrevented || !l) return; menu(ev, [{ title: l.nom || titleOf(l.to) }, { label: "Ouvrir à côté", hint: "Alt clic", run: () => aCote(l) }, { label: "Ouvrir dans un nouvel onglet", hint: "Ctrl clic", run: () => tabs.open(l.to, { newTab: true }) }, { label: "Ouvrir dans un nouvel espace", run: () => m.ouvrir({ nom: l.nom || titleOf(l.to), path: l.to }) }]); };

  const found = locate(tree, path);
  const crumbs: Crumb[] = []; const here = founder ? navOf(path) : ""; const entry = founderNav.find((n) => n.id === here); const space = founder ? spaceOf(path) : undefined; const self = active.title || titleOf(path);
  const parents = founder ? OBJECTS.find(([rx]) => rx.test(pathname))?.[1](pathname, new URLSearchParams(recherche)) : undefined;
  if (parents) crumbs.push(...parents); else if (space && space.home !== path) crumbs.push({ label: space.title, to: space.home }); else if (founder && entry && entry.to !== path) crumbs.push({ label: entry.label, to: entry.to });
  if (!founder && found) found.trail.forEach((n) => crumbs.push({ label: n.label, to: n.to }));
  if (crumbs[crumbs.length - 1]?.label !== self) crumbs.push({ label: self, to: path });

  const navMode = mode === "complet" ? nav : "hidden";
  const canExp = uses.explorer > 0; const canIns = uses.inspector > 0;
  const droite = founder ? panneauVu(e, "droite") : undefined; const bas = founder ? panneauVu(e, "bas") : undefined; const grandD = !!droite && e.grand === droite.id; const grandB = !!bas && e.grand === bas.id;
  const [large, setLarge] = useState(innerWidth); useEffect(() => { const f = () => setLarge(innerWidth); addEventListener("resize", f); return () => removeEventListener("resize", f); }, []);
  // Place manquante : les volets latéraux de la page se retirent le temps du panneau, puis reviennent. Le réglage de l'espace ne change pas.
  // Le travail central garde au moins 420 px : le panneau cède d'abord, sa largeur choisie revient quand la fenêtre s'agrandit.
  const menuL = navMode === "full" ? navW : navMode === "rail" ? 52 : 0; const cote = droite && !e.reduit.droite ? Math.min(e.taille.droite, Math.round(large * 0.62), Math.max(300, large - menuL - 420)) : 0; const reste = large - menuL - cote;
  const mini = cote ? 560 : 300; const expOn = canExp && showExp && mode !== "immersif" && !grandD && reste - expW > mini; const insOn = canIns && showIns && mode !== "immersif" && !grandD && reste - (expOn ? expW : 0) - insW > mini;
  const waiting = live.interventions.action + live.interventions.alert;
  const t = live.telemetry; const running = live.sessions.filter((s) => s.alive);
  const cols = `${navMode === "full" ? `${navW}px 5px` : navMode === "rail" ? "52px 0" : mode === "immersif" && founder ? "56px 0" : "0 0"} ${expOn ? `${expW}px 5px` : "0 0"} ${grandD ? "0" : "minmax(0,1fr)"} ${insOn ? `5px ${insW}px` : "0 0"}${droite ? (e.reduit.droite ? " 0 34px" : grandD ? " 0 minmax(0,1fr)" : large <= 1000 ? " 0 0" : ` 5px ${cote}px`) : " 0 0"}`;
  const gripNav = useDrag(navW, setNavW, 1, 180, 440), gripExp = useDrag(expW, (n) => pose({ expW: n }), 1, 180, 560), gripIns = useDrag(insW, (n) => pose({ insW: n }), -1, 240, 640), gripCote = useDrag(cote, (n) => m.panneaux.taille(e.id, "droite", n), -1, 300, 1400);

  const openGuide = useCallback(() => setPanel("guide"), []); const isLite = lite();
  const display = (ev: React.MouseEvent) => menu(ev, [{ title: "Panneaux" }, { label: `${nav === "full" ? "Réduire" : nav === "rail" ? "Masquer" : "Afficher"} la navigation`, run: () => { setMode("complet"); setNav(nav === "full" ? "rail" : nav === "rail" ? "hidden" : "full"); } }, ...(canExp ? [{ label: showExp ? "Masquer l’explorateur" : "Afficher l’explorateur", run: () => pose({ exp: !showExp }) }] : []), ...(canIns ? [{ label: showIns ? "Masquer les propriétés" : "Afficher les propriétés", run: () => pose({ ins: !showIns }) }] : []), ...(founder ? [{ label: dock.open ? "Masquer les terminaux" : "Afficher les terminaux", hint: "Ctrl J", run: () => dock.setOpen(!dock.open) }] : []),
    ...(founder && e.avant.length ? [{ label: "Disposition précédente", hint: "Alt Maj D", run: () => m.panneaux.precedente(e.id) }] : []), { title: "Disposition" }, { label: "Complète", hint: "Alt 1", disabled: mode === "complet", run: () => setMode("complet") }, { label: "Concentrée : sans navigation", hint: "Alt 2", disabled: mode === "travail", run: () => setMode("travail") }, { label: "Immersive : le contenu seul", hint: "Alt 3", disabled: mode === "immersif", run: () => setMode("immersif") }, { label: "Plein écran", run: () => { if (document.fullscreenElement) void document.exitFullscreen(); else void document.documentElement.requestFullscreen(); } }, "-", { label: isLite ? "Quitter le mode léger" : "Mode léger", hint: "moins de relevés et d’onglets en mémoire", run: () => { localStorage.setItem("obsidia.lite", String(!isLite)); window.location.reload(); } }]);
  const tirer = (h: number, set: (n: number) => void) => (ev: React.PointerEvent) => { ev.preventDefault(); const el = ev.currentTarget; const y = ev.clientY; el.setPointerCapture(ev.pointerId); const mv = (x: Event) => set(h - ((x as PointerEvent).clientY - y)); const up = () => { el.removeEventListener("pointermove", mv); el.removeEventListener("pointerup", up); }; el.addEventListener("pointermove", mv); el.addEventListener("pointerup", up); };
  const hauteurBas = (n: number) => m.panneaux.taille(e.id, "bas", Math.max(140, Math.min(innerHeight - 240, n))); const cwd = useCwd(); const dockOn = founder && dock.open && pathname !== "/terminaux" && !grandB;
  const saisies = useRef(new Set<string>()); const montees = useMontees(e, m, saisies.current); const surface = (x: { target: EventTarget }) => (x.target as HTMLElement).closest?.<HTMLElement>("[data-surface]")?.dataset.surface || "";
  const cles = useRef(new Map<string, { magasin: Magasin; id: string }>()); const chez = (id: string) => { let c = cles.current.get(id); if (!c) cles.current.set(id, (c = { magasin: m, id })); return c; };
  const pages = (zone: Zone) => montees.filter((x) => x.p?.zone === zone).map((x) => <EspaceContext.Provider key={x.id} value={chez(x.e.id)}><PagePanneau p={x.p!} visible={x.visible} /></EspaceContext.Provider>);
  // Activité d'un espace : celle des programmes qu'il a réellement lancés et que le moteur local suit.
  const vie = (x: Espace) => { const l = running.filter((s) => x.sessions.includes(s.id)); return { n: l.length, code: ["WAITING", "WORKING"].find((c) => l.some((s) => s.activity === c)) || l[0]?.activity || "" }; };
  const fermerEspace = (x: Espace) => { const n = vie(x).n; m.fermer(x.id); setAvis({ text: `Espace « ${x.nom} » fermé.${n ? ` ${n} programme${n > 1 ? "s continuent" : " continue"}.` : ""}`, id: x.id }); }; useEffect(() => { if (!avis) return; const t = setTimeout(() => setAvis(null), 9000); return () => clearTimeout(t); }, [avis]);
  const menuEspace = (ev: React.MouseEvent, x: Espace) => menu(ev, [{ title: x.nom }, { label: "Nom, chantier et dossier…", run: () => setRegler({ modifier: x.id }) }, ...(x.projet ? [{ label: `Fiche : ${x.projet.nom}`, run: () => { m.naviguer(x.id, "", x.projet!.to); m.activer(x.id); } }] : []), "-", { label: "Fermer l’espace", hint: "ses programmes continuent", disabled: ordre.ouverts.length < 2, run: () => fermerEspace(x) }]);
  const listeEspaces = (ev: React.MouseEvent) => menu(ev, [{ title: "Espaces ouverts" }, ...ordre.ouverts.map((id) => m.get(id)).map((x): Item => ({ label: x.nom, hint: x.projet?.nom, disabled: x === e, run: () => m.activer(x.id) })), ...(ordre.fermes.length ? [{ title: "Fermés récemment" }, ...ordre.fermes.slice(0, 12).map((id) => m.get(id)).map((x): Item => ({ label: `Rouvrir ${x.nom}`, hint: vie(x).n ? `${vie(x).n} en cours` : undefined, run: () => m.activer(x.id) }))] : []), "-", { label: "Nouvel espace…", hint: "Alt Maj N", run: () => setRegler({}) }]);
  const menuOnglet = (ev: React.MouseEvent, x: Onglet) => { if (!founder) return; menu(ev, [{ label: "Placer à côté", disabled: tabs.tabs.length < 2, run: () => m.panneaux.depuisOnglet(e.id, x.id) }, { label: "Ouvrir dans un nouvel espace", run: () => m.ouvrir({ nom: x.title || titleOf(x.path), path: x.path }) }, { label: "Dupliquer", run: () => tabs.duplicate(x.id) }, "-", { label: "Fermer", hint: "Alt W", run: () => tabs.close(x.id) }, { label: "Fermer les autres", disabled: tabs.tabs.length < 2, run: () => tabs.closeOthers(x.id) }]); };
  const navItem = (n: { id: string; label: string; to: string }, on: boolean) => { const Icon = ICONS[n.id] || Compass; const badge = n.id === "traiter" || n.id === "interventions" ? waiting : n.id === "terminaux" ? running.length : 0; return <li key={n.id}><Link to={n.to} className={on ? "on" : ""} aria-current={on ? "page" : undefined} title={n.label} aria-label={n.label}><Icon size={navMode === "rail" ? 18 : 16} />{navMode === "full" && <span>{n.label}</span>}{badge > 0 && <b className={`ob-badge ${n.id === "terminaux" ? "calm" : ""}`}>{badge}</b>}</Link></li>; };
  const dedans = founderGroups.flatMap((g) => g.items).find((i) => i.sub?.some((x) => x.id === here)); const favorites = marks.items.filter((m) => m.favorite).slice(0, 8);
  return <LiveContext.Provider value={{ ...live, refresh, kinds, reloadKinds, watch }}><ActionsContext.Provider value={actions}><SlotContext.Provider value={slots}>
    <div className={`ob ${mode} ${founder ? "founder" : "client"} ${grandB ? "grand-bas" : ""}`} onClickCapture={linkTab} onAuxClickCapture={linkTab} onContextMenu={menuLien} onInputCapture={(ev) => { const x = surface(ev); if (x) saisies.current.add(x); }} onSubmitCapture={(ev) => saisies.current.delete(surface(ev))} onMouseDownCapture={(ev) => { if (ev.button === 1 && (ev.target as HTMLElement).closest("a")) ev.preventDefault(); }}>
      <header className="ob-top">
        <div className="ob-brand" aria-hidden>O<i>.</i></div>
        <select aria-label="Espace" value={environment} onChange={(e) => setEnvironment(e.target.value as "CLIENT" | "FOUNDER")}><option value="FOUNDER">Obsidia Fondateur</option><option value="CLIENT">P1 Client</option></select>
        {founder ? <div className="ob-espaces" role="tablist" aria-label="Espaces de travail ouverts">{ordre.ouverts.map((id) => m.get(id)).map((x) => { const v = vie(x); return <div key={x.id} role="tab" tabIndex={0} aria-selected={x === e} className={x === e ? "on" : ""} draggable onDragStart={(ev) => ev.dataTransfer.setData("application/x-obsidia-espace", x.id)} onDragOver={(ev) => { if (ev.dataTransfer.types.includes("application/x-obsidia-espace")) ev.preventDefault(); }} onDrop={(ev) => { const id = ev.dataTransfer.getData("application/x-obsidia-espace"); if (id) m.deplacer(id, x.id); }} onClick={() => m.activer(x.id)} onDoubleClick={() => setRegler({ modifier: x.id })} onContextMenu={(ev) => menuEspace(ev, x)} onAuxClick={(ev) => ev.button === 1 && fermerEspace(x)} onKeyDown={(ev) => { if (ev.key === "Enter") m.activer(x.id); }} title={`${x.nom}${x.projet && x.projet.nom !== x.nom ? `, ${x.projet.nom}` : ""}${x.dossier ? `\n${x.dossier}` : ""}\n${v.n ? `${v.n} programme${v.n > 1 ? "s" : ""} en cours${v.code === "WAITING" ? ", vous attend" : v.code === "WORKING" ? ", travaille" : ""}` : "Aucun programme lancé d’ici"}`}>{v.n > 0 && <span className={`ob-dot ${v.code}`} />}<span>{x.nom}</span>{v.n > 1 && <small>{v.n}</small>}{ordre.ouverts.length > 1 && <button type="button" tabIndex={-1} aria-label={`Fermer l’espace ${x.nom}`} onClick={(ev) => { ev.stopPropagation(); fermerEspace(x); }}><X size={12} /></button>}</div>; })}
          <Btn kind="quiet" title="Nouvel espace de travail (Alt Maj N)" onClick={() => setRegler({})}><Plus size={15} /></Btn><Btn kind="quiet" title="Tous les espaces, ouverts et fermés" onClick={listeEspaces}><ChevronDown size={14} /></Btn></div> : <><div className="ob-group"><Btn kind="quiet" title="Navigation : complète, icônes, masquée" onClick={() => { if (mode !== "complet") setMode("complet"); else setNav(nav === "full" ? "rail" : nav === "rail" ? "hidden" : "full"); }}><PanelLeft size={16} /></Btn><Btn kind="quiet" title="Précédent, dans cet espace (Alt+←)" disabled={e.pos === 0} onClick={() => m.aller(e.id, -1)}><ArrowLeft size={16} /></Btn><Btn kind="quiet" title="Suivant, dans cet espace (Alt+→)" disabled={e.pos >= e.hist.length - 1} onClick={() => m.aller(e.id, 1)}><ArrowRight size={16} /></Btn><Btn kind="quiet" title="Pages récentes" onClick={() => setPanel("recent")}><History size={15} /></Btn></div><nav className="ob-crumbs" aria-label="Fil d’Ariane">{crumbs.map((c, i) => <span key={i}>{i > 0 && <i>/</i>}{i === crumbs.length - 1 ? <strong aria-current="page">{c.label}</strong> : c.to ? <Link to={c.to}>{c.label}</Link> : <span>{c.label}</span>}</span>)}</nav></>}
                <button type="button" className="ob-search" onClick={() => setPanel("search")}><Search size={14} /><span>Rechercher</span><kbd>Ctrl K</kbd></button>
        <div className="ob-group"><Btn kind={panel === "guide" ? "on" : "quiet"} title="Guide de cette page et première utilisation (F1)" onClick={() => setPanel(panel === "guide" ? "" : "guide")}><BookOpen size={15} /> Guide</Btn><Btn kind={panel === "interventions" ? "on" : "quiet"} title={founder ? "À traiter : ce qui attend votre réponse (Alt+I)" : "À valider (Alt+I)"} onClick={() => setPanel(panel === "interventions" ? "" : "interventions")}><Bell size={16} />{waiting > 0 && <b className="ob-badge">{waiting}</b>}</Btn><Btn kind="quiet" title="Affichage : panneaux, disposition, mode léger" onClick={display}><SlidersHorizontal size={15} /></Btn></div>
      </header>
      <div className={founder ? "ob-ligne" : "ob-seule"}>{founder && <div className="ob-group"><Btn kind="quiet" title="Navigation : complète, icônes, masquée" onClick={() => { if (mode !== "complet") setMode("complet"); else setNav(nav === "full" ? "rail" : nav === "rail" ? "hidden" : "full"); }}><PanelLeft size={16} /></Btn><Btn kind="quiet" title="Précédent, dans cet espace (Alt+←)" disabled={e.pos === 0} onClick={() => m.aller(e.id, -1)}><ArrowLeft size={16} /></Btn><Btn kind="quiet" title="Suivant, dans cet espace (Alt+→)" disabled={e.pos >= e.hist.length - 1} onClick={() => m.aller(e.id, 1)}><ArrowRight size={16} /></Btn><Btn kind="quiet" title="Pages récentes" onClick={() => setPanel("recent")}><History size={15} /></Btn></div>}<div className="ob-tabs" role="tablist" aria-label="Onglets ouverts">{tabs.tabs.map((x) => { const label = x.title || titleOf(x.path); const s = live.sessions.find((y) => x.path === `/session/obsidia/${y.id}`); return <div key={x.id} role="tab" tabIndex={0} aria-selected={x.id === tabs.active} className={x.id === tabs.active ? "on" : ""} draggable onDragStart={(e) => e.dataTransfer.setData("text/plain", x.id)} onDragOver={(e) => e.preventDefault()} onDrop={(e) => { const id = e.dataTransfer.getData("text/plain"); if (id !== x.id && tabs.tabs.some((y) => y.id === id)) tabs.move(id, x.id); }} onClick={() => tabs.activate(x.id)} onKeyDown={(e) => { if (e.key === "Enter") tabs.activate(x.id); if (e.key === "Delete") tabs.close(x.id); }} onAuxClick={(e) => e.button === 1 && tabs.close(x.id)} onDoubleClick={() => tabs.duplicate(x.id)} onContextMenu={(ev) => menuOnglet(ev, x)} title={`${label}\nFermer l’onglet n’arrête pas la session.`}>{s && <span className={`ob-dot ${s.activity}`} />}<span>{label}</span><button type="button" tabIndex={-1} aria-label={`Fermer ${label}`} onClick={(e) => { e.stopPropagation(); tabs.close(x.id); }}><X size={12} /></button></div>; })}
        <Btn kind="quiet" title="Nouvel onglet" onClick={() => tabs.open(founder ? "/accueil" : "/", { newTab: true })}><Plus size={14} /></Btn></div></div>
      {founder && mode !== "immersif" && <div className="ob-ctx"><nav className="ob-crumbs" aria-label="Fil d’Ariane">{crumbs.map((c, i) => <span key={i}>{i > 0 && <i>/</i>}{i === crumbs.length - 1 ? <strong aria-current="page">{c.label}</strong> : c.to ? <Link to={c.to}>{c.label}</Link> : <span>{c.label}</span>}</span>)}</nav>{e.projet && e.projet.to !== path && <Link className="ob-chip" to={e.projet.to} title="Chantier de cet espace">{e.projet.nom}</Link>}{e.dossier && <Link className="ob-chip" to={`/fichiers?chemin=${encodeURIComponent(e.dossier)}`} title={`Dossier de cet espace : ${e.dossier}`}>{baseName(e.dossier)}</Link>}{e.dossier && <PuceDepot key={e.id} />}<Link className="ob-btn quiet" to="/discussion" title="Poser une question : vous choisissez à qui"><MessageSquare size={14} /> Demander</Link><BoutonCote erreur={setQuickErr} /></div>}
      {!founder && <DemoBanner />}
      <div className="ob-body" style={{ gridTemplateColumns: cols }}>
        <aside className={`ob-nav ${navMode}`} aria-label="Navigation principale">{founder && (navMode === "full" || navMode === "rail") && <>{founderGroups.map((g) => <section key={g.label || "_"} className="ob-navgroup">{navMode === "full" && g.label && <h3>{g.label}</h3>}<ul className={navMode === "rail" ? "ob-rail" : "ob-main-nav"}>{g.items.map((n) => (n.sub && navMode === "full" ? <li key={n.id} className="ob-pli"><ul>{navItem(n, false)}</ul><button type="button" aria-expanded={organes || dedans === n} title={organes ? "Replier les organes" : "Voir les organes"} onClick={() => setOrganes(!organes)}>{organes || dedans === n ? <ChevronDown size={14} /> : <ChevronRight size={14} />}</button>{(organes || dedans === n) && <ul className="ob-sous">{n.sub.map((x) => navItem(x, here === x.id))}</ul>}</li> : navItem(n, here === n.id || dedans === n)))}</ul></section>)}{navMode === "full" && favorites.length > 0 && <div className="ob-favs"><h3>Favoris</h3>{favorites.map((m) => <Link key={m.ref} to={m.path}>{m.label}</Link>)}</div>}</>}
          {!founder && (navMode === "full" || navMode === "rail") && <>{[clientTree, clientMore].map((part, k) => <section key={k} className="ob-navgroup"><ul className={navMode === "rail" ? "ob-rail" : "ob-main-nav"}>{part.map((n) => navItem({ id: n.id, label: n.label, to: n.to! }, found?.node.id === n.id || !!found?.trail.some((x) => x.id === n.id) || n.to === path))}</ul></section>)}{navMode === "full" && favorites.length > 0 && <div className="ob-favs"><h3>Favoris</h3>{favorites.map((m) => <Link key={m.ref} to={m.path}>{m.label}</Link>)}</div>}</>}
          {navMode === "hidden" && mode === "immersif" && founder && <div className="ob-rail sessions" aria-label="Sessions actives">{running.map((s) => <Link key={s.id} to={`/session/obsidia/${s.id}`} title={`${s.title} · ${s.label}`} className={path.startsWith(`/session/obsidia/${s.id}`) ? "on" : ""}><span className={`ob-dot ${s.activity}`} />{s.label.slice(0, 2)}</Link>)}<button type="button" title="Lancer une session" onClick={() => actions.launch({}, e.id)}><Plus size={16} /></button><button type="button" title="Quitter le mode immersif" onClick={() => setMode("complet")}><Maximize2 size={15} /></button></div>}</aside>
        {navMode === "full" ? <div {...gripNav} aria-label="Largeur de la navigation" /> : <span />}
        <aside className="ob-side" aria-label="Explorateur contextuel" ref={setExpEl} hidden={!expOn} />{expOn && <div {...gripExp} className="ob-grip ob-grip-exp" aria-label="Largeur de l’explorateur" />}
        <main className="ob-main">{montees.filter((x) => x.o).map((x) => <EspaceContext.Provider key={x.id} value={chez(x.e.id)}><PageOnglet t={x.o!} visible={x.visible} guide={openGuide} /></EspaceContext.Provider>)}</main>
        {insOn && <div {...gripIns} className="ob-grip ob-grip-ins" aria-label="Largeur de l’inspecteur" />}<aside className="ob-side ins" aria-label="Inspecteur" ref={setInsEl} hidden={!insOn} />
        {founder && droite && !e.reduit.droite && !grandD && large > 1000 && <div {...gripCote} className="ob-grip ob-grip-cote" aria-label="Largeur du panneau" />}{founder && <aside className={`ob-cote ${e.reduit.droite ? "mince" : ""}`} aria-label="À côté" hidden={!droite}><ZonePanneaux zone="droite">{pages("droite")}</ZonePanneaux></aside>}
      </div>
      {founder && <section className={`ob-bas ${e.reduit.bas ? "reduit" : ""}`} style={grandB || e.reduit.bas ? undefined : { height: e.taille.bas }} aria-label="Sous le travail" hidden={!bas}>{!e.reduit.bas && !grandB && <div className="ob-dock-grip" role="separator" aria-orientation="horizontal" tabIndex={0} aria-label="Hauteur du panneau" aria-valuenow={e.taille.bas} onPointerDown={tirer(e.taille.bas, hauteurBas)} onKeyDown={(ev) => { if (ev.key === "ArrowUp" || ev.key === "ArrowDown") { ev.preventDefault(); hauteurBas(e.taille.bas + (ev.key === "ArrowUp" ? 24 : -24)); } }} />}<ZonePanneaux zone="bas">{pages("bas")}</ZonePanneaux></section>}
      {founder && quickErr && <div className="ob-quickerr"><Note tone="error">Demande impossible : {quickErr} <button type="button" className="ob-btn quiet" onClick={() => setQuickErr("")}>Fermer</button></Note></div>}
      {dockOn && <section className="ob-dock" style={{ height: dock.height }} aria-label="Terminaux"><div className="ob-dock-grip" role="separator" aria-orientation="horizontal" tabIndex={0} aria-label="Hauteur des terminaux" aria-valuenow={dock.height} onPointerDown={tirer(dock.height, dock.setHeight)} onKeyDown={(e) => { if (e.key === "ArrowUp" || e.key === "ArrowDown") { e.preventDefault(); dock.setHeight(dock.height + (e.key === "ArrowUp" ? 24 : -24)); } }} /><TermSpace key={e.id} cwd={cwd} /></section>}
      <footer className="ob-status"><span className={live.error ? "bad" : "ok"}>{live.error ? `Serveur : ${live.error}` : live.at ? "Serveur relié" : "Connexion…"}</span>{founder && <><button type="button" className={dock.open ? "on" : ""} title="Zone de terminaux (Ctrl J)" onClick={() => dock.setOpen(!dock.open)}>Terminaux ({running.length})</button><div className="ob-meters" title={live.error || "Mesures de la machine locale"}><Link to="/systeme/performances">{([["CPU", t?.cpu_percent], ["RAM", t?.memory?.percent], ["GPU", t?.gpu?.observable ? t.gpu.percent : null]] as Array<[string, number | null | undefined]>).map(([k, v]) => <span key={k} className={(v || 0) > 90 ? "hot" : ""}>{k} <b>{v == null ? "?" : `${Math.round(v)} %`}</b></span>)}</Link></div>{rust() && <span title="Le service P1 démarre seulement quand une page en a besoin">Service P1 : {({ RUNNING: "en marche", STOPPED: "en veille", STARTING: "démarrage" } as Record<string, string>)[live.p1 || ""] || "état inconnu"}</span>}</>}<span className="ob-right">{founder ? "KX108 est seule autorité de décision. Exécution réelle : HOLD." : "Aucune action réelle n’est exécutée sans décision de l’autorité."}</span>{founder && <Link to="/preferences" title={`Interface ${UI.release} ${UI.commit}${ver.h.data ? `, gestionnaire ${ver.h.data.release || ver.h.data.version} ${ver.h.data.commit || ""}` : ""}`} className={ver.same ? "" : "bad"}>{UI.release}{ver.same ? "" : " : versions différentes"}</Link>}<button type="button" onClick={() => setPanel("keys")}>Raccourcis</button></footer>
      {panel === "interventions" && <Tiroir label="À traiter"><header><h2>{founder ? "À traiter" : "À valider"}</h2><Btn kind="quiet" onClick={() => setPanel("")}>Fermer</Btn></header><Escale titleOf={titleOf}><InterventionList compact onGo={() => setPanel("")} /></Escale></Tiroir>}
      {panel === "guide" && <GuidePanel key={path.split("?")[0]} path={path} onClose={() => setPanel("")} ask={founder ? undefined : () => setPanel("chat")} />}
      {panel === "search" && <SearchPanel founder={founder} tree={founder ? tree : [...tree, ...clientMore]} onClose={() => setPanel("")} />}
      {panel === "recent" && <Modal title="Pages récentes" onClose={() => setPanel("")}><ul className="ob-list">{tabs.recent.map((r) => <li key={r.path}><button type="button" onClick={() => { setPanel(""); tabs.open(r.path); }}><strong>{titleOf(r.path)}</strong><small>{ago(r.at)} · {decodeURIComponent(r.path)}</small></button></li>)}</ul></Modal>}
      {panel === "keys" && <Modal title="Raccourcis" onClose={() => setPanel("")}><dl className="ob-props">{[["Rechercher", "Ctrl K"], ["Précédent, suivant", "Alt ← / Alt → ou boutons latéraux de la souris"], ["Onglet suivant, précédent", "Alt Page suivante / Alt Page précédente"], ["Fermer l’onglet", "Alt W ou clic du milieu"], ["Rouvrir un onglet fermé", "Alt Maj T"], ["Ouvrir dans un nouvel onglet", "Ctrl clic ou clic du milieu"], ...(founder ? [["Ouvrir à côté", "Alt clic, ou clic droit sur un lien"], ["Nouvel espace de travail", "Alt Maj N"], ["Espace suivant, précédent", "Alt Maj → / Alt Maj ←"], ["Disposition précédente", "Alt Maj D"]] : []), ["Complète, concentrée, immersive", "Alt 1, 2, 3"], ["À traiter", "Alt I"], ["Guide", "F1"], ["Zone de terminaux", "Ctrl J"], ["Fichiers : parent, renommer, corbeille", "Alt ↑, F2, Suppr"], ["Copier dans le terminal", "Ctrl C avec une sélection"], ["Redimensionner un panneau", "Glisser le bord, ou flèches au clavier"]].map(([a, b]) => <div key={a}><dt>{a}</dt><dd>{b}</dd></div>)}</dl></Modal>}
      {toasts.length > 0 && <div className="ob-toasts" role="status"><Escale titleOf={titleOf}>{toasts.map((x) => { const d = founder ? m.concerne(x) : undefined; return <Link key={x.id} to={x.target} title={founder ? "S’ouvre à côté : votre travail reste en place" : undefined} onClick={() => setToasts([])}><strong>{x.title}</strong><small>{[d && d !== e ? `Espace « ${d.nom} »` : "", x.source].filter(Boolean).join(" · ")}</small></Link>; })}</Escale></div>}
      {avis && <div className="ob-toasts" role="status"><div className="ob-avis"><span>{avis.text}</span>{avis.id && <Btn onClick={() => { m.activer(avis.id!); setAvis(null); }}>Rouvrir</Btn>}</div></div>}{regler && <EspaceDialog depart={regler} onClose={() => setRegler(null)} />}
      {launch && <EspaceContext.Provider value={chez(launch.espace)}><LaunchDialog preset={launch.p} onClose={() => setLaunch(null)} /></EspaceContext.Provider>}{ask && <EspaceContext.Provider value={chez(ask.espace)}><AskDialog context={ask.c} onClose={() => setAsk(null)} /></EspaceContext.Provider>}
      {panel === "chat" && <GuideChat environment={environment} page={titleOf(path)} onExit={() => setPanel("")} />}
    </div>
  </SlotContext.Provider></ActionsContext.Provider></LiveContext.Provider>;
}
export const ACTIVITY: Record<string, string> = { WORKING: "travaille", WAITING: "vous attend", IDLE: "attend un message", QUIET: "calme", PAUSED: "suspendue", ENDED: "terminée" };
