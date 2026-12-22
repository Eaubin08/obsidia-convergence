import { memo, useMemo } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import type { Environment } from "../lib/api";
import { legacyRoutes } from "../App";
import { ActivityPage, FavoritesPage, MissionsRegistryPage, PreferencesPage, RegistryPage, TestsPage } from "../features/misc";
import { BuildNeedPage, ClientDiscussion, ClientHistory, ClientInterventions, CoherencePage, ConstitutionPage, DocumentsPage, FichePage, OperationPage, OrgChartPage } from "../features/client";
import { CalcPage, MemoryPage, PatrimonyPage, ProofsPage, SurfacesPage, UwgPage } from "../features/patrimony";
import { ChatPage, DashboardPage, DiscussionPage, WorkPage } from "../features/work";
import { DerivedPage, FilePage, LocationsPage, TrashPage } from "../features/files";
import { FilesPage } from "../features/explorer";
import { HomePage as FounderHome, IndexPage, TerminalsPage } from "../features/home";
import { EnginePage, LayersPage, RegistriesPage, ResourcePage, ResourcesPage, VaultPage } from "../features/resources";
import { GitPage } from "../features/git";
import { InfraPage, SystemPage } from "../features/system";
import { InterventionsPage } from "../features/interventions";
import { ProjectPage, ProjectsPage } from "../features/projects";
import { SessionPage } from "../features/session";

type P = { params: URLSearchParams; p: Record<string, string> };
function At({ render }: { render: (x: P) => React.ReactNode }) { const { search } = useLocation(); const p = useParams() as Record<string, string>; const params = useMemo(() => new URLSearchParams(search), [search]); return <>{render({ params, p })}</>; }
const at = (render: (x: P) => React.ReactNode) => <At render={render} />;

const founder = <>
  <Route path="/" element={<Navigate to="/accueil" replace />} /><Route path="/accueil" element={<FounderHome />} /><Route path="/terminaux" element={<TerminalsPage />} /><Route path="/obsidia" element={<IndexPage name="obsidia" />} /><Route path="/p1" element={<IndexPage name="p1" />} /><Route path="/machines" element={<IndexPage name="machines" />} /><Route path="/bureau" element={<DashboardPage />} /><Route path="/discussion" element={<DiscussionPage />} /><Route path="/interventions" element={<InterventionsPage />} />
  <Route path="/travail" element={at(({ params }) => <WorkPage params={params} />)} /><Route path="/activite" element={at(({ params }) => <ActivityPage params={params} />)} /><Route path="/chat" element={at(({ params }) => <ChatPage params={params} />)} />
  <Route path="/session/:tool/:id" element={at(({ p }) => <SessionPage key={`${p.tool}${p.id}`} tool={p.tool} id={p.id} />)} /><Route path="/projets" element={<ProjectsPage />} /><Route path="/projet/:id" element={at(({ p }) => <ProjectPage key={p.id} id={p.id} />)} /><Route path="/missions-registre" element={<MissionsRegistryPage />} />
  <Route path="/fichiers" element={at(({ params }) => <FilesPage params={params} />)} /><Route path="/fichier" element={at(({ params }) => <FilePage key={params.get("chemin")} params={params} />)} /><Route path="/corbeille" element={<TrashPage />} /><Route path="/emplacements" element={at(({ params }) => <LocationsPage params={params} />)} /><Route path="/transformations" element={<DerivedPage />} />
  <Route path="/git" element={at(({ params }) => <GitPage key={params.get("repo") || "liste"} params={params} />)} /><Route path="/tests" element={at(({ params }) => <TestsPage params={params} />)} />
  <Route path="/ressources" element={at(({ params }) => <ResourcesPage key={params.get("famille")} params={params} />)} /><Route path="/ressource/:id" element={at(({ p }) => <ResourcePage key={p.id} id={p.id} />)} /><Route path="/coffre" element={<VaultPage />} /><Route path="/moteurs/:name" element={at(({ p }) => <EnginePage key={p.name} name={p.name} />)} /><Route path="/couches" element={at(({ params }) => <LayersPage params={params} />)} /><Route path="/registres-capacites" element={<RegistriesPage />} />
  <Route path="/patrimoine/:family" element={at(({ p, params }) => <PatrimonyPage key={p.family} family={p.family} params={params} />)} /><Route path="/calcul" element={<CalcPage />} /><Route path="/preuves" element={<ProofsPage />} /><Route path="/memoire" element={at(({ params }) => <MemoryPage params={params} />)} /><Route path="/surfaces" element={<SurfacesPage />} /><Route path="/uwg" element={at(({ params }) => <UwgPage params={params} />)} />
  <Route path="/infra/:view" element={at(({ p, params }) => <InfraPage view={p.view} params={params} />)} /><Route path="/systeme/:view" element={at(({ p, params }) => <SystemPage view={p.view} params={params} />)} /><Route path="/vue/:name" element={at(({ p }) => <RegistryPage key={p.name} name={p.name} />)} />
</>;
const client = <>
  <Route path="/client/discussion" element={<ClientDiscussion />} /><Route path="/client/activites" element={<ClientHistory mode="activites" />} /><Route path="/client/interventions" element={<ClientInterventions />} /><Route path="/client/historique" element={<ClientHistory mode="historique" />} /><Route path="/client/decisions" element={<ClientHistory mode="decisions" />} />
  <Route path="/client/constitution" element={<ConstitutionPage />} /><Route path="/client/operation" element={<OperationPage />} /><Route path="/client/coherence" element={<CoherencePage />} /><Route path="/client/construire" element={at(({ params }) => <BuildNeedPage params={params} />)} /><Route path="/client/documents" element={<DocumentsPage />} />
</>;
const both = <>
  <Route path="/organigramme" element={at(({ params }) => <OrgChartPage params={params} />)} /><Route path="/fiches/:section" element={at(({ p }) => <FichePage key={p.section} section={p.section} />)} /><Route path="/favoris" element={at(({ params }) => <FavoritesPage params={params} />)} /><Route path="/tags" element={at(({ params }) => <FavoritesPage key={params.get("t")} tags params={params} />)} /><Route path="/preferences" element={<PreferencesPage />} />
</>;
const OWN = /^\/(accueil|terminaux|obsidia|p1|machines|bureau|discussion|interventions|travail|activite|chat|session|projets|projet|missions-registre|fichiers|fichier|corbeille|emplacements|transformations|git|tests|ressources|ressource|coffre|moteurs|couches|registres-capacites|patrimoine|calcul|preuves|memoire|surfaces|uwg|infra|systeme|vue|client|organigramme|fiches|favoris|tags|preferences)(\/|$|\?)/;

/** Chaque onglet rend sa propre adresse : le changement d'onglet ne démonte rien. */
export const SpaceRoutes = memo(function SpaceRoutes({ path, environment }: { path: string; environment: Environment }) {
  const view = <Routes location={path}>{both}{environment === "FOUNDER" ? founder : client}{legacyRoutes(environment)}</Routes>;
  return OWN.test(path) || path === "/bureau" ? <div className="ob-own">{view}</div> : <div className="page-content">{view}</div>;
});
