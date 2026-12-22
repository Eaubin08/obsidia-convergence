import { Link } from "react-router-dom";
import { ago, type Any, baseName, bytes, q, usePoll, useStored } from "../shared/api";
import { Btn, Empty, Head, Note, State } from "../shared/ui";
import { rust } from "../shared/runtime";
import { useActions, useLive } from "../shell/live";
import { TermSpace, useDock } from "../shell/dock";
import { useTabs } from "../shell/tabs";
import { ACTIVITY } from "../shell/Shell";
import { founderNav, founderTree } from "../workspaces/founder/tree";
import type { Node } from "../workspaces/tree";
import { recentFolders } from "./explorer";
import { TOOL } from "./session";

/** Accueil : reprendre le travail. Rien ici ne réveille le service P1. */
export function HomePage() {
  const live = useLive(); const dock = useDock(); const { quick, launch } = useActions(); const s = usePoll<Any>("/api/ws/sessions", 20000); const r = usePoll<Any>("/api/ws/files/roots", 60000); const p = usePoll<Any>("/api/ws/projects");
  const running = live.sessions.filter((x) => x.alive); const recent: Any[] = (s.data?.observed || []).filter((x: Any) => !x.parent_id).slice(0, 7); const folders: Any[] = (r.data?.folders || []).filter((x: Any) => x.exists); const disks: Any[] = r.data?.disks || []; const last = recentFolders().slice(0, 6); const wait = live.interventions.latest.filter((i) => i.level !== "info"); const cwd = last[0] || "";
  return <><Head title="Accueil" /><div className="ob-dash">
    <section className="wide"><h2>Ouvrir{cwd && <> dans <Link to={`/fichiers?chemin=${q(cwd)}`}>{baseName(cwd)}</Link></>}</h2><div className="ob-tiles">{live.kinds.filter((k) => k.present && ["connu", "déclaré", undefined].includes(k.origin)).map((k) => <button key={k.id} type="button" title={k.path} onClick={() => (["ollama", "ssh"].includes(k.id) ? launch({ kind: k.id, cwd }) : quick(k.id, cwd))}><strong>{k.label}</strong><small>{k.agent ? "agent" : "terminal"}</small></button>)}</div>{!live.kinds.length && <Empty>Recherche des outils installés…</Empty>}</section>
    {wait.length > 0 && <section className="wide"><h2>Vous attend</h2><ul className="ob-list">{wait.map((i) => <li key={i.id}><Link to={i.target}><strong><span className="ob-dot WAITING" />{i.title}</strong><small>{i.source} · {ago(i.at)}</small></Link></li>)}</ul><Link to="/interventions">Tout voir dans Demander</Link></section>}
    <section><h2>Ordinateur</h2><State s={r} what="Ordinateur" /><ul className="ob-list tight">{folders.map((f) => <li key={f.key}><Link to={`/fichiers?chemin=${q(f.path)}`}><strong>{f.label}</strong></Link></li>)}{disks.map((d) => <li key={d.mount}><Link to={`/fichiers?chemin=${q(d.mount)}`}><strong>{d.label || "Disque"} ({d.mount.slice(0, 2)})</strong><small>{d.observable ? `${bytes(d.free)} libres sur ${bytes(d.total)}` : "non lisible"}</small></Link></li>)}</ul></section>
    <section><h2>Dossiers récents</h2>{last.length ? <ul className="ob-list">{last.map((x) => <li key={x}><Link to={`/fichiers?chemin=${q(x)}`}><strong>{baseName(x)}</strong><small>{x}</small></Link></li>)}</ul> : <Empty>Les dossiers ouverts apparaîtront ici.</Empty>}</section>
    <section><h2>En cours</h2>{running.length ? <ul className="ob-list">{running.map((x) => <li key={x.id}><button type="button" onClick={() => dock.focus(x.id)}><strong><span className={`ob-dot ${x.activity}`} />{x.title}</strong><small>{x.label} · {ACTIVITY[x.activity]} · {x.cwd}</small></button></li>)}</ul> : <Empty>Aucun terminal ouvert dans Obsidia.</Empty>}</section>
    <section><h2>Conversations récentes</h2><State s={s} what="Sessions" /><ul className="ob-list">{recent.map((x) => <li key={x.id}><Link to={`/session/${x.tool}/${x.id}`}><strong>{x.live && <span className="ob-dot LIVE" />}{x.title || x.id.slice(0, 8)}</strong><small>{TOOL[x.tool]} · {ago(x.updated_at)} · {baseName(x.cwd || "")}</small></Link></li>)}</ul></section>
    <section><h2>Projets</h2><State s={p} what="Projets" /><ul className="ob-list">{(p.data?.items || []).filter((x: Any) => !x.archived).slice(0, 6).map((x: Any) => <li key={x.id}><Link to={`/projet/${q(x.id)}`}><strong>{x.name}</strong><small>{x.last_activity ? ago(x.last_activity) : "activité inconnue"}</small></Link></li>)}</ul></section></div></>;
}

export function TerminalsPage() { const last = recentFolders()[0] || ""; return <div className="ob-termpage"><TermSpace page cwd={last} /></div>; }

const TEXT: Record<string, [string, string]> = {
  obsidia: ["Obsidia", "Organes natifs, connaissances, architecture et développement."],
  p1: ["P1 Gouvernance", "Gouverner, optimiser, construire, prouver. KX108 est seule autorité de décision."],
  machines: ["Machines", "Cet ordinateur, les machines déclarées, le réseau et les services."],
};
/** Page d'index : les rubriques spécialisées, rangées par domaine et filtrables. */
export function IndexPage({ name }: { name: string }) {
  const [text, setText] = useStored(`obsidia.index.${name}`, ""); const tabs = useTabs(); const tops = founderNav.find((n) => n.id === name)?.tops || []; const w = text.trim().toLowerCase();
  const line = (n: Node): React.ReactNode => { const kids = (n.children || []).filter((c) => !w || hit(c)); return <li key={n.id}>{n.to ? <Link to={n.to}>{n.label}</Link> : <span>{n.label}</span>}{kids.length > 0 && <ul>{kids.map(line)}</ul>}</li>; }; const hit = (n: Node): boolean => `${n.label} ${n.hint || ""}`.toLowerCase().includes(w) || !!n.children?.some(hit);
  const groups = founderTree.filter((n) => tops.includes(n.id)).sort((a, b) => tops.indexOf(a.id) - tops.indexOf(b.id));
  return <><Head title={TEXT[name][0]} sub={TEXT[name][1]} actions={<input type="search" aria-label="Filtrer les rubriques" placeholder="Filtrer…" value={text} onChange={(e) => setText(e.target.value)} />} />{name === "obsidia" && <div className="ob-actions"><Btn kind="primary" onClick={() => tabs.open("/brody")}>Brody</Btn><Btn onClick={() => tabs.open("/uwg?vue=global")}>Universal World Graph</Btn><Btn onClick={() => tabs.open("/obsidure")}>Obsidure</Btn><Btn onClick={() => tabs.open("/memoire")}>Mémoire</Btn></div>}{name === "p1" && <div className="ob-actions"><Btn kind="primary" onClick={() => tabs.open("/gouvernance")}>Gouverner</Btn><Btn onClick={() => tabs.open("/improve")}>Optimiser</Btn><Btn onClick={() => tabs.open("/build")}>Construire</Btn><Btn onClick={() => tabs.open("/approvals")}>Approbations</Btn></div>}
    <div className="ob-index">{groups.map((g) => { const kids = (g.children || []).filter((c) => !w || hit(c)); return kids.length > 0 && <section key={g.id}><h2>{g.label}</h2><ul>{kids.map(line)}</ul></section>; })}</div>{w && !groups.some((g) => g.children?.some(hit)) && <Empty>Aucune rubrique ne correspond.</Empty>}{!rust() && name === "machines" && <Note tone="warn">Page servie par l’ancien serveur Python : le gestionnaire de sessions Rust n’est pas utilisé.</Note>}</>;
}
