import { useEffect } from "react";
import { Link } from "react-router-dom";
import { ago, type Any, baseName, post, q, usePoll, useStored, when } from "../shared/api";
import { Btn, Empty, Head, State, Tabs, useAction } from "../shared/ui";
import { EtatMark } from "../shared/etat";
import { useEnvironment } from "../App";
import { useLive } from "../shell/live";
import { useEspace, useMagasin, useOrdre } from "../shell/tabs";
import { natureDe, NATURES, type Nature } from "../lib/travaux";
import { organise, useAgents } from "./agents";

/** Le mot dit ce qu'on attend de la personne, pas le nom interne de l'événement. */
const KIND: Record<string, [string, string]> = { PERMISSION_OUTIL: ["Autorisation", "Un outil demande la permission d’agir"], REPONSE_ATTENDUE: ["Question", "Une réponse est attendue"], AGENT_EN_ATTENTE: ["Question", "Un agent est bloqué sur une réponse"], ECHEC_SESSION: ["Erreur bloquante", "Un programme s’est arrêté en erreur"], APPROBATION: ["Approbation P1", "À confirmer au terminal"], MISSION_A_CONTROLER: ["Contrôle", "Un travail rendu est à relire"], OPERATION_HOLD: ["Décision en attente", "L’autorité a répondu HOLD"], CONNEXION: ["Donnée manquante", "Une connexion est incomplète"], AUTHENTIFICATION: ["Connexion à refaire", "Une session doit être rouverte"], CONNEXIONS_FACULTATIVES: ["Connexions facultatives", "Aucun travail n’en dépend. Elles s’ouvrent depuis Ressources, serveurs MCP"], MACHINE_INDISPONIBLE: ["Machine", "Une machine ne répond pas"], STOCKAGE: ["Espace disque", "Sans place libre, les enregistrements et les compilations peuvent échouer"] };
const OLD = 3 * 86400;
/** Un résultat rendu se lit, une demande attend, un incident bloque : trois couleurs, trois gestes. */
const stateOf = (i: Any) => (i.level === "alert" ? "BLOQUE" : ["MISSION_A_CONTROLER"].includes(i.kind) ? "EXAMINER" : i.level === "action" ? "ATTENTE" : "NON_VERIFIE");
const DO: Record<string, string> = { APPROBATION: "Examiner", MISSION_A_CONTROLER: "Relire", OPERATION_HOLD: "Voir la réponse", STOCKAGE: "Voir ce qui occupe le disque", ECHEC_SESSION: "Lire l’erreur", CONNEXIONS_FACULTATIVES: "Voir les connexions", MACHINE_INDISPONIBLE: "Voir la machine", CONNEXION: "Compléter la connexion" };
/** Une demande par objet : la même session n'apparaît pas deux fois sous deux formulations. Le gestionnaire prévient des changements ; la relecture n'est qu'un filet. */
export function useAttention(founder: boolean) {
  const live = useLive(); const s = usePoll<{ items: Any[]; p1_observed?: boolean; p1_at?: number }>(founder ? "/api/ws/interventions" : "/api/client/interventions", founder ? 20000 : 6000); const { refresh } = s;
  const signe = founder ? live.interventions.latest.map((i) => `${i.id}${i.seen}`).join() + live.interventions.action + live.interventions.alert + live.interventions.info : ""; useEffect(() => { if (s.data) refresh(); }, [signe]); // eslint-disable-line react-hooks/exhaustive-deps
  const seen = new Set<string>(); const items = (s.data?.items || []).slice().sort((a, b) => (b.at || 0) - (a.at || 0)).filter((i) => { const k = i.session_id ? `s:${i.session_id}` : i.id; if (seen.has(k)) return false; seen.add(k); return true; });
  const now = Date.now() / 1000; const todo = items.filter((i) => !i.seen && (founder ? natureDe(i) !== "INFORMATION" : i.level !== "info")); return { s, items, fresh: todo.filter((i) => !i.at || now - i.at < OLD), old: todo.filter((i) => i.at && now - i.at >= OLD) };
}
/** D'où vient une demande : l'espace qui la concerne, son chantier, sa session. Ce qui n'est pas connu n'est pas deviné. */
function useProvenance() {
  const m = useMagasin(); useOrdre(); const ici = useEspace().id;
  return (i: Any, projet?: string) => { const e = m.concerne(i); return { e, ici: e?.id === ici, ligne: [i.actor || i.source, e && `espace « ${e.nom} »`, projet || e?.projet?.nom, i.cwd && baseName(i.cwd)].filter(Boolean).join(" · ") }; };
}
/** Lire une demande à côté : ni l'onglet ni l'espace affichés ne changent. */
function useConsulter() { const m = useMagasin(); const id = useEspace().id; return (i: Any) => { const e = m.concerne(i); m.panneaux.ouvrir(id, { outil: "notification", titre: KIND[i.kind]?.[0] || "À traiter", path: i.target, ctx: { objet: e ? `Notification de « ${e.nom} »` : "Notification", lie: false } }); }; }
/** Ce qui se passe, pourquoi, où, qui, depuis quand, et le geste proposé. */
export function AttentionRow({ i, project }: { i: Any; project?: string }) {
  const [k, what] = KIND[i.kind] || ["À faire", ""]; const lire = useConsulter(); const p = useProvenance()(i, project);
  return <li className="ob-need"><EtatMark code={stateOf(i)} label={k} title={what} propre /><div><strong>{i.session || i.title}</strong><p>{i.session ? i.detail && i.kind === "PERMISSION_OUTIL" ? `${i.title} : ${i.detail}` : what || i.title : i.detail || what}</p><small>{p.ligne} · {i.at ? ago(i.at) : "date inconnue"}</small></div><span className="ob-actions"><Btn kind="primary" title="S’ouvre à côté, votre travail reste en place" onClick={() => lire(i)}>{DO[i.kind] || "Consulter"}</Btn><Ailleurs i={i} /></span></li>;
}

/** Une demande qui vient d'un autre espace le dit, et propose d'y aller. Rien ne change de place sans ce geste. */
function Ailleurs({ i, onGo }: { i: Any; onGo?: () => void }) { const m = useMagasin(); const ici = useEspace().id; const e = m.concerne(i); return e && e.id !== ici ? <Btn title={e.projet?.nom} onClick={() => { onGo?.(); m.activer(e.id); }}>Aller à « {e.nom} »</Btn> : null; }

const GROUPES: Nature[] = ["DEMANDE", "DECISION", "BLOCAGE", "RECEPTION"];
/** `compact` : le volet rapide, où un lien s'ouvre déjà à côté. Côté Client, la liste reste celle de ses propres validations. */
export function InterventionList({ compact, onGo, projetDe }: { compact?: boolean; onGo?: () => void; projetDe?: (i: Any) => string | undefined }) {
  const { environment } = useEnvironment(); const founder = environment === "FOUNDER"; const live = useLive(); const { s, items, fresh, old } = useAttention(founder); const [tab, setTab] = useStored("obsidia.traiter.vue", "maintenant"); const lire = useConsulter(); const prov = useProvenance();
  const g: Record<string, Any[]> = { maintenant: fresh, ancien: old, info: items.filter((i) => (founder ? natureDe(i) === "INFORMATION" : i.level === "info") && !i.seen), lues: items.filter((i) => i.seen) }; const shown = g[tab] || g.maintenant;
  const see = (list: Any[], seen: boolean) => void Promise.all(list.map((i) => post("/api/ws/interventions/seen", { id: i.id, seen }))).then(() => { s.refresh(); live.refresh(); });
  const ligne = (i: Any) => { const [k, what] = KIND[i.kind] || ["À faire", ""]; return <li key={i.id}><div><EtatMark code={stateOf(i)} label={k} title={what} propre /><time title={when(i.at)}>{i.at ? ago(i.at) : "date inconnue"}</time>{i.seen && <span className="ob-dim">Écartée</span>}</div><strong>{i.session || i.title}</strong><p className="ob-clip">{i.session ? i.detail && i.kind === "PERMISSION_OUTIL" ? `${i.title} : ${i.detail}` : what || i.title : i.detail || what}</p>{!compact && <small title={i.cwd}>{[founder ? prov(i, projetDe?.(i)).ligne : i.source, i.project_id && `projet ${i.project_id}`, i.mission_id && `mission ${i.mission_id}`, i.expires_at && `expire ${when(i.expires_at)}`].filter(Boolean).join(" · ")}</small>}
      <div className="ob-actions">{compact || !founder ? <Link className="ob-btn primary" to={i.target} onClick={onGo}>{DO[i.kind] || (founder ? "Consulter" : "Ouvrir pour répondre")}</Link> : <Btn kind="primary" title="S’ouvre à côté, votre travail reste en place" onClick={() => lire(i)}>{DO[i.kind] || "Consulter"}</Btn>}{founder && <Ailleurs i={i} onGo={onGo} />}{founder && <Btn kind="quiet" title="Ne change rien chez l’agent ou dans le registre" onClick={() => see([i], !i.seen)}>{i.seen ? "Remettre à traiter" : "Écarter"}</Btn>}</div>{!compact && i.authority && <details><summary>Portée de cette réponse</summary><p>{i.authority}</p></details>}</li>; };
  return <><State s={s} what="Attentes" />{founder && s.data && s.data.p1_observed === false && <p className="ob-dim">Le service P1 ne répond pas encore. Ses demandes viennent {s.data.p1_at ? `du relevé du ${when(s.data.p1_at)}` : "d’un relevé qui n’existe pas : elles sont inconnues"}.</p>}{s.data && <Tabs value={g[tab] ? tab : "maintenant"} onChange={setTab} items={[["maintenant", "Maintenant", g.maintenant.length], ["ancien", "Plus de trois jours", g.ancien.length], ["info", "Pour information", g.info.length], ["lues", "Écartées", g.lues.length]]} />}
    {s.data && !shown.length && <Empty>{tab === "maintenant" ? (g.ancien.length ? `Rien de récent. ${g.ancien.length} attente(s) plus ancienne(s) dans l’onglet suivant.` : "Rien ne vous attend.") : "Rien ici."}</Empty>}
    {founder && tab === "ancien" && shown.length > 1 && <div className="ob-actions"><Btn onClick={() => see(shown, true)}>Tout écarter</Btn><span className="ob-dim">Écarter masque le rappel ici. L’agent, lui, attend toujours.</span></div>}
    {founder && tab === "maintenant" ? GROUPES.map((n) => { const l = shown.filter((i) => natureDe(i) === n); return l.length > 0 && <section key={n} className="ob-nature"><h2 title={NATURES[n][1]}>{NATURES[n][0]} <i>{l.length}</i></h2><ul className={`ob-waits ${compact ? "compact" : ""}`}>{l.map(ligne)}</ul></section>; }) : <ul className={`ob-waits ${compact ? "compact" : ""}`}>{shown.map(ligne)}</ul>}</>;
}

/** Travaux que la personne a notés dans ses chantiers. La case les marque faits, rien d'autre. */
function Notes() {
  const o = usePoll<Any>("/api/ws/organisation"); const act = useAction(); const next: Any[] = (o.data?.chantiers || []).filter((c: Any) => !c.archived).flatMap((c: Any) => c.next.filter((x: Any) => !x.done).map((x: Any) => ({ ...x, c })));
  const tick = (x: Any) => act.run("suite", async () => { await organise("Travail fait", [{ op: "chantier", id: x.c.id, next: x.c.next.map((y: Any) => (y.id === x.id ? { ...y, done: true } : y)) }]); o.refresh(); });
  return next.length ? <section className="ob-block"><h2>Prochains travaux que vous avez notés</h2><ul className="ob-todo">{next.map((x) => <li key={x.c.id + x.id}><label><input type="checkbox" checked={false} disabled={!!act.busy} onChange={() => void tick(x)} /><span>{x.text}</span></label><Link to={`/chantier/${q(x.c.id)}`}>{x.c.name}</Link></li>)}</ul>{act.feedback}</section> : null;
}
/** Chantier ou projet d'une demande, lu sur sa session. */
export const projetDe = (agents: Any[]) => (i: Any): string | undefined => { const a = i.session_id && agents.find((x) => x.id === i.session_id || x.terminal === i.session_id); const p = a && a.projects?.[0]; return a ? a.chantiers?.[0]?.name || (p && `${p.name}${p.sure ? "" : " (à confirmer)"}`) : undefined; };
export function TraiterPage() { const a = useAgents(30000); return <><Head title="À traiter" sub="Ce qui attend une réponse de votre part. Obsidia ne répond jamais à votre place." actions={<Link className="ob-btn" to="/p1/approbations">Approbations P1</Link>} /><InterventionList projetDe={projetDe(a.data?.items || [])} /><Notes /></>; }
