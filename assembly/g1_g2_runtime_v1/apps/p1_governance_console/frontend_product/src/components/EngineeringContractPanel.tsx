import { useState } from "react";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EvidenceButton, FormError, InlineNotice, Panel, SelectField, TextAreaField, TextField } from "./ui";

type Contract = Record<string, unknown> & { engineering_id?: string; revision?: number; contract_sha256?: string };
type Validation = { valid: boolean; reason?: string; revision?: number; contract_sha256?: string };
type Made = { connected: boolean; error?: string; contract: Contract | null; validation: Validation | null; op_id: string; applied: boolean };
type Revised = { status?: string; reason?: string; contract: Contract | null; validation: Validation | null };
type Pre = { connected: boolean; status: Record<string, string | boolean> | null; operation_types: string[]; labels: Record<string, string> };

const HOLDS: Record<string, string> = {
  C132: "Mesure d’autorité C132", EAH: "Autorisation humaine exacte", BINDER: "Reçu canonique du Binder",
};
const HOLD_TEXT: Record<string, string> = {
  HOLD_MEASUREMENT_NOT_AUTHENTICATED: "mesure non authentifiée", HOLD_EXACT_AUTHORIZATION_ABSENT: "autorisation exacte absente", HOLD_CANONICAL_RECEIPT_ABSENT: "reçu canonique absent",
};
const lines = (s: string) => s.split("\n").map((x) => x.trim()).filter(Boolean);
const REASONS: Record<string, string> = { ENGINEERING_OPERATION_UNSUPPORTED: "Type d’opération non pris en charge.", ENGINEERING_CONTRACT_HASH_MISMATCH: "L’empreinte du contrat ne correspond plus : il a été modifié hors du processus de révision.", ENGINEERING_CONTRACT_FIELDS_MISSING: "Des champs du contrat sont manquants." };

// BUILD09 : contrat d'ingénierie (construction, réparation, adaptation). Préparé et vérifié, jamais appliqué.
export function EngineeringContractPanel() {
  const pre = useLoad<Pre>("/api/v16/build09/preconditions");
  const [f, setF] = useState({ objective: "", operation: "REPAIR", authorized: "", protectedSources: "", preserve: "", criteria: "", environment: "" });
  const [made, setMade] = useState<Made | null>(null);
  const [revised, setRevised] = useState<Revised | null>(null);
  const [newObjective, setNewObjective] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const current = revised?.contract && revised.validation?.valid ? revised : made;

  async function create() {
    setBusy("create"); setError(""); setRevised(null);
    try { setMade(await post<Made>("/api/v16/build09/contract", { objective: f.objective, operation_type: f.operation, authorized_sources: lines(f.authorized), protected_sources: lines(f.protectedSources), preserve_features: lines(f.preserve), validation_criteria: lines(f.criteria), target_environment: f.environment })); }
    catch (r) { setError(friendlyError(r, "Le contrat n’a pas pu être préparé.")); } finally { setBusy(""); }
  }
  async function revise() {
    if (!current?.contract) return;
    setBusy("revise"); setError("");
    try { setRevised(await post<Revised>("/api/v16/build09/contract/revise", { contract: current.contract, changes: { objective: newObjective.trim() } })); setNewObjective(""); }
    catch (r) { setError(friendlyError(r, "La révision a échoué.")); } finally { setBusy(""); }
  }
  const valid = current?.validation?.valid;
  const contract = current?.contract;

  return <Panel title="Contrat d’ingénierie" description="Décrivez ce que l’on veut construire ou réparer, ce qui est autorisé, ce qui est protégé et ce qu’il faut préserver. Le module natif vérifie le contrat. Rien n’est appliqué.">
    <FormError>{error}</FormError>
    <TextAreaField label="Objectif" rows={2} value={f.objective} onChange={(e) => setF({ ...f, objective: e.target.value })} placeholder="Ex. Réparer le module de relance sans changer son interface." />
    <div className="form-grid">
      <SelectField label="Type d’opération" value={f.operation} onChange={(e) => setF({ ...f, operation: e.target.value })}>{(pre.data?.operation_types || ["REPAIR"]).map((o) => <option key={o} value={o}>{pre.data?.labels?.[o] || o}</option>)}</SelectField>
      <TextField label="Environnement cible" value={f.environment} onChange={(e) => setF({ ...f, environment: e.target.value })} placeholder="Ex. laboratoire" />
    </div>
    <div className="form-grid">
      <TextAreaField label="Sources autorisées (une par ligne)" rows={3} value={f.authorized} onChange={(e) => setF({ ...f, authorized: e.target.value })} />
      <TextAreaField label="Sources protégées (une par ligne)" rows={3} value={f.protectedSources} onChange={(e) => setF({ ...f, protectedSources: e.target.value })} />
      <TextAreaField label="À préserver" rows={3} value={f.preserve} onChange={(e) => setF({ ...f, preserve: e.target.value })} />
      <TextAreaField label="Critères de validation" rows={3} value={f.criteria} onChange={(e) => setF({ ...f, criteria: e.target.value })} />
    </div>
    <div className="form-actions"><Button busy={busy === "create"} disabled={!f.objective.trim()} onClick={() => void create()}>Préparer et vérifier le contrat</Button></div>
    {made && (!made.connected ? <InlineNotice tone="warning">Le module n’est pas joignable : {made.error}</InlineNotice> : current && <div className="decision-card">
      <div className="space-between"><strong>Contrat {contract?.engineering_id as string} · révision {contract?.revision}</strong><Badge tone={valid ? "green" : "red"}>{valid ? "Valide" : "Refusé"}</Badge></div>
      {valid ? <p>Contrat conforme : effets automatiques interdits (application, commit, fusion, envoi). Empreinte : <code className="hash-code">{contract?.contract_sha256}</code></p>
        : <p>{REASONS[current.validation?.reason || ""] || current.validation?.reason}</p>}
      <p className="muted small">Non appliqué · non souverain · trace {made.op_id}</p>
      {valid && <div className="process-bar"><TextField label="Réviser l’objectif" value={newObjective} onChange={(e) => setNewObjective(e.target.value)} /><div className="inline-action"><Button variant="secondary" busy={busy === "revise"} disabled={!newObjective.trim()} onClick={() => void revise()}>Créer la révision</Button></div></div>}
      {revised && <InlineNotice tone={revised.status === "CANDIDATE_REVISION" ? "success" : "warning"}>{revised.status === "CANDIDATE_REVISION" ? `Révision ${revised.contract?.revision} créée, chaînée à la précédente par son empreinte.` : `Révision refusée : ${REASONS[revised.reason || ""] || revised.reason}`}</InlineNotice>}
      <EvidenceButton label="Voir le contrat complet" proof={current} /></div>)}
    {pre.data?.status && <details className="step-options"><summary>Qu’est-ce qui bloque une exécution réelle ?</summary>
      <ul className="result-list">{Object.entries(pre.data.status).filter(([k]) => HOLDS[k]).map(([k, v]) => <li key={k}><Badge tone="amber">HOLD</Badge> {HOLDS[k]} : {HOLD_TEXT[String(v)] || String(v)}</li>)}</ul>
      <p className="muted small">Tant que ces trois éléments ne sont pas fournis, aucune exécution réelle n’est possible. Aucune autorité n’est modifiée.</p></details>}
  </Panel>;
}
