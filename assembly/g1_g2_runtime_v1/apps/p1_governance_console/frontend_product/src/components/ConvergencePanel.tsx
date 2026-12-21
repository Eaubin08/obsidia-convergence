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

type Wrapped<T> = { available: boolean; reason?: string; result?: T };
type Seal = { ok: boolean; reason?: string; count?: number; merkle_root?: string; matches?: boolean | null; note?: string };

// Sceller des éléments (CAP-PROV-01) : racine Merkle d’une liste. Prouve une empreinte, ne décide rien.
function SealTool() {
  const [text, setText] = useState("");
  const [expected, setExpected] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Wrapped<Seal> | null>(null);
  const [error, setError] = useState("");
  const items = text.split("\n").map((l) => l.trim()).filter(Boolean);
  async function run() {
    setBusy(true); setError("");
    try { setAnswer(await api<Wrapped<Seal>>("/api/v16/convergence/seal?environment=FOUNDER", { method: "POST", body: JSON.stringify({ items, expected_root: expected.trim() || null }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Scellement impossible"); setAnswer(null); }
    finally { setBusy(false); }
  }
  const r = answer?.result;
  return <div className="intent-try">
    <strong>Sceller une liste d’éléments (CAP-PROV-01)</strong>
    <small>Un élément par ligne. Vous obtenez une empreinte unique (racine Merkle) : si un seul caractère ou l’ordre change, l’empreinte change. Vous pouvez coller une empreinte attendue pour vérifier.</small>
    <textarea value={text} rows={4} maxLength={20000} placeholder={"Ex. :\ndécision A\ndécision B"} onChange={(e) => setText(e.target.value)} aria-label="Éléments à sceller" />
    <div className="row"><input value={expected} maxLength={64} placeholder="Empreinte attendue (facultatif)" onChange={(e) => setExpected(e.target.value)} aria-label="Empreinte attendue" />
      <Button busy={busy} disabled={!items.length || busy} onClick={() => void run()}>Sceller</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r && !r.ok ? <InlineNotice tone="warning">Refusé : {r.reason}.</InlineNotice> : null}
    {r?.ok ? <div><div className="row"><Badge tone="blue">{r.count} élément(s)</Badge>
      {r.matches === true ? <Badge tone="green">Empreinte conforme ✓</Badge> : null}{r.matches === false ? <Badge tone="amber">Empreinte différente</Badge> : null}</div>
      <pre className="chain-text">{r.merkle_root}</pre><small className="cap-limits">{r.note}</small></div> : null}
  </div>;
}

type SigmaOut = { ok: boolean; reason?: string; supported_domains?: string[]; domain?: string; sigma_gate?: string; verdict?: string; reason_code?: string; severity?: string; confidence?: number;
  unknowns?: string[]; risk_flags?: string[]; contradictions?: string[]; summary?: string; note?: string };
const DOMAINS: [string, string][] = [["bank", "Banque"], ["trading", "Trading"], ["ecom", "Commerce en ligne"], ["gps_defense_aviation", "GPS / défense / aviation"]];
const GATE_TONE: Record<string, "green" | "amber" | "blue"> = { ALLOW: "green", HOLD: "amber", BLOCK: "amber" };

// Avis Sigma (CAP-SIG-01) : consultatif seulement. L’avis n’autorise rien, KX108 reste seul décideur.
function SigmaTool() {
  const [domain, setDomain] = useState("bank");
  const [fields, setFields] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Wrapped<SigmaOut> | null>(null);
  const [error, setError] = useState("");
  function payload() {
    const out: Record<string, string | number | boolean> = {};
    for (const line of fields.split("\n")) {
      const i = line.indexOf("="); if (i < 1) continue;
      const k = line.slice(0, i).trim(); const v = line.slice(i + 1).trim();
      out[k] = v !== "" && !Number.isNaN(Number(v)) ? Number(v) : v === "true" ? true : v === "false" ? false : v;
    }
    return out;
  }
  async function run() {
    setBusy(true); setError("");
    try { setAnswer(await api<Wrapped<SigmaOut>>("/api/v16/convergence/sigma?environment=FOUNDER", { method: "POST", body: JSON.stringify({ domain, payload: payload() }) })); }
    catch (e) { setError(e instanceof Error ? e.message : "Consultation impossible"); setAnswer(null); }
    finally { setBusy(false); }
  }
  const r = answer?.result;
  return <div className="intent-try">
    <strong>Demander l’avis de Sigma (CAP-SIG-01)</strong>
    <small>Choisissez un domaine et, si vous voulez, des valeurs (une par ligne, ex. « amount = 5000 »). Sigma donne un <b>avis consultatif</b> : il n’autorise rien, seul KX108 décide.</small>
    <div className="row"><select value={domain} onChange={(e) => setDomain(e.target.value)} aria-label="Domaine">{DOMAINS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>
      <Button busy={busy} disabled={busy} onClick={() => void run()}>Consulter</Button></div>
    <textarea value={fields} rows={3} maxLength={4000} placeholder={"amount = 5000"} onChange={(e) => setFields(e.target.value)} aria-label="Valeurs" />
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r && !r.ok ? <InlineNotice tone="warning">Refusé : {r.reason}.</InlineNotice> : null}
    {r?.ok ? <div><div className="row"><Badge tone={GATE_TONE[r.sigma_gate || ""] || "blue"}>Avis Sigma : {r.sigma_gate}</Badge>{r.severity ? <Badge tone="neutral">Sévérité {r.severity}</Badge> : null}
      {typeof r.confidence === "number" ? <small>confiance {r.confidence}</small> : null}</div>
      {r.reason_code ? <small>Raison : {r.reason_code}</small> : null}
      {r.unknowns?.length ? <small>Inconnues : {r.unknowns.join(", ")}</small> : null}
      {r.risk_flags?.length ? <small>Risques : {r.risk_flags.join(", ")}</small> : null}
      <small className="cap-limits">{r.note}</small></div> : null}
  </div>;
}

type Proofs = { ok: boolean; reason?: string; modules?: number; theorems?: number; flagged_count?: number; flagged_files?: { file: string; found: string[] }[]; clean?: boolean; note?: string };

// Preuves du noyau (CAP-LEAN-01) : contrôle textuel, pas une compilation.
function ProofsTool() {
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Wrapped<Proofs> | null>(null);
  const [error, setError] = useState("");
  async function run() {
    setBusy(true); setError("");
    try { setAnswer(await api<Wrapped<Proofs>>("/api/v16/convergence/proofs?environment=FOUNDER")); }
    catch (e) { setError(e instanceof Error ? e.message : "Contrôle impossible"); setAnswer(null); }
    finally { setBusy(false); }
  }
  const r = answer?.result;
  return <div className="intent-try">
    <strong>Contrôler les preuves du noyau (CAP-LEAN-01)</strong>
    <small>Parcourt les preuves Lean et cherche les trous (« sorry », « admit », « axiom »). C’est une lecture du texte, pas une compilation.</small>
    <div className="row"><Button busy={busy} disabled={busy} onClick={() => void run()}>Contrôler</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r?.ok ? <div><div className="row"><Badge tone="blue">{r.modules} modules</Badge><Badge tone="blue">{r.theorems} théorèmes</Badge>
      <Badge tone={r.clean ? "green" : "amber"}>{r.clean ? "Aucun trou détecté ✓" : `${r.flagged_count} fichier(s) avec trou`}</Badge></div>
      {r.flagged_files?.map((f) => <small key={f.file}>{f.file} : {f.found.join(", ")}</small>)}
      <small className="cap-limits">{r.note}</small></div> : null}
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
    <SealTool />
    <SigmaTool />
    <ProofsTool />
    <ul className="cap-list">{advanced.map((c) => <li key={c.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{c.id} · {c.name}</strong>
      <small>{c.tests ? `Tests : ${c.tests.passed} réussis, ${c.tests.failed} échec(s)${c.tests.set_aside.length ? `, ${c.tests.set_aside.length} mis à part avec sa raison` : ""} · ${c.tests.when}` : `Sources : ${c.sources.slice(0, 2).join(" ; ")}`}</small>
      {c.tests && c.notes ? <small className="cap-limits"><strong>Limites connues :</strong> {c.notes}</small> : null}</span>
      <Badge tone={LABEL[c.status]?.tone || "neutral"}>{LABEL[c.status]?.text || c.status}</Badge></div></li>)}</ul>
  </Panel>;
}
