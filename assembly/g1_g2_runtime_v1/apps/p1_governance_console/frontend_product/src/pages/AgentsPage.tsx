import { useMemo, useState } from "react";
import { SectionTabs } from "../components/SectionTabs";
import { useLoad } from "../lib/useLoad";
import { environmentQuery, post } from "../lib/api";
import type { ApiService, McpServer, NovaOrganization } from "../lib/api";
import { Badge, Button, InlineNotice, Loading, PageHeader, Panel, TextAreaField, TextField } from "../components/ui";
import { useEnvironment } from "../App";
import { Link } from "react-router-dom";

type Org = NovaOrganization;
type External = { agents: Array<{ id: string; name: string; state: string; kind?: string; capabilities?: string[] }> };
type Capability = { id: string; label: string };
type GmailCapabilities = { capabilities: Array<{ id: string; label: string; read_only: boolean }> };

const TEMPLATES = [
  { title: "Lecteur de dépôts GitHub", role: "Lecture du code", objective: "Lister et lire les dépôts GitHub autorisés pour m’en faire un résumé clair.", restrictions: "Ne jamais modifier un dépôt, ni publier ou supprimer quoi que ce soit." },
  { title: "Veilleur de boîte mail", role: "Suivi des mails", objective: "Compter les messages récents de ma boîte Gmail et me dire s’il y en a de nouveaux.", restrictions: "Ne jamais conserver ni recopier l’objet, l’expéditeur ou le contenu d’un mail. Ne jamais répondre." },
  { title: "Relecteur de missions", role: "Contrôle de comptes rendus", objective: "Relire le compte rendu qu’une IA m’a rendu et signaler ce qui manque ou semble incohérent.", restrictions: "Ne jamais valider à ma place. Ne rien modifier." },
];

export function AgentsPage() {
  const { environment } = useEnvironment();
  const org = useLoad<Org>("/api/v13/nova");
  const adapters = useLoad<External>("/api/agents");
  const mcp = useLoad<{ servers: McpServer[] }>(`/api/v15/mcp/servers?${environmentQuery(environment)}`);
  const apiServices = useLoad<{ services: ApiService[] }>(`/api/v15/api-client/services?${environmentQuery(environment)}`);
  const gmail = useLoad<GmailCapabilities>(`/api/v16/gmail/capabilities?${environmentQuery(environment)}`);
  const github = useLoad<{ capabilities: string[] }>(`/api/v16/github/connection?${environmentQuery(environment)}`);
  const [name, setName] = useState(""); const [role, setRole] = useState(""); const [objective, setObjective] = useState(""); const [restrictions, setRestrictions] = useState("");
  const [notice, setNotice] = useState(""); const [error, setError] = useState("");
  const capabilities = useMemo<Capability[]>(() => {
    const list: Capability[] = [
    ...(mcp.data?.servers || []).flatMap(server => (server.selected_tools || server.tools.map(tool => tool.name)).map(tool => ({ id: `MCP:${server.name}/${tool}`, label: `${server.name} · ${tool}` }))),
    ...(apiServices.data?.services || []).flatMap(service => service.operations.map(operation => ({ id: `API:${service.name}/${operation.method} ${operation.path}`, label: `${service.name} · ${operation.method} ${operation.path}` }))),
    ...(gmail.data?.capabilities || []).map(capability => ({ id: capability.id, label: capability.label })),
    ...(github.data?.capabilities || []).map(id => ({ id, label: id.endsWith("/LIST_REPOSITORIES") ? "Lister les dépôts GitHub autorisés" : "Lire le contenu GitHub autorisé" })),
    ];
    return [...new Map(list.map(item => [item.id, item])).values()];
  }, [mcp.data, apiServices.data, gmail.data, github.data, environment]);
  if (org.loading || adapters.loading || mcp.loading || apiServices.loading || gmail.loading || github.loading) return <Loading />;
  async function create() {
    setError(""); setNotice("");
    try { await post("/api/v13/nova/agents", { name, role, objective, restrictions }); setName(""); setRole(""); setObjective(""); setRestrictions(""); setNotice("Assistant créé. Cochez ci-dessous les outils qu’il peut utiliser, puis enregistrez."); await org.refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Creation refusee"); }
  }
  async function saveAgent(id: string, values: Record<string, unknown>) {
    setError(""); setNotice("");
    try { await post(`/api/v13/nova/agents/${encodeURIComponent(id)}`, values); setNotice("Enregistré."); await org.refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Enregistrement refuse"); }
  }
  return <>
    <SectionTabs group="organisation" />
    <PageHeader eyebrow={environment === "CLIENT" ? "ESPACE CLIENT" : "ESPACE FONDATEUR"} title="Assistants" help={{"purpose": "Un assistant est une fiche de poste : un nom, un rôle, ce qu’il doit faire, ce qu’il ne doit pas faire, et la liste exacte des outils qu’il a le droit d’utiliser (GitHub, Gmail…). Il ne fait rien tout seul.", "steps": ["Créez un assistant (ou partez d’un modèle ci-dessous).", "Cochez les outils qu’il peut utiliser : sans coche, il n’a aucun accès.", "Dans un processus, attribuez-lui une étape : c’est là qu’il travaille, dans les limites que vous avez fixées."], "note": "Ne cochez que le nécessaire. Vous pouvez retirer un outil à tout moment."}} description={environment === "CLIENT" ? "Un assistant fait un travail précis pour vous, avec uniquement les outils que vous lui donnez." : "Configurez les assistants et examinez les exécutants effectivement observés par le système."} />
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <InlineNotice tone="error">{error}</InlineNotice>}
    {<Panel title="Modèles prêts à l’emploi" description="Un clic remplit le formulaire ci-dessous. Vous pouvez tout modifier avant de créer l’assistant."><div className="row">{TEMPLATES.map(t => <Button key={t.title} variant="secondary" onClick={() => { setName(t.title); setRole(t.role); setObjective(t.objective); setRestrictions(t.restrictions); setNotice("Modèle chargé : vérifiez le formulaire, puis cliquez sur « Créer l’assistant »."); setError(""); }}>{t.title}</Button>)}</div></Panel>}
    {<Panel title="Créer un assistant" description="Donnez-lui un nom et expliquez ce qu’il doit faire. Il ne lance rien tout seul."><div className="form-grid"><TextField label="Nom de l’assistant" value={name} onChange={e => setName(e.target.value)} required /><TextField label="Son rôle (ex. Aide au support)" value={role} onChange={e => setRole(e.target.value)} required /><TextAreaField label="Ce qu’il doit faire" value={objective} onChange={e => setObjective(e.target.value)} required /><TextAreaField label="Ce qu’il ne doit pas faire (facultatif)" value={restrictions} onChange={e => setRestrictions(e.target.value)} /></div><div className="form-actions"><Button onClick={() => void create()} disabled={!name.trim() || !role.trim() || !objective.trim()}>Créer l’assistant</Button></div></Panel>}
    <div className="grid grid-2">
      <Panel title="Vos assistants" description="Cochez les outils que chaque assistant a le droit d’utiliser.">{(org.data?.agents || []).map(agent => <AgentCard key={agent.id} agent={agent} capabilities={capabilities} onSave={values => void saveAgent(agent.id, values)} />)}</Panel>
      {environment === "FOUNDER" && <Panel title="Exécutants observés" description="Statuts provenant des adaptateurs natifs. Aucune session externe n’est fabriquée.">{(adapters.data?.agents || []).map(agent => <div className="connection-row" key={agent.id}><div><strong>{agent.name}</strong><small>{agent.kind || agent.id}</small></div><Badge tone={agent.state.includes("AVAILABLE") || agent.state === "ACTIVE" ? "green" : "amber"}>{agent.state}</Badge></div>)}{!adapters.data?.agents?.length && <p className="muted">Aucun exécutant observé.</p>}</Panel>}
    </div>
    {environment === "FOUNDER" && <Panel title="États à distinguer"><div className="row"><Badge tone="neutral">CONFIGURE</Badge><Badge tone="blue">DISPONIBLE</Badge><Badge tone="green">CONNECTE</Badge><Badge tone="amber">QUALIFIE</Badge></div><p className="muted">La configuration ne confere ni disponibilite, ni connexion, ni qualification.</p></Panel>}
  </>;
}

function AgentCard({ agent, capabilities, onSave }: { agent: NovaOrganization["agents"][number]; capabilities: Capability[]; onSave: (values: Record<string, unknown>) => void }) {
  const [role, setRole] = useState(agent.role || ""); const [objective, setObjective] = useState(agent.objective || ""); const [mission, setMission] = useState(agent.active_mission || ""); const [restrictions, setRestrictions] = useState(agent.restrictions || "");
  const [tools, setTools] = useState<string[]>(agent.usable_tools || []);
  return <div className="stack agent-card" data-agent-id={agent.id} style={{ borderBottom: "1px solid var(--border)", paddingBottom: 14, marginBottom: 14 }}>
    <div className="space-between"><strong>{agent.name}</strong><Badge tone={agent.state === "ACTIVE" ? "green" : "amber"}>{agent.state || "CONFIGURATION_CANDIDATE"}</Badge></div>
    <div className="form-grid"><TextField label="Rôle" value={role} onChange={e => setRole(e.target.value)} /><TextField label="Mission en cours" value={mission} onChange={e => setMission(e.target.value)} /><TextAreaField label="Objectif" value={objective} onChange={e => setObjective(e.target.value)} /><TextAreaField label="Ce qu’il ne doit pas faire" value={restrictions} onChange={e => setRestrictions(e.target.value)} /></div>
    <div className="field-label">Outils autorisés</div>
    <div className="selection-list">{capabilities.map(capability => <label className="selection-item" key={capability.id}><input type="checkbox" aria-label={capability.id} checked={tools.includes(capability.id)} onChange={e => setTools(current => e.target.checked ? [...current, capability.id] : current.filter(value => value !== capability.id))} /><span>{capability.label}</span></label>)}{!capabilities.length && <span className="tool-hint">Aucun outil disponible pour l’instant. <Link to="/connections">Connectez GitHub ou une autre application</Link> pour le lui donner.</span>}</div>
    <Button variant="secondary" onClick={() => onSave({ role, objective, active_mission: mission, restrictions, usable_tools: tools })}>Enregistrer</Button>
  </div>;
}
