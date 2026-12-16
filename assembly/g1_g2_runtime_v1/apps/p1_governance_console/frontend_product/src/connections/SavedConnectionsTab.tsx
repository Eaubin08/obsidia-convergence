import { useEnvironment } from "../App";
import { Badge, Button, EmptyState, Panel } from "../components/ui";
import { environmentQuery, remove } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import type { ApiService, McpServer } from "../lib/api";

export function SavedConnectionsTab({ onEdit }: { onEdit: (type: "mcp" | "api" | "apps") => void }) {
  const { environment } = useEnvironment(); const query = environmentQuery(environment);
  const mcp = useLoad<{servers:McpServer[]}>(`/api/v15/mcp/servers?${query}`); const api = useLoad<{services:ApiService[]}>(`/api/v15/api-client/services?${query}`);
  async function del(url:string) { if (!window.confirm("Supprimer cette configuration et son secret associé ?")) return; await remove(url); await Promise.all([mcp.refresh(),api.refresh()]); }
  return <div className="stack"><Panel title="Serveurs MCP" description="Les outils restent disponibles selon leur sélection et les contrôles natifs.">{(mcp.data?.servers||[]).length ? mcp.data!.servers.map(s=><div className="connection-row" key={s.server_id}><div><strong>{s.name}</strong><small>{s.transport} · {s.tools?.length||0} outils découverts · {s.url||s.command}</small></div><Badge tone={s.status==="CONNECTED_DISCOVERED"?"green":"amber"}>{s.status}</Badge><Button variant="ghost" onClick={()=>onEdit("mcp")}>Modifier</Button><Button variant="danger" onClick={()=>del(`/api/v15/mcp/servers/${encodeURIComponent(s.server_id)}?${query}`)}>Supprimer</Button></div>) : <EmptyState title="Aucun serveur enregistré" description="Ajoutez un serveur MCP pour négocier et découvrir ses capacités." action={<Button onClick={()=>onEdit("mcp")}>Ajouter un serveur</Button>} />}</Panel>
  <Panel title="API configurées" description="Les secrets ne sont jamais restitués par ces routes.">{(api.data?.services||[]).length ? api.data!.services.map(s=><div className="connection-row" key={s.service_id}><div><strong>{s.name}</strong><small>{s.base_url} · {s.operations.length} opérations · {s.has_secret?"secret conservé dans le coffre":"sans secret"}</small></div><Badge tone="blue">{s.observed_status}</Badge><Button variant="ghost" onClick={()=>onEdit("api")}>Modifier</Button><Button variant="danger" onClick={()=>del(`/api/v15/api-client/services/${encodeURIComponent(s.service_id)}?${query}`)}>Supprimer</Button></div>) : <EmptyState title="Aucune API enregistrée" description="Définissez une API REST ou importez une spécification OpenAPI." action={<Button onClick={()=>onEdit("api")}>Ajouter une API</Button>} />}</Panel></div>;
}
