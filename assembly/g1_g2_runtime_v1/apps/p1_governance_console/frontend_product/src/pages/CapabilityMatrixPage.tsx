import { useMemo, useState } from "react";
import { Search } from "lucide-react";
import { useLoad } from "../lib/useLoad";
import { Badge, EmptyState, EvidenceButton, InlineNotice, Loading, PageHeader, Panel } from "../components/ui";
import { BuildModules } from "../components/BuildModules";
import { ConvergencePanel } from "../components/ConvergencePanel";

type Capability = { id: string; domain: string; capability: string; status_in_P1: string; client_access: string; evidence_observed: string; limit: string; source_documents: string; operational_authorization: string };
type Matrix = { source: string; sha256: string; status_date: string; production_authorization: string; counts: Record<string, number>; capabilities: Capability[] };

const STATUS: Array<{ key: string; label: string; tone: "green" | "amber" | "blue" | "neutral"; help: string }> = [
  { key: "Construite et qualifiée (sandbox)", label: "Construite et qualifiée", tone: "green", help: "Vérifiée par des tests de laboratoire. Pas de mise en service." },
  { key: "Construite, qualification partielle", label: "Construite, qualification partielle", tone: "amber", help: "Réalisée mais vérifiée en partie, avec des écarts connus." },
  { key: "Envisagée", label: "Envisagée", tone: "blue", help: "Prévue ou cadrée, pas encore construite dans P1." },
  { key: "Non établie", label: "Non établie", tone: "neutral", help: "Aucune preuve suffisante pour l’instant." },
];
const toneOf = (status: string) => STATUS.find((s) => s.key === status)?.tone || "neutral";
const labelOf = (status: string) => STATUS.find((s) => s.key === status)?.label || status;

// État des fonctions : lecture de la matrice de maturité publiée, sans rien inventer ni arrondir.
export function CapabilityMatrixPage() {
  const matrix = useLoad<Matrix>("/api/v16/capability-matrix");
  const [filter, setFilter] = useState("");
  const [query, setQuery] = useState("");
  const [openId, setOpenId] = useState("");

  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    return (matrix.data?.capabilities || []).filter((c) => (!filter || c.status_in_P1 === filter) && (!q || `${c.id} ${c.domain} ${c.capability}`.toLowerCase().includes(q)));
  }, [matrix.data, filter, query]);

  if (!matrix.data) return matrix.loading ? <Loading label="Lecture de la matrice des fonctions…" /> : <InlineNotice tone="error">{matrix.error || "Matrice indisponible."}</InlineNotice>;
  const data = matrix.data;

  return <>
    <PageHeader eyebrow="ESPACE FONDATEUR · AVANCÉ" title="État des fonctions" help={{"purpose": "La liste honnête des 27 fonctions d’Obsidia : lesquelles marchent, lesquelles sont partielles, lesquelles ne sont que prévues.", "steps": ["Repérez le statut de chaque fonction.", "Ouvrez une fonction pour voir ce qui est observé et ses limites."], "note": "C’est la page à consulter pour savoir ce qui est réellement disponible."}} description="Où en est chaque fonction d’Obsidia P1 : construite, partielle, envisagée ou non établie. Lecture seule, telle que documentée." />
    <InlineNotice tone="info">Situation au 17/12/2026 : <strong>aucune fonction n’a d’autorisation de production</strong> (HOLD). « Construite et qualifiée » veut dire vérifiée en laboratoire, pas mise en service.</InlineNotice>

    <div className="metric-strip">
      {STATUS.map((s) => <button type="button" key={s.key} className={`stat-card stat-filter ${filter === s.key ? "active" : ""}`} onClick={() => setFilter(filter === s.key ? "" : s.key)} title={s.help}>
        <div className="stat-value">{data.counts[s.key] ?? 0}</div><div className="stat-label">{s.label}</div></button>)}
    </div>

    <Panel title={`Fonctions (${rows.length} sur ${data.capabilities.length})`} description="Cliquez sur une fonction pour voir ce qui a été observé et sa limite." action={<label className="search-box"><Search size={15} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Rechercher…" aria-label="Rechercher une fonction" /></label>}>
      {rows.length === 0 && <EmptyState title="Aucune fonction" description="Aucune fonction ne correspond à ce filtre." />}
      <ul className="cap-list">{rows.map((c) => <li key={c.id} className={`cap-item ${openId === c.id ? "open" : ""}`}>
        <button type="button" className="cap-head" onClick={() => setOpenId(openId === c.id ? "" : c.id)} aria-expanded={openId === c.id}>
          <span className="cap-id">{c.id}</span>
          <span className="cap-main"><strong>{c.capability}</strong><small>{c.domain} · accès : {c.client_access}</small></span>
          <Badge tone={toneOf(c.status_in_P1)}>{labelOf(c.status_in_P1)}</Badge>
        </button>
        {openId === c.id && <div className="cap-detail">
          <div><div className="field-label">Ce qui a été observé</div><p>{c.evidence_observed}</p></div>
          <div><div className="field-label">Limite</div><p>{c.limit}</p></div>
          <div className="row"><small className="muted">Autorisation de production : {c.operational_authorization}</small><EvidenceButton label="Sources" proof={{ id: c.id, source_documents: c.source_documents }} /></div>
        </div>}
      </li>)}</ul>
    </Panel>
    <ConvergencePanel />
    <BuildModules />
    <p className="muted small">Source : {data.source} · empreinte SHA-256 {data.sha256.slice(0, 16)}…</p>
  </>;
}
