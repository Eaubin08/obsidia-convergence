import { useState } from "react";
import { Search } from "lucide-react";
import { post, type Environment } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, FormError, InlineNotice, Panel } from "./ui";

type Finding = { kind: string; status: string; entity?: string; entities?: string[]; subject?: string };
type Analysis = { connected: boolean; error?: string; status?: string; findings: Finding[]; labels: Record<string, string> };

// BUILD08 : analyse structurelle native. Elle ne porte que sur ce que vous avez déclaré dans le processus.
export function WorkflowAnalysisPanel({ workflowId, environment, beforeAnalyze, hasSteps }: { workflowId?: string; environment: Environment; beforeAnalyze: () => Promise<string | void>; hasSteps: boolean }) {
  const [data, setData] = useState<Analysis | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function analyze() {
    setBusy(true); setError("");
    try {
      const id = (await beforeAnalyze()) || workflowId;
      if (!id) throw new Error("Le processus n’a pas pu être enregistré : vérifiez son nom et ses étapes.");
      setData(await post<Analysis>(`/api/v16/workflows/${encodeURIComponent(id)}/analysis`, { environment }));
    } catch (reason) { setError(friendlyError(reason, "L’analyse a échoué.")); }
    finally { setBusy(false); }
  }

  const name = (id?: string) => (id && data?.labels[id]) || id || "";
  const text = (f: Finding): string => {
    switch (f.kind) {
      case "RESPONSIBILITY_UNASSIGNED": return `Étape « ${name(f.entity)} » : aucun responsable désigné (voir « Options de l’étape »).`;
      case "DEPENDENCY_CYCLE": return `Boucle entre les étapes : ${(f.entities || []).map(name).join(" → ")}.`;
      case "PROVENANCE_MISSING": return `« ${name(f.entity)} » : origine de l’information non indiquée.`;
      case "TASK_BLOCKED": return `Étape « ${name(f.entity)} » bloquée.`;
      case "RESOURCE_UNAVAILABLE": return `Ressource « ${name(f.entity)} » indisponible.`;
      case "CONTRADICTORY_INFORMATION": return `Informations contradictoires : ${f.subject || ""}.`;
      case "POSSIBLE_REDUNDANCY": return `Doublon possible entre : ${(f.entities || []).map(name).join(", ")} (à vérifier, la ressemblance ne prouve rien).`;
      default: return f.kind;
    }
  };

  return <Panel title="Analyser ce processus" description="Le module d’analyse structurelle repère ce qui manque ou se contredit : étapes sans responsable, boucles, informations sans origine. Il ne modifie rien.">
    <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!hasSteps} onClick={() => void analyze()}><Search size={14} />Analyser le processus</Button></div>
    <FormError>{error}</FormError>
    {data && (!data.connected ? <InlineNotice tone="warning">Le module d’analyse n’est pas joignable : {data.error || "raison inconnue"}.</InlineNotice> :
      data.findings.length === 0 ? <InlineNotice tone="success">Aucun point à signaler sur ce qui est déclaré. Cela ne prouve pas que le processus est correct.</InlineNotice> :
      <ul className="result-list">{data.findings.map((f, i) => <li key={i}><Badge tone={f.status === "VERIFIED" ? "amber" : "neutral"}>{f.status === "VERIFIED" ? "Constaté" : "À confirmer"}</Badge> {text(f)}</li>)}</ul>)}
  </Panel>;
}
