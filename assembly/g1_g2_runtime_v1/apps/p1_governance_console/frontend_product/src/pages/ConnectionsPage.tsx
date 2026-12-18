import { useState } from "react";
import { Cable, CloudCog, LaptopMinimal, Link2, PlugZap } from "lucide-react";
import { useEnvironment } from "../App";
import { PageHeader, Panel } from "../components/ui";
import { AppsTab } from "../connections/AppsTab";
import { McpTab } from "../connections/McpTab";
import { ApiTab } from "../connections/ApiTab";
import { ResourcesTab } from "../connections/ResourcesTab";
import { SavedConnectionsTab } from "../connections/SavedConnectionsTab";

const tabs = [
  { id: "apps", label: "Applications", icon: CloudCog },
  { id: "saved", label: "Mes connexions", icon: Link2 },
  { id: "mcp", label: "Serveurs MCP (avancé)", icon: Cable },
  { id: "api", label: "API (avancé)", icon: PlugZap },
  { id: "local", label: "Outils locaux", icon: LaptopMinimal },
] as const;
type TabId = typeof tabs[number]["id"];

export function ConnectionsPage() {
  const { environment } = useEnvironment();
  const [active, setActive] = useState<TabId>("apps");
  return <>
    <PageHeader eyebrow={`${environment === "CLIENT" ? "ESPACE CLIENT" : "ESPACE FONDATEUR"} · CONNEXIONS`} title="Centre de connexion" description="Connectez vos applications et vos outils. Commencez par l’onglet Applications ; les autres onglets sont réservés aux utilisateurs avancés." />
    <Panel className="connection-panel">
      <div className="tab-list" role="tablist" aria-label="Types de connexion">{tabs.map(({ id, label, icon: Icon }) => <button key={id} role="tab" aria-selected={active === id} className={`tab-button ${active === id ? "active" : ""}`} onClick={() => setActive(id)}><Icon size={14} />{label}</button>)}</div>
      {active === "apps" && <AppsTab />}
      {active === "mcp" && <McpTab />}
      {active === "api" && <ApiTab />}
      {active === "local" && <ResourcesTab />}
      {active === "saved" && <SavedConnectionsTab onEdit={(type) => setActive(type)} />}
    </Panel>
  </>;
}
