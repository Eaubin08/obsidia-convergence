import { useState } from "react";
import { api } from "../lib/api";
import { Badge, Button, InlineNotice, PageHeader, Panel } from "../components/ui";
import { ConvergencePanel, SaveRow } from "../components/ConvergencePanel";

type Piloted = { tool: string; label: string; intent?: string; available?: boolean; answer: string; details: string[]; save_summary?: string };

const EXAMPLES = [
  "Que dit la mémoire sur KX108 autorité de décision ?",
  "Quel est le risque d’un virement de 5000 euros ?",
  "Crée un code : décision A ; décision B",
  "Les preuves du noyau sont-elles complètes ?",
];
const TOOL_TONE: Record<string, "green" | "amber" | "blue"> = { memory: "blue", sigma: "blue", seal: "blue", proofs: "green", action_blocked: "amber", need_input: "amber" };

// Piloter : une phrase en français, Obsidia choisit l’outil. Lecture seule : rien n’est exécuté ni décidé.
export function PilotPage() {
  const [message, setMessage] = useState("");
  const [busy, setBusy] = useState(false);
  const [answer, setAnswer] = useState<Piloted | null>(null);
  const [asked, setAsked] = useState("");
  const [error, setError] = useState("");
  async function run(text: string) {
    const clean = text.trim(); if (!clean) return;
    setMessage(clean); setBusy(true); setError("");
    try { setAnswer(await api<Piloted>("/api/v16/convergence/pilot?environment=FOUNDER", { method: "POST", body: JSON.stringify({ message: clean }) })); setAsked(clean); }
    catch (e) { setError(e instanceof Error ? e.message : "Impossible de répondre"); setAnswer(null); }
    finally { setBusy(false); }
  }
  return <>
    <PageHeader eyebrow="Piloter" title="Dites ce que vous voulez" description="Écrivez une phrase en français. Obsidia choisit le bon outil, vous répond et vous laisse garder le résultat. Il lit et conseille : il n’exécute rien." />
    <Panel title="Ma demande">
      <div className="intent-try">
        <div className="row"><input value={message} maxLength={2000} placeholder="Ex. : Quel est le risque d’un virement de 5000 euros ?" onChange={(e) => setMessage(e.target.value)}
          onKeyDown={(e) => { if (e.key === "Enter" && !busy) void run(message); }} aria-label="Ma demande" />
          <Button busy={busy} disabled={!message.trim() || busy} onClick={() => void run(message)}>Go</Button></div>
        <small>Pas d’idée ? Cliquez sur un exemple :</small>
        <div className="row">{EXAMPLES.map((e) => <Button key={e} variant="secondary" disabled={busy} onClick={() => void run(e)}>{e}</Button>)}</div>
        {error ? <InlineNotice tone="warning">{error}</InlineNotice> : null}
        {answer ? <div>
          <div className="row"><Badge tone={TOOL_TONE[answer.tool] || "neutral"}>{answer.label}</Badge></div>
          <p className="chain-text">{answer.answer}</p>
          {answer.details?.length ? <details open={answer.tool === "memory" || answer.tool === "sigma"}><summary>Détails</summary>{answer.details.map((d, i) => <small key={i}>{d}</small>)}</details> : null}
          {answer.available && answer.save_summary ? <SaveRow kind={answer.tool} title={`${answer.label} : « ${asked.slice(0, 60)} »`} summary={answer.save_summary} details={{ question: asked, details: answer.details }} /> : null}
        </div> : null}
      </div>
    </Panel>
    <ConvergencePanel />
  </>;
}
