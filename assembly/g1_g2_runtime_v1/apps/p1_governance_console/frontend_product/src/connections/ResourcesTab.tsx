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
  async function add() { setError(""); setNotice(""); try { await post("/api/v16/resources", { name, kind, environment }); setName(""); setNotice("Référence enregistrée. Elle ne lance ni ne connecte rien."); resources.refresh(); } catch (e) { setError(e instanceof Error ? e.message : "L’enregistrement a échoué."); } }
  return <div className="stack"><Panel title="Outils sur cet ordinateur" description="Les logiciels et agents repérés ou notés ici. Les noter ne les connecte pas et ne leur donne aucun droit.">{resources.loading ? <p className="muted">Lecture en cours…</p> : (resources.data?.resources || []).length ? <div className="stack">{resources.data!.resources!.map((item, i) => <div className="summary-row" key={item.id || item.item_id || item.path || i}><div><strong>{item.name || item.path || "Ressource locale"}</strong><small>{item.category || item.path || "Type à préciser"}</small></div><Badge tone={item.runtime_connected ? "green" : "amber"}>{item.runtime_connected ? "Détecté · connecté" : "Simplement noté"}</Badge></div>)}</div> : <p className="muted">Aucun outil noté pour l’instant.</p>}</Panel>
  <Panel title="Noter un logiciel ou un agent" description="Gardez la trace d’un outil que vous utilisez. Cela ne lance aucun programme."><div className="form-grid"><TextField label="Nom de la ressource" value={name} onChange={e=>setName(e.target.value)} required /><TextField label="Type" value={kind} onChange={e=>setKind(e.target.value)} required /></div><div className="form-actions"><Button onClick={add} disabled={!name.trim()}>Enregistrer la référence</Button></div>{notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <InlineNotice tone="error">{error}</InlineNotice>}</Panel></div>;
}
