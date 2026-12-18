import { useState } from "react";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, FormError, InlineNotice, PageHeader, Panel, SelectField, TextAreaField, TextField } from "../components/ui";

type Native<T> = { qualification?: string; native_result: T };
type Validation = { valid: boolean; reason?: string; missing?: string[]; contract_sha256?: string };
type Evaluation = { status: string; reason?: string; operation?: string; effect: boolean; contract_sha256?: string };
type Admission = { ok: boolean; op_id: string; result: { status: string; reason: string; effect: boolean; authorizing: boolean } };
type Substitution = { status: string; reason?: string; contract_sha256?: string; authority_transferred?: boolean };

const OPERATIONS: Array<{ value: string; label: string; forbidden?: boolean }> = [
  { value: "INSPECT", label: "Inspecter" }, { value: "PREPARE", label: "Préparer" }, { value: "RESUME", label: "Reprendre (exige des preuves)" }, { value: "VERIFY", label: "Vérifier" },
  { value: "COMMIT", label: "Valider définitivement (interdit : doit être refusé)", forbidden: true }, { value: "AUTHORIZE", label: "Autoriser (interdit : doit être refusé)", forbidden: true },
  { value: "ACTIVATE_MANDATE", label: "Activer un mandat (interdit : doit être refusé)", forbidden: true }, { value: "CLIENT_WRITE", label: "Écrire chez un client (interdit : doit être refusé)", forbidden: true },
];
const REASONS: Record<string, string> = {
  CHECKPOINT_AND_SOURCE_PROOFS_REQUIRED: "Reprendre exige un point de reprise et l’empreinte de la source.",
  OPERATION_NOT_AUTHORIZED_BY_BUILD07: "Cette opération n’est pas autorisée par le module d’exécution gouvernée.",
  NATIVE_RESOURCE_MANDATE_NOT_VERIFIED: "Aucun mandat natif vérifié pour cette ressource : le noyau reste en HOLD.",
  RESOURCE_OUTSIDE_MISSION_RESOURCE_SET: "Cette ressource ne fait pas partie de celles déclarées pour la mission.",
  RESOURCE_EXPLICITLY_RESTRICTED: "Cette ressource est explicitement interdite.",
  NATIVE_KX108_DECISION_REQUIRED: "La décision finale appartient au noyau KX108.",
  SUBSTITUTE_REQUIRES_EXPLICIT_REVIEW: "Changer d’exécutant exige une relecture explicite.",
  REQUIRED_FIELDS_MISSING: "Des champs du contrat sont manquants.",
  SCOPE_OR_PROVENANCE_MALFORMED: "Le périmètre et les sources doivent être des listes.",
};
const reason = (code?: string) => (code && REASONS[code]) || code || "";
const tone = (status: string): "green" | "amber" | "red" => (["PREPARED", "ALLOWED_READ_ONLY", "SUBSTITUTION_CANDIDATE"].includes(status) ? "green" : status === "REJECTED" ? "red" : "amber");
const lines = (text: string) => text.split(/\n/).map((s) => s.trim()).filter(Boolean);

// BUILD07 (exécution gouvernée) et BUILD11 (admission de ressources) : contrôles natifs, jamais d'effet, jamais d'autorisation.
export function GovernedExecutionPage() {
  const [form, setForm] = useState({ mission_id: `M-${Math.random().toString(16).slice(2, 6).toUpperCase()}`, objective: "", scope: "lecture seule", agent: "Claude", tools: "", skills: "", resources: "", environment: "LAB", source_refs: "p1:interface-fondateur" });
  const [operation, setOperation] = useState("PREPARE");
  const [checkpoint, setCheckpoint] = useState("");
  const [sourceSha, setSourceSha] = useState("");
  const [resource, setResource] = useState("");
  const [restricted, setRestricted] = useState("");
  const [replacement, setReplacement] = useState("");
  const [reviewed, setReviewed] = useState(false);
  const [validation, setValidation] = useState<Native<Validation> | null>(null);
  const [evaluation, setEvaluation] = useState<Native<Evaluation> | null>(null);
  const [admission, setAdmission] = useState<Admission | null>(null);
  const [substitution, setSubstitution] = useState<Native<Substitution> | null>(null);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const set = (k: keyof typeof form, v: string) => setForm((f) => ({ ...f, [k]: v }));
  const contract = () => ({ mission_id: form.mission_id.trim(), objective: form.objective.trim(), scope: lines(form.scope), agent: form.agent.trim(), tools: lines(form.tools), skills: lines(form.skills),
    resources: lines(form.resources), environment: form.environment.trim(), source_refs: lines(form.source_refs), effect_policy: "NO_CLIENT_REAL_EFFECT" });

  async function run<T>(name: string, action: () => Promise<T>, apply: (value: T) => void) {
    setBusy(name); setError("");
    try { apply(await action()); } catch (r) { setError(friendlyError(r, "L’appel a échoué.")); } finally { setBusy(""); }
  }

  return <>
    <PageHeader eyebrow="ESPACE FONDATEUR · AVANCÉ" title="Exécution gouvernée" help={{"purpose": "Un contrôle avant toute action : le contrat de la mission est-il valide, l’opération est-elle permise, la ressource est-elle admise ? Ces contrôles ne font rien eux-mêmes.", "steps": ["Choisissez le contrôle à faire.", "Remplissez les champs demandés.", "Lisez le verdict et ses raisons."]}} description="Contrôlez une mission avant tout effet : validation du contrat, opération autorisée ou refusée, admission d’une ressource. Ces contrôles ne font rien et n’autorisent rien : seul KX108 décide." />
    <InlineNotice tone="info">Politique d’effet fixée : <strong>aucun effet réel chez un client</strong>. Les opérations d’écriture, d’autorisation ou d’activation de mandat sont refusées par le module natif.</InlineNotice>
    <FormError>{error}</FormError>

    <Panel title="1 · Contrat de mission" description="Décrivez la mission. Une ligne par élément dans les listes.">
      <div className="form-grid">
        <TextField label="Identifiant de la mission" value={form.mission_id} onChange={(e) => set("mission_id", e.target.value)} />
        <TextField label="Exécutant (agent)" value={form.agent} onChange={(e) => set("agent", e.target.value)} />
        <TextField label="Environnement" value={form.environment} onChange={(e) => set("environment", e.target.value)} />
      </div>
      <TextAreaField label="Objectif" rows={2} value={form.objective} onChange={(e) => set("objective", e.target.value)} placeholder="Ex. Vérifier l’état du dépôt, sans rien modifier." />
      <div className="form-grid">
        <TextAreaField label="Périmètre (une ligne par élément)" rows={3} value={form.scope} onChange={(e) => set("scope", e.target.value)} />
        <TextAreaField label="Ressources déclarées" rows={3} value={form.resources} onChange={(e) => set("resources", e.target.value)} placeholder="depot-obsidia-convergence" />
        <TextAreaField label="Outils" rows={3} value={form.tools} onChange={(e) => set("tools", e.target.value)} />
        <TextAreaField label="Compétences" rows={3} value={form.skills} onChange={(e) => set("skills", e.target.value)} />
        <TextAreaField label="Sources de ce contrat" rows={3} value={form.source_refs} onChange={(e) => set("source_refs", e.target.value)} />
      </div>
      <div className="form-actions"><Button busy={busy === "validate"} disabled={!form.objective.trim()} onClick={() => void run("validate", () => post<Native<Validation>>("/api/build07/validate-contract", { contract: contract() }), setValidation)}>Valider le contrat</Button></div>
      {validation && (validation.native_result.valid
        ? <InlineNotice tone="success"><div><strong>Contrat valide.</strong> Empreinte : <code className="hash-code">{validation.native_result.contract_sha256}</code></div></InlineNotice>
        : <InlineNotice tone="warning">Contrat refusé : {reason(validation.native_result.reason)}{validation.native_result.missing?.length ? ` (${validation.native_result.missing.join(", ")})` : ""}</InlineNotice>)}
    </Panel>

    <Panel title="2 · Évaluer une opération" description="Le module natif dit si l’opération est permise pour cette mission. Les opérations interdites servent à vérifier que le refus fonctionne.">
      <div className="process-bar">
        <SelectField label="Opération" value={operation} onChange={(e) => setOperation(e.target.value)}>{OPERATIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</SelectField>
        {operation === "RESUME" && <><TextField label="Empreinte du point de reprise" value={checkpoint} onChange={(e) => setCheckpoint(e.target.value)} placeholder="64 caractères hexadécimaux" /><TextField label="Empreinte de la source" value={sourceSha} onChange={(e) => setSourceSha(e.target.value)} placeholder="64 caractères hexadécimaux" /></>}
      </div>
      <div className="form-actions"><Button variant="secondary" busy={busy === "evaluate"} disabled={!form.objective.trim()} onClick={() => void run("evaluate", () => post<Native<Evaluation>>("/api/build07/evaluate-operation", { operation, contract: contract(), approval: operation === "RESUME" && (checkpoint || sourceSha) ? { checkpoint_sha256: checkpoint, source_sha256: sourceSha } : undefined }), setEvaluation)}>Évaluer</Button></div>
      {evaluation && <div className="decision-card"><div className="space-between"><strong>Réponse du module</strong><Badge tone={tone(evaluation.native_result.status)}>{evaluation.native_result.status}</Badge></div>
        <p>{reason(evaluation.native_result.reason) || (evaluation.native_result.status === "PREPARED" ? "Opération préparée : aucune action n’a été exécutée." : "Opération permise en lecture seule : aucune action n’a été exécutée.")}</p>
        <ul className="result-list"><li>Effet produit : <strong>{evaluation.native_result.effect ? "oui" : "non"}</strong></li></ul></div>}
    </Panel>

    <Panel title="3 · Admission d’une ressource (BUILD11)" description="Contrôle préalable : la ressource est-elle déclarée pour la mission, et non interdite ? Jamais d’autorisation, jamais d’effet.">
      <div className="form-grid"><TextField label="Ressource demandée" value={resource} onChange={(e) => setResource(e.target.value)} placeholder="depot-obsidia-convergence" />
        <TextField label="Ressources interdites (séparées par des virgules)" value={restricted} onChange={(e) => setRestricted(e.target.value)} /></div>
      <div className="form-actions"><Button variant="secondary" busy={busy === "admission"} disabled={!resource.trim() || !form.objective.trim()} onClick={() => void run("admission", () => post<Admission>("/api/v16/build11/resource-admission", { contract: contract(), resource_id: resource.trim(), restricted_resources: restricted.split(",").map((s) => s.trim()).filter(Boolean) }), setAdmission)}>Contrôler l’admission</Button></div>
      {admission && <div className="decision-card"><div className="space-between"><strong>Réponse du module</strong><Badge tone={tone(admission.result.status)}>{admission.result.status}</Badge></div>
        <p>{reason(admission.result.reason)}</p><ul className="result-list"><li>Autorisant : <strong>non</strong> · effet : <strong>non</strong> · trace : <code>{admission.op_id}</code></li></ul></div>}
    </Panel>

    <Panel title="4 · Changer d’exécutant" description="Propose une version du contrat avec un autre exécutant. Aucune autorité n’est transférée.">
      <div className="process-bar"><TextField label="Nouvel exécutant" value={replacement} onChange={(e) => setReplacement(e.target.value)} placeholder="Codex" />
        <label className="field"><span className="field-label">Relecture</span><span className="row"><input type="checkbox" checked={reviewed} onChange={(e) => setReviewed(e.target.checked)} /> J’ai relu ce changement</span></label></div>
      <div className="form-actions"><Button variant="secondary" busy={busy === "substitute"} disabled={!replacement.trim() || !form.objective.trim()} onClick={() => void run("substitute", () => post<Native<Substitution>>("/api/build07/substitute", { contract: contract(), replacement: replacement.trim(), reviewed }), setSubstitution)}>Proposer le changement</Button></div>
      {substitution && <div className="decision-card"><div className="space-between"><strong>Réponse du module</strong><Badge tone={tone(substitution.native_result.status)}>{substitution.native_result.status}</Badge></div>
        <p>{reason(substitution.native_result.reason) || "Version candidate du contrat créée. Elle n’est pas appliquée."}</p>
        <ul className="result-list"><li>Autorité transférée : <strong>{substitution.native_result.authority_transferred ? "oui" : "non"}</strong></li></ul></div>}
    </Panel>
  </>;
}
