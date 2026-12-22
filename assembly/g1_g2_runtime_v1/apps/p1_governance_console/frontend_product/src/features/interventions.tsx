import { Link } from "react-router-dom";
import { ago, type Any, post, usePoll, useStored, when } from "../shared/api";
import { Btn, Empty, Head, Pill, State, Tabs } from "../shared/ui";
import { useEnvironment } from "../App";
import { useLive } from "../shell/live";

const KINDS: Record<string, string> = { PERMISSION_OUTIL: "Permission d’outil", REPONSE_ATTENDUE: "Message attendu", AGENT_EN_ATTENTE: "Agent en attente", ECHEC_SESSION: "Échec", APPROBATION: "Approbation", MISSION_A_CONTROLER: "Mission à contrôler", OPERATION_HOLD: "Opération en HOLD", CONNEXION: "Connexion", AUTHENTIFICATION: "Authentification", MACHINE_INDISPONIBLE: "Machine", STOCKAGE: "Stockage" };

export function InterventionList({ compact, onGo }: { compact?: boolean; onGo?: () => void }) {
  const { environment } = useEnvironment(); const founder = environment === "FOUNDER"; const live = useLive();
  const s = usePoll<{ items: Any[] }>(founder ? "/api/ws/interventions" : "/api/client/interventions", 6000);
  const [level, setLevel] = useStored("obsidia.interventions.level", "a-traiter");
  const items = s.data?.items || [];
  const groups: Record<string, Any[]> = { "a-traiter": items.filter((i) => i.level !== "info" && !i.seen), info: items.filter((i) => i.level === "info" && !i.seen), lues: items.filter((i) => i.seen) };
  const shown = groups[level] || groups["a-traiter"];
  return <><State s={s} what="Interventions" />{s.data && <Tabs value={level} onChange={setLevel} items={[["a-traiter", "À traiter", groups["a-traiter"].length], ["info", "Pour information", groups.info.length], ["lues", "Lues", groups.lues.length]]} />}
    {s.data && !shown.length && <Empty>Rien dans cette liste.</Empty>}
    <ul className={`ob-interv ${compact ? "compact" : ""}`}>{shown.map((i) => <li key={i.id} className={i.level}><div><Pill tone={i.level === "action" ? "warn" : i.level === "alert" ? "bad" : "info"}>{KINDS[i.kind] || i.kind || "À faire"}</Pill><time title={when(i.at)}>{i.at ? ago(i.at) : ""}</time></div>
      <strong>{i.title}</strong>{i.detail && <p className="ob-clip">{i.detail}</p>}<small>{[i.source, i.actor !== i.source && i.actor, i.session, i.project_id && `projet ${i.project_id}`, i.mission_id && `mission ${i.mission_id}`, i.expires_at && `expire ${when(i.expires_at)}`].filter(Boolean).join(" · ")}</small>
      {!compact && i.authority && <small>Portée : {i.authority}</small>}
      <div className="ob-actions"><Link className="ob-btn primary" to={i.target} onClick={onGo}>Ouvrir</Link>{founder && <Btn kind="quiet" title="Ne modifie pas l’objet d’origine" onClick={() => void post("/api/ws/interventions/seen", { id: i.id, seen: !i.seen }).then(() => { s.refresh(); live.refresh(); })}>{i.seen ? "Remettre à traiter" : "Marquer comme lue"}</Btn>}</div></li>)}</ul></>;
}
export function InterventionsPage() { return <><Head title="Demander" sub="Tout ce qui attend votre réponse. On répond dans l’objet ouvert, jamais automatiquement ni depuis cette liste." actions={<Link className="ob-btn" to="/discussion">Poser une question à Obsidia</Link>} /><InterventionList /></>; }
