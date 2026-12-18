import { useMemo, useState } from "react";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EvidenceButton, FormError, InlineNotice } from "./ui";

type Entry = { canonical_id: string; article_number: number; title: string; status: string };
type Catalogue = { found: boolean; count: number; entries: Entry[] };
type Link = { canonical_id: string; linkage_status: string; disposition_record: { title?: string; status?: string; article_number?: number } | null };
type Result = { connected: boolean; error?: string; linkage: { links: Link[]; linkage_sha256: string } | null };

const STATUS: Record<string, string> = {
  DOCUMENTED_ONLY: "Documenté seulement", CONTRACT_DEFINED: "Contrat défini", IMPLEMENTED_NOT_CONNECTED: "Réalisé, non connecté",
  CONNECTED_NOT_DEMONSTRATED: "Connecté, non démontré", FUNCTIONALLY_DEMONSTRATED: "Démontré fonctionnellement", FORMALLY_PROVEN: "Prouvé formellement",
};

// BUILD10 : relie une trace aux seuls articles que vous déclarez. Il n'évalue ni le sens ni l'applicabilité.
export function ConstitutionLinkPanel({ opId }: { opId: string }) {
  const catalogue = useLoad<Catalogue>("/api/v16/build10/dispositions");
  const [query, setQuery] = useState("");
  const [picked, setPicked] = useState<string[]>([]);
  const [result, setResult] = useState<Result | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const matches = useMemo(() => {
    const q = query.trim().toLowerCase();
    return q ? (catalogue.data?.entries || []).filter((e) => `${e.canonical_id} ${e.title}`.toLowerCase().includes(q)).slice(0, 8) : [];
  }, [catalogue.data, query]);

  async function link() {
    setBusy(true); setError("");
    try { setResult(await post<Result>("/api/v16/build10/link", { op_id: opId, refs: picked })); }
    catch (r) { setError(friendlyError(r, "La liaison a échoué.")); } finally { setBusy(false); }
  }
  return <div className="step-test">
    <div className="field-label">Relier cette trace à la constitution (vous choisissez les articles)</div>
    <input className="repo-search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Chercher un article : « portée », « séparation », ART-33…" aria-label="Chercher un article de la constitution" />
    {matches.length > 0 && <div className="picker-list">{matches.map((m) => <button type="button" key={m.canonical_id} className="picker-item" onClick={() => { if (!picked.includes(m.canonical_id)) setPicked([...picked, m.canonical_id]); setQuery(""); }}>{m.canonical_id} · {m.title}</button>)}</div>}
    {picked.length > 0 && <div className="chip-row">{picked.map((p) => <button type="button" key={p} className="chip" onClick={() => setPicked(picked.filter((x) => x !== p))} title="Retirer">{p} ✕</button>)}</div>}
    <div className="form-actions"><Button variant="secondary" busy={busy} disabled={picked.length === 0} onClick={() => void link()}>Relier à ces articles</Button></div>
    <FormError>{error}</FormError>
    {result && (!result.connected || !result.linkage ? <InlineNotice tone="warning">Liaison impossible : {result.error}</InlineNotice> : <InlineNotice tone="success"><div>
      <strong>Liaison candidate enregistrée.</strong> L’applicabilité de ces articles à cette trace n’est pas évaluée.
      <ul className="result-list">{result.linkage.links.map((l) => <li key={l.canonical_id}>{l.canonical_id}{l.disposition_record?.title ? ` · ${l.disposition_record.title}` : ""} — {l.linkage_status === "EXPLICIT_REFERENCE_FOUND" ? <Badge tone="blue">{STATUS[l.disposition_record?.status || ""] || l.disposition_record?.status}</Badge> : <Badge tone="amber">article introuvable</Badge>}</li>)}</ul>
      <small className="muted">Empreinte de la liaison : <code className="hash-code">{result.linkage.linkage_sha256}</code></small> <EvidenceButton label="Détails" proof={result} /></div></InlineNotice>)}
  </div>;
}
