import { useState } from "react";
import { api } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { Badge, Button, InlineNotice, Panel } from "./ui";

type Entry = { id: string; name: string; domain: string; status: string; notes: string; sources: string[]; tests?: { passed: number; failed: number; set_aside: string[]; when: string } };
type Convergence = { available: boolean; reason?: string; counts?: Record<string, number>; capabilities?: Entry[]; snapshots?: number };

const LABEL: Record<string, { text: string; tone: "green" | "amber" | "blue" | "neutral" }> = {
  FUNCTIONAL_FOR_P1: { text: "Fonctionnelle pour P1", tone: "green" },
  MERGED_IN_LAB: { text: "Reprise et testée en laboratoire", tone: "green" },
  SOURCES_IMPORTED: { text: "Sources rapatriées", tone: "blue" },
  NOT_IMPORTED: { text: "Pas encore rapatriée", tone: "neutral" },
  X138_SCOPE: { text: "Chantier X138 (fixe)", tone: "amber" },
  TO_DECIDE: { text: "À trancher", tone: "amber" },
};
const ORDER = ["FUNCTIONAL_FOR_P1", "MERGED_IN_LAB", "SOURCES_IMPORTED", "TO_DECIDE", "X138_SCOPE", "NOT_IMPORTED"];

type IntentTry = { available: boolean; reason?: string; limit?: string; result?: { intent_category: string; needs_human_confirmation: boolean } };
const INTENT_TEXT: Record<string, string> = {
  INFORMATION_REQUEST: "Question d’information", HYPOTHETICAL_ANALYSIS: "Analyse d’une hypothèse", PREPARATION_REQUEST: "Demande de préparation",
  READONLY_EVALUATION: "Évaluation en lecture seule", ACTION_REQUEST: "Demande d’action", AUTHORIZATION_REQUEST: "Demande d’autorisation",
};

// Essai de la garde d’intention (CAP-ORCH-01) : classe une phrase, n’exécute rien, n’autorise rien.
function IntentTryout() {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<IntentTry | null>(null);
  const [error, setError] = useState("");
  async function run() {
    setBusy(true); setError("");
    try { setAnswer(await api<IntentTry>("/api/v16/convergence/try-intent?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Essai impossible"); setAnswer(null); }
    finally { setBusy(false); }
  }
  const r = answer?.result;
  return <div className="intent-try">
    <strong>Essayer la garde d’intention (CAP-ORCH-01)</strong>
    <small>Tapez une phrase : la garde dit s’il s’agit d’une question ou d’une demande d’action. Rien n’est exécuté.</small>
    <div className="row"><input value={message} maxLength={2000} placeholder="Ex. : Supprime le dépôt maintenant" onChange={(e) => setMessage(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && message.trim() && !busy) void run(); }} aria-label="Phrase à classer" />
      <Button busy={busy} disabled={!message.trim() || busy} onClick={() => void run()}>Classer</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r ? <div className="row"><Badge tone={r.needs_human_confirmation ? "amber" : "green"}>{INTENT_TEXT[r.intent_category] || r.intent_category}</Badge>
      <small>{r.needs_human_confirmation ? "Une confirmation humaine serait demandée." : "Aucune confirmation requise pour cette phrase."}</small></div> : null}
    {answer?.limit ? <small className="cap-limits">{answer.limit}</small> : null}
  </div>;
}

type ChainAnswer = { available: boolean; steps: { memory: { ran: boolean; ok: boolean; reason?: string | null }; context: { ran: boolean; ok: boolean; states: number }; voice: { ran: boolean } };
  results: { title: string; source_ref: string; excerpt: string; score?: number }[]; sources_lines: string[]; qualification_lines: string[] };
const plain = (line: string) => line.replace(/\*\*|`|\*/g, "");

// Interroger la mémoire d’Obsidia : chaîne mémoire -> contexte -> voix (3 capacités reprises). Lecture seule, n’autorise rien.
function MemoryAsk() {
  const [question, setQuestion] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<ChainAnswer | null>(null);
  const [error, setError] = useState("");
  async function run() {
    setBusy(true); setError("");
    try { setAnswer(await api<ChainAnswer>("/api/v16/convergence/ask?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: question }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Interrogation impossible"); setAnswer(null); }
    finally { setBusy(false); }
  }
  const step = (label: string, ok: boolean | undefined) => <Badge tone={ok ? "green" : "amber"}>{label} {ok ? "✓" : "—"}</Badge>;
  return <div className="intent-try">
    <strong>Interroger la mémoire d’Obsidia</strong>
    <small>Votre question traverse trois capacités reprises : mémoire (3 267 fiches), contexte borné, voix qui cite ses sources. Lecture seule : rien n’est décidé ni exécuté.</small>
    <div className="row"><input value={question} maxLength={2000} placeholder="Ex. : KX108 autorité de décision" onChange={(e) => setQuestion(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && question.trim() && !busy) void run(); }} aria-label="Question pour la mémoire" />
      <Button busy={busy} disabled={!question.trim() || busy} onClick={() => void run()}>Interroger</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La mémoire n’est pas disponible sur cet ordinateur (instantané absent d’OBSIDIA_UNIFIED).</InlineNotice> : null}
    {answer?.available ? <>
      <div className="row">{step("Mémoire", answer.steps.memory.ok)}{step("Contexte", answer.steps.context.ok)}{step("Voix", answer.steps.voice.ran)}<small>{answer.results.length} fiche(s) trouvée(s)</small></div>
      {answer.results.length === 0 ? <small>Aucune fiche ne correspond : essayez d’autres mots.</small> : null}
      <ul className="cap-list">{answer.results.map((r, i) => <li key={i} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{r.title || r.source_ref}</strong>
        <small>{r.source_ref}</small><small>{r.excerpt}</small></span></div></li>)}</ul>
      {answer.qualification_lines.length ? <details><summary>Qualification (faits, hypothèses, inconnues)</summary><pre className="chain-text">{answer.qualification_lines.map(plain).join("\n")}</pre></details> : null}
      <small className="cap-limits">Limite connue : la qualification dit « vérifié dans la mémoire native » même quand c’est seulement trouvé ; relisez les sources avant de vous y fier.</small>
    </> : null}
  </div>;
}

// Avancement de la convergence : lecture seule du dépôt OBSIDIA_UNIFIED. N'autorise rien et n'exécute rien.
export function ConvergencePanel() {
  const data = useLoad<Convergence>("/api/v16/convergence?environment=FOUNDER");
  if (!data.data) return null;
  if (!data.data.available) return <Panel title="Convergence d’Obsidia" description="Avancement du rapatriement des capacités."><InlineNotice tone="info">Le dépôt OBSIDIA_UNIFIED n’est pas trouvé sur cet ordinateur : rien à afficher.</InlineNotice></Panel>;
  const caps = data.data.capabilities || [];
  const counts = data.data.counts || {};
  const advanced = caps.filter((c) => c.status === "FUNCTIONAL_FOR_P1" || c.status === "MERGED_IN_LAB" || c.status === "SOURCES_IMPORTED");
  return <Panel title="Convergence d’Obsidia" description={`Où en est le rapatriement des ${caps.length} capacités dans un seul dépôt (${data.data.snapshots} sources conservées). Lecture seule : cela n’autorise rien.`}>
    <div className="row">{ORDER.filter((k) => counts[k]).map((k) => <Badge key={k} tone={LABEL[k]?.tone || "neutral"}>{counts[k]} · {LABEL[k]?.text || k}</Badge>)}</div>
    <MemoryAsk />
    <IntentTryout />
    <ul className="cap-list">{advanced.map((c) => <li key={c.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{c.id} · {c.name}</strong>
      <small>{c.tests ? `Tests : ${c.tests.passed} réussis, ${c.tests.failed} échec(s)${c.tests.set_aside.length ? `, ${c.tests.set_aside.length} mis à part avec sa raison` : ""} · ${c.tests.when}` : `Sources : ${c.sources.slice(0, 2).join(" ; ")}`}</small>
      {c.tests && c.notes ? <small className="cap-limits"><strong>Limites connues :</strong> {c.notes}</small> : null}</span>
      <Badge tone={LABEL[c.status]?.tone || "neutral"}>{LABEL[c.status]?.text || c.status}</Badge></div></li>)}</ul>
  </Panel>;
}
