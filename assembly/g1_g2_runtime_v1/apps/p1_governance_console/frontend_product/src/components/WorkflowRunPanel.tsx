import { useCallback, useEffect, useState } from "react";
import { Play } from "lucide-react";
import { Badge, Button, FormError, Panel } from "./ui";
import { get, post, type Environment } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";

type Step = { node_id: string; label: string; status: "OK" | "FAILED" | "SKIPPED" | "NEEDS_INPUT" | "NOT_AVAILABLE"; message: string; lines: string[] };
type Run = { run_id: string; started_at: string; outcome: "COMPLETED" | "FAILED" | "INCOMPLETE"; steps: Step[] };

const STEP_LABEL: Record<Step["status"], { text: string; tone: "green" | "red" | "amber" | "neutral" }> = {
  OK: { text: "Réussie", tone: "green" },
  FAILED: { text: "Échec", tone: "red" },
  SKIPPED: { text: "Ignorée", tone: "neutral" },
  NEEDS_INPUT: { text: "À compléter", tone: "amber" },
  NOT_AVAILABLE: { text: "Non disponible", tone: "amber" },
};
const OUTCOME: Record<Run["outcome"], { text: string; tone: "green" | "red" | "amber" }> = {
  COMPLETED: { text: "Terminé", tone: "green" },
  FAILED: { text: "Échec", tone: "red" },
  INCOMPLETE: { text: "Incomplet", tone: "amber" },
};

function when(iso: string) {
  const d = new Date(iso);
  return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" });
}

// Lancement d'un processus en lecture seule. L'exécution se fait côté serveur ; rien n'est modifié.
export function WorkflowRunPanel({ workflowId, environment, beforeRun, hasSteps, afterRun }: { workflowId?: string; environment: Environment; beforeRun: () => Promise<string | void>; hasSteps: boolean; afterRun: () => void }) {
  const [runs, setRuns] = useState<Run[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const load = useCallback(async () => {
    if (!workflowId) { setRuns([]); return; }
    try { setRuns((await get<{ runs: Run[] }>(`/api/v16/workflows/${encodeURIComponent(workflowId)}/runs?environment=${environment}`)).runs); }
    catch { setRuns([]); }
  }, [workflowId, environment]);
  useEffect(() => { void load(); }, [load]);

  async function launch() {
    setBusy(true); setError("");
    try {
      const savedId = (await beforeRun()) || workflowId;
      if (!savedId) throw new Error("Le processus n’a pas pu être enregistré : vérifiez son nom et ses étapes, puis relancez.");
      await post(`/api/v16/workflows/${encodeURIComponent(savedId)}/run`, { environment });
      const result = await get<{ runs: Run[] }>(`/api/v16/workflows/${encodeURIComponent(savedId)}/runs?environment=${environment}`);
      setRuns(result.runs);
      afterRun();
    } catch (reason) { setError(friendlyError(reason, "Le lancement a échoué.")); }
    finally { setBusy(false); }
  }

  const latest = runs[0];
  return <Panel title="Lancer le processus" description="Exécute les étapes dans l’ordre. Seules les lectures sont lancées : rien n’est modifié, envoyé ou supprimé. Le processus est d’abord enregistré.">
    <div className="form-actions"><Button busy={busy} disabled={!hasSteps} onClick={() => void launch()}><Play size={14} />Lancer le processus</Button></div>
    {!hasSteps && <p className="muted small">Ajoutez au moins une étape pour pouvoir lancer.</p>}
    <FormError>{error}</FormError>
    {latest && <div className="run-result">
      <div className="space-between"><strong>Dernier lancement · {when(latest.started_at)}</strong><Badge tone={OUTCOME[latest.outcome].tone}>{OUTCOME[latest.outcome].text}</Badge></div>
      <ol className="run-steps">{latest.steps.map((s, i) => <li key={s.node_id} className="run-step">
        <div className="space-between"><span><strong>{i + 1}. {s.label || "Étape"}</strong></span><Badge tone={STEP_LABEL[s.status].tone}>{STEP_LABEL[s.status].text}</Badge></div>
        <p className="muted small">{s.message}</p>
        {s.lines.length > 0 && <ul className="result-list">{s.lines.map((l, j) => <li key={j}>{l}</li>)}</ul>}
      </li>)}</ol>
    </div>}
    {runs.length > 1 && <details className="run-history"><summary>Historique ({runs.length} lancements)</summary>
      <ul>{runs.map(r => <li key={r.run_id}>{when(r.started_at)} — <Badge tone={OUTCOME[r.outcome].tone}>{OUTCOME[r.outcome].text}</Badge></li>)}</ul></details>}
  </Panel>;
}
