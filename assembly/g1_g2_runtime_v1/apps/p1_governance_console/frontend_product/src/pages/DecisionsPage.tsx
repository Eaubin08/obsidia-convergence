import { useState } from "react";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Advanced, Badge, Button, EmptyState, FormError, InlineNotice, Loading, PageHeader, Panel, SelectField, TextAreaField, TextField } from "../components/ui";

type Verdict = { status: string; reason?: string; execution_authorized?: boolean; target_mutated?: boolean; action_ticket_issued?: boolean };
type Attempt = { ok: boolean; native_verdict: Verdict; op_id: string };
type Operation = { op_id: string; kind: string; status: string; created_at: string; payload?: { operation?: string }; result?: Verdict };
type Status = { connected: boolean; capabilities: Record<string, unknown> };

const OPERATIONS: Array<{ value: string; label: string }> = [
  { value: "CREATE_TARGET_FROM_SOURCE", label: "Créer une cible à partir d’une source" },
  { value: "UPDATE_TARGET_FROM_SOURCE", label: "Modifier une cible à partir d’une source" },
  { value: "WORLD_ACTION", label: "Agir sur le monde réel" },
];
const OP_HELP: Record<string, string> = {
  CREATE_TARGET_FROM_SOURCE: "Je veux créer quelque chose à partir d’une source (ex. un fichier à partir d’un modèle).",
  UPDATE_TARGET_FROM_SOURCE: "Je veux modifier quelque chose qui existe déjà, à partir d’une source.",
  WORLD_ACTION: "Je veux faire une action réelle (envoyer, publier, payer…). La plus sensible.",
};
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

type VoteForm = { agent_id: string; claim: string; verdict: string; confidence: string; unknowns: string; contradictions: string; risks: string };
type Advisory = { ok: boolean; op_id: string; advisory: { market_verdict: string; guard_gate_observed: string; reason_code: string; vote_count: number; unknowns: string[]; contradictions: string[]; risk_flags: string[] } };
const blankVote = (i: number): VoteForm => ({ agent_id: `Avis ${i}`, claim: "", verdict: "ACT", confidence: "80", unknowns: "", contradictions: "", risks: "" });
const MARKET: Record<string, string> = { READY_FOR_COMMIT_REVIEW: "Prêt pour une revue avant validation", BUILD_HOLD: "Construction à suspendre (HOLD)" };
function sigmaReason(code: string): string {
  if (code === "RULELESS_VOTE_CANNOT_AUTHORIZE") return "Un avis sans règle contractuelle ne peut jamais autoriser une action : la garde reste en HOLD.";
  if (code.startsWith("ADVISORY_ALERT_HOLD_")) return `L’avis « ${code.replace("ADVISORY_ALERT_HOLD_", "")} » signale une alerte : la garde reste en HOLD.`;
  return code;
}
const splitSignals = (text: string) => text.split(/[;\n]/).map((s) => s.trim()).filter(Boolean);

export function DecisionsPage() {
  const status = useLoad<Status>("/api/v16/kx108/status");
  const audit = useLoad<{ operations: Operation[] }>("/api/audit");
  const [operation, setOperation] = useState(OPERATIONS[0].value);
  const [attempt, setAttempt] = useState<Attempt | null>(null);
  const [digests, setDigests] = useState("");
  const [root, setRoot] = useState<{ root: string; count: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [votes, setVotes] = useState<VoteForm[]>([1, 2, 3, 4].map(blankVote));
  const [advice, setAdvice] = useState<Advisory | null>(null);
  const patchVote = (index: number, values: Partial<VoteForm>) => setVotes((list) => list.map((v, i) => (i === index ? { ...v, ...values } : v)));

  async function askSigma() {
    setBusy(true); setError(""); setAdvice(null);
    try {
      const payload = votes.map((v) => ({ agent_id: v.agent_id.trim(), domain: "tooling_build", claim: v.claim.trim(), proposed_verdict: v.verdict, confidence: Number(v.confidence) / 100,
        unknowns: splitSignals(v.unknowns), contradictions: splitSignals(v.contradictions), risk_flags: splitSignals(v.risks) }));
      setAdvice(await post<Advisory>("/api/v16/sigma/tooling-advisory", { votes: payload })); audit.refresh();
    } catch (reason) { setError(friendlyError(reason, "L’avis Sigma n’a pas pu être obtenu.")); }
    finally { setBusy(false); }
  }

  async function ask(op: string) {
    setOperation(op); setBusy(true); setError(""); setAttempt(null);
    try { setAttempt(await post<Attempt>("/api/governed/execute-attempt", { operation: op })); audit.refresh(); }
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
    <PageHeader eyebrow="ESPACE FONDATEUR" title="Décisions" help={{"purpose": "C’est le guichet du noyau KX108, la seule autorité. Vous lui demandez « ai-je le droit de faire cela ? » et vous voyez sa réponse telle quelle. Dans cette version, la réponse est toujours HOLD (« pas encore »).", "steps": ["Choisissez l’opération à demander.", "Cliquez sur « Demander au noyau » et lisez la réponse.", "Facultatif : utilisez les outils avancés (avis Sigma, racine de preuve) plus bas."], "note": "HOLD n’est pas une panne : c’est le comportement voulu tant que l’exécution n’est pas libérée."}} description="Demandez au noyau KX108 s’il autorise une opération. Cette page ne décide rien : elle transmet la demande et affiche sa réponse, telle quelle." />
    <InlineNotice tone="info">Règles : pas d’exécution sans ALLOW, le doute donne HOLD, et tout est tracé. Dans cette version, l’exécution n’est pas libérée : toute demande reçoit HOLD.</InlineNotice>
    <FormError>{error}</FormError>

    <Panel title="Faire une demande au noyau" description="La demande passe par la vraie porte d’entrée du noyau. Aucune opération n’est exécutée.">
      <div className="grid grid-3">{OPERATIONS.map((o) => <article className="app-card" key={o.value}>
        <div className="app-name">{o.label}</div><p className="muted small">{OP_HELP[o.value]}</p>
        <div className="app-state"><span /><Button busy={busy && operation === o.value} disabled={busy} onClick={() => void ask(o.value)}>Demander au noyau</Button></div>
      </article>)}</div>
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

    <Advanced title="Outils avancés : avis Sigma et racine de preuve">
    <Panel title="Avis Sigma (outillage et construction)" description="Saisissez 4 avis (les vôtres ou ceux de vos assistants). Sigma les agrège et rend un avis consultatif : il ne peut jamais autoriser une action.">
      <div className="grid grid-2">{votes.map((v, i) => <div className="vote-card" key={i}>
        <TextField label="Nom de l’avis" value={v.agent_id} onChange={(e) => patchVote(i, { agent_id: e.target.value })} />
        <TextAreaField label="Ce que cet avis constate" rows={2} value={v.claim} onChange={(e) => patchVote(i, { claim: e.target.value })} placeholder="Ex. Les tests passent et le périmètre est borné." />
        <div className="form-grid">
          <SelectField label="Verdict proposé" value={v.verdict} onChange={(e) => patchVote(i, { verdict: e.target.value })}><option value="ACT">Aller de l’avant</option><option value="HOLD">Attendre</option><option value="BLOCK">Bloquer</option></SelectField>
          <TextField label="Confiance (%)" type="number" min={0} max={100} value={v.confidence} onChange={(e) => patchVote(i, { confidence: e.target.value })} />
        </div>
        <details className="step-options"><summary>Inconnues, contradictions, risques</summary>
          <TextField label="Inconnues (séparées par « ; »)" value={v.unknowns} onChange={(e) => patchVote(i, { unknowns: e.target.value })} />
          <TextField label="Contradictions" value={v.contradictions} onChange={(e) => patchVote(i, { contradictions: e.target.value })} />
          <TextField label="Risques" value={v.risks} onChange={(e) => patchVote(i, { risks: e.target.value })} />
        </details></div>)}</div>
      <div className="form-actions"><Button busy={busy} disabled={votes.some((v) => !v.claim.trim() || !v.agent_id.trim())} onClick={() => void askSigma()}>Obtenir l’avis Sigma</Button></div>
      {advice && <div className="decision-card">
        <div className="space-between"><strong>Avis consultatif de Sigma</strong><Badge tone="amber">Garde KX108 : {advice.advisory.guard_gate_observed}</Badge></div>
        <p><strong>{MARKET[advice.advisory.market_verdict] || advice.advisory.market_verdict}</strong></p>
        <p>{sigmaReason(advice.advisory.reason_code)}</p>
        <ul className="result-list">
          <li>Action autorisée : <strong>non</strong> · ticket émis : <strong>non</strong> · cible modifiée : <strong>non</strong></li>
          <li>Origine des avis : saisis par vous, non attestés · trace : <code>{advice.op_id}</code></li>
          {advice.advisory.unknowns.length > 0 && <li>Inconnues : {advice.advisory.unknowns.join(" ; ")}</li>}
          {advice.advisory.contradictions.length > 0 && <li>Contradictions : {advice.advisory.contradictions.join(" ; ")}</li>}
          {advice.advisory.risk_flags.length > 0 && <li>Risques : {advice.advisory.risk_flags.join(" ; ")}</li>}
        </ul></div>}
    </Panel>

    <Panel title="Calculer une racine de preuve" description="Collez des empreintes SHA-256 (une par ligne). Le noyau calcule leur racine de Merkle, en lecture seule, sans rien écrire.">
      <TextAreaField label="Empreintes SHA-256" rows={5} value={digests} onChange={(e) => setDigests(e.target.value)} placeholder="64 caractères hexadécimaux par ligne" />
      <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!digests.trim()} onClick={() => void computeRoot()}>Calculer la racine</Button></div>
      {root && <InlineNotice tone="success"><div><strong>Racine calculée sur {root.count} empreinte(s)</strong><div><code className="hash-code">{root.root}</code></div></div></InlineNotice>}
    </Panel>
    </Advanced>
  </>;
}
