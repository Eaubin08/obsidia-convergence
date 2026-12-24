import { lazy, memo, Suspense, useMemo } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import type { Environment } from "../lib/api";
import { ActivityPage, FavoritesPage, PreferencesPage, TestsPage } from "../features/misc";
import { AgentsPage } from "../features/agents";
import { ProjectPage } from "../features/carte";
import { GuideHint } from "../features/guide";
import { ChantierPage, ChantiersPage } from "../features/chantiers";
import { ChatPage } from "../features/work";
import { DerivedPage, FilePage, LocationsPage, TrashPage } from "../features/files";
import { DiscussionPage } from "../features/conversation";
import { FilesPage } from "../features/explorer";
import { GitPage } from "../features/git";
import { HomePage, MachinesPage, TerminalsPage } from "../features/accueil";
import { AssistantsPage, RelaisPage } from "../features/assistants";
import { DocumentationPage, SessionsEspacePage } from "../features/dossier";
import { InfraPage, SystemPage } from "../features/system";
import { RangerPage } from "../features/ranger";
import { ResourcePage, ResourcesPage, VaultPage } from "../features/resources";
import { SessionPage } from "../features/session";
import { TraiterPage } from "../features/traiter";
import { spaceOf } from "../workspaces/founder/tree";
import { ClientViews, SpaceFrame } from "./SpaceNav";

type P = { params: URLSearchParams; p: Record<string, string> };
function At({ render }: { render: (x: P) => React.ReactNode }) { const { search } = useLocation(); const p = useParams() as Record<string, string>; const params = useMemo(() => new URLSearchParams(search), [search]); return <>{render({ params, p })}</>; }
const at = (render: (x: P) => React.ReactNode) => <At render={render} />;
const Metier = lazy(() => import("./MetierRoutes")); const Spaces = lazy(() => import("./FounderSpaces")); const Client = lazy(() => import("./ClientRoutes"));
const Wait = () => <p className="ob-empty">Ouverture…</p>;

const founder = <>
  <Route path="/accueil" element={<HomePage />} /><Route path="/projets" element={at(({ params }) => <ChantiersPage key={params.get("vue") || ""} params={params} />)} /><Route path="/carte/:id" element={at(({ p }) => <ProjectPage key={p.id} id={p.id} />)} /><Route path="/chantier/:id" element={at(({ p }) => <ChantierPage key={p.id} id={p.id} />)} /><Route path="/ranger" element={at(({ params }) => <RangerPage key={params.toString()} params={params} />)} /><Route path="/git" element={at(({ params }) => <GitPage key={params.get("repo") || `d${params.get("dossier") ?? "liste"}`} params={params} />)} /><Route path="/tests" element={at(({ params }) => <TestsPage params={params} />)} />
  <Route path="/travail" element={at(({ params }) => <AgentsPage params={params} />)} /><Route path="/activite" element={at(({ params }) => <ActivityPage params={params} />)} /><Route path="/session/:tool/:id" element={at(({ p, params }) => <SessionPage key={`${p.tool}${p.id}${params.get("position") || ""}`} tool={p.tool} id={p.id} position={params.get("position") || undefined} />)} /><Route path="/chat" element={at(({ params }) => <ChatPage params={params} />)} /><Route path="/discussion" element={at(({ params }) => <DiscussionPage params={params} />)} /><Route path="/a-traiter" element={<TraiterPage />} />
  <Route path="/fichiers" element={at(({ params }) => <FilesPage params={params} />)} /><Route path="/fichier" element={at(({ params }) => <FilePage key={params.get("chemin")} params={params} />)} /><Route path="/corbeille" element={<TrashPage />} /><Route path="/emplacements" element={at(({ params }) => <LocationsPage params={params} />)} /><Route path="/transformations" element={<DerivedPage />} /><Route path="/documentation" element={at(({ params }) => <DocumentationPage params={params} />)} /><Route path="/terminaux" element={<TerminalsPage />} /><Route path="/assistants" element={at(({ params }) => <AssistantsPage params={params} />)} /><Route path="/relais" element={at(({ params }) => <RelaisPage key={params.get("de") || ""} params={params} />)} /><Route path="/espace/sessions" element={<SessionsEspacePage />} />
  <Route path="/ressources" element={at(({ params }) => <ResourcesPage key={params.get("famille")} params={params} />)} /><Route path="/ressources/connexions" element={<Metier name="connexions" />} /><Route path="/ressource/:id" element={at(({ p }) => <ResourcePage key={p.id} id={p.id} />)} /><Route path="/coffre" element={<VaultPage />} />
  <Route path="/machines" element={<MachinesPage />} /><Route path="/infra/:view" element={at(({ p, params }) => <InfraPage view={p.view} params={params} />)} /><Route path="/systeme/:view" element={at(({ p, params }) => <SystemPage view={p.view} params={params} />)} />
  <Route path="/stack/*" element={<Spaces space="stack" />} /><Route path="/patrimoine/*" element={<Spaces space="patrimoine" />} /><Route path="/p1/*" element={<Spaces space="p1" />} /><Route path="*" element={<Navigate to="/accueil" replace />} />
</>;
const both = <><Route path="/favoris" element={at(({ params }) => <FavoritesPage params={params} />)} /><Route path="/tags" element={at(({ params }) => <FavoritesPage key={params.get("t")} tags params={params} />)} /><Route path="/preferences" element={<PreferencesPage />} /></>;

/** Chaque onglet rend sa propre adresse : le changement d'onglet ne démonte rien. Les espaces se chargent à la première visite. */
export const SpaceRoutes = memo(function SpaceRoutes({ path, environment, guide, panneau }: { path: string; environment: Environment; guide: () => void; panneau?: boolean }) {
  const space = environment === "FOUNDER" ? spaceOf(path) : undefined; const view = <Suspense fallback={<Wait />}><Routes location={path}>{both}{environment === "FOUNDER" ? founder : <Route path="*" element={<Client />} />}</Routes></Suspense>;
  if (panneau) return <div className="ob-own">{view}</div>; // un panneau montre la page seule : ni menu d’organe, ni conseil
  const hint = <GuideHint path={path} open={guide} />;
  return <div className="ob-own">{space ? <SpaceFrame space={space} path={path}>{hint}{view}</SpaceFrame> : <>{hint}{environment === "CLIENT" && <ClientViews path={path} />}{view}</>}</div>;
});
