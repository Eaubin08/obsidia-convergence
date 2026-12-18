import { useLoad } from "../lib/useLoad";
import { Badge, InlineNotice, Panel } from "./ui";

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
    <ul className="cap-list">{advanced.map((c) => <li key={c.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{c.id} · {c.name}</strong>
      <small>{c.tests ? `Tests : ${c.tests.passed} réussis, ${c.tests.failed} échec(s)${c.tests.set_aside.length ? `, ${c.tests.set_aside.length} mis à part avec sa raison` : ""} · ${c.tests.when}` : `Sources : ${c.sources.slice(0, 2).join(" ; ")}`}</small>
      {c.tests && c.notes ? <small className="cap-limits"><strong>Limites connues :</strong> {c.notes}</small> : null}</span>
      <Badge tone={LABEL[c.status]?.tone || "neutral"}>{LABEL[c.status]?.text || c.status}</Badge></div></li>)}</ul>
  </Panel>;
}
