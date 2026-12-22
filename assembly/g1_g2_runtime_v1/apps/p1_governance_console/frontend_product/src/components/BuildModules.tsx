import { Link } from "react-router-dom";
import { useLoad } from "../lib/useLoad";
import { Badge, Panel } from "./ui";

type Receipt = { found?: boolean; build09_found?: boolean; manifest_verified?: boolean; status?: string; qualification?: string; build09_status?: string;
  manifest_entries_checked?: number; manifest_entries?: number; manifest_entries_verified?: number; manifest_entries_expected?: number; present_count?: number; expected_count?: number };

type Module = { n: string; name: string; role: string; where?: { to: string; label: string }; receiptPath?: string };

const MODULES: Module[] = [
  { n: "01", name: "Modèle d’organisation", role: "Représente l’entreprise (services, rôles, relations) sous forme vérifiable.", where: { to: "/organization", label: "Organisation" } },
  { n: "02", name: "Personnes et affectations", role: "Contrôle qui fait quoi, sans rien authentifier ni autoriser.", where: { to: "/organization", label: "Organisation · Qui fait quoi" } },
  { n: "03", name: "Cycle de vie de l’organisation", role: "Projette l’impact d’un changement (changement de service, départ, suspension).", where: { to: "/pilotage", label: "Pilotage · Changements" } },
  { n: "04", name: "Missions et délégations bornées", role: "Revue d’une mission et de ses délégations (candidates, jamais activées).", where: { to: "/pilotage", label: "Pilotage · Missions" } },
  { n: "05", name: "Parcours administrateur", role: "Moteur de requêtes en lecture seule qui compose les modules 01 à 04.", where: { to: "/pilotage", label: "Pilotage · Aperçu" } },
  { n: "06", name: "Identités de laboratoire", role: "Identités synthétiques de qualification uniquement : pas d’identité réelle.", where: { to: "/pilotage", label: "Pilotage · Démonstration" } },
  { n: "07", name: "Exécution gouvernée", role: "Contrat de mission, opérations permises ou refusées, changement d’exécutant.", where: { to: "/governed", label: "Exécution gouvernée" }, receiptPath: "/api/build07/status" },
  { n: "08", name: "Analyse structurelle", role: "Repère étapes sans responsable, boucles, informations sans origine.", where: { to: "/workflows", label: "Processus · Analyser" }, receiptPath: "/api/build08/status" },
  { n: "09", name: "Ingénierie (Obsidure)", role: "Contrats de construction et de réparation, qualification de candidats.", where: { to: "/build", label: "Construire et réparer · Contrat" }, receiptPath: "/api/v8/build09/status" },
  { n: "10", name: "Preuves constitutionnelles", role: "Relie une trace aux articles que vous déclarez, en lecture seule.", where: { to: "/heritage", label: "Historique · Relier" }, receiptPath: "/api/v9/build10/status" },
  { n: "11", name: "Admission de ressources", role: "Contrôle préalable : la ressource est-elle déclarée et non interdite ?", where: { to: "/governed", label: "Exécution gouvernée" }, receiptPath: "/api/v11/build11/status" },
];

function Receipt({ path }: { path: string }) {
  const { data, loading, error } = useLoad<Receipt>(path);
  if (loading && !data) return <Badge tone="neutral">Lecture du reçu…</Badge>;
  if (error || !data) return <Badge tone="amber">Reçu illisible</Badge>;
  const found = data.found ?? data.build09_found ?? false;
  const entries = data.manifest_entries_checked ?? data.manifest_entries_verified ?? data.manifest_entries ?? data.present_count;
  const expected = data.manifest_entries_expected ?? data.expected_count;
  if (!found) return <Badge tone="amber">Reçu introuvable</Badge>;
  const verified = data.manifest_verified !== false;
  return <Badge tone={verified ? "green" : "amber"}>{verified ? "Reçu vérifié" : "Reçu à vérifier"}{entries ? ` · ${entries}${expected ? `/${expected}` : ""} pièces` : ""}</Badge>;
}

// Les 11 modules BUILD de P1 : ce que chacun fait, où il est dans l'interface, et l'état de son reçu vérifié par le serveur.
export function BuildModules() {
  return <Panel title="Les 11 modules BUILD de P1" description="Chaque module est une brique déjà construite dans votre dépôt. Le reçu indique si ses pièces ont été revérifiées par le serveur.">
    <ul className="cap-list">{MODULES.map((m) => <li key={m.n} className="cap-item"><div className="cap-head">
      <span className="cap-id">B{m.n}</span>
      <span className="cap-main"><strong>{m.name}</strong><small>{m.role}</small></span>
      {m.receiptPath && <Receipt path={m.receiptPath} />}
      {m.where ? <Link className="button button-ghost" to={m.where.to}>{m.where.label}</Link> : <Badge tone="neutral">Pas encore dans l’interface</Badge>}
    </div></li>)}</ul>
  </Panel>;
}
