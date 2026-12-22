import { useMemo, useState } from "react";
import { useLoad } from "../lib/useLoad";
import { environmentQuery, post } from "../lib/api";
import type { ApiService, McpServer, NovaOrganization } from "../lib/api";
import { Advanced, Badge, Button, Dialog, EmptyState, InlineNotice, Loading, PageHeader, Panel, TextAreaField, TextField } from "../components/ui";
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
  const adapters = useLoad<External>(environment === "FOUNDER" ? "/api/agents" : "");
  const mcp = useLoad<{ servers: McpServer[] }>(`/api/v15/mcp/servers?${environmentQuery(environment)}`);
  const apiServices = useLoad<{ services: ApiService[] }>(`/api/v15/api-client/services?${environmentQuery(environment)}`);
  const gmail = useLoad<GmailCapabilities>(`/api/v16/gmail/capabilities?${environmentQuery(environment)}`);
  const github = useLoad<{ capabilities: string[] }>(`/api/v16/github/connection?${environmentQuery(environment)}`);
  const [name, setName] = useState(""); const [role, setRole] = useState(""); const [objective, setObjective] = useState(""); const [restrictions, setRestrictions] = useState("");
  const [notice, setNotice] = useState(""); const [error, setError] = useState("");
  const [managed, setManaged] = useState<string | null>(null);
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
  async function createWith(values: { name: string; role: string; objective: string; restrictions: string }, openAfter: boolean) {
    setError(""); setNotice("");
    try {
      const res = await post<{ agent: { id: string } }>("/api/v13/nova/agents", values);
      setName(""); setRole(""); setObjective(""); setRestrictions(""); await org.refresh();
      if (openAfter) { setManaged(res.agent.id); setNotice("Assistant créé. Cochez les outils qu’il peut utiliser, puis enregistrez."); }
      else setNotice("Assistant créé. Cliquez sur « Gérer » pour lui donner des outils.");
    }
    catch (e) { setError(e instanceof Error ? e.message : "Creation refusee"); }
  }
  const create = () => createWith({ name, role, objective, restrictions }, true);
  async function saveAgent(id: string, values: Record<string, unknown>) {
    setError(""); setNotice("");
    try { await post(`/api/v13/nova/agents/${encodeURIComponent(id)}`, values); setNotice("Enregistré."); await org.refresh(); }
    catch (e) { setError(e instanceof Error ? e.message : "Enregistrement refuse"); }
  }
  const agents = org.data?.agents || [];
  const managedAgent = agents.find((a) => a.id === managed) || null;
  return <>
    <PageHeader eyebrow={environment === "CLIENT" ? "ESPACE CLIENT" : "ESPACE FONDATEUR"} title="Assistants" help={{"purpose":"Un assistant est une fiche de poste : un nom, un rôle, ce qu’il doit faire, ce qu’il ne doit pas faire, et la liste exacte des outils qu’il a le droit d’utiliser (GitHub, Gmail…). Il ne fait rien tout seul.","steps":["Créez un assistant à partir d’un modèle (un clic), ou sur mesure.","Cliquez sur « Gérer » et cochez ses outils : sans coche, il n’a aucun accès.","Dans Mes processus, attribuez-le à une étape : c’est là qu’il travaille, dans les limites que vous avez fixées."],"note":"Ne cochez que le nécessaire. Vous pouvez retirer un outil à tout moment."}} description="Des collaborateurs numériques avec un rôle précis et uniquement les outils que vous leur donnez." />
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <InlineNotice tone="error">{error}</InlineNotice>}

    <Panel title="Mes assistants" description={agents.length ? "Cliquez sur « Gérer » pour changer son rôle ou ses outils." : undefined}>
      {agents.length === 0
        ? <EmptyState title="Aucun assistant pour l’instant" description="Choisissez un modèle prêt à l’emploi ci-dessous : un clic suffit." />
        : <div className="grid grid-3">{agents.map((agent) => {
          const toolCount = (agent.usable_tools || []).length;
          return <article className="app-card" key={agent.id} data-agent-id={agent.id}>
            <div className="app-name">{agent.name}</div><div className="app-family">{agent.role || "Sans rôle défini"}</div>
            <p className="muted small">{toolCount ? `${toolCount} outil(s) autorisé(s)` : "Aucun outil autorisé : il ne peut encore rien utiliser."}</p>
            <div className="app-state"><Badge tone={toolCount ? "green" : "amber"}>{toolCount ? "Prêt" : "Sans outil"}</Badge><Button variant="secondary" onClick={() => setManaged(agent.id)}>Gérer</Button></div>
          </article>;
        })}</div>}
    </Panel>

    <Panel title="Prêts à l’emploi" description="Un clic crée l’assistant ; vous choisirez ensuite ses outils.">
      <div className="grid grid-3">{TEMPLATES.map((t) => <article className="app-card" key={t.title}>
        <div className="app-name">{t.title}</div><div className="app-family">{t.role}</div><p className="muted small">{t.objective}</p>
        <div className="app-state"><span /><Button onClick={() => void createWith({ name: t.title, role: t.role, objective: t.objective, restrictions: t.restrictions }, true)}>Créer</Button></div>
      </article>)}</div>
    </Panel>

    <Advanced title="Créer un assistant sur mesure">
      <Panel title="Créer un assistant" description="Donnez-lui un nom et expliquez ce qu’il doit faire. Il ne lance rien tout seul."><div className="form-grid"><TextField label="Nom de l’assistant" value={name} onChange={e => setName(e.target.value)} required /><TextField label="Son rôle (ex. Aide au support)" value={role} onChange={e => setRole(e.target.value)} required /><TextAreaField label="Ce qu’il doit faire" value={objective} onChange={e => setObjective(e.target.value)} required /><TextAreaField label="Ce qu’il ne doit pas faire (facultatif)" value={restrictions} onChange={e => setRestrictions(e.target.value)} /></div><div className="form-actions"><Button onClick={() => void create()} disabled={!name.trim() || !role.trim() || !objective.trim()}>Créer l’assistant</Button></div></Panel>
    </Advanced>

    {environment === "FOUNDER" && <Advanced title="Outils locaux détectés sur ce PC (exécutants observés)">
      <p className="muted small">Statuts provenant des adaptateurs natifs. Aucune session externe n’est fabriquée. La configuration ne confère ni disponibilité, ni connexion, ni qualification.</p>
      {(adapters.data?.agents || []).map(agent => <div className="connection-row" key={agent.id}><div><strong>{agent.name}</strong><small>{agent.kind || agent.id}</small></div><Badge tone={agent.state.includes("AVAILABLE") || agent.state === "ACTIVE" ? "green" : "amber"}>{agent.state}</Badge></div>)}
      {!adapters.data?.agents?.length && <p className="muted">Aucun exécutant observé.</p>}
    </Advanced>}

    <Dialog open={!!managedAgent} onClose={() => setManaged(null)} title={managedAgent ? `Gérer : ${managedAgent.name}` : ""} description="Cochez les outils que cet assistant a le droit d’utiliser.">
      {managedAgent && <AgentCard key={managedAgent.id} agent={managedAgent} capabilities={capabilities} onSave={values => void saveAgent(managedAgent.id, values)} />}
    </Dialog>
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
