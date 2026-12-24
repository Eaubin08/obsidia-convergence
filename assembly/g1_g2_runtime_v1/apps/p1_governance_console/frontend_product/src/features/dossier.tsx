import { Link } from "react-router-dom";
import { ago, type Any, baseName, bytes, q, usePoll, useViewState, when } from "../shared/api";
import { Btn, Empty, Head, Note, State, Tabs } from "../shared/ui";
import { NATURES_RES } from "../lib/contexte";
import { CLASSES, references, situation } from "../lib/travaux";
import { dans } from "../shell/espaces";
import { useDock } from "../shell/dock";
import { useLive } from "../shell/live";
import { useACote, useEspace, useMagasin, useTabs, useTabTitle } from "../shell/tabs";
import { AgentRow, useAgentAction, useAgents, useInstalles } from "./agents";

const PREUVES = ["RESULTAT", "RECU", "ESSAI", "FORMELLE"];
/** Fichiers d'un dossier rangés par nature. Le classement vient du nom et de l'emplacement : il ne valide rien, et la page le dit. */
export function ListeRessources({ dossier, natures }: { dossier: string; natures?: string[] }) {
  const s = usePoll<Any>(`/api/ws/dossier/ressources?path=${q(dossier)}`); const cote = useACote(); const l = natures || Object.keys(NATURES_RES); const n: Record<string, number> = s.data?.nombres || {}; const [vue, setVue] = useViewState("res.nature", ""); const [text, setText] = useViewState("res.q", ""); const [max, setMax] = useViewState("res.max", 40); const [vieux, setVieux] = useViewState("res.ancien", false);
  const v = vue && l.includes(vue) ? vue : l.find((k) => n[k]) || l[0]; const w = text.trim().toLowerCase(); const tous: Any[] = (s.data?.items || []).filter((x: Any) => x.nature === v && (!w || x.rel.toLowerCase().includes(w))); const caches = tous.filter((x) => x.ancien).length; const rows = tous.filter((x) => vieux || !x.ancien);
  return <><State s={s} what="Ressources" />{s.data && <><Tabs value={v} onChange={(k) => { setVue(k); setMax(40); }} items={l.map((k) => [k, NATURES_RES[k][0], n[k] || 0] as [string, string, number])} />
    <div className="ob-tools"><input type="search" aria-label="Filtrer les ressources" placeholder="Filtrer…" value={text} onChange={(e) => setText(e.target.value)} />{caches > 0 && <label className="ob-check"><input type="checkbox" checked={vieux} onChange={(e) => setVieux(e.target.checked)} /> Archives ({caches})</label>}<span className="ob-grow" /><Btn kind="quiet" onClick={s.refresh}>Relire</Btn></div>
    <p className="ob-dim">{NATURES_RES[v][1]}</p>
    {rows.length ? <ul className="ob-list ob-res">{rows.slice(0, max).map((x) => <li key={x.path}><Link to={`/fichier?chemin=${q(x.path)}`} title={`${x.path}\n${x.raison}`}><strong>{x.name}</strong><small>{x.rel.includes("\\") ? `${x.rel.slice(0, x.rel.lastIndexOf("\\"))} · ` : ""}{x.raison}{x.ancien ? " · archive" : ""}</small></Link><time title={when(x.modified_at)}>{ago(x.modified_at)}</time><small>{bytes(x.size)}</small><Btn kind="quiet" title="Ouvrir à côté, dans son propre panneau" onClick={() => void cote(`/fichier?chemin=${q(x.path)}`, x.name, { fichiers: [x.path] })}>À côté</Btn></li>)}</ul> : <Empty>{w || caches ? "Rien ne correspond." : `Aucun fichier de ce type dans ${baseName(dossier)}.`}</Empty>}
    {rows.length > max && <Btn kind="quiet" onClick={() => setMax(max + 80)}>Afficher la suite ({rows.length - max})</Btn>}
    {n[v] > 250 && <p className="ob-dim">Les 250 plus récents sur {n[v]}.</p>}{!s.data.complet && <Note tone="warn">Dossier très grand : la lecture s’est arrêtée avant la fin. Ouvrez un sous-dossier pour tout voir.</Note>}{s.data.depots_a_part > 0 && <p className="ob-dim">{s.data.depots_a_part} dépôt{s.data.depots_a_part > 1 ? "s" : ""} imbriqué{s.data.depots_a_part > 1 ? "s" : ""} non compris.</p>}</>}</>;
}
/** Documentation, essais et preuves du dossier de travail, sans quitter le chantier. */
export function DocumentationPage({ params }: { params: URLSearchParams }) {
  const e = useEspace(); const tabs = useTabs(); const d = params.get("chemin") || e.dossier; const preuves = params.get("vue") === "preuves"; useTabTitle(d ? `${preuves ? "Essais et preuves" : "Documentation"} · ${baseName(d)}` : undefined);
  return <><Head title={preuves ? "Essais et preuves" : "Documentation"} sub={d || undefined} actions={d ? <><Btn title={d} onClick={() => tabs.open(`/fichiers?chemin=${q(d)}`)}>Ouvrir le dossier</Btn><Link className="ob-btn" to={`/documentation?chemin=${q(d)}${preuves ? "" : "&vue=preuves"}`}>{preuves ? "Documentation" : "Essais et preuves"}</Link></> : undefined} />
    {preuves && <Note>Classement d’après le nom des fichiers. Leur présence ne valide rien : les reçus gouvernés sont dans <Link to="/p1/historique">l’historique P1</Link>, les tests lancés par vos agents dans <Link to="/tests">Tests</Link>.</Note>}
    {d ? <ListeRessources key={`${d}${preuves}`} dossier={d} natures={preuves ? PREUVES : ["DOCUMENT", "RAPPORT"]} /> : <Empty>Cet espace n’a pas de dossier de travail. Donnez-lui en un depuis son onglet, ou ouvrez un dossier dans l’explorateur.</Empty>}</>;
}

/** Sessions d'un espace : celles qu'il a lancées, puis celles vues dans son dossier. Chacune dit ce qu'une reprise donnera. */
export function SessionsEspacePage() {
  const e = useEspace(); const m = useMagasin(); const live = useLive(); const dock = useDock(); const tabs = useTabs(); const cote = useACote(); const ag = useAgents(); const s = usePoll<Any>("/api/ws/sessions", 15000); const outils = useInstalles(); const agir = useAgentAction(); useTabTitle(`Sessions · ${e.nom}`);
  const refs = references(e.sessions, s.data?.here, ag.data?.items || [], outils).reverse(); const vues = (ag.data?.items || []).filter((a) => e.dossier && a.cwd && !a.outside && dans(a.cwd, e.dossier) && !refs.some((r) => r.agent?.key === a.key)).slice(0, 30);
  const ligne = (r: (typeof refs)[number]) => { const x: Any | undefined = live.sessions.find((y) => y.id === r.sid) || r.session; const vive = !!x?.alive; const bas = dock.has(r.sid);
    return <li key={r.sid}><span className={`ob-classe ${r.classe}`} title={CLASSES[r.classe][1]}>{CLASSES[r.classe][0]}</span><div><strong>{r.agent?.name || x?.title || r.sid}</strong><small>{[x?.label, x?.cwd && baseName(x.cwd), x && (vive ? `ouvert ${ago(x.created_at)}` : x.ended_at ? `fini ${ago(x.ended_at)}` : "fin inconnue")].filter(Boolean).join(" · ") || "Le gestionnaire local ne la connaît plus"}</small></div>
      <span className="ob-actions">{vive ? <><Btn title="Le terminal prend la place du travail central" onClick={() => { dock.hide(r.sid); tabs.open(`/session/obsidia/${r.sid}`, { newTab: true }); }}>Au centre</Btn><Btn kind={bas ? "" : "primary"} onClick={() => dock.focus(r.sid)}>En bas</Btn></> : r.classe === "RECONNECTABLE" && r.agent ? ((b) => <Btn kind="primary" title={b.hint} onClick={b.run}>{b.label}</Btn>)(agir(r.agent)) : x ? <Btn onClick={() => void cote(`/session/obsidia/${r.sid}`, x.title || "Session", { session: r.sid })}>Relire</Btn> : r.classe === "REFERENCE" ? <Btn title="Retire l’identifiant de l’espace. Aucun fichier n’est touché" onClick={() => m.terminaux.oublier(r.sid)}>Oublier la référence</Btn> : null}</span></li>; };
  return <><Head title="Sessions de cet espace" sub={e.nom} /><State s={s} what="Sessions" />
    <section className="ob-block"><h2>Lancées depuis cet espace</h2>{refs.length ? <ul className="ob-manage ob-sessions">{refs.map(ligne)}</ul> : s.data && <Empty>Aucune pour l’instant.</Empty>}</section>
    {vues.length > 0 && <section className="ob-block"><h2>Vues dans ce dossier</h2><p className="ob-dim">Ouvertes ailleurs ou avant cet espace. Elles sont rapprochées par leur dossier de travail.</p><ul className="ob-agents">{vues.sort((a, b) => Number(situation(b) === "ACTIF") - Number(situation(a) === "ACTIF") || (b.updated_at || 0) - (a.updated_at || 0)).map((a) => <AgentRow key={a.key} a={a} />)}</ul></section>}</>;
}
