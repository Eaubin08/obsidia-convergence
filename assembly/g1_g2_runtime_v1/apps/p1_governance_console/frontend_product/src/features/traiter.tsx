import { Link } from "react-router-dom";
import { ago, type Any, baseName, post, usePoll, useStored, when } from "../shared/api";
import { Btn, Empty, Head, State, Tabs } from "../shared/ui";
import { EtatMark } from "../shared/etat";
import { useEnvironment } from "../App";
import { useLive } from "../shell/live";
import { useEspace, useMagasin } from "../shell/tabs";

/** Le mot dit ce qu'on attend de la personne, pas le nom interne de l'événement. */
const KIND: Record<string, [string, string]> = { PERMISSION_OUTIL: ["Autorisation", "Un outil demande la permission d’agir"], REPONSE_ATTENDUE: ["Question", "Une réponse est attendue"], AGENT_EN_ATTENTE: ["Question", "Un agent est bloqué sur une réponse"], ECHEC_SESSION: ["Erreur bloquante", "Un programme s’est arrêté en erreur"], APPROBATION: ["Approbation P1", "À confirmer au terminal"], MISSION_A_CONTROLER: ["Contrôle", "Un travail rendu est à relire"], OPERATION_HOLD: ["Décision en attente", "L’autorité a répondu HOLD"], CONNEXION: ["Donnée manquante", "Une connexion est incomplète"], AUTHENTIFICATION: ["Connexion à refaire", "Une session doit être rouverte"], CONNEXIONS_FACULTATIVES: ["Connexions facultatives", "Aucun travail n’en dépend. Elles s’ouvrent depuis Ressources, serveurs MCP"], MACHINE_INDISPONIBLE: ["Machine", "Une machine ne répond pas"], STOCKAGE: ["Espace disque", "Sans place libre, les enregistrements et les compilations peuvent échouer"] };
const OLD = 3 * 86400;
/** Un résultat rendu se lit, une demande attend, un incident bloque : trois couleurs, trois gestes. */
const stateOf = (i: Any) => (i.level === "alert" ? "BLOQUE" : ["MISSION_A_CONTROLER"].includes(i.kind) ? "EXAMINER" : i.level === "action" ? "ATTENTE" : "NON_VERIFIE");
const DO: Record<string, string> = { APPROBATION: "Examiner", MISSION_A_CONTROLER: "Relire", OPERATION_HOLD: "Voir la réponse", STOCKAGE: "Voir ce qui occupe le disque", ECHEC_SESSION: "Lire l’erreur", CONNEXIONS_FACULTATIVES: "Voir les connexions", MACHINE_INDISPONIBLE: "Voir la machine", CONNEXION: "Compléter la connexion" };
/** Une demande par objet : la même session n'apparaît pas deux fois sous deux formulations. */
export function useAttention(founder: boolean) {
  const s = usePoll<{ items: Any[] }>(founder ? "/api/ws/interventions" : "/api/client/interventions", 6000); const seen = new Set<string>(); const items = (s.data?.items || []).slice().sort((a, b) => (b.at || 0) - (a.at || 0)).filter((i) => { const k = i.session_id ? `s:${i.session_id}` : i.id; if (seen.has(k)) return false; seen.add(k); return true; });
  const now = Date.now() / 1000; const todo = items.filter((i) => i.level !== "info" && !i.seen); return { s, items, fresh: todo.filter((i) => !i.at || now - i.at < OLD), old: todo.filter((i) => i.at && now - i.at >= OLD) };
}
/** Ce qui se passe, pourquoi, où, qui, depuis quand, et le geste proposé. */
export function AttentionRow({ i, project, onGo, children }: { i: Any; project?: string; onGo?: () => void; children?: React.ReactNode }) {
  const [k, what] = KIND[i.kind] || ["À faire", ""]; return <li className="ob-need"><EtatMark code={stateOf(i)} label={k} /><div><strong>{i.session || i.title}</strong><p>{i.session ? i.detail && i.kind === "PERMISSION_OUTIL" ? `${i.title} : ${i.detail}` : what || i.title : i.detail || what}</p><small>{[project || (i.cwd && baseName(i.cwd)), i.actor || i.source, i.at ? ago(i.at) : ""].filter(Boolean).join(" · ")}</small></div><span className="ob-actions"><Link className="ob-btn primary" to={i.target} onClick={onGo}>{DO[i.kind] || "Répondre"}</Link><Ailleurs i={i} onGo={onGo} />{children}</span></li>;
}

/** Une demande qui vient d'un autre espace le dit, et propose d'y aller. Rien ne change de place sans ce geste. */
function Ailleurs({ i, onGo }: { i: Any; onGo?: () => void }) { const m = useMagasin(); const ici = useEspace().id; const e = m.concerne(i); return e && e.id !== ici ? <Btn title={e.projet?.nom} onClick={() => { onGo?.(); m.activer(e.id); }}>Aller à « {e.nom} »</Btn> : null; }

export function InterventionList({ compact, onGo }: { compact?: boolean; onGo?: () => void }) {
  const { environment } = useEnvironment(); const founder = environment === "FOUNDER"; const live = useLive(); const { s, items, fresh, old } = useAttention(founder); const [tab, setTab] = useStored("obsidia.traiter.vue", "maintenant");
  const g: Record<string, Any[]> = { maintenant: fresh, ancien: old, info: items.filter((i) => i.level === "info" && !i.seen), lues: items.filter((i) => i.seen) }; const shown = g[tab] || g.maintenant;
  const see = (list: Any[], seen: boolean) => void Promise.all(list.map((i) => post("/api/ws/interventions/seen", { id: i.id, seen }))).then(() => { s.refresh(); live.refresh(); });
  return <><State s={s} what="Attentes" />{s.data && <Tabs value={g[tab] ? tab : "maintenant"} onChange={setTab} items={[["maintenant", "Maintenant", g.maintenant.length], ["ancien", "Plus de trois jours", g.ancien.length], ["info", "Pour information", g.info.length], ["lues", "Écartées", g.lues.length]]} />}
    {s.data && !shown.length && <Empty>{tab === "maintenant" ? (g.ancien.length ? `Rien de récent. ${g.ancien.length} attente(s) plus ancienne(s) dans l’onglet suivant.` : "Rien ne vous attend.") : "Rien ici."}</Empty>}
    {founder && tab === "ancien" && shown.length > 1 && <div className="ob-actions"><Btn onClick={() => see(shown, true)}>Tout écarter</Btn><span className="ob-dim">Écarter masque le rappel ici. L’agent, lui, attend toujours.</span></div>}
    <ul className={`ob-waits ${compact ? "compact" : ""}`}>{shown.map((i) => { const [k, what] = KIND[i.kind] || ["À faire", ""]; return <li key={i.id}><div><EtatMark code={stateOf(i)} label={k} /><time title={when(i.at)}>{i.at ? ago(i.at) : "date inconnue"}</time></div><strong>{i.session || i.title}</strong><p className="ob-clip">{i.session ? what || i.title : i.detail || what}</p>{!compact && <small>{[i.source, i.cwd, i.project_id && `projet ${i.project_id}`, i.mission_id && `mission ${i.mission_id}`, i.expires_at && `expire ${when(i.expires_at)}`].filter(Boolean).join(" · ")}</small>}
      <div className="ob-actions"><Link className="ob-btn primary" to={i.target} onClick={onGo}>{DO[i.kind] || "Ouvrir pour répondre"}</Link>{founder && <Ailleurs i={i} onGo={onGo} />}{founder && <Btn kind="quiet" title="Ne change rien chez l’agent ou dans le registre" onClick={() => see([i], !i.seen)}>{i.seen ? "Remettre à traiter" : "Écarter"}</Btn>}</div>{!compact && i.authority && <details><summary>Portée de cette réponse</summary><p>{i.authority}</p></details>}</li>; })}</ul></>;
}
export function TraiterPage() { return <><Head title="À traiter" sub="Ce qui attend une réponse de votre part. Obsidia ne répond jamais à votre place." actions={<Link className="ob-btn" to="/p1/approbations">Approbations P1</Link>} /><InterventionList /></>; }
