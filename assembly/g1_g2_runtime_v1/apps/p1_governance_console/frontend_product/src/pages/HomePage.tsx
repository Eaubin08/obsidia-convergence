import { ArrowRight, Bot, Boxes, CircleCheck, Link2, Workflow } from "lucide-react";
import { Link } from "react-router-dom";
import { useLoad } from "../lib/useLoad";
import type { NovaOrganization } from "../lib/api";
import { Badge, EmptyState, Loading, PageHeader, Panel } from "../components/ui";

type Dashboard = { authority: string; release: string; metrics?: Record<string, number>; runtime?: { connected: boolean } };
type NovaResponse = NovaOrganization & { active_organization_id: string; organizations: Array<{ organization_id: string; name: string; is_synthetic_demo: boolean }> };

export function HomePage() {
  const dashboard = useLoad<Dashboard>("/api/dashboard");
  const organization = useLoad<NovaResponse>("/api/v13/nova");
  const [mcp, apiServices] = [useLoad<{ servers: Array<{ status: string }> }>("/api/v15/mcp/servers?environment=CLIENT"), useLoad<{ services: unknown[] }>("/api/v15/api-client/services?environment=CLIENT")];
  if (dashboard.loading || organization.loading || mcp.loading || apiServices.loading) return <Loading label="Préparation de votre espace…" />;
  const org = organization.data;
  const routeCards = [
    { to: "/organization", title: "Configurer l’organisation", text: "Collaborateurs, services, responsabilités et agents.", icon: Boxes },
    { to: "/connections", title: "Connecter une ressource", text: "Applications, API, MCP et outils locaux.", icon: Link2 },
    { to: "/workflows", title: "Concevoir un processus", text: "Relier une capacité découverte à une étape candidate.", icon: Workflow },
    { to: "/agents", title: "Affecter un agent", text: "Examiner ses capacités, ses restrictions et son état réel.", icon: Bot },
  ];
  return <>
    <PageHeader eyebrow="ESPACE CLIENT" title={`Bonjour${org?.company?.name ? ` · ${org.company.name}` : ""}`} description="Reprenez la configuration de votre organisation et préparez vos opérations avec les contrôles de gouvernance intégrés." />
    <div className="metric-strip">
      <div className="stat-card"><div className="stat-value">{org?.company?.collaborators_count ?? 0}</div><div className="stat-label">Collaborateurs</div></div>
      <div className="stat-card"><div className="stat-value">{org?.company?.workflows_count ?? 0}</div><div className="stat-label">Processus de l’organisation</div></div>
      <div className="stat-card"><div className="stat-value">{mcp.data?.servers.length ?? 0}</div><div className="stat-label">Serveurs MCP configurés</div></div>
      <div className="stat-card"><div className="stat-value">{apiServices.data?.services.length ?? 0}</div><div className="stat-label">Services API configurés</div></div>
    </div>
    <Panel title="Continuer" description="Choisissez la prochaine action à réaliser.">
      <div className="grid grid-2">{routeCards.map(({ to, title, text, icon: Icon }) => <Link className="action-card" to={to} key={to}><div className="action-icon"><Icon size={18} /></div><div className="action-copy"><strong>{title}</strong><span>{text}</span></div><ArrowRight size={16} className="action-arrow" /></Link>)}</div>
    </Panel>
    <div className="grid grid-2">
      <Panel title="Organisation active" description={org?.is_synthetic_demo ? "Démonstration NOVA Commerce · données synthétiques" : "Organisation candidate · données isolées du jeu NOVA"}>
        {org ? <div className="summary-row"><div><strong>{org.company.name}</strong><small>{org.company.activity || "Activité à préciser"}</small></div><Badge tone={org.is_synthetic_demo ? "blue" : "green"}>{org.is_synthetic_demo ? "DÉMONSTRATION" : "ORGANISATION"}</Badge></div> : <EmptyState title="Organisation indisponible" description={organization.error || "Réessayez après le chargement."} />}
      </Panel>
      <Panel title="Garde-fous en vigueur" description="Les connexions et configurations ne confèrent aucune autorisation d’effet réel.">
        <div className="governance-summary"><CircleCheck size={18} /><div><strong>KX108 conserve l’autorité décisionnelle</strong><small>Frontend : aucune autorité · effets client réels : désactivés · état global : HOLD</small></div></div>
        <div className="row" style={{ marginTop: 13 }}><Badge tone="green">{dashboard.data?.authority || "KX108_ONLY"}</Badge><Badge tone="amber">RELEASE {dashboard.data?.release || "HOLD"}</Badge></div>
      </Panel>
    </div>
  </>;
}
