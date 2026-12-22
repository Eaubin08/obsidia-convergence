import { useLoad } from "../lib/useLoad";
import { Badge, EvidenceButton, InlineNotice, Loading, Panel } from "./ui";
import { useEnvironment } from "../App";

type Dimension = { dimension: string; status: string; contract_support: string; present_count: number };
type Profile = {
  dimensions_examined: Dimension[]; missing_elements: Array<{ item: string }>; contract_limits: string[]; external_proofs_required: string[];
  completeness_counts: { represented_node_count: number; represented_relation_count: number; dimensions_with_represented_elements: { numerator: number; denominator: number } };
  organization_recognized: boolean; authority_granted: boolean; mandate_activated: boolean; execution_authorized: boolean;
};
type Result = { connected: boolean; profile: Profile | null; error?: string; object_count: number; relation_count: number };

const DIMENSIONS: Record<string, string> = {
  A_ORGANIZATIONAL_IDENTITY: "Identité de l’organisation", B_STRUCTURE: "Structure (rôles, rattachements)", C_ACTORS: "Personnes (acteurs)", D_FUNCTIONS: "Fonctions et responsabilités",
  E_GOVERNANCE: "Gouvernance", F_INFRASTRUCTURE: "Outils et infrastructure", G_COHERENCE: "Cohérence", H_PROVENANCE: "Origine des informations",
};
const STATUS: Record<string, { text: string; tone: "green" | "amber" | "neutral" }> = {
  PRESENT: { text: "Présent", tone: "green" }, NOT_APPLICABLE_OR_ABSENT: { text: "Pas encore renseigné", tone: "amber" }, NOT_REPRESENTED: { text: "Non géré par le modèle", tone: "neutral" },
};
const MISSING: Record<string, string> = { TEAM_ROLE: "Des rôles d’équipe (personnes et leurs rôles)", RELATION: "Des relations entre les éléments (qui fait quoi)" };
const LIMITS: Record<string, string> = {
  ACTOR_IDENTITIES_AND_ASSIGNMENTS_NOT_REPRESENTED_BY_C1: "Les identités des personnes et leurs affectations ne sont pas gérées par ce modèle.",
  APPLICATION_USERS_AND_PROVIDER_IDENTITIES_NOT_REPRESENTED_BY_C1: "Les utilisateurs des applications et les identités chez les fournisseurs ne sont pas gérés.",
  SOFTWARE_PERMISSIONS_NOT_REPRESENTED_AS_OBSIDIA_AUTHORITY: "Les permissions d’un logiciel ne valent pas autorité dans Obsidia.",
  MANDATE_CANDIDACY_ACTIVATION_AND_REVOCATION_NOT_REPRESENTED_BY_C1: "Les mandats (candidature, activation, révocation) ne sont pas gérés par ce modèle : ils relèvent de contrats gouvernés séparés.",
  UNKEYED_HASHES_ESTABLISH_INTEGRITY_NOT_AUTHENTICITY_OR_LEGITIMACY: "Les empreintes prouvent que rien n’a changé, pas que l’information est authentique ou légitime.",
  NO_DOMAIN_RULES_FOR_HIERARCHY_CYCLES_OR_CROSS_ORGANIZATION_RELATIONS_IN_C1: "Aucune règle ne contrôle encore les cycles hiérarchiques ni les relations entre organisations.",
};

// BUILD02/03 : diagnostic natif de complétude du modèle d'entreprise. Lecture seule, n'accorde aucune autorité.
export function OrganizationDiagnostic({ refreshKey }: { refreshKey: string }) {
  const { environment } = useEnvironment();
  const result = useLoad<Result>(`/api/v16/organization/completeness?environment=${environment}&k=${encodeURIComponent(refreshKey)}`);
  if (!result.data) return result.loading ? <Loading label="Analyse de l’organisation…" /> : <InlineNotice tone="error">{result.error || "Diagnostic indisponible."}</InlineNotice>;
  const { profile } = result.data;
  if (!result.data.connected || !profile) return <InlineNotice tone="warning">Le diagnostic natif n’est pas joignable : {result.data.error || "raison inconnue"}.</InlineNotice>;
  const coverage = profile.completeness_counts.dimensions_with_represented_elements;
  return <Panel title="Diagnostic de l’organisation" description={`${coverage.numerator} domaine(s) sur ${coverage.denominator} contiennent déjà des éléments. Ce diagnostic dit ce que le modèle représente, et ce qu’il ne peut pas établir.`}>
    <ul className="cap-list">{profile.dimensions_examined.map((d) => { const s = STATUS[d.status] || { text: d.status, tone: "neutral" as const };
      return <li key={d.dimension} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{DIMENSIONS[d.dimension] || d.dimension}</strong>{d.present_count > 0 && <small>{d.present_count} élément(s)</small>}</span><Badge tone={s.tone}>{s.text}</Badge></div></li>; })}</ul>
    {profile.missing_elements.length > 0 && <div><div className="field-label">Ce qui manque</div><ul className="result-list">{profile.missing_elements.map((m) => <li key={m.item}>{MISSING[m.item] || m.item}</li>)}</ul></div>}
    <div><div className="field-label">Ce que le modèle ne peut pas établir</div><ul className="result-list">{profile.contract_limits.map((l) => <li key={l}>{LIMITS[l] || l}</li>)}</ul></div>
    <InlineNotice tone="info">Organisation reconnue : <strong>non</strong> · autorité accordée : <strong>non</strong> · mandat activé : <strong>non</strong> · exécution autorisée : <strong>non</strong>. Seul KX108 décide.</InlineNotice>
    <div className="row"><EvidenceButton label="Voir le diagnostic complet" proof={profile} /></div>
  </Panel>;
}
