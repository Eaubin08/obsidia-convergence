import { useState } from "react";
import { Badge, Button, InlineNotice, Panel, TextField } from "../components/ui";
import { environmentQuery, post } from "../lib/api";
import { useEnvironment } from "../App";
import { useLoad } from "../lib/useLoad";

type Resource = { id?: string; item_id?: string; name?: string; path?: string; category?: string; status?: string; runtime_connected?: boolean };
export function ResourcesTab() {
  const { environment } = useEnvironment();
  const resources = useLoad<{ resources?: Resource[] }>(`/api/v16/resources?${environmentQuery(environment)}`);
  const [name, setName] = useState(""); const [kind, setKind] = useState("Agent local"); const [notice, setNotice] = useState(""); const [error, setError] = useState("");
  async function add() { setError(""); setNotice(""); try { await post("/api/v16/resources", { name, kind, environment }); setName(""); setNotice("Reference enregistree comme candidate dans cet environnement."); resources.refresh(); } catch (e) { setError(e instanceof Error ? e.message : "Echec de l'enregistrement"); } }
  return <div className="stack"><Panel title="Inventaire observe et references candidates" description="L'inventaire local vient du backend. Une reference ne prouve ni presence, ni connexion, ni autorisation.">{resources.loading ? <p className="muted">Lecture de l'inventaire...</p> : (resources.data?.resources || []).length ? <div className="stack">{resources.data!.resources!.map((item, i) => <div className="summary-row" key={item.id || item.item_id || item.path || i}><div><strong>{item.name || item.path || "Ressource locale"}</strong><small>{item.category || item.path || "Type a qualifier"}</small></div><Badge tone={item.runtime_connected ? "green" : "amber"}>{item.runtime_connected ? "OBSERVEE · CONNECTEE" : "CANDIDATE"}</Badge></div>)}</div> : <p className="muted">Aucune reference candidate dans {environment}.</p>}</Panel>
  <Panel title="Ajouter une reference de logiciel ou d'agent" description="Cette action enregistre une reference candidate. Elle ne lance pas un programme et ne connecte pas un agent."><div className="form-grid"><TextField label="Nom de la ressource" value={name} onChange={e=>setName(e.target.value)} required /><TextField label="Type" value={kind} onChange={e=>setKind(e.target.value)} required /></div><div className="form-actions"><Button onClick={add} disabled={!name.trim()}>Enregistrer la reference candidate</Button></div>{notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <InlineNotice tone="error">{error}</InlineNotice>}</Panel></div>;
}
