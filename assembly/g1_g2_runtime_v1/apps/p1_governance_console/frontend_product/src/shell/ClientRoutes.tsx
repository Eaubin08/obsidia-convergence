import { useMemo } from "react";
import { Navigate, Route, Routes, useLocation, useParams } from "react-router-dom";
import { BuildNeedPage, ClientDiscussion, ClientHistory, ClientInterventions, CoherencePage, DocumentsPage, FichePage, GuaranteesPage, OrgChartPage } from "../features/client";
import { AssistantsPage, ClientHome, ConnexionsPage, MandatsPage, OptimisePage, OrganisationPage, ProcessPage } from "../features/metier";
import { ClientCapacites } from "../features/socle";
import { ConstitutionPage, OperationPage } from "../features/p1";

type P = { params: URLSearchParams; p: Record<string, string> };
function At({ render }: { render: (x: P) => React.ReactNode }) { const { search } = useLocation(); const p = useParams() as Record<string, string>; const params = useMemo(() => new URLSearchParams(search), [search]); return <>{render({ params, p })}</>; }
const at = (render: (x: P) => React.ReactNode) => <At render={render} />;
const k = (s: URLSearchParams) => s.toString();
export default function ClientRoutes() { return <Routes>
  <Route path="/" element={<ClientHome />} /><Route path="/organization" element={<OrganisationPage />} /><Route path="/organigramme" element={at(({ params }) => <OrgChartPage params={params} />)} /><Route path="/fiches/:section" element={at(({ p }) => <FichePage key={p.section} section={p.section} />)} /><Route path="/pilotage" element={<MandatsPage />} /><Route path="/workflows" element={at(({ params }) => <ProcessPage key={k(params)} params={params} />)} /><Route path="/agents" element={<AssistantsPage />} /><Route path="/connections" element={at(({ params }) => <ConnexionsPage key={k(params)} params={params} />)} /><Route path="/improve" element={<OptimisePage />} /><Route path="/governance" element={<GuaranteesPage />} />
  <Route path="/client/operation" element={<OperationPage founder={false} />} /><Route path="/client/capacites" element={<ClientCapacites />} /><Route path="/client/discussion" element={<ClientDiscussion />} /><Route path="/client/activites" element={<ClientHistory mode="activites" />} /><Route path="/client/interventions" element={<ClientInterventions />} /><Route path="/client/historique" element={<ClientHistory mode="historique" />} /><Route path="/client/decisions" element={<ClientHistory mode="decisions" />} /><Route path="/client/constitution" element={at(({ params }) => <ConstitutionPage founder={false} params={params} />)} /><Route path="/client/coherence" element={<CoherencePage />} /><Route path="/client/construire" element={at(({ params }) => <BuildNeedPage key={k(params)} params={params} />)} /><Route path="/client/documents" element={<DocumentsPage />} />
  <Route path="*" element={<Navigate to="/" replace />} />
</Routes>; }
