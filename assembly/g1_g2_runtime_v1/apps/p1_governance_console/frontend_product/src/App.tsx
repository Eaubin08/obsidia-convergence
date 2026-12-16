import { createContext, useContext, useMemo, useState } from "react";
import { NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { Bot, Building2, ChevronDown, CircleGauge, Database, FolderKanban, Layers3, Link2, Menu, Scale, ShieldCheck, Sparkles, Workflow } from "lucide-react";
import type { Environment } from "./lib/api";
import { HomePage } from "./pages/HomePage";
import { ConnectionsPage } from "./pages/ConnectionsPage";
import { OrganizationPage } from "./pages/OrganizationPage";
import { WorkflowsPage } from "./pages/WorkflowsPage";
import { AgentsPage } from "./pages/AgentsPage";
import { FounderDirectionPage } from "./pages/FounderDirectionPage";
import { GovernancePage } from "./pages/GovernancePage";
import { BuildPage } from "./pages/BuildPage";

type EnvironmentContextValue = { environment: Environment; setEnvironment: (environment: Environment) => void };
const EnvironmentContext = createContext<EnvironmentContextValue | null>(null);
export function useEnvironment() {
  const value = useContext(EnvironmentContext);
  if (!value) throw new Error("EnvironmentContext unavailable");
  return value;
}

const clientNavigation = [
  { to: "/", label: "Espace de travail", icon: CircleGauge, end: true },
  { to: "/organization", label: "Organisation", icon: Building2 },
  { to: "/connections", label: "Connexions", icon: Link2 },
  { to: "/workflows", label: "Processus", icon: Workflow },
  { to: "/agents", label: "Agents & ressources", icon: Bot },
  { to: "/improve", label: "Analyser & construire", icon: Sparkles },
];

const founderNavigation = [
  { to: "/", label: "Direction", icon: CircleGauge, end: true },
  { to: "/connections", label: "Connexions", icon: Link2 },
  { to: "/agents", label: "Exécutants", icon: Bot },
  { to: "/projects", label: "Projets & campagnes", icon: FolderKanban },
  { to: "/heritage", label: "Patrimoine", icon: Layers3 },
  { to: "/governance", label: "Gouvernance", icon: Scale },
  { to: "/qualification", label: "Capacités natives", icon: Database },
];

function pageTitle(path: string, env: Environment) {
  if (path === "/") return env === "CLIENT" ? "Espace de travail" : "Direction Obsidia";
  return ({
    "/organization": "Organisation",
    "/connections": "Centre de connexion",
    "/workflows": "Processus",
    "/agents": env === "CLIENT" ? "Agents & ressources" : "Exécutants",
    "/improve": "Analyser & construire",
    "/projects": "Projets & campagnes",
    "/heritage": "Patrimoine",
    "/governance": "Gouvernance",
    "/qualification": "Capacités natives",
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
      <nav className="primary-nav" aria-label="Navigation principale">{navigation.map(({ to, label, icon: Icon, end }) => <NavLink key={to} to={to} end={end} onClick={() => setMobileNav(false)} className={({ isActive }) => `nav-link ${isActive ? "active" : ""}`}><Icon size={17} strokeWidth={1.8} /><span>{label}</span></NavLink>)}</nav>
      <div className="sidebar-bottom"><div className="sidebar-status"><span className="status-indicator" /><div><strong>Autorité KX108</strong><small>Exécution réelle : HOLD</small></div></div><div className="sidebar-version">Espace produit indépendant · V1</div></div>
    </aside>
    {mobileNav && <button className="mobile-scrim" aria-label="Fermer la navigation" onClick={() => setMobileNav(false)} />}
    <main className="main-area">
      <header className="topbar"><button className="icon-button mobile-menu" onClick={() => setMobileNav(!mobileNav)} aria-label="Ouvrir la navigation"><Menu size={19} /></button><div className="breadcrumbs"><span>{environment === "CLIENT" ? "Client" : "Fondateur"}</span><span className="crumb-sep">/</span><strong>{pageTitle(location.pathname, environment)}</strong></div><div className="topbar-actions"><div className="security-label"><ShieldCheck size={15} /><span>KX108 · aucun effet réel sans contrôle</span></div><button className="topbar-profile" title="Paramètres"><span className="avatar">{environment === "CLIENT" ? "C" : "F"}</span><ChevronDown size={14} /></button></div></header>
      <div className="page-content"><Routes>
        <Route path="/" element={environment === "CLIENT" ? <HomePage /> : <FounderDirectionPage />} />
        <Route path="/organization" element={environment === "CLIENT" ? <OrganizationPage /> : <Navigate to="/" replace />} />
        <Route path="/connections" element={<ConnectionsPage />} />
        <Route path="/workflows" element={environment === "CLIENT" ? <WorkflowsPage /> : <Navigate to="/projects" replace />} />
        <Route path="/agents" element={<AgentsPage />} />
        <Route path="/improve" element={environment === "CLIENT" ? <BuildPage mode="improve" /> : <Navigate to="/" replace />} />
        <Route path="/projects" element={environment === "FOUNDER" ? <FounderDirectionPage showCampaigns /> : <Navigate to="/" replace />} />
        <Route path="/heritage" element={environment === "FOUNDER" ? <BuildPage mode="heritage" /> : <Navigate to="/" replace />} />
        <Route path="/governance" element={<GovernancePage />} />
        <Route path="/qualification" element={<BuildPage mode="qualification" />} />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Routes></div>
    </main>
  </div>;
}
