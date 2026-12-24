import { useState } from "react";
import { Link } from "react-router-dom";
import { ago, type Any, baseName, q, usePoll } from "../shared/api";
import { Btn, Empty, Head, State } from "../shared/ui";
import { EtatMark } from "../shared/etat";
import { useMenu } from "../shared/menu";
import { projectPath } from "../lib/projets";
import { useLive } from "../shell/live";
import { TermSpace, useToolItems } from "../shell/dock";
import { AgentRow, Etat, useAgentAction, useAgents, useInstalles } from "./agents";
import { bilan, derniere, references, reprise, situation, type Situation, SITUATIONS } from "../lib/travaux";
import { EspaceDialog } from "./espace";
import { recentFolders } from "./explorer";
import { useCwd, useEspace, useTousEspaces } from "../shell/tabs";
import { FirstGuide, useGuides } from "./guide";
import { AttentionRow, projetDe, useAttention } from "./traiter";

type Thread = { id: string; name: string; to: string; project: string; sure: boolean; agents: Any[]; last: number };
/** Ce qui prime dans un chantier. Au-delà, la conversation la plus récente qu’on peut ouvrir. */
const RANK: Situation[] = ["ATTENTE", "ACTIF"];
/** Les conversations d'un même chantier forment un seul travail : votre chantier, sinon le chantier reconnu, sinon le projet, sinon le dossier. */
export function threads(agents: Any[]): Thread[] {
  const m = new Map<string, Thread>();
  for (const a of agents) { if (!a.agent || a.outside || a.etat === "TERMINE") continue; const c = a.chantiers?.[0]; const p = a.projects?.[0]; const w = a.works?.[0]; const [id, name, to] = c ? [c.id, c.name, `/chantier/${q(c.id)}`] : w ? [w.id, w.name, projectPath(p?.id || w.project)] : p?.sure ? [p.id, p.name, projectPath(p.id)] : a.repo ? [a.worktree, baseName(a.worktree), `/fichiers?chemin=${q(a.worktree)}`] : [a.key, a.name, a.target]; const t: Thread = m.get(id) || { id, name, to, project: p && p.name !== name ? p.name : "", sure: !p || p.sure, agents: [], last: 0 }; t.agents.push(a); t.last = Math.max(t.last, a.updated_at || 0); m.set(id, t); }
  return [...m.values()].sort((a, b) => b.last - a.last);
}
function ThreadRow({ t }: { t: Thread }) {
  const [open, setOpen] = useState(false); const act = useAgentAction(); const outils = useInstalles(); const can = (a: Any) => ["VIVANTE", "RECONNECTABLE"].includes(reprise(a, outils).classe); const main = RANK.map((k) => t.agents.find((a) => situation(a) === k)).find(Boolean) || t.agents.find(can) || t.agents[0]; const go = act(main); /* L’état et le bouton parlent toujours de la même conversation. */ const rest = t.agents.filter((a) => a !== main);
  return <li className="ob-thread"><div className="ob-thread-top"><Etat a={main} /><div><Link to={t.to}>{t.name}</Link><p>{main.name === t.name ? main.label : `${main.label} : ${main.name}`}</p><small>{[t.project && `${t.project}${t.sure ? "" : " (à confirmer)"}`, main.branch && main.branch !== "HEAD" && `branche ${main.branch}`, main.cwd && baseName(main.cwd), ago(main.updated_at)].filter(Boolean).join(" · ")}</small></div><Btn kind={situation(main) === "ATTENTE" ? "primary" : ""} title={go.hint} onClick={go.run}>{go.label}</Btn></div>
    {rest.length > 0 && <button type="button" className="ob-link" aria-expanded={open} onClick={() => setOpen(!open)}>{open ? "Replier" : `${rest.length} autre${rest.length > 1 ? "s" : ""} conversation${rest.length > 1 ? "s" : ""}`}</button>}{open && <ul className="ob-agents">{rest.slice(0, 12).map((a) => <AgentRow key={a.key} a={a} hide="chantier" />)}</ul>}</li>;
}
/** Où l'on en était : une ligne par espace, la dernière page vue et ce que valent ses sessions. L'espace affiché n'y figure que s'il contient autre chose que l'accueil. */
function Espaces({ agents }: { agents: Any[] }) {
  const m = useTousEspaces(); const o = m.ordre(); const e0 = useEspace(); const live = useLive(); const outils = useInstalles(); const [tout, setTout] = useState(false); const nom = (p: string, t?: string) => t || m.recents().find((r) => r.path === p)?.title || p;
  const suite = (id: string) => { const e = m.get(id); const d = derniere(e); if (id === e0.id) { if (d) m.onglets.activer(id, d.tab); return; } m.activer(id); };
  const ligne = (id: string, ferme = false) => { const e = m.get(id); const d = derniere(e); const refs = references(e.sessions, live.at ? live.sessions : undefined, agents, outils).filter((r) => r.classe !== "REFERENCE"); const attend = refs.filter((r) => r.agent && situation(r.agent) === "ATTENTE").length; const ici = id === e0.id; return { id, d, vu: e.vu_le, el: <li key={id} className={ici ? "ici" : ""}><div><strong>{e.nom}</strong><small>{[ici && "espace actuel", d ? `dernière page : ${nom(d.path, d.title)}` : "rien d’ouvert encore", bilan(refs), !ici && ago(e.vu_le)].filter(Boolean).join(" · ")}</small></div>{attend > 0 && <EtatMark code="ATTENTE" label={`${attend} en attente`} propre />}<Btn title={ferme ? "Rouvre cet espace tel qu’il était" : ici ? "Revient à la dernière page de cet espace" : "Vous fait passer à cet espace, tel que vous l’avez laissé"} onClick={() => suite(id)}>{ferme ? "Rouvrir" : "Reprendre"}</Btn></li> }; };
  const ouverts = o.ouverts.map((id) => ligne(id)).filter((x) => x.id !== e0.id || x.d).sort((a, b) => Number(b.id === e0.id) - Number(a.id === e0.id) || b.vu - a.vu); const fermes = o.fermes.map((id) => ligne(id, true));
  if (!ouverts.length && !fermes.length) return null;
  return <><ul className="ob-reprises">{ouverts.map((x) => x.el)}{tout && fermes.map((x) => x.el)}</ul>{fermes.length > 0 && <button type="button" className="ob-link" aria-expanded={tout} onClick={() => setTout(!tout)}>{tout ? "Cacher les espaces fermés" : `${fermes.length} espace${fermes.length > 1 ? "s" : ""} fermé${fermes.length > 1 ? "s" : ""}`}</button>}</>;
}
function Fold({ title, children }: { title: string; children: () => React.ReactNode }) { const [on, setOn] = useState(false); return <details className="ob-fold-block" onToggle={(e) => setOn(e.currentTarget.open)}><summary>{title}</summary>{on && children()}</details>; }
const Recent = () => { const files = (() => { try { return (JSON.parse(localStorage.getItem("obsidia.tabs.FOUNDER.recent") || "[]") as Any[]).filter((v) => String(v.path).startsWith("/fichier?")).slice(0, 6); } catch { return []; } })(); const dirs = recentFolders().slice(0, 6); const l: string[][] = [...dirs.map((d) => [`/fichiers?chemin=${q(d)}`, d]), ...files.map((f) => [f.path, new URLSearchParams(f.path.split("?")[1]).get("chemin") || ""])]; return l.length ? <ul className="ob-list tight">{l.map(([to, d]) => <li key={to}><Link to={to} title={d}><strong>{baseName(d)}</strong></Link></li>)}</ul> : <Empty>Les dossiers et fichiers ouverts apparaîtront ici.</Empty>; };
const Repos = () => { const r = usePoll<Any>("/api/ws/repos"); const l: Any[] = [...(r.data?.items || [])].filter((x: Any) => x.last_at).sort((a, b) => b.last_at - a.last_at).slice(0, 8); return <><State s={r} what="Dépôts" /><p className="ob-dim">Dernière activité Git. Elle ne prouve pas qu’un agent travaille.</p><ul className="ob-list tight">{l.map((x) => <li key={x.path}><Link to={`/git?repo=${q(x.path)}`} title={x.path}><strong>{x.name}</strong><small>{x.branch}, {ago(x.last_at)}</small></Link></li>)}</ul></>; };
const Services = () => { const live = useLive(); const g = usePoll<Any>("/api/ws/uwg/status"); return <ul className="ob-states"><li><EtatMark code={live.error ? "BLOQUE" : "ACTIVITE"} label={live.error ? "Ne répond pas" : "Répond"} /><div><strong>Gestionnaire local</strong><small>{live.error || "Fichiers, terminaux et agents"}</small></div><span /></li><li><EtatMark code={live.p1 === "RUNNING" ? "ACTIVITE" : "INACTIF"} label={live.p1 === "RUNNING" ? "Répond" : "En veille"} /><div><strong>Service P1</strong><small>Il démarre quand une page en a besoin</small></div><span /></li><li><EtatMark code={g.data ? (g.data.reachable ? "ACTIVITE" : "INACTIF") : "NON_VERIFIE"} label={g.data ? (g.data.reachable ? "Répond" : "Arrêté") : "Vérification"} /><div><strong>Universal World Graph</strong><small>Se démarre depuis son propre lanceur</small></div><span /></li></ul>; };

const AU_PLUS = 4;
/** Point d'entrée : reprendre, répondre, savoir ce qui tourne, commencer. Le détail est dans « Au travail », « Projets et chantiers » et « À traiter ». */
export function HomePage() {
  const live = useLive(); const menu = useMenu(); const tools = useToolItems(); const s = useAgents(15000); const need = useAttention(true); const guide = useGuides(); const [more, setMore] = useState(AU_PLUS); const [neuf, setNeuf] = useState(false);
  const agents = s.data?.items || []; const cwd = useCwd(); const work = threads(agents); const projet = projetDe(agents); const actifs = agents.filter((a) => situation(a) === "ACTIF"); const n = (k: Situation) => agents.filter((a) => situation(a) === k).length; const autres = (["ATTENTE", "OUVERT", "DETECTE"] as Situation[]).filter(n);
  const list = (agent: boolean) => (e: React.MouseEvent) => menu(e, [{ title: cwd ? `Dans ${baseName(cwd)}` : "Dans le dossier personnel" }, ...tools(cwd).filter((x) => x === "-" || !("label" in x) || live.kinds.some((k) => k.label === x.label && !!k.agent === agent) || x.label === "Autre réglage…").filter((x, i, l) => x !== "-" || (i > 0 && l[i - 1] !== "-"))]);
  const go = (to: string, a: string, b: string) => <Link to={to}><strong>{a}</strong><small>{b}</small></Link>; const ask = (run: (e: React.MouseEvent) => void, a: string, b: string, off = false) => <button type="button" onClick={run} disabled={off}><strong>{a}</strong><small>{b}</small></button>; const total = need.fresh.length + need.old.length;
  return <><Head title="Accueil" />{guide.m.first === "ouvert" && <FirstGuide />}
    <section className="ob-block"><h2>Reprendre mon travail</h2><Espaces agents={agents} /><State s={s} what="Travaux" />{work.length ? <><h3>Travaux récents</h3><ul className="ob-threads">{work.slice(0, more).map((t) => <ThreadRow key={t.id} t={t} />)}</ul></> : s.data && <Empty>Aucun travail récent. Ouvrez un dossier ou lancez un agent ci-dessous.</Empty>}{work.length > more ? <div className="ob-actions"><Btn onClick={() => setMore(more + 6)}>Voir plus de travaux</Btn><Link className="ob-btn quiet" to="/projets">Tous les projets</Link></div> : null}</section>
    <section className="ob-block"><h2>Ce qui nécessite mon attention</h2><State s={need.s} what="Demandes" />{need.s.data && (need.fresh.length ? <ul className="ob-needs">{need.fresh.slice(0, 3).map((i) => <AttentionRow key={i.id} i={i} project={projet(i)} />)}</ul> : <p>Rien de récent ne vous attend.</p>)}{total > Math.min(3, need.fresh.length) && <p><Link to="/a-traiter">Tout voir dans À traiter ({total})</Link></p>}</section>
    <section className="ob-block"><h2>Ce qui travaille actuellement</h2>{actifs.length ? <ul className="ob-agents">{actifs.slice(0, AU_PLUS).map((a) => <AgentRow key={a.key} a={a} />)}</ul> : s.data ? <p>Aucune activité d’agent constatée.</p> : s.error && <p>Inconnu pour l’instant : les sessions n’ont pas pu être lues.</p>}
      {s.data && (autres.length > 0 || actifs.length > AU_PLUS) && <p className="ob-comptes">{actifs.length > AU_PLUS && <Link to="/travail?etat=ACTIF">{actifs.length} actifs en tout</Link>}{autres.map((k) => <Link key={k} to={`/travail?etat=${k}`} title={SITUATIONS[k].what}><EtatMark code={SITUATIONS[k].code} label={SITUATIONS[k].label} propre /> {n(k)}</Link>)}</p>}</section>
    <section className="ob-block"><h2>Commencer une nouvelle activité</h2><div className="ob-start">{ask(() => setNeuf(true), "Nouvel espace de travail", "Chantier et dossier facultatifs")}{go(cwd ? `/fichiers?chemin=${q(cwd)}` : "/fichiers", "Ouvrir un dossier", cwd ? `Dernier ouvert : ${baseName(cwd)}` : "Parcourir vos disques")}{ask(list(false), "Ouvrir un terminal", "PowerShell, WSL…", !live.kinds.length)}{ask(list(true), "Lancer un agent", "Claude Code, Codex, AGY…", !live.kinds.length)}</div>
      <p className="ob-acces"><Link to="/projets">Continuer un chantier</Link><Link to="/activite">Retrouver un résultat</Link><Link to="/stack/organe/brody">Utiliser Brody</Link><Link to="/p1/missions">Examiner une mission</Link><Link to="/p1/operation">Préparer une opération</Link></p></section>
    <section className="ob-block"><h2>Suivi complémentaire</h2><Fold title="Dossiers et fichiers récents">{() => <Recent />}</Fold><Fold title="Dépôts modifiés récemment">{() => <Repos />}</Fold><Fold title="Services">{() => <Services />}</Fold><Fold title="Cet ordinateur">{() => <Gauges />}</Fold></section>{neuf && <EspaceDialog depart={{}} onClose={() => setNeuf(false)} />}</>;
}

/** Machines : cet ordinateur d'abord, puis le reste du réseau, sans menu de rubriques. */
const PARTS: Array<[string, Array<[string, string, string]>]> = [
  ["Cet ordinateur", [["/systeme/performances", "Performances", "Processeur, mémoire, carte graphique"], ["/systeme/processus", "Processus", "Ce qui tourne maintenant"], ["/systeme/programmes", "Programmes", "Logiciels installés"], ["/infra/services", "Services", "Services Windows et ports ouverts"], ["/infra/locale", "Fiche de la machine", "Matériel et système"]]],
  ["Espace et entretien", [["/systeme/stockage", "Stockage", "Disques et dossiers lourds"], ["/systeme/espace", "Libérer de l’espace", "Caches et fichiers temporaires"], ["/systeme/mises-a-jour", "Mises à jour", "Outils à mettre à jour"], ["/systeme/sauvegardes", "Sauvegardes", "Copies de sécurité et maintenance"]]],
  ["Réseau et machines distantes", [["/infra/machines", "Appareils et machines", "Déclarer, tester, ouvrir"], ["/infra/serveurs", "Serveurs", "Serveurs déclarés"], ["/infra/reseau", "Réseau", "Interfaces et adresses"], ["/infra/ssh", "SSH", "Connexions à distance"], ["/infra/vpn", "VPN", "Réseaux privés"]]],
  ["Environnements isolés", [["/infra/docker", "Conteneurs", "Docker"], ["/infra/vms", "Machines virtuelles", "Hyper-V et autres"]]],
];
/** Mesures du moment. Ce qui n'est pas mesurable est dit « non mesuré ». */
function Gauges() {
  const t = useLive().telemetry; const r = usePoll<Any>("/api/ws/files/roots", 60000); const disks: Any[] = r.data?.disks || []; const meter = (l: string, v?: number | null, s = "") => <div className="ob-meter" key={l}><div><span>{l}</span><strong>{v == null ? "non mesuré" : `${Math.round(v)} %`}</strong></div><span className="ob-track"><i className={(v || 0) > 90 ? "hot" : ""} style={{ width: `${v || 0}%` }} /></span>{s && <small>{s}</small>}</div>;
  return <section className="ob-gauges">{meter("Processeur", t?.cpu_percent)}{meter("Mémoire", t?.memory?.percent)}{meter("Carte graphique", t?.gpu?.observable ? t.gpu.percent : null)}{disks.map((d) => meter(`Disque ${d.mount.slice(0, 2)}`, d.observable && d.total ? (1 - d.free / d.total) * 100 : null))}</section>;
}
export function MachinesPage() {
  return <><Head title="Machines" /><Gauges /><div className="ob-dash">{PARTS.map(([h, l]) => <section key={h}><h2>{h}</h2><ul className="ob-list">{l.map(([to, a, b]) => <li key={to}><Link to={to}><strong>{a}</strong><small>{b}</small></Link></li>)}</ul></section>)}</div></>;
}

export function TerminalsPage() { return <div className="ob-termpage"><TermSpace page cwd={useCwd()} /></div>; }
