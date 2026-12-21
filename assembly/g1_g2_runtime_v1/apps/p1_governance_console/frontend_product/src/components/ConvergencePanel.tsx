import { useEffect, useState } from "react";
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

type Saved = { id: string; saved_at: string; kind: string; title: string; summary: string };
const SAVED_EVENT = "obsidia-saved-results";

// Garde un résultat dans l’historique du produit (texte seulement). N’agit sur rien d’extérieur.
function SaveRow({ kind, title, summary, details }: { kind: string; title: string; summary: string; details: Record<string, unknown> }) {
  const [state, setState] = useState<"idle" | "busy" | "done" | "error">("idle");
  useEffect(() => { setState("idle"); }, [summary]);
  async function save() {
    setState("busy");
    try { await api("/api/v16/convergence/saved?environment=FOUNDER", { method: "POST", body: JSON.stringify({ kind, title, summary, details }) }); setState("done"); window.dispatchEvent(new Event(SAVED_EVENT)); }
    catch { setState("error"); }
  }
  return <div className="row">{state === "done" ? <Badge tone="green">✓ Gardé dans « Résultats gardés » plus bas</Badge> : <Button busy={state === "busy"} disabled={state === "busy"} onClick={() => void save()}>Garder ce résultat</Button>}
    {state === "error" ? <small>Enregistrement impossible, réessayez.</small> : null}</div>;
}

const KIND_TEXT: Record<string, string> = { memory: "Mémoire", intent: "Garde d’intention", seal: "Code anti-modification", sigma: "Avis Sigma", proofs: "Preuves du noyau" };

function SavedResults() {
  const [items, setItems] = useState<Saved[]>([]);
  async function load() { try { setItems((await api<{ items: Saved[] }>("/api/v16/convergence/saved?environment=FOUNDER")).items); } catch { setItems([]); } }
  useEffect(() => { void load(); window.addEventListener(SAVED_EVENT, load); return () => window.removeEventListener(SAVED_EVENT, load); }, []);
  async function remove(id: string) { await api(`/api/v16/convergence/saved/${id}?environment=FOUNDER`, { method: "DELETE" }); void load(); }
  return <div className="intent-try">
    <strong>Résultats gardés</strong>
    {items.length === 0 ? <small>Rien de gardé pour l’instant. Après chaque outil, cliquez sur « Garder ce résultat » pour le retrouver ici.</small> : null}
    <ul className="cap-list">{items.map((i) => <li key={i.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{i.title}</strong>
      <small>{KIND_TEXT[i.kind] || i.kind} · {i.saved_at.replace("T", " ").slice(0, 16)}</small><small>{i.summary}</small></span>
      <Button onClick={() => void remove(i.id)}>Retirer</Button></div></li>)}</ul>
  </div>;
}

type IntentTry = { available: boolean; reason?: string; limit?: string; result?: { intent_category: string; needs_human_confirmation: boolean } };
const INTENT_TEXT: Record<string, string> = {
  INFORMATION_REQUEST: "Question d’information", HYPOTHETICAL_ANALYSIS: "Analyse d’une hypothèse", PREPARATION_REQUEST: "Demande de préparation",
  READONLY_EVALUATION: "Évaluation en lecture seule", ACTION_REQUEST: "Demande d’action", AUTHORIZATION_REQUEST: "Demande d’autorisation",
};

// Essai de la garde d’intention (CAP-ORCH-01) : classe une phrase, n’exécute rien, n’autorise rien.
function IntentTryout() {
  const [message, setMessage] = useState("Supprime le dépôt maintenant");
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
    <strong>2. Cette phrase demande-t-elle une action ?</strong>
    <small>Tapez une phrase puis cliquez sur « Classer ». Obsidia dit si c’est une simple question ou une demande d’action qui aurait besoin de votre accord. Rien n’est exécuté.</small>
    <div className="row"><input value={message} maxLength={2000} placeholder="Ex. : Supprime le dépôt maintenant" onChange={(e) => setMessage(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && message.trim() && !busy) void run(); }} aria-label="Phrase à classer" />
      <Button busy={busy} disabled={!message.trim() || busy} onClick={() => void run()}>Classer</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r ? <div className="row"><Badge tone={r.needs_human_confirmation ? "amber" : "green"}>{INTENT_TEXT[r.intent_category] || r.intent_category}</Badge>
      <small>{r.needs_human_confirmation ? "Obsidia vous demanderait votre accord avant d’agir." : "Aucun accord nécessaire : c’est seulement une question."}</small></div> : null}
    {r ? <SaveRow kind="intent" title={`Garde d’intention : « ${message.slice(0, 60)} »`} summary={`${INTENT_TEXT[r.intent_category] || r.intent_category} · ${r.needs_human_confirmation ? "accord humain demandé" : "aucun accord nécessaire"}`} details={{ message, result: r }} /> : null}
    {answer?.limit ? <small className="cap-limits">{answer.limit}</small> : null}
  </div>;
}

type ChainAnswer = { available: boolean; steps: { memory: { ran: boolean; ok: boolean; reason?: string | null }; context: { ran: boolean; ok: boolean; states: number }; voice: { ran: boolean } };
  results: { title: string; source_ref: string; excerpt: string; score?: number }[]; sources_lines: string[]; qualification_lines: string[] };
const plain = (line: string) => line.replace(/\*\*|`|\*/g, "");

// Interroger la mémoire d’Obsidia : chaîne mémoire -> contexte -> voix (3 capacités reprises). Lecture seule, n’autorise rien.
function MemoryAsk() {
  const [question, setQuestion] = useState("KX108 autorité de décision");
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
    <strong>1. Poser une question à la mémoire d’Obsidia</strong>
    <small>Écrivez une question puis cliquez sur « Interroger ». Vous obtenez les fiches trouvées parmi les 3 267 de la mémoire. Rien n’est décidé ni exécuté.</small>
    <div className="row"><input value={question} maxLength={2000} placeholder="Ex. : KX108 autorité de décision" onChange={(e) => setQuestion(e.target.value)} onKeyDown={(e) => { if (e.key === "Enter" && question.trim() && !busy) void run(); }} aria-label="Question pour la mémoire" />
      <Button busy={busy} disabled={!question.trim() || busy} onClick={() => void run()}>Interroger</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La mémoire n’est pas disponible sur cet ordinateur (instantané absent d’OBSIDIA_UNIFIED).</InlineNotice> : null}
    {answer?.available ? <>
      <div className="row">{step("Mémoire", answer.steps.memory.ok)}{step("Contexte", answer.steps.context.ok)}{step("Voix", answer.steps.voice.ran)}<small>{answer.results.length} fiche(s) trouvée(s)</small></div>
      {answer.results.length === 0 ? <small>Aucune fiche ne correspond : essayez d’autres mots.</small> : null}
      <ul className="cap-list">{answer.results.map((r, i) => <li key={i} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{r.title || r.source_ref}</strong>
        <small>{r.source_ref}</small><small>{r.excerpt}</small></span></div></li>)}</ul>
      {answer.results.length ? <SaveRow kind="memory" title={`Mémoire : « ${question.slice(0, 60)} »`} summary={`${answer.results.length} fiche(s) : ${answer.results.map((x) => x.title || x.source_ref).join(" ; ")}`.slice(0, 1900)} details={{ question, sources: answer.results.map((x) => x.source_ref), qualification: answer.qualification_lines }} /> : null}
      {answer.qualification_lines.length ? <details><summary>Qualification (faits, hypothèses, inconnues)</summary><pre className="chain-text">{answer.qualification_lines.map(plain).join("\n")}</pre></details> : null}
      <small className="cap-limits">Limite connue : la qualification dit « vérifié dans la mémoire native » même quand c’est seulement trouvé ; relisez les sources avant de vous y fier.</small>
    </> : null}
  </div>;
}

type Wrapped<T> = { available: boolean; reason?: string; result?: T };
type Seal = { ok: boolean; reason?: string; count?: number; merkle_root?: string; matches?: boolean | null; note?: string };

// Sceller des éléments (CAP-PROV-01) : racine Merkle d’une liste. Prouve une empreinte, ne décide rien.
function SealTool() {
  const [text, setText] = useState("décision A\ndécision B");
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
    <strong>3. Créer le code anti-modification d’une liste</strong>
    <small>Écrivez un élément par ligne puis cliquez sur « Créer le code ». Si quelqu’un change la liste ensuite (un mot ou l’ordre), le code ne correspondra plus : c’est la preuve que rien n’a été modifié.</small>
    <textarea value={text} rows={4} maxLength={20000} placeholder={"Ex. :\ndécision A\ndécision B"} onChange={(e) => setText(e.target.value)} aria-label="Éléments à sceller" />
    <details><summary>J’ai déjà un code et je veux vérifier ma liste</summary><input value={expected} maxLength={64} placeholder="Collez le code ici" onChange={(e) => setExpected(e.target.value)} aria-label="Code à vérifier" /></details>
    <div className="row"><Button busy={busy} disabled={!items.length || busy} onClick={() => void run()}>{expected.trim() ? "Vérifier la liste" : "Créer le code"}</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r && !r.ok ? <InlineNotice tone="warning">Refusé : {r.reason}.</InlineNotice> : null}
    {r?.ok ? <div><div className="row"><Badge tone="blue">{r.count} élément(s)</Badge>
      {r.matches === true ? <Badge tone="green">✓ La liste est identique : rien n’a été modifié</Badge> : null}{r.matches === false ? <Badge tone="amber">✗ La liste ne correspond pas à ce code : elle a été modifiée</Badge> : null}</div>
      <small>Votre code (à garder) :</small><pre className="chain-text">{r.merkle_root}</pre>
      <SaveRow kind="seal" title={`Code anti-modification (${r.count} élément(s))`} summary={`Code : ${r.merkle_root}`} details={{ items, merkle_root: r.merkle_root, count: r.count }} /></div> : null}
  </div>;
}

type SigmaOut = { ok: boolean; reason?: string; supported_domains?: string[]; domain?: string; sigma_gate?: string; verdict?: string; reason_code?: string; severity?: string; confidence?: number;
  unknowns?: string[]; risk_flags?: string[]; contradictions?: string[]; summary?: string; note?: string };
const DOMAINS: [string, string][] = [["bank", "Une opération bancaire"], ["trading", "Un échange financier (trading)"], ["ecom", "Une vente en ligne"], ["gps_defense_aviation", "Un cas GPS / défense / aviation"]];
const GATE_TEXT: Record<string, string> = { HOLD: "Sigma conseille d’attendre (HOLD)", BLOCK: "Sigma déconseille (BLOCK)", ALLOW: "Sigma ne voit pas d’obstacle (ALLOW)" };
const GATE_TONE: Record<string, "green" | "amber" | "blue"> = { ALLOW: "green", HOLD: "amber", BLOCK: "amber" };

// Avis Sigma (CAP-SIG-01) : consultatif seulement. L’avis n’autorise rien, KX108 reste seul décideur.
function SigmaTool() {
  const [domain, setDomain] = useState("bank");
  const [amount, setAmount] = useState("5000");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Wrapped<SigmaOut> | null>(null);
  const [error, setError] = useState("");
  function payload() {
    const out: Record<string, number> = {};
    if (amount.trim() !== "" && !Number.isNaN(Number(amount))) out.amount = Number(amount);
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
    <strong>4. Demander un avis sur un risque</strong>
    <small>Choisissez le type de situation, indiquez un montant si vous voulez, puis cliquez sur « Demander l’avis ». Sigma répond par un conseil : il n’autorise rien, seul KX108 décide.</small>
    <div className="row"><select value={domain} onChange={(e) => setDomain(e.target.value)} aria-label="Type de situation">{DOMAINS.map(([k, t]) => <option key={k} value={k}>{t}</option>)}</select>
      <input type="number" value={amount} min={0} placeholder="Montant (facultatif)" onChange={(e) => setAmount(e.target.value)} aria-label="Montant" />
      <Button busy={busy} disabled={busy} onClick={() => void run()}>Demander l’avis</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r && !r.ok ? <InlineNotice tone="warning">Refusé : {r.reason}.</InlineNotice> : null}
    {r?.ok ? <div><div className="row"><Badge tone={GATE_TONE[r.sigma_gate || ""] || "blue"}>{GATE_TEXT[r.sigma_gate || ""] || `Avis : ${r.sigma_gate}`}</Badge></div>
      <details><summary>Pourquoi ? (détails)</summary>
        {r.reason_code ? <small>Raison : {r.reason_code}</small> : null}
        {r.unknowns?.length ? <small>Ce qui n’est pas mesuré : {r.unknowns.join(", ")}</small> : null}
        {r.risk_flags?.length ? <small>Risques repérés : {r.risk_flags.join(", ")}</small> : null}
        {typeof r.confidence === "number" ? <small>Confiance : {r.confidence} · sévérité {r.severity}</small> : null}</details>
      <SaveRow kind="sigma" title={`Avis Sigma : ${DOMAINS.find(([k]) => k === domain)?.[1] || domain}`} summary={`${GATE_TEXT[r.sigma_gate || ""] || r.sigma_gate}${r.reason_code ? ` · ${r.reason_code}` : ""}`} details={{ domain, payload: payload(), result: r }} />
      <small className="cap-limits">Ce n’est qu’un avis : il n’autorise rien. Seul KX108 décide.</small></div> : null}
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
    <strong>5. Les preuves mathématiques du noyau sont-elles complètes ?</strong>
    <small>Un clic : Obsidia parcourt les preuves du noyau et cherche les endroits laissés « à faire ».</small>
    <div className="row"><Button busy={busy} disabled={busy} onClick={() => void run()}>Vérifier</Button></div>
    {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
    {answer && !answer.available ? <InlineNotice tone="info">La capacité n’est pas disponible sur cet ordinateur ({answer.reason}).</InlineNotice> : null}
    {r?.ok ? <div><div className="row"><Badge tone={r.clean ? "green" : "amber"}>{r.clean ? `✓ ${r.modules} fichiers de preuve, ${r.theorems} théorèmes, aucun trou` : `${r.flagged_count} fichier(s) avec un trou`}</Badge></div>
      {r.flagged_files?.map((f) => <small key={f.file}>{f.file} : {f.found.join(", ")}</small>)}
      <SaveRow kind="proofs" title="Contrôle des preuves du noyau" summary={r.clean ? `${r.modules} fichiers, ${r.theorems} théorèmes, aucun trou` : `${r.flagged_count} fichier(s) avec un trou`} details={{ result: r }} />
      <small className="cap-limits">C’est une lecture du texte, pas un calcul complet des preuves (celui-ci se fait en laboratoire).</small></div> : null}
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
    <InlineNotice tone="info">Cinq outils prêts à l’emploi : chacun a déjà un exemple rempli, il suffit de cliquer sur le bouton. Tout est en lecture seule : rien n’est décidé ni exécuté.</InlineNotice>
    <MemoryAsk />
    <IntentTryout />
    <SealTool />
    <SigmaTool />
    <ProofsTool />
    <SavedResults />
    <details className="cap-details"><summary>Détails techniques : où en est chaque capacité</summary>
    <div className="row">{ORDER.filter((k) => counts[k]).map((k) => <Badge key={k} tone={LABEL[k]?.tone || "neutral"}>{counts[k]} · {LABEL[k]?.text || k}</Badge>)}</div>
    <ul className="cap-list">{advanced.map((c) => <li key={c.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{c.id} · {c.name}</strong>
      <small>{c.tests ? `Tests : ${c.tests.passed} réussis, ${c.tests.failed} échec(s)${c.tests.set_aside.length ? `, ${c.tests.set_aside.length} mis à part avec sa raison` : ""} · ${c.tests.when}` : `Sources : ${c.sources.slice(0, 2).join(" ; ")}`}</small>
      {c.tests && c.notes ? <small className="cap-limits"><strong>Limites connues :</strong> {c.notes}</small> : null}</span>
      <Badge tone={LABEL[c.status]?.tone || "neutral"}>{LABEL[c.status]?.text || c.status}</Badge></div></li>)}</ul>
    </details>
  </Panel>;
}
