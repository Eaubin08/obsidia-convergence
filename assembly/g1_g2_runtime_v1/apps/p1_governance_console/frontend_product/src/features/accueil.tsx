import { Link } from "react-router-dom";
import { ago, type Any, baseName, q, usePoll } from "../shared/api";
import { Btn, Empty, Head, State, useAction } from "../shared/ui";
import { useActions, useLive } from "../shell/live";
import { TermSpace, useDock } from "../shell/dock";
import { AgentRow, organise, useAgents } from "./agents";
import { recentFolders } from "./explorer";

const recentFiles = (): Any[] => { try { return (JSON.parse(localStorage.getItem("obsidia.tabs.FOUNDER.recent") || "[]") as Any[]).filter((v) => String(v.path).startsWith("/fichier?")).slice(0, 5); } catch { return []; } };
/** Reprendre son travail. Aucune donnée n'est déduite : un terminal inactif n'est jamais présenté comme une mission. */
export function HomePage() {
  const live = useLive(); const dock = useDock(); const { quick, launch } = useActions(); const act = useAction(); const s = useAgents(); const o = usePoll<Any>("/api/ws/organisation", 30000);
  const agents = s.data?.items || []; const recent = recentFolders().slice(0, 6); const files = recentFiles(); const cwd = recent[0] || ""; const now = Date.now() / 1000;
  const wait = agents.filter((a) => a.etat === "ATTEND"); const fresh = wait.filter((a) => now - (a.updated_at || 0) < 3 * 86400); const busy = agents.filter((a) => a.etat === "TRAVAILLE"); const back = agents.filter((a) => a.agent && a.resume && !a.alive && a.etat !== "TERMINE").slice(0, 5);
  const others = live.interventions.latest.filter((i) => i.level !== "info" && i.kind !== "AGENT_EN_ATTENTE"); const works: Any[] = (o.data?.chantiers || []).filter((c: Any) => !c.archived && c.last_at).sort((a: Any, b: Any) => b.last_at - a.last_at).slice(0, 6); const next: Any[] = (o.data?.chantiers || []).filter((c: Any) => !c.archived).flatMap((c: Any) => c.next.filter((x: Any) => !x.done).map((x: Any) => ({ ...x, c }))).slice(0, 8); const sort = o.data?.to_sort;
  const done = (x: Any) => act.run("suite", async () => { await organise("Travail fait", [{ op: "chantier", id: x.c.id, next: x.c.next.map((y: Any) => (y.id === x.id ? { ...y, done: true } : y)) }]); o.refresh(); });
  return <><Head title="Accueil" actions={<><Btn kind="primary" disabled={!back.length && !fresh.length} onClick={() => { const a = fresh[0] || back[0]; if (a.terminal && a.alive) dock.focus(a.terminal); else quick(a.tool, a.cwd, { resume: a.id, title: a.name }); }}>{back.length || fresh.length ? "Reprendre le dernier travail" : "Rien à reprendre"}</Btn></>} />
    <div className="ob-home"><div className="ob-home-main">
      {(fresh.length > 0 || others.length > 0) && <section><h2>Vous attend</h2><ul className="ob-agents">{fresh.slice(0, 5).map((a) => <AgentRow key={a.key} a={a} hide="etat" />)}</ul>{others.length > 0 && <ul className="ob-list">{others.slice(0, 4).map((i) => <li key={i.id}><Link to={i.target}><strong>{i.title}</strong><small>{[i.session, i.source, i.at && ago(i.at)].filter(Boolean).join(" · ")}</small></Link></li>)}</ul>}<Link to="/a-traiter">Tout ce qui est à traiter</Link></section>}
      <section><h2>Travaille en ce moment</h2><State s={s} what="Agents" />{busy.length ? <ul className="ob-agents">{busy.map((a) => <AgentRow key={a.key} a={a} hide="etat" />)}</ul> : s.data && <Empty>Aucun agent n’est en train de travailler.</Empty>}</section>
      <section><h2>À reprendre</h2>{back.length ? <ul className="ob-agents">{back.map((a) => <AgentRow key={a.key} a={a} hide="etat" />)}</ul> : s.data && <Empty>Aucune conversation à reprendre.</Empty>}<Link to="/travail">Tous les agents</Link></section>
      <section><h2>Chantiers récents</h2>{works.length ? <ul className="ob-works">{works.map((c) => <li key={c.id}><Link to={`/chantier/${q(c.id)}`}><strong>{c.name}</strong><small>{c.last?.name || "aucune conversation"}</small></Link><time>{ago(c.last_at)}</time></li>)}</ul> : o.data && <Empty>Aucun chantier n’a encore d’activité rattachée.</Empty>}{sort && sort.sessions > 0 && <p className="ob-callout"><span>{sort.sessions} conversations et {sort.families} dépôts ne sont pas encore rangés.</span><Link className="ob-btn" to="/ranger">Les ranger</Link></p>}</section>
      {next.length > 0 && <section><h2>Prochains travaux déclarés</h2><ul className="ob-todo">{next.map((x) => <li key={x.c.id + x.id}><label><input type="checkbox" checked={false} disabled={!!act.busy} onChange={() => void done(x)} /><span>{x.text}</span></label><Link to={`/chantier/${q(x.c.id)}`}>{x.c.name}</Link></li>)}</ul>{act.feedback}</section>}
    </div><aside className="ob-home-side">
      <section><h2>Ouvrir{cwd && <> dans <Link to={`/fichiers?chemin=${q(cwd)}`}>{baseName(cwd)}</Link></>}</h2><div className="ob-launch">{live.kinds.filter((k) => k.present && ["connu", "déclaré", undefined].includes(k.origin)).map((k) => <button key={k.id} type="button" title={k.path} onClick={() => (["ollama", "ssh"].includes(k.id) ? launch({ kind: k.id, cwd }) : quick(k.id, cwd))}>{k.label}</button>)}</div>{!live.kinds.length && <Empty>Recherche des outils installés…</Empty>}</section>
      <section><h2>Dossiers récents</h2>{recent.length ? <ul className="ob-list tight">{recent.map((x) => <li key={x}><Link to={`/fichiers?chemin=${q(x)}`} title={x}><strong>{baseName(x)}</strong></Link></li>)}</ul> : <Empty>Les dossiers ouverts apparaîtront ici.</Empty>}<Link to="/fichiers">Ouvrir l’explorateur</Link></section>
      {files.length > 0 && <section><h2>Fichiers récents</h2><ul className="ob-list tight">{files.map((f) => <li key={f.path}><Link to={f.path}><strong>{baseName(new URLSearchParams(f.path.split("?")[1]).get("chemin") || "")}</strong></Link></li>)}</ul></section>}
    </aside></div></>;
}

/** Machines : cet ordinateur d'abord, puis le reste du réseau, sans menu de rubriques. */
const PARTS: Array<[string, Array<[string, string, string]>]> = [
  ["Cet ordinateur", [["/systeme/performances", "Performances", "Processeur, mémoire, carte graphique"], ["/systeme/processus", "Processus", "Ce qui tourne maintenant"], ["/systeme/programmes", "Programmes", "Logiciels installés"], ["/infra/services", "Services", "Services Windows et ports ouverts"], ["/infra/locale", "Fiche de la machine", "Matériel et système"]]],
  ["Espace et entretien", [["/systeme/stockage", "Stockage", "Disques et dossiers lourds"], ["/systeme/espace", "Libérer de l’espace", "Caches et fichiers temporaires"], ["/systeme/mises-a-jour", "Mises à jour", "Outils à mettre à jour"], ["/systeme/sauvegardes", "Sauvegardes", "Copies de sécurité et maintenance"]]],
  ["Réseau et machines distantes", [["/infra/machines", "Appareils et machines", "Déclarer, tester, ouvrir"], ["/infra/serveurs", "Serveurs", "Serveurs déclarés"], ["/infra/reseau", "Réseau", "Interfaces et adresses"], ["/infra/ssh", "SSH", "Connexions à distance"], ["/infra/vpn", "VPN", "Réseaux privés"]]],
  ["Environnements isolés", [["/infra/docker", "Conteneurs", "Docker"], ["/infra/vms", "Machines virtuelles", "Hyper-V et autres"]]],
];
export function MachinesPage() {
  const t = useLive().telemetry; const r = usePoll<Any>("/api/ws/files/roots", 60000); const disks: Any[] = r.data?.disks || []; const meter = (l: string, v?: number | null, s = "") => <div className="ob-meter" key={l}><div><span>{l}</span><strong>{v == null ? "non mesuré" : `${Math.round(v)} %`}</strong></div><span className="ob-track"><i className={(v || 0) > 90 ? "hot" : ""} style={{ width: `${v || 0}%` }} /></span>{s && <small>{s}</small>}</div>;
  return <><Head title="Machines" /><section className="ob-gauges">{meter("Processeur", t?.cpu_percent)}{meter("Mémoire", t?.memory?.percent)}{meter("Carte graphique", t?.gpu?.observable ? t.gpu.percent : null)}{disks.map((d) => meter(`Disque ${d.mount.slice(0, 2)}`, d.observable && d.total ? (1 - d.free / d.total) * 100 : null))}</section><div className="ob-dash">{PARTS.map(([h, l]) => <section key={h}><h2>{h}</h2><ul className="ob-list">{l.map(([to, a, b]) => <li key={to}><Link to={to}><strong>{a}</strong><small>{b}</small></Link></li>)}</ul></section>)}</div></>;
}

export function TerminalsPage() { return <div className="ob-termpage"><TermSpace page cwd={recentFolders()[0] || ""} /></div>; }
