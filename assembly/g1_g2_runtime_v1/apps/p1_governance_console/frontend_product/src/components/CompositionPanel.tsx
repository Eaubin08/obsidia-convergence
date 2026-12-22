import { useMemo, useState } from "react";
import { Link2, Trash2 } from "lucide-react";
import { Badge, Button, EmptyState, FormError, InlineNotice, Loading, Panel, SelectField } from "./ui";
import { post, remove } from "../lib/api";
import { useEnvironment } from "../App";
import { useLoad } from "../lib/useLoad";

type CompositionObject = { record_id: string; kind: string; label: string };
type Relation = { relation_id: string; from_record_id: string; to_record_id: string; relation_kind: string; candidate_state: string; verification: string; allowed_to_act: boolean; source_label: string; target_label: string };
type Composition = { available: boolean; objects: CompositionObject[]; relations: Relation[]; relation_rules: Record<string, { from: string[]; to: string[] }>; relations_are_candidate_claims?: boolean; reason?: string };

const relationNames: Record<string, string> = {
  HAS_ROLE: "L'organisation porte le rôle de",
  BINDS_DOMAIN: "L'organisation inclut le domaine",
  HAS_RESPONSIBILITY: "Le rôle porte la responsabilité",
  REPORTS_TO: "Rend compte à",
  OPERATES_PROCESS: "Le rôle intervient dans le processus",
  USES_TOOL: "Le processus utilise l'outil",
  HAS_SOURCE: "Le processus s'appuie sur la ressource",
  DEPENDS_ON: "Le processus dépend de",
};

export function CompositionPanel({ focusId, title = "Relier les objets" }: { focusId?: string; title?: string }) {
  const { environment } = useEnvironment();
  const query = useLoad<Composition>(`/api/v16/composition?environment=${environment}`);
  const [kind, setKind] = useState("");
  const [fromId, setFromId] = useState("");
  const [toId, setToId] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const objects = query.data?.objects || [];
  const byId = useMemo(() => new Map(objects.map((item) => [item.record_id, item])), [objects]);
  const rule = query.data?.relation_rules?.[kind];
  const focused = focusId ? byId.get(focusId) : undefined;
  const fromChoices = objects.filter((item) => rule?.from.includes(item.kind) && item.record_id !== toId && (!focused || item.record_id === focusId || toId === focusId));
  const toChoices = objects.filter((item) => rule?.to.includes(item.kind) && item.record_id !== fromId && (!focused || item.record_id === focusId || fromId === focusId));
  const relevant = (query.data?.relations || []).filter((item) => !focusId || item.from_record_id === focusId || item.to_record_id === focusId);

  function chooseKind(value: string) {
    setKind(value); setError(""); setNotice("");
    const nextRule = query.data?.relation_rules?.[value];
    const focusObject = focusId ? byId.get(focusId) : undefined;
    setFromId(focusObject && nextRule?.from.includes(focusObject.kind) ? focusId! : "");
    setToId(focusObject && nextRule?.to.includes(focusObject.kind) ? focusId! : "");
  }

  async function addRelation() {
    setBusy(true); setError(""); setNotice("");
    try {
      await post("/api/v16/composition/relations", { environment, relation_kind: kind, from_record_id: fromId, to_record_id: toId });
      setNotice("Lien candidat enregistré dans le graphe Company Model. Il ne valide ni mandat, ni autorisation.");
      await query.refresh();
      if (!focusId) { setKind(""); setFromId(""); setToId(""); }
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Lien refusé par le contrat natif"); }
    finally { setBusy(false); }
  }

  async function removeRelation(relationId: string) {
    setBusy(true); setError(""); setNotice("");
    try { await remove(`/api/v16/composition/relations/${encodeURIComponent(relationId)}?environment=${environment}`); setNotice("Lien candidat retiré."); await query.refresh(); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Suppression refusée"); }
    finally { setBusy(false); }
  }

  if (query.loading) return <Loading label="Chargement des objets composables…" />;
  if (!query.data?.available) return <Panel title={title}><InlineNotice tone="info">{query.data?.reason || query.error || "Le graphe de relation n'est pas disponible dans cet environnement."}</InlineNotice></Panel>;
  return <Panel title={title} description={focused ? `Depuis : ${focused.label}. Les liens restent des déclarations candidates.` : "Reliez les objets réellement présents dans cette organisation. Le graphe conserve les liens comme déclarations non souveraines."}>
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <FormError>{error}</FormError>}
    <div className="composition-create">
      <SelectField label="Type de relation natif" value={kind} onChange={(event) => chooseKind(event.target.value)}><option value="">Choisir une relation…</option>{Object.keys(query.data.relation_rules).map((value) => <option key={value} value={value}>{relationNames[value] || value}</option>)}</SelectField>
      <SelectField label="Depuis" value={fromId} onChange={(event) => setFromId(event.target.value)} disabled={!rule || fromChoices.length === 1 && fromChoices[0]?.record_id === focusId}><option value="">Choisir un objet…</option>{fromChoices.map((item) => <option key={item.record_id} value={item.record_id}>{item.label} · {item.kind}</option>)}</SelectField>
      <SelectField label="Vers" value={toId} onChange={(event) => setToId(event.target.value)} disabled={!rule || toChoices.length === 1 && toChoices[0]?.record_id === focusId}><option value="">Choisir un objet…</option>{toChoices.map((item) => <option key={item.record_id} value={item.record_id}>{item.label} · {item.kind}</option>)}</SelectField>
      <Button busy={busy} disabled={!rule || !fromId || !toId || fromId === toId} onClick={() => void addRelation()}><Link2 size={15} />Créer le lien candidat</Button>
    </div>
    {relevant.length ? <div className="composition-list">{relevant.map((relation) => <div className="connection-row" key={relation.relation_id}><div className="connection-primary"><strong>{relation.source_label} → {relation.target_label}</strong><small>{relationNames[relation.relation_kind] || relation.relation_kind} · non vérifié · sans autorité d'action</small></div><Badge tone="amber">{relation.candidate_state}</Badge><Button variant="ghost" disabled={busy} aria-label={`Retirer le lien ${relation.relation_id}`} onClick={() => void removeRelation(relation.relation_id)}><Trash2 size={14} />Retirer</Button></div>)}</div> : <EmptyState title="Aucun lien candidat" description="Ajoutez un lien entre objets existants. Les types et extrémités sont contrôlés par le contrat Company Model." />}
  </Panel>;
}
