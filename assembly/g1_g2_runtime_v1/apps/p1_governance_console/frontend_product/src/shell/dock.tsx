import { createContext, useCallback, useContext, useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { ChevronDown, Columns2, ExternalLink, Info, Maximize2, Minimize2, Plus, Rows2, Search, Square, X } from "lucide-react";
import { type Any, api, baseName, get, post, q, useStored, when, why } from "../shared/api";
import { Btn, Empty, Modal, Note } from "../shared/ui";
import { type Item, useMenu } from "../shared/menu";
import { rust } from "../shared/runtime";
import { LiveTerminal } from "../features/terminal";
import { useActions, useLive } from "./live";

/** Disposition des terminaux. Elle ne contient que des identifiants : fermer un panneau n'arrête jamais un processus. */
type Pane = { s: string } | { d: "h" | "v"; a: Pane; b: Pane; r: number };
type Tab = { id: string; root: Pane };
type Layout = { tabs: Tab[]; active: string; open: boolean; height: number };
type Dock = Layout & { add: (sid: string, where?: "tab" | "h" | "v", near?: string) => void; hide: (sid: string) => void; focus: (sid: string) => void; activate: (id: string) => void; setOpen: (v: boolean) => void; setHeight: (n: number) => void; ratio: (sid: string, r: number) => void; detach: (sid: string) => void; has: (sid: string) => boolean; visible: (sid: string) => boolean; focused: string; setFocused: (s: string) => void; max: string; setMax: (s: string) => void };
const Ctx = createContext<Dock | null>(null);
export const useDock = () => { const d = useContext(Ctx); if (!d) throw new Error("Dock unavailable"); return d; };

const leaves = (p: Pane): string[] => ("s" in p ? [p.s] : [...leaves(p.a), ...leaves(p.b)]);
const without = (p: Pane, sid: string): Pane | null => { if ("s" in p) return p.s === sid ? null : p; const a = without(p.a, sid), b = without(p.b, sid); return a && b ? { ...p, a, b } : a || b; };
const split = (p: Pane, near: string, sid: string, d: "h" | "v"): Pane => ("s" in p ? (p.s === near ? { d, a: p, b: { s: sid }, r: 50 } : p) : { ...p, a: split(p.a, near, sid, d), b: split(p.b, near, sid, d) });
const setR = (p: Pane, first: string, r: number): Pane => ("s" in p ? p : `${leaves(p.a)[0]}|${leaves(p.b)[0]}` === first ? { ...p, r } : { ...p, a: setR(p.a, first, r), b: setR(p.b, first, r) });
const CHANNEL = "obsidia.terminaux";

export function DockProvider({ children }: { children: React.ReactNode }) {
  const [l, set] = useStored<Layout>("obsidia.dock", { tabs: [], active: "", open: false, height: 300 }); const ref = useRef(l); ref.current = l;
  const [focused, setFocused] = useState(""); const [max, setMax] = useState("");
  const put = useCallback((f: (l: Layout) => Layout) => { const n = f(ref.current); ref.current = n; set(n); }, []); // eslint-disable-line react-hooks/exhaustive-deps
  const drop = (l: Layout, sid: string): Layout => { const tabs = l.tabs.map((t) => ({ ...t, root: without(t.root, sid) })).filter((t): t is Tab => !!t.root); return { ...l, tabs, active: tabs.some((t) => t.id === l.active) ? l.active : tabs[tabs.length - 1]?.id || "" }; };
  const d = useMemo(() => ({
    add: (sid: string, where: "tab" | "h" | "v" = "tab", near = "") => { setFocused(sid); setMax(""); put((l0) => { const l = drop(l0, sid); const host = l.tabs.find((t) => leaves(t.root).includes(near)) || l.tabs.find((t) => t.id === l.active); if (where !== "tab" && host) { const at = leaves(host.root).includes(near) ? near : leaves(host.root).slice(-1)[0]; return { ...l, open: true, active: host.id, tabs: l.tabs.map((t) => (t.id === host.id ? { ...t, root: split(t.root, at, sid, where) } : t)) }; } const t = { id: `t${sid}`, root: { s: sid } as Pane }; return { ...l, open: true, tabs: [...l.tabs, t], active: t.id }; }); },
    hide: (sid: string) => { setMax(""); put((l) => drop(l, sid)); }, activate: (id: string) => { setMax(""); put((l) => ({ ...l, active: id, open: true })); }, setOpen: (v: boolean) => put((l) => ({ ...l, open: v })), setHeight: (n: number) => put((l) => ({ ...l, height: Math.max(120, Math.min(innerHeight - 220, n)) })),
    ratio: (key: string, r: number) => put((l) => ({ ...l, tabs: l.tabs.map((t) => ({ ...t, root: setR(t.root, key, Math.max(12, Math.min(88, r))) })) })), has: (sid: string) => ref.current.tabs.some((t) => leaves(t.root).includes(sid)), visible: (sid: string) => ref.current.open && ref.current.tabs.some((t) => t.id === ref.current.active && leaves(t.root).includes(sid)),
  }), [put]);
  const focus = useCallback((sid: string) => { const t = ref.current.tabs.find((t) => leaves(t.root).includes(sid)); if (t) { setFocused(sid); d.activate(t.id); } else d.add(sid); }, [d]);
  const detach = useCallback((sid: string) => { if (window.open(`/product/detache/${sid}`, `obsidia-${sid}`, "popup,width=980,height=640")) d.hide(sid); }, [d]);
  useEffect(() => { const c = new BroadcastChannel(CHANNEL); c.onmessage = (e) => { if (e.data?.attach) d.add(e.data.attach); }; return () => c.close(); }, [d]);
  return <Ctx.Provider value={{ ...l, ...d, focus, detach, focused, setFocused, max, setMax }}>{children}</Ctx.Provider>;
}

/** Outils réellement présents, pour ouvrir quelque chose dans un dossier. */
export function useToolItems() { const { kinds } = useLive(); const { quick, launch } = useActions(); return (cwd: string, o: { where?: "tab" | "h" | "v"; near?: string } = {}, suffix = "", short?: (e: { clientX: number; clientY: number }, all: Item[]) => void): Item[] => { const go = (k: Any): Item => ({ label: `${k.label}${suffix}`, run: () => (["ollama", "ssh"].includes(k.id) ? launch({ kind: k.id, cwd }) : quick(k.id, cwd, o)) }); const here = kinds.filter((k) => k.present); if (!here.length) return [{ label: "Recherche des outils installés…", disabled: true }]; if (short) return [...["powershell", "claude", "codex", "agy"].map((id) => here.find((k) => k.id === id)).filter((k): k is Any & (typeof here)[number] => !!k).map(go), { label: "Autre terminal ou agent ici…", at: (e: { clientX: number; clientY: number }) => short(e, all()) }]; return all(); function all(): Item[] { return [...here.filter((k) => !k.agent).map(go), "-", ...here.filter((k) => k.agent).map(go), "-", { label: "Autre réglage…", hint: "permissions, modèle, consigne", run: () => launch({ cwd }) }]; } }; }

function Leaf({ sid }: { sid: string }) {
  const live = useLive(); const dock = useDock(); const { launch } = useActions(); const menu = useMenu(); const tools = useToolItems(); const [old, setOld] = useState<Any>(); const [ask, setAsk] = useState(false); const [err, setErr] = useState("");
  const now = live.sessions.find((x) => x.id === sid); const s: Any | undefined = now || old;
  useEffect(() => { if (!now) void get<Any>(`/api/ws/sessions/here/${sid}`).then(setOld).catch((e) => setErr(why(e))); }, [sid, !now]); // eslint-disable-line react-hooks/exhaustive-deps
  const act = (a: string) => void post(`/api/ws/sessions/here/${sid}/${a}`, {}).then(() => live.refresh()).catch((e) => setErr(why(e)));
  const splitMenu = (e: React.MouseEvent, where: "h" | "v") => menu(e, [{ title: where === "h" ? "Fractionner à droite avec" : "Fractionner en bas avec" }, ...tools(s?.cwd || "", { where, near: sid })]);
  return <section className={`ob-leaf ${dock.focused === sid ? "on" : ""}`} onMouseDownCapture={() => dock.focused !== sid && dock.setFocused(sid)} aria-label={s?.title || "Terminal"}>
    <header onDoubleClick={() => dock.setMax(dock.max ? "" : sid)}><span className={`ob-dot ${s?.activity || ""}`} /><strong title={s?.title}>{s?.title || sid}</strong>{s && <small title={s.cwd}>{s.activity === "WAITING" ? "vous attend" : s.alive ? s.label : "terminée"} · {baseName(s.cwd)}</small>}<span className="ob-leaf-tools">
      {s?.alive && <><button type="button" title="Fractionner à droite" onClick={(e) => splitMenu(e, "h")}><Columns2 size={14} /></button><button type="button" title="Fractionner en bas" onClick={(e) => splitMenu(e, "v")}><Rows2 size={14} /></button></>}
      <button type="button" title={dock.max === sid ? "Rétablir" : "Agrandir"} onClick={() => dock.setMax(dock.max === sid ? "" : sid)}>{dock.max === sid ? <Minimize2 size={14} /> : <Maximize2 size={14} />}</button>
      {s?.alive && <button type="button" title="Détacher dans une fenêtre" onClick={() => dock.detach(sid)}><ExternalLink size={14} /></button>}<Link title="Fiche : historique, fichiers, Git, projet" to={`/session/obsidia/${sid}`}><Info size={14} /></Link>
      {s?.alive && <button type="button" title="Arrêter le programme" onClick={() => setAsk(true)}><Square size={13} /></button>}<button type="button" title={s?.alive ? "Masquer le panneau (le programme continue)" : "Fermer le panneau"} onClick={() => dock.hide(sid)}><X size={14} /></button></span></header>
    {err && <Note tone="error">{err}</Note>}<LiveTerminal sid={sid} alive={!!s?.alive || !s} focused={dock.focused === sid} onEnd={live.refresh} />
    {s && !s.alive && <footer><Btn onClick={() => dock.hide(sid)}>Fermer</Btn>{s.can?.resume ? <Btn kind="primary" onClick={() => { dock.hide(sid); launch({ kind: s.kind, resume: s.native_id, cwd: s.cwd, title: s.title, project_id: s.project_id }); }}>Reprendre la conversation</Btn> : <Btn onClick={() => { dock.hide(sid); launch({ kind: s.kind, cwd: s.cwd }); }}>Relancer</Btn>}</footer>}
    {ask && <Modal title="Arrêter le programme" onClose={() => setAsk(false)}><p>{s?.label} et ses sous-processus lancés ici seront arrêtés. Pour seulement libérer l’écran, masquez le panneau.</p><div className="ob-actions"><Btn onClick={() => setAsk(false)}>Annuler</Btn><Btn kind="danger" onClick={() => { setAsk(false); act("stop"); }}>Arrêter</Btn></div></Modal>}</section>;
}
function Split({ p }: { p: Pane }) {
  const dock = useDock(); const box = useRef<HTMLDivElement>(null); if ("s" in p) return <Leaf key={p.s} sid={p.s} />; const h = p.d === "h"; const key = `${leaves(p.a)[0]}|${leaves(p.b)[0]}`;
  const drag = (e: React.PointerEvent) => { e.preventDefault(); const el = e.currentTarget; const r = box.current!.getBoundingClientRect(); el.setPointerCapture(e.pointerId); const mv = (m: Event) => { const x = m as PointerEvent; dock.ratio(key, h ? ((x.clientX - r.left) / r.width) * 100 : ((x.clientY - r.top) / r.height) * 100); }; const up = () => { el.removeEventListener("pointermove", mv); el.removeEventListener("pointerup", up); }; el.addEventListener("pointermove", mv); el.addEventListener("pointerup", up); };
  const t = `minmax(0,${p.r}fr) 5px minmax(0,${100 - p.r}fr)`;
  return <div ref={box} className="ob-splitbox" style={h ? { gridTemplateColumns: t } : { gridTemplateRows: t }}><Split p={p.a} /><div className={`ob-split-grip ${h ? "h" : "v"}`} role="separator" tabIndex={0} aria-label="Répartition des panneaux" aria-valuenow={Math.round(p.r)} onPointerDown={drag} onKeyDown={(e) => { const n = ({ ArrowLeft: -4, ArrowUp: -4, ArrowRight: 4, ArrowDown: 4 } as Record<string, number>)[e.key]; if (n) { e.preventDefault(); dock.ratio(key, p.r + n); } }} /><Split p={p.b} /></div>;
}

/** Zone de terminaux : la même en bas de chaque page et en pleine page dans « Terminaux ». */
export function TermSpace({ page, cwd }: { page?: boolean; cwd: string }) {
  const live = useLive(); const dock = useDock(); const menu = useMenu(); const tools = useToolItems(); const [find, setFind] = useState(false); const running = live.sessions.filter((s) => s.alive); const loose = running.filter((s) => !dock.has(s.id)); const tab = dock.tabs.find((t) => t.id === dock.active); const name = (t: Tab) => leaves(t.root).map((s) => live.sessions.find((x) => x.id === s)?.title || "terminée").join(" | ");
  const near = tab && leaves(tab.root).includes(dock.focused) ? dock.focused : "";
  return <div className={`ob-terms ${page ? "page" : ""}`}><div className="ob-terms-bar" role="tablist" aria-label="Terminaux">
    {dock.tabs.map((t) => { const ids = leaves(t.root); const w = ids.map((i) => live.sessions.find((x) => x.id === i)?.activity); return <button key={t.id} type="button" role="tab" aria-selected={t.id === dock.active} className={t.id === dock.active ? "on" : ""} title={name(t)} onClick={() => dock.activate(t.id)}><span className={`ob-dot ${w.includes("WAITING") ? "WAITING" : w.find(Boolean) || ""}`} /><span>{name(t)}</span></button>; })}
    <Btn kind="quiet" title="Ouvrir un terminal ou un agent" disabled={!live.kinds.length} onClick={(e) => menu(e, [{ title: cwd ? `Ouvrir dans ${baseName(cwd)}` : "Ouvrir dans le dossier personnel" }, ...tools(cwd)])}><Plus size={14} /> Ouvrir</Btn>
    {loose.length > 0 && <Btn kind="quiet" title="Sessions en cours sans panneau" onClick={(e) => menu(e, [{ title: "Afficher de nouveau" }, ...loose.map((s) => ({ label: s.title, hint: s.label, run: () => dock.add(s.id) }))])}>{loose.length} masquée(s) <ChevronDown size={13} /></Btn>}
    <span className="ob-grow" />{rust() && <Btn kind="quiet" title="Chercher dans l’historique des terminaux" onClick={() => setFind(true)}><Search size={14} /></Btn>}{!page && <><Link className="ob-btn quiet" to="/terminaux" title="Terminaux en pleine page"><Maximize2 size={14} /></Link><Btn kind="quiet" title="Masquer la zone (Ctrl J)" onClick={() => dock.setOpen(false)}><ChevronDown size={15} /></Btn></>}</div>
    <div className="ob-terms-body">{dock.max && dock.has(dock.max) ? <Leaf key={dock.max} sid={dock.max} /> : tab ? <Split p={tab.root} /> : <Welcome cwd={cwd} />}</div>
    {find && <FindHistory sid={near} onClose={() => setFind(false)} onGo={(s) => { setFind(false); dock.focus(s); }} />}</div>;
}
function Welcome({ cwd }: { cwd: string }) { const { kinds } = useLive(); const { quick, launch } = useActions(); return <div className="ob-welcome"><p>Ouvrir dans <strong>{cwd || "votre dossier personnel"}</strong></p><div className="ob-tiles">{kinds.filter((k) => k.present).map((k) => <button key={k.id} type="button" title={k.path} onClick={() => (["ollama", "ssh"].includes(k.id) ? launch({ kind: k.id, cwd }) : quick(k.id, cwd))}><strong>{k.label}</strong><small>{k.agent ? "agent" : "terminal"}</small></button>)}</div>{!kinds.length && <Empty>Recherche des outils installés…</Empty>}</div>; }

function FindHistory({ sid, onClose, onGo }: { sid: string; onClose: () => void; onGo: (s: string) => void }) {
  const [text, setText] = useState(""); const [only, setOnly] = useState(false); const [r, setR] = useState<Any>(); const [err, setErr] = useState("");
  const go = async (e: React.FormEvent) => { e.preventDefault(); try { setErr(""); setR(await get(only && sid ? `/api/ws/sessions/here/${sid}/find?q=${q(text)}` : `/api/ws/sessions/find?q=${q(text)}`)); } catch (x) { setErr(why(x)); } };
  return <Modal wide title="Chercher dans l’historique des terminaux" onClose={onClose}><form className="ob-inline" onSubmit={(e) => void go(e)}><input autoFocus type="search" aria-label="Texte cherché" placeholder="Au moins deux caractères, puis Entrée" value={text} onChange={(e) => setText(e.target.value)} />{sid && <label className="ob-check"><input type="checkbox" checked={only} onChange={(e) => setOnly(e.target.checked)} /> Terminal sélectionné seulement</label>}</form>{err && <Note tone="error">{err}</Note>}{r && !r.complete && <Note tone="warn">Recherche arrêtée à sa limite : précisez le texte.</Note>}{r && (r.items.length ? <ul className="ob-list ob-found">{r.items.map((x: Any, i: number) => <li key={i}><button type="button" onClick={() => onGo(x.id)}><strong>{x.title} · ligne {x.line}</strong><small><code>{x.text}</code></small></button></li>)}</ul> : <Empty>Aucun résultat.</Empty>)}</Modal>;
}

/** Fenêtre détachée : un second affichage du même processus. */
export function DetachedTerminal({ sid }: { sid: string }) {
  const [s, setS] = useState<Any>(); const [err, setErr] = useState(""); useEffect(() => { let on = true; const f = () => void api<Any>(`/api/ws/sessions/here/${sid}`).then((x) => { if (on) { setS(x); setErr(""); document.title = `${x.title} · Obsidia`; } }).catch((e) => on && setErr(why(e))); f(); const t = setInterval(f, 4000); return () => { on = false; clearInterval(t); }; }, [sid]);
  const back = () => { const c = new BroadcastChannel(CHANNEL); c.postMessage({ attach: sid }); setTimeout(() => { c.close(); window.close(); }, 80); };
  return <div className="ob ob-detached"><section className="ob-leaf on"><header><span className={`ob-dot ${s?.activity || ""}`} /><strong>{s?.title || "Terminal"}</strong><small>{s ? `${s.label} · ${s.cwd} · ouvert ${when(s.created_at)}` : ""}</small><span className="ob-leaf-tools"><button type="button" onClick={back} title="Remettre dans la fenêtre principale d’Obsidia">Rattacher</button></span></header>{err && <Note tone="error">{err}</Note>}<LiveTerminal sid={sid} alive={!!s?.alive || !s} focused /></section></div>;
}
