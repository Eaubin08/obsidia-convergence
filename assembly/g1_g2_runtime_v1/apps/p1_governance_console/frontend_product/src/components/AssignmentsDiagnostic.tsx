import { useState } from "react";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EmptyState, FormError, InlineNotice, Loading, Panel } from "./ui";
import { useEnvironment } from "../App";

type Diagnostic = { category: string; code: string; detail: string };
type Person = { id: string; name: string; role: string; service: string; diagnostics: Diagnostic[] };
type Result = { connected: boolean; error?: string; organization_id: string; people: Person[]; diagnostic_counts: Record<string, number> };

const TEXT: Record<string, string> = {
  ROLE_ORGANIZATION_LINK_MISSING: "Pas encore relié à l’organisation (relation « porte le rôle »).",
  ACTOR_IDENTITY_UNKNOWN: "Identité non vérifiée.",
  ACTOR_IDENTITY_NOT_AUTHENTICATED: "Identité non authentifiée : ce n’est qu’une déclaration.",
  ACTOR_ORGANIZATION_RELATIONSHIP_UNKNOWN: "Lien avec l’organisation non précisé (salarié, prestataire…).",
  ACTOR_PROVENANCE_MISSING: "Origine de l’information sur la personne non indiquée.",
  ASSIGNMENT_PROVENANCE_MISSING: "Origine de l’affectation non indiquée.",
  ACTOR_EVIDENCE_NOT_SUPPLIED: "Aucune preuve fournie pour cette personne.",
  ASSIGNMENT_EVIDENCE_NOT_SUPPLIED: "Aucune preuve fournie pour cette affectation.",
  ASSIGNMENT_NOT_AUTHENTICATED: "Affectation non authentifiée : ce n’est qu’une déclaration.",
};
const label = (d: Diagnostic) => TEXT[d.code] || d.detail || d.code;
const tone = (category: string): "red" | "amber" | "neutral" => (category === "ERROR" ? "red" : category === "WARNING" ? "amber" : "neutral");

// BUILD02 : « qui fait quoi » sur ce que vous avez déclaré. Aucune valeur n'est inventée ; rien n'est authentifié ni autorisé.
export function AssignmentsDiagnostic({ refreshKey }: { refreshKey: string }) {
  const { environment } = useEnvironment();
  const result = useLoad<Result>(`/api/v16/organization/assignments?environment=${environment}&k=${encodeURIComponent(refreshKey)}`);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");

  async function linkToOrganization(personId: string, organizationId: string) {
    setBusy(personId); setError("");
    try { await post("/api/v16/composition/relations", { environment, relation_kind: "HAS_ROLE", from_record_id: organizationId, to_record_id: personId }); result.refresh(); }
    catch (reason) { setError(friendlyError(reason, "La relation n’a pas pu être créée.")); }
    finally { setBusy(""); }
  }

  if (!result.data) return result.loading ? <Loading label="Analyse des affectations…" /> : <InlineNotice tone="error">{result.error || "Diagnostic indisponible."}</InlineNotice>;
  const data = result.data;
  if (!data.connected) return <InlineNotice tone="warning">Le diagnostic natif des affectations n’est pas joignable : {data.error || "raison inconnue"}.</InlineNotice>;

  return <Panel title="Qui fait quoi : contrôle des affectations" description="Chaque personne est contrôlée par le module natif d’affectations. Il signale ce qui manque, sans rien inventer ni rien autoriser.">
    <FormError>{error}</FormError>
    {data.people.length === 0 ? <EmptyState title="Aucune personne" description="Ajoutez une personne avec un rôle pour voir son contrôle ici." /> :
      <ul className="cap-list">{data.people.map((p) => {
        const actionable = p.diagnostics.filter((d) => d.category !== "EXTERNAL_PROOF_REQUIRED");
        const proofs = p.diagnostics.filter((d) => d.category === "EXTERNAL_PROOF_REQUIRED");
        const needsLink = p.diagnostics.some((d) => d.code === "ROLE_ORGANIZATION_LINK_MISSING");
        return <li key={p.id} className="cap-item"><div className="person-card">
          <div className="space-between"><div><strong>{p.name}</strong><div className="muted small">{p.role || "Rôle non précisé"} · {p.service || "Service non précisé"}</div></div>
            {needsLink && <Button variant="secondary" busy={busy === p.id} onClick={() => void linkToOrganization(p.id, data.organization_id)}>Relier à l’organisation</Button>}</div>
          {actionable.length === 0 ? <Badge tone="green">Rien à signaler sur ce qui est déclaré</Badge> :
            <ul className="result-list">{actionable.map((d) => <li key={d.code}><Badge tone={tone(d.category)}>{d.category === "ERROR" ? "À corriger" : d.category === "WARNING" ? "À compléter" : "Inconnu"}</Badge> {label(d)}</li>)}</ul>}
          {proofs.length > 0 && <details className="step-options"><summary>Preuves à fournir en dehors de ce modèle ({proofs.length})</summary><ul className="result-list">{proofs.map((d) => <li key={d.code}>{label(d)}</li>)}</ul></details>}
        </div></li>; })}</ul>}
    <InlineNotice tone="info">Identité authentifiée : <strong>non</strong> · mandat activé : <strong>non</strong> · autorité accordée : <strong>non</strong>. L’authentification d’une personne et l’activation d’un mandat relèvent de contrats gouvernés séparés.</InlineNotice>
  </Panel>;
}
