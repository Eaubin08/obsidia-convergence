import { createContext, useContext, useMemo, useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Bot, Building2, KeyRound, ChevronDown, CircleGauge, Database, FolderKanban, Gavel, Wrench, Layers3, Link2, Menu, Scale, ShieldCheck, Sparkles, Workflow } from "lucide-react";
import type { Environment } from "./lib/api";
import { HomePage } from "./pages/HomePage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { OrganizationPage } from "./pages/OrganizationPage";
import { WorkflowsPage } from "./pages/WorkflowsPage";
import { AgentsPage } from "./pages/AgentsPage";
import { MissionsPage } from "./pages/MissionsPage";
import { DecisionsPage } from "./pages/DecisionsPage";
import { ApprovalsPage } from "./pages/ApprovalsPage";
import { HistoryProofsPage } from "./pages/HistoryProofsPage";
import { PilotagePage } from "./pages/PilotagePage";
import { ImprovePage } from "./pages/ImprovePage";
import { GovernedExecutionPage } from "./pages/GovernedExecutionPage";
import { GovernancePage } from "./pages/GovernancePage";
import { BuildPage } from "./pages/BuildPage";
import { CapabilityMatrixPage } from "./pages/CapabilityMatrixPage";

type EnvironmentContextValue = { environment: Environment; setEnvironment: (environment: Environment) => void };
const EnvironmentContext = createContext<EnvironmentContextValue | null>(null);
export function useEnvironment() {
  const value = useContext(EnvironmentContext);
  if (!value) throw new Error("EnvironmentContext unavailable");
  return value;
}

const clientNavigation = [
  { to: "/", label: "Accueil", icon: CircleGauge, end: true },
  { to: "/organization", label: "Organisation", icon: Building2 },
  { to: "/connections", label: "Connexions", icon: Link2 },
  { to: "/workflows", label: "Processus", icon: Workflow },
  { to: "/agents", label: "Assistants", icon: Bot },
  { to: "/improve", label: "Améliorer", icon: Sparkles },
];

const founderNavigation = [
  { to: "/", label: "Accueil", icon: CircleGauge, end: true },
  { to: "/organization", label: "Organisation", icon: Building2 },
  { to: "/connections", label: "Connexions", icon: Link2 },
  { to: "/workflows", label: "Processus", icon: Workflow },
  { to: "/agents", label: "Assistants", icon: Bot },
  { to: "/projects", label: "Missions", icon: FolderKanban },
  { to: "/decisions", label: "Décisions", icon: Gavel },
  { to: "/approvals", label: "Approbations", icon: KeyRound },
];

const founderAdvancedNavigation = [
  { to: "/heritage", label: "Historique & preuves", icon: Layers3 },
  { to: "/improve", label: "Améliorer", icon: Sparkles },
  { to: "/pilotage", label: "Pilotage de l’organisation", icon: Building2 },
  { to: "/governed", label: "Exécution gouvernée", icon: ShieldCheck },
  { to: "/build", label: "Construire et réparer", icon: Wrench },
  { to: "/governance", label: "Sécurité", icon: Scale },
  { to: "/qualification", label: "État des fonctions", icon: Database },
];

function pageTitle(path: string, _env: Environment) {
  if (path === "/") return "Accueil";
  return ({
    "/organization": "Organisation",
    "/connections": "Centre de connexion",
    "/workflows": "Processus",
    "/agents": "Assistants",
    "/improve": "Améliorer",
    "/projects": "Missions",
    "/decisions": "Décisions",
    "/approvals": "Approbations",
    "/heritage": "Historique & preuves",
    "/build": "Construire et réparer",
    "/governed": "Exécution gouvernée",
    "/pilotage": "Pilotage de l’organisation",
    "/governance": "Sécurité et preuves",
    "/qualification": "État des fonctions",
  } as Record<string, string>)[path] || "OBSIDIA P1";
}

export function App() {
  const [environment, setEnvironmentState] = useState<Environment>(() => localStorage.getItem("obsidia.product.environment") === "FOUNDER" ? "FOUNDER" : "CLIENT");
  const setEnvironment = (value: Environment) => {
    localStorage.setItem("obsidia.product.environment", value);
    setEnvironmentState(value);
  };
  const context = useMemo(() => ({ environment, setEnvironment }), [environment]);

  return <EnvironmentContext.Provider value={context}><ProductShell /></EnvironmentContext.Provider>;
}

function ProductShell() {
  const { environment, setEnvironment } = useEnvironment();
  const location = useLocation();
  const navigation = environment === "CLIENT" ? clientNavigation : founderNavigation;
  const [mobileNav, setMobileNav] = useState(false);

  return <div className={`product-shell ${mobileNav ? "mobile-nav-open" : ""}`}>
    <aside className="sidebar">
      <div className="brand"><div className="brand-mark">O<span>.</span></div><div><strong>OBSIDIA</strong><small>Product 1</small></div></div>
      <div className="environment-switch" aria-label="Environnement"><button className={environment === "CLIENT" ? "selected" : ""} onClick={() => setEnvironment("CLIENT")}>Client</button><button className={environment === "FOUNDER" ? "selected" : ""} onClick={() => setEnvironment("FOUNDER")}>Fondateur</button></div>
      <div className="sidebar-section-label">ESPACE {environment === "CLIENT" ? "CLIENT" : "FONDATEUR"}</div>
      <nav className="primary-nav" aria-label="Navigation principale">{navigation.map(({ to, label, icon: Icon, end }) => <NavLink key={to} to={to} end={end} onClick={() => setMobileNav(false)} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}><Icon size={17} strokeWidth={1.8} /><span>{label}</span></NavLink>)}
        {environment === "FOUNDER" && <><div className="sidebar-section-label nav-subsection">AVANCÉ</div>{founderAdvancedNavigation.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} onClick={() => setMobileNav(false)} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}><Icon size={17} strokeWidth={1.8} /><span>{label}</span></NavLink>)}</>}</nav>
      <div className="sidebar-bottom"><div className="sidebar-status"><span className="status-indicator" /><div><strong>Autorité KX108</strong><small>Exécution réelle : HOLD</small></div></div><div className="sidebar-version">Espace produit indépendant · V1</div></div>
    </aside>
    {mobileNav && <button className="mobile-scrim" aria-label="Fermer la navigation" onClick={() => setMobileNav(false)} />}
    <main className="main-area">
      <header className="topbar"><button className="icon-button mobile-menu" onClick={() => setMobileNav(!mobileNav)} aria-label="Ouvrir la navigation"><Menu size={19} /></button><div className="breadcrumbs"><span>{environment === "CLIENT" ? "Client" : "Fondateur"}</span><span className="crumb-sep">/</span><strong>{pageTitle(location.pathname, environment)}</strong></div><div className="topbar-actions"><div className="security-label"><ShieldCheck size={15} /><span>Mode sécurisé · aucune action réelle sans validation</span></div><button className="topbar-profile" title="Paramètres"><span className="avatar">{environment === "CLIENT" ? "C" : "F"}</span><ChevronDown size={14} /></button></div></header>
      <div className="page-content" key={environment}><Routes>
        <Route path="/" element={<HomePage />} />
        <Route path="/organization" element={<OrganizationPage />} />
        <Route path="/connections" element={<ConnectionsPage />} />
        <Route path="/workflows" element={<WorkflowsPage />} />
        <Route path="/agents" element={<AgentsPage />} />
        <Route path="/improve" element={<ImprovePage />} />
        <Route path="/projects" element={environment === "FOUNDER" ? <MissionsPage /> : <Navigate to="/" replace />} />
        <Route path="/heritage" element={environment === "FOUNDER" ? <HistoryProofsPage /> : <Navigate to="/" replace />} />
        <Route path="/pilotage" element={<PilotagePage />} />
        <Route path="/governed" element={environment === "FOUNDER" ? <GovernedExecutionPage /> : <Navigate to="/" replace />} />
        <Route path="/build" element={environment === "FOUNDER" ? <BuildPage mode="heritage" /> : <Navigate to="/" replace />} />
        <Route path="/approvals" element={environment === "FOUNDER" ? <ApprovalsPage /> : <Navigate to="/" replace />} />
        <Route path="/decisions" element={environment === "FOUNDER" ? <DecisionsPage /> : <Navigate to="/" replace />} />
        <Route path="/governance" element={<GovernancePage />} />
        <Route path="/qualification" element={<CapabilityMatrixPage />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes></div>
    </main>
  </div>;
}
