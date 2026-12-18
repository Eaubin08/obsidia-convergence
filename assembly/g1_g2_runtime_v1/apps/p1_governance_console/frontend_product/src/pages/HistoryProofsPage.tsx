import { useMemo, useState } from "react";
import { useLoad } from "../lib/useLoad";
import { get, post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EmptyState, EvidenceButton, FormError, InlineNotice, Loading, PageHeader, Panel } from "../components/ui";
import { ConstitutionLinkPanel } from "../components/ConstitutionLinkPanel";

type Operation = { op_id: string; kind: string; actor_id: string; status: string; authority: string; intent: string; fingerprint_sha256: string; provenance_class?: string; created_at: string };
type Stage = { stage: string; detail?: unknown; actor?: string; authority?: string; status?: string; sha256?: string; timestamp?: string };
type Replay = { op_id: string; provenance_class: string; causal_chain: Stage[]; operation: Operation };

const KINDS: Record<string, string> = { GOVERNED_EXECUTE_ATTEMPT: "Demande au noyau", SIGMA_TOOLING_ADVISORY: "Avis Sigma", BUILD07_VALIDATE_CONTRACT: "Contrat de mission validé", BUILD07_EVALUATE_OPERATION: "Opération de mission évaluée", BUILD11_RESOURCE_ADMISSION: "Admission de ressource", BUILD09_ENGINEERING_CONTRACT: "Contrat d’ingénierie", BUILD10_CONSTITUTIONAL_LINKAGE: "Liaison constitutionnelle", CONSOLE_BOOTSTRAP: "Démarrage de la console" };
const kindLabel = (kind: string) => KINDS[kind] || kind.replace(/_/g, " ").toLowerCase().replace(/^./, (c) => c.toUpperCase());
const tone = (status: string): "green" | "amber" | "red" | "blue" | "neutral" => (status === "ALLOW" ? "green" : status === "BLOCK" ? "red" : status === "HOLD" ? "amber" : status === "ADVISORY_ONLY" ? "blue" : "neutral");
const when = (iso: string) => { const d = new Date(iso); return Number.isNaN(d.getTime()) ? iso : d.toLocaleString("fr-FR", { dateStyle: "short", timeStyle: "medium" }); };
const STAGES: Record<string, string> = { "1_INTENTION": "Intention", "2_PAYLOAD_CONTRACT": "Demande transmise", "3_DECISION_OUTCOME": "Décision", "4_PROOF_FINGERPRINT": "Empreinte de preuve" };

function show(detail: unknown): string {
  if (detail && typeof detail === "object") {
    const d = detail as Record<string, unknown>;
    if (typeof d.status === "string") return `${d.status}${d.reason ? ` · ${String(d.reason)}` : ""}${d.execution_authorized === false ? " · aucune exécution autorisée" : ""}`;
    if (typeof d.operation === "string") return `Opération : ${d.operation}`;
    return JSON.stringify(detail);
  }
  return String(detail ?? "");
}

export function HistoryProofsPage() {
  const audit = useLoad<{ operations: Operation[] }>("/api/audit");
  const [filter, setFilter] = useState("");
  const [openId, setOpenId] = useState("");
  const [replay, setReplay] = useState<Replay | null>(null);
  const [root, setRoot] = useState<{ root: string; count: number } | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  const all = audit.data?.operations || [];
  const kinds = useMemo(() => [...new Set(all.map((o) => o.kind))], [all]);
  const rows = useMemo(() => all.filter((o) => !filter || o.kind === filter), [all, filter]);

  async function open(id: string) {
    if (openId === id) { setOpenId(""); setReplay(null); return; }
    setOpenId(id); setReplay(null); setError("");
    try { setReplay(await get<Replay>(`/api/audit/replay/${encodeURIComponent(id)}`)); }
    catch (reason) { setError(friendlyError(reason, "Lecture de la trace impossible.")); }
  }
  async function computeRoot() {
    setBusy(true); setError(""); setRoot(null);
    try {
      const result = await post<{ result: { status: string; root?: string; count?: number; reason?: string } }>("/api/audit/merkle", { digests: rows.map((o) => o.fingerprint_sha256) });
      if (result.result.status !== "MERKLE_ROOT_COMPUTED_READ_ONLY" || !result.result.root) throw new Error("Le noyau n’a pas pu calculer la racine de ces preuves.");
      setRoot({ root: result.result.root, count: result.result.count || rows.length });
    } catch (reason) { setError(friendlyError(reason, "Calcul impossible.")); }
    finally { setBusy(false); }
  }

  if (!audit.data && audit.loading) return <Loading label="Lecture de l’historique…" />;

  return <>
    <PageHeader eyebrow="ESPACE FONDATEUR · AVANCÉ" title="Historique & preuves" help={{"purpose": "Le journal de tout ce qui s’est passé : chaque demande, la réponse du noyau, et l’empreinte qui prouve que rien n’a été modifié ensuite.", "steps": ["Parcourez la liste, la plus récente d’abord.", "Ouvrez une ligne pour voir ses détails et sa chaîne de preuve."], "note": "Lecture seule : cette page ne change rien."}} description="Tout ce que le système a tracé : qui a demandé quoi, quelle a été la décision, et l’empreinte qui l’atteste. Lecture seule." />
    <InlineNotice tone="info">Une empreinte SHA-256 identifie une trace de façon unique : si la trace changeait, l’empreinte changerait. La racine de Merkle résume toutes les empreintes en une seule valeur.</InlineNotice>
    <FormError>{error}</FormError>

    <Panel title={`Traces (${rows.length})`} description="Cliquez sur une trace pour voir sa chaîne : intention, demande, décision, empreinte."
      action={<div className="row"><Button variant={filter ? "ghost" : "secondary"} onClick={() => setFilter("")}>Toutes</Button>{kinds.map((k) => <Button key={k} variant={filter === k ? "secondary" : "ghost"} onClick={() => setFilter(filter === k ? "" : k)}>{kindLabel(k)}</Button>)}</div>}>
      {rows.length === 0 ? <EmptyState title="Aucune trace" description="Les demandes et événements apparaîtront ici." /> :
        <ul className="cap-list">{rows.map((o) => <li key={o.op_id} className={`cap-item ${openId === o.op_id ? "open" : ""}`}>
          <button type="button" className="cap-head" onClick={() => void open(o.op_id)} aria-expanded={openId === o.op_id}>
            <span className="cap-main"><strong>{kindLabel(o.kind)}</strong><small>{when(o.created_at)} · {o.op_id} · {o.provenance_class === "REAL_NATIVE" ? "noyau réel" : "console"}</small></span>
            <Badge tone={tone(o.status)}>{o.status}</Badge></button>
          {openId === o.op_id && <div className="cap-detail">
            {!replay ? <p className="muted">Lecture de la trace…</p> : <>
              {replay.causal_chain.map((s) => <div key={s.stage}><div className="field-label">{STAGES[s.stage] || s.stage}</div>
                {s.sha256 ? <p><code className="hash-code">{s.sha256}</code><br /><small className="muted">enregistrée le {when(s.timestamp || "")}</small></p> : <p>{show(s.detail)}{s.actor ? <><br /><small className="muted">par {s.actor}</small></> : null}</p>}</div>)}
              <div className="row"><EvidenceButton label="Voir la trace complète" proof={replay} /></div><ConstitutionLinkPanel opId={o.op_id} /></>}
          </div>}
        </li>)}</ul>}
    </Panel>

    <Panel title="Racine de preuve de cet historique" description="Demande au noyau de calculer, en lecture seule, la racine de Merkle des empreintes affichées ci-dessus.">
      <div className="form-actions"><Button variant="secondary" busy={busy} disabled={rows.length === 0} onClick={() => void computeRoot()}>Calculer la racine ({rows.length} trace{rows.length > 1 ? "s" : ""})</Button></div>
      {root && <InlineNotice tone="success"><div><strong>Racine calculée sur {root.count} empreinte(s)</strong><div><code className="hash-code">{root.root}</code></div><small className="muted">Notez-la : elle changera dès qu’une trace est ajoutée.</small></div></InlineNotice>}
    </Panel>
  </>;
}
