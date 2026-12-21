import { useSearchParams } from "react-router-dom";
import { Button } from "../components/ui";
import { AssistantPage } from "./AssistantPage";
import { ObsidurePage } from "./ObsidurePage";
import { CockpitPage } from "./CockpitPage";
import { MissionsPage } from "./MissionsPage";
import { ConnectionsPage } from "./ConnectionsPage";
import { DecisionsPage } from "./DecisionsPage";
import { HistoryProofsPage } from "./HistoryProofsPage";
import { GovernancePage } from "./GovernancePage";
import { WorkflowsPage } from "./WorkflowsPage";
import { AgentsPage } from "./AgentsPage";
import { OrganizationPage } from "./OrganizationPage";
import { ImprovePage } from "./ImprovePage";
import { BuildPage } from "./BuildPage";
import { CapabilityMatrixPage } from "./CapabilityMatrixPage";
import { GovernedExecutionPage } from "./GovernedExecutionPage";
import { PilotagePage } from "./PilotagePage";
import { MapPage } from "./MapPage";

// Une seule page pour tout Obsidia : un bandeau d'onglets, le même partout. Les adresses historiques restent valables.
const MAIN: [string, string][] = [["discuter", "Discuter (piloter)"], ["savoir", "Savoir"], ["construire", "Construire"], ["piloter", "Piloter"], ["skills", "Skills"], ["outils", "Outils"]];
const MORE: [string, string][] = [["decisions", "Décisions"], ["preuves", "Historique & preuves"], ["securite", "Sécurité"], ["processus", "Processus"], ["assistants", "Assistants"], ["organisation", "Organisation"],
  ["ameliorer", "Améliorer"], ["pilotage", "Pilotage de l’organisation"], ["gouvernee", "Exécution gouvernée"], ["batir", "Construire et réparer (avancé)"], ["fonctions", "État des fonctions"]];

function Skills() {
  return <>
    <div className="atelier-simple"><h1>Skills</h1>
      <p className="atelier-lead">Les skills sont des méthodes de travail d’Obsidia. Ici, vous les utilisez en trois étapes : décrire le travail, le confier à une IA, contrôler ce qu’elle rend.</p>
      <div className="guide-list">
        <div className="guide-card"><strong>1. Confier un travail à une IA</strong><small>Obsidia prépare la consigne. Qwen (local) peut la traiter directement ; Codex, Claude ou une autre IA la reçoivent par copier-coller.</small></div>
        <div className="guide-card"><strong>2. Contrôler son retour</strong><small>Obsidia lit le compte rendu de l’IA et signale ce qui manque ou ne tient pas. Ce n’est pas une validation.</small></div>
        <div className="guide-card"><strong>3. Invariants</strong><small>Règles qui valent pour tout : le noyau KX108 seul décide, Sigma conseille, rien d’externe sans votre accord, aucune clé affichée.</small></div>
      </div></div>
    <MissionsPage />
  </>;
}

export function HubPage() {
  const [params, setParams] = useSearchParams();
  const tab = params.get("t") || "discuter";
  const go = (t: string, q?: string) => setParams(q ? { t, q } : { t }, { replace: false });
  const view = (() => {
    switch (tab) {
      case "savoir": return <MapPage go={go} />;
      case "construire": return <ObsidurePage />;
      case "piloter": return <CockpitPage />;
      case "skills": return <Skills />;
      case "outils": return <ConnectionsPage />;
      case "decisions": return <DecisionsPage />;
      case "preuves": return <HistoryProofsPage />;
      case "securite": return <GovernancePage />;
      case "processus": return <WorkflowsPage />;
      case "assistants": return <AgentsPage />;
      case "organisation": return <OrganizationPage />;
      case "ameliorer": return <ImprovePage />;
      case "pilotage": return <PilotagePage />;
      case "gouvernee": return <GovernedExecutionPage />;
      case "batir": return <BuildPage mode="heritage" />;
      case "fonctions": return <CapabilityMatrixPage />;
      default: return <AssistantPage />;
    }
  })();
  const inMore = MORE.some(([k]) => k === tab);
  return <>
    <div className="hub-tabs">
      {MAIN.map(([k, label]) => <Button key={k} variant={tab === k || (k === "discuter" && !tab) ? "primary" : "secondary"} onClick={() => go(k)}>{label}</Button>)}
      <select aria-label="Autres pages" className={inMore ? "on" : ""} value={inMore ? tab : ""} onChange={(e) => e.target.value && go(e.target.value)}>
        <option value="">Plus…</option>{MORE.map(([k, label]) => <option key={k} value={k}>{label}</option>)}</select>
    </div>
    {view}
  </>;
}
