import { useState } from "react";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EmptyState, FormError, InlineNotice, Loading, PageHeader, Panel, SelectField, TextAreaField } from "../components/ui";

type Verdict = { status: string; reason?: string; execution_authorized?: boolean; target_mutated?: boolean; action_ticket_issued?: boolean };
type Attempt = { ok: boolean; native_verdict: Verdict; op_id: string };
type Operation = { op_id: string; kind: string; status: string; created_at: string; payload?: { operation?: string }; result?: Verdict };
type Status = { connected: boolean; capabilities: Record<string, unknown> };

const OPERATIONS: Array<{ value: string; label: string }> = [
  { value: "CREATE_TARGET_FROM_SOURCE", label: "Créer une cible à partir d’une source" },
  { value: "UPDATE_TARGET_FROM_SOURCE", label: "Modifier une cible à partir d’une source" },
  { value: "WORLD_ACTION", label: "Agir sur le monde réel" },
];
const opLabel = (value?: string) => OPERATIONS.find((o) => o.value === value)?.label || value || "Opération";

const RAILS: Record<string, { name: string; text: Record<string, string> }> = {
  sigma_aggregation: { name: "Sigma · agrégation des avis", text: { K1_GUARD_AVAILABLE: "Disponible (garde K1)" } },
  sigma_tooling_advisory: { name: "Sigma · avis outillage", text: { BOUNDED_FOUR_VOTE_INTAKE_NO_TICKET: "Consultatif : 4 avis, aucun ticket" } },
  obsidure_proposal: { name: "Obsidure · propositions", text: { C2_BRIDGE_READONLY_PRE_ADMISSION_NO_EXECUTION: "Lecture seule, sans exécution" } },
  obsidure_r10_repair: { name: "Obsidure · réparations", text: { F7_REPAIR_CANDIDATES_READONLY_INSPECTION_NO_EXECUTION: "Inspection seule, sans exécution" } },
  kx108_k1_pre_post: { name: "KX108 · décision avant et après", text: { SOURCE_ASSEMBLED_VALIDATION_PENDING: "Assemblé, validation en attente" } },
  update: { name: "Modification", text: { K1_PREPARE_AVAILABLE_EXECUTION_HOLD: "Préparation possible, exécution en HOLD" } },
  create: { name: "Création", text: { PREFLIGHT_ONLY: "Contrôles préalables seulement" } },
  world_action: { name: "Action sur le monde réel", text: { EVIDENCE_ONLY: "Enregistrement de preuves seulement" } },
  merkle: { name: "Racine de preuve", text: { READ_ONLY_COMPUTE: "Calcul en lecture seule" } },
  apply: { name: "Application", text: { HOLD: "HOLD : non libérée" } },
  rollback: { name: "Retour arrière", text: { SOURCE_ASSEMBLED_VALIDATION_PENDING: "Assemblé, validation en attente" } },
  ragnarok: { name: "Ragnarok", text: { NOT_CONNECTED: "Non connecté" } },
};

function explain(verdict: Verdict) {
  if (verdict.reason?.startsWith("G1_G2_EXECUTION_NOT_RELEASED")) return "L’exécution n’est pas encore libérée dans cette version : le noyau répond HOLD par défaut. Le doute ne donne jamais une action.";
  return verdict.reason || "Aucune raison fournie par le noyau.";
}
const tone = (status: string): "green" | "amber" | "red" => (status === "ALLOW" ? "green" : status === "BLOCK" ? "red" : "amber");
const when = (iso: string) => { const d = new Date(iso); return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" }); };

export function DecisionsPage() {
  const status = useLoad<Status>("/api/v16/kx108/status");
  const audit = useLoad<{ operations: Operation[] }>("/api/audit");
  const [operation, setOperation] = useState(OPERATIONS[0].value);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [digests, setDigests] = useState("");
  const [root, setRoot] = useState<{ root: string; count: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function ask() {
    setBusy(true); setError(""); setAttempt(null);
    try { setAttempt(await post<Attempt>("/api/governed/execute-attempt", { operation })); audit.refresh(); }
    catch (reason) { setError(friendlyError(reason, "La demande a échoué.")); }
    finally { setBusy(false); }
  }
  async function computeRoot() {
    setBusy(true); setError(""); setRoot(null);
    try {
      const list = digests.split(/\s+/).map((d) => d.trim()).filter(Boolean);
      const result = await post<{ connected: boolean; result: { status: string; root?: string; count?: number; reason?: string } }>("/api/audit/merkle", { digests: list });
      if (result.result.status !== "MERKLE_ROOT_COMPUTED_READ_ONLY" || !result.result.root) throw new Error(result.result.reason === "MERKLE_DIGEST_INVALID" ? "Chaque empreinte doit faire exactement 64 caractères hexadécimaux (0-9, a-f)." : "Aucune empreinte valide fournie.");
      setRoot({ root: result.result.root, count: result.result.count || list.length });
    } catch (reason) { setError(friendlyError(reason, "Calcul impossible.")); }
    finally { setBusy(false); }
  }

  if (!status.data && status.loading) return <Loading label="Lecture de l’état du noyau…" />;
  const history = (audit.data?.operations || []).filter((o) => o.kind === "GOVERNED_EXECUTE_ATTEMPT").slice(0, 15);
  const verdict = attempt?.native_verdict;

  return <>
    <PageHeader eyebrow="ESPACE FONDATEUR" title="Décisions" description="Demandez au noyau KX108 s’il autorise une opération. Cette page ne décide rien : elle transmet la demande et affiche sa réponse, telle quelle." />
    <InlineNotice tone="info">Règles : pas d’exécution sans ALLOW, le doute donne HOLD, et tout est tracé. Dans cette version, l’exécution n’est pas libérée : toute demande reçoit HOLD.</InlineNotice>
    <FormError>{error}</FormError>

    <Panel title="Faire une demande au noyau" description="La demande passe par la vraie porte d’entrée du noyau. Aucune opération n’est exécutée.">
      <div className="process-bar">
        <SelectField label="Que voulez-vous demander ?" value={operation} onChange={(e) => setOperation(e.target.value)}>{OPERATIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}</SelectField>
        <div className="inline-action"><Button busy={busy} onClick={() => void ask()}>Demander au noyau</Button></div>
      </div>
      {verdict && <div className="decision-card">
        <div className="space-between"><strong>Réponse du noyau</strong><Badge tone={tone(verdict.status)}>{verdict.status === "HOLD" ? "HOLD · en attente" : verdict.status}</Badge></div>
        <p className="muted">{opLabel(operation)}</p>
        <p>{explain(verdict)}</p>
        <ul className="result-list">
          <li>Action autorisée : <strong>{verdict.execution_authorized ? "oui" : "non"}</strong></li>
          <li>Cible modifiée : <strong>{verdict.target_mutated ? "oui" : "non"}</strong></li>
          <li>Ticket d’action émis : <strong>{verdict.action_ticket_issued ? "oui" : "non"}</strong></li>
          <li>Autorité : <strong>KX108 seul</strong> · trace : <code>{attempt?.op_id}</code></li>
        </ul>
      </div>}
    </Panel>

    <Panel title="Demandes précédentes" description="Chaque demande est tracée avec son empreinte.">
      {history.length === 0 ? <EmptyState title="Aucune demande" description="Vos demandes au noyau apparaîtront ici." /> :
        <ul className="cap-list">{history.map((o) => <li key={o.op_id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{opLabel(o.payload?.operation)}</strong><small>{when(o.created_at)} · {o.op_id}</small></span><Badge tone={tone(o.status)}>{o.status}</Badge></div></li>)}</ul>}
    </Panel>

    <Panel title="État des rails du noyau" description="Ce que chaque rail sait faire aujourd’hui. Aucun n’ouvre un droit d’écriture.">
      {!status.data?.connected && <InlineNotice tone="warning">Le noyau n’est pas joignable depuis ce serveur.</InlineNotice>}
      <ul className="cap-list">{Object.entries(status.data?.capabilities || {}).filter(([key]) => RAILS[key]).map(([key, value]) => {
        const rail = RAILS[key]; const text = rail.text[String(value)] || String(value);
        const t: "green" | "amber" | "neutral" = /HOLD|attente|non libérée/i.test(text) ? "amber" : /Non connecté/.test(text) ? "neutral" : "green";
        return <li key={key} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{rail.name}</strong></span><Badge tone={t}>{text}</Badge></div></li>;
      })}</ul>
    </Panel>

    <Panel title="Calculer une racine de preuve" description="Collez des empreintes SHA-256 (une par ligne). Le noyau calcule leur racine de Merkle, en lecture seule, sans rien écrire.">
      <TextAreaField label="Empreintes SHA-256" rows={5} value={digests} onChange={(e) => setDigests(e.target.value)} placeholder="64 caractères hexadécimaux par ligne" />
      <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!digests.trim()} onClick={() => void computeRoot()}>Calculer la racine</Button></div>
      {root && <InlineNotice tone="success"><div><strong>Racine calculée sur {root.count} empreinte(s)</strong><div><code className="hash-code">{root.root}</code></div></div></InlineNotice>}
    </Panel>
  </>;
}
