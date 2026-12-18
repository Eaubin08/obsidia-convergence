import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trash2 } from "lucide-react";
import { useLoad } from "../lib/useLoad";
import { post, remove } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { useEnvironment } from "../App";
import { Badge, Button, EmptyState, EvidenceButton, FormError, InlineNotice, Loading, PageHeader, Panel, SelectField, TextAreaField, TextField } from "../components/ui";

type Person = { id: string; name: string; role: string; service: string; unit_ref: string | null; assignment_start: string | null };
type Mission = { mission_ref: string; title: string; requester_id: string; lead_id: string; unit_ref: string | null };
type Delegation = { delegation_ref: string; mission_ref: string; assignor_id: string; delegatee_id: string; scope: string[]; expires_utc: string | null };
type Transition = { transition_ref: string; transition_kind: string; person_id: string; target_unit_ref: string | null; effective_at_utc: string };
type Records = { people: Person[]; units: Array<{ id: string; name: string }>; missions: Mission[]; delegations: Delegation[]; transitions: Transition[]; transition_kinds: Record<string, string> };
type Diag = { category: string; code: string; object_ref?: string; detail: string };
type Journey = { operation: string; labels: Record<string, string>; reference_time_utc: string; result: { result: unknown; operation_status: string; source_profile_statuses?: Record<string, string> } };
type Demo = { connected: boolean; error?: string; scenario_count: number; scenarios: Array<{ scenario: string; observed_status: string; identity?: string }>; guarantees: Record<string, boolean> };

const PROFILE: Record<string, { label: string; tone: "green" | "amber" | "red" }> = {
  STRUCTURALLY_VALID_UNAUTHENTICATED_CLAIMS: { label: "Structure valide, non authentifiée", tone: "amber" }, INVALID: { label: "À corriger", tone: "red" },
  BOUND_DECLARATIVE_PROFILE: { label: "Déclaré et cohérent", tone: "green" }, BOUND_DECLARATIVE_REVIEW: { label: "Revue prête (déclarations)", tone: "green" },
};
const MODULES: Record<string, string> = { build01: "Modèle d’organisation", build02: "Personnes et affectations", build03: "Changements dans le temps", build04: "Missions et délégations" };
const DIAG: Record<string, string> = {
  EXPLICIT_PARENT_MANDATE_REQUIRED: "Aucun mandat parent : il n’est ni inventé ni déduit. Une revue externe est nécessaire.",
  TRANSITION_EFFECTIVE_TIME_INVALID: "Date d’effet manquante ou invalide.",
  TRANSITION_FUTURE_AT_REFERENCE_TIME: "Ce changement est postérieur à la date de calcul.",
  TRANSITION_TIME_OUTSIDE_SOURCE_INTERVAL: "La date d’effet doit être après le début de l’affectation actuelle.",
  UNIT_HAS_NO_PARENT_RELATION: "Ce service n’a pas de service parent déclaré (ce n’est pas obligatoire).",
  ROLE_ORGANIZATION_LINK_MISSING: "Une personne n’est pas reliée à l’organisation : faites-le dans Organisation, « Qui fait quoi ».",
  PROPOSED_ASSIGNMENT_REQUIRED: "Ce changement exige une nouvelle affectation déclarée.",
};
const STATE: Record<string, string> = { EXTERNAL_REVIEW_REQUIRED: "Revue externe requise", MISSING_INFORMATION: "Informations manquantes", REVIEW_PREPARATION_ONLY: "Préparation de revue seulement",
  PROJECTED_CANDIDATE: "Projection candidate possible", HOLD_INVALID_CANDIDATE: "En HOLD : changement invalide", ANALYZED: "Analysé" };
const d = (iso?: string | null) => (iso ? iso.slice(0, 10) : "—");
const diagText = (x: Diag) => DIAG[x.code] || x.detail || x.code;
const tone = (c: string): "red" | "amber" | "neutral" => (c === "ERROR" ? "red" : c === "WARNING" ? "amber" : "neutral");

export function PilotagePage() {
  const { environment } = useEnvironment();
  const rec = useLoad<Records>(`/api/v16/build/records?environment=${environment}`);
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [mForm, setMForm] = useState({ title: "", requester: "", lead: "", unit: "" });
  const [dForm, setDForm] = useState({ mission: "", assignor: "", delegatee: "", scope: "", expires: "" });
  const [tForm, setTForm] = useState({ person: "", kind: "TRANSFER_ASSIGNMENT", target: "", effective: "", start: "" });
  const [picked, setPicked] = useState<string[]>([]);
  const [projection, setProjection] = useState<{ project: Journey; impacts: Journey } | null>(null);
  const [review, setReview] = useState<{ title: string; data: Journey } | null>(null);
  const [demo, setDemo] = useState<Demo | null>(null);
  const [ov, setOv] = useState<Journey | null>(null);
  const [dStates, setDStates] = useState<Journey | null>(null);

  const signature = rec.data ? `${rec.data.missions.length}-${rec.data.delegations.length}-${rec.data.transitions.length}-${rec.data.people.map((p) => p.assignment_start || "").join("|")}` : "";
  useEffect(() => { if (signature) void loadOverview(); }, [signature, environment]);
  const refreshAll = async () => { rec.refresh(); };
  async function loadOverview() { try { setOv(await post<Journey>("/api/v16/build/journey", { environment, operation: "overview" })); } catch (r) { setOv(null); setError(friendlyError(r, "L’aperçu n’a pas pu être calculé.")); } }
  async function act(name: string, fn: () => Promise<unknown>, done: string) {
    setBusy(name); setError(""); setNotice("");
    try { await fn(); setNotice(done); await refreshAll(); } catch (r) { setError(friendlyError(r, "L’enregistrement a échoué.")); } finally { setBusy(""); }
  }
  const data = rec.data;
  if (!data) return rec.loading ? <Loading label="Chargement du pilotage…" /> : <InlineNotice tone="error">{rec.error || "Indisponible."}</InlineNotice>;

  const name = (id?: string | null) => (id && (ov?.labels?.[id] || data.people.find((p) => p.id === id)?.name || data.units.find((u) => u.id === id)?.name || data.missions.find((m) => m.mission_ref === id)?.title)) || id || "";
  const person = data.people.find((p) => p.id === tForm.person);
  const needsStart = Boolean(person && !person.assignment_start);
  const noPeople = data.people.length === 0;
  const ovResult = ov?.result.result as { counts?: Record<string, number>; external_proof_categories?: string[] } | undefined;

  async function project() {
    setBusy("project"); setError("");
    try {
      const [p, i] = await Promise.all([post<Journey>("/api/v16/build/journey", { environment, operation: "project-change", transition_refs: picked }), post<Journey>("/api/v16/build/journey", { environment, operation: "impacts", transition_refs: picked })]);
      setProjection({ project: p, impacts: i });
    } catch (r) { setError(friendlyError(r, "La projection a échoué.")); } finally { setBusy(""); }
  }
  async function runReview(m: Mission) {
    setBusy("review-" + m.mission_ref); setError("");
    try { setReview({ title: m.title, data: await post<Journey>("/api/v16/build/journey", { environment, operation: "review", mission_ref: m.mission_ref }) }); }
    catch (r) { setError(friendlyError(r, "La revue a échoué.")); } finally { setBusy(""); }
  }
  async function delegationStates() { return post<Journey>("/api/v16/build/journey", { environment, operation: "delegations" }); }

  const proj = projection?.project.result.result as { status?: string; applied_transition_refs?: string[]; diagnostics?: Diag[]; before_after?: { assignments?: { added?: Array<{ value: Record<string, string | null> }>; removed?: unknown[]; modified?: Array<{ before: Record<string, string | null>; after: Record<string, string | null> }> } } } | undefined;
  const impacts = projection?.impacts.result.result as { build04_mission_impacts?: { direct_impacts?: unknown[]; indirect_impacts?: unknown[]; potential_impacts?: unknown[]; unknowns?: unknown[] } } | undefined;
  const missionImpacts = impacts?.build04_mission_impacts;
  const reviewData = review?.data.result.result as { mission_dossier?: { status?: string }; contextual_review?: { status?: string }; limits?: string[] } | undefined;

  return <>
    <PageHeader eyebrow={environment === "FOUNDER" ? "ESPACE FONDATEUR · AVANCÉ" : "ESPACE CLIENT · AVANCÉ"} title="Pilotage de l’organisation" help={{"purpose": "Pour déclarer qui est chargé de quoi, qui remplace qui, et voir ce que cela change dans l’organisation.", "steps": ["Déclarez une mission ou une délégation.", "Déclarez un changement (transfert, fin, suspension).", "Consultez le bilan calculé à partir de ce que vous avez déclaré."], "note": "Rien n’est inventé : sans déclaration, le bilan reste vide."}} description="Déclarez des missions, des délégations et des changements, puis laissez les modules natifs en projeter les effets. Tout reste candidat : rien n’est activé, authentifié ni exécuté." />
    <InlineNotice tone="info">Ce que vous saisissez ici est une <strong>déclaration</strong>. Les modules signalent ce qui manque ou se contredit, sans rien inventer. Aucun mandat n’est accordé : seul KX108 décide.</InlineNotice>
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}<FormError>{error}</FormError>
    {noPeople && <InlineNotice tone="warning">Ajoutez d’abord des personnes dans <Link to="/organization">Organisation</Link> : les missions et délégations s’appuient sur elles.</InlineNotice>}

    <Panel title="Aperçu (parcours administratif)" description="État de chaque module sur ce que vous avez déclaré.">
      {!ov ? <Loading label="Calcul de l’aperçu…" /> : <>
        <ul className="cap-list">{Object.entries(ov.result.source_profile_statuses || {}).map(([k, v]) => { const s = PROFILE[v] || { label: v, tone: "amber" as const };
          return <li key={k} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{MODULES[k] || k}</strong></span><Badge tone={s.tone}>{s.label}</Badge></div></li>; })}</ul>
        {ovResult?.counts && <p className="muted small">{ovResult.counts.actors} personne(s) · {ovResult.counts.units} service(s) · {ovResult.counts.assignments} affectation(s) · {ovResult.counts.missions} mission(s) · {ovResult.counts.delegations} délégation(s)</p>}
        {(ovResult?.external_proof_categories?.length || 0) > 0 && <details className="step-options"><summary>Preuves à fournir en dehors de ce modèle ({ovResult!.external_proof_categories!.length})</summary><ul className="result-list">{ovResult!.external_proof_categories!.map((c) => <li key={c}>{c.replace(/_/g, " ").toLowerCase()}</li>)}</ul></details>}
        <div className="row"><EvidenceButton label="Voir le résultat complet" proof={ov} /></div></>}
    </Panel>

    <Panel title="Missions" description="Une mission, qui la demande, qui la mène. La revue native liste ce qui manque.">
      <div className="form-grid">
        <TextField label="Titre de la mission" value={mForm.title} onChange={(e) => setMForm({ ...mForm, title: e.target.value })} placeholder="Ex. Reprise du support" />
        <SelectField label="Demandée par" value={mForm.requester} onChange={(e) => setMForm({ ...mForm, requester: e.target.value })}><option value="">Choisir…</option>{data.people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</SelectField>
        <SelectField label="Menée par" value={mForm.lead} onChange={(e) => setMForm({ ...mForm, lead: e.target.value })}><option value="">Choisir…</option>{data.people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</SelectField>
        <SelectField label="Service concerné (facultatif)" value={mForm.unit} onChange={(e) => setMForm({ ...mForm, unit: e.target.value })}><option value="">Aucun</option>{data.units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</SelectField>
      </div>
      <div className="form-actions"><Button busy={busy === "mission"} disabled={!mForm.title.trim() || !mForm.requester || !mForm.lead} onClick={() => void act("mission", async () => { await post("/api/v16/build/missions", { environment, title: mForm.title, requester_id: mForm.requester, lead_id: mForm.lead, unit_ref: mForm.unit || undefined }); setMForm({ title: "", requester: "", lead: "", unit: "" }); }, "Mission déclarée.")}>Déclarer la mission</Button></div>
      {data.missions.length === 0 ? <EmptyState title="Aucune mission" description="Les missions déclarées apparaîtront ici." /> : <ul className="cap-list">{data.missions.map((m) => <li key={m.mission_ref} className="cap-item"><div className="cap-head">
        <span className="cap-main"><strong>{m.title}</strong><small>Demandée par {name(m.requester_id)} · menée par {name(m.lead_id)}{m.unit_ref ? ` · ${name(m.unit_ref)}` : ""}</small></span>
        <Button variant="secondary" busy={busy === "review-" + m.mission_ref} onClick={() => void runReview(m)}>Revue native</Button>
        <button type="button" className="icon-button danger" aria-label="Supprimer la mission" onClick={() => void act("del", () => remove(`/api/v16/build/records/missions/${m.mission_ref}?environment=${environment}`), "Mission supprimée (et ses délégations).")}><Trash2 size={15} /></button></div></li>)}</ul>}
      {review && <div className="decision-card"><strong>Revue de « {review.title} »</strong>
        <ul className="result-list"><li>Dossier : <strong>{STATE[reviewData?.mission_dossier?.status || ""] || reviewData?.mission_dossier?.status}</strong></li><li>Revue contextuelle : <strong>{STATE[reviewData?.contextual_review?.status || ""] || reviewData?.contextual_review?.status}</strong></li></ul>
        <p className="muted small">Ce dossier prépare une relecture humaine : ce n’est pas une autorisation.</p><EvidenceButton label="Voir la revue complète" proof={review.data} /></div>}
    </Panel>

    <Panel title="Délégations" description="Une personne confie une partie d’une mission à une autre. C’est un candidat : aucune délégation n’est activée.">
      <div className="form-grid">
        <SelectField label="Mission" value={dForm.mission} onChange={(e) => setDForm({ ...dForm, mission: e.target.value })}><option value="">Choisir…</option>{data.missions.map((m) => <option key={m.mission_ref} value={m.mission_ref}>{m.title}</option>)}</SelectField>
        <SelectField label="Délégant" value={dForm.assignor} onChange={(e) => setDForm({ ...dForm, assignor: e.target.value })}><option value="">Choisir…</option>{data.people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</SelectField>
        <SelectField label="Délégataire" value={dForm.delegatee} onChange={(e) => setDForm({ ...dForm, delegatee: e.target.value })}><option value="">Choisir…</option>{data.people.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</SelectField>
        <TextField label="Jusqu’au (facultatif)" type="date" value={dForm.expires} onChange={(e) => setDForm({ ...dForm, expires: e.target.value })} />
      </div>
      <TextAreaField label="Ce qui est confié (une ligne par élément)" rows={2} value={dForm.scope} onChange={(e) => setDForm({ ...dForm, scope: e.target.value })} placeholder="Ex. Répondre aux demandes de niveau 1" />
      <div className="form-actions"><Button busy={busy === "deleg"} disabled={!dForm.mission || !dForm.assignor || !dForm.delegatee || !dForm.scope.trim()} onClick={() => void act("deleg", async () => { await post("/api/v16/build/delegations", { environment, mission_ref: dForm.mission, assignor_id: dForm.assignor, delegatee_id: dForm.delegatee, scope: dForm.scope.split("\n"), expires_utc: dForm.expires || undefined }); setDForm({ mission: "", assignor: "", delegatee: "", scope: "", expires: "" }); setDStates(null); }, "Délégation déclarée (candidate).")}>Déclarer la délégation</Button>
        {data.delegations.length > 0 && <Button variant="secondary" onClick={() => void delegationStates().then(setDStates).catch((r) => setError(friendlyError(r, "Lecture impossible.")))}>Voir l’état natif</Button>}</div>
      {data.delegations.length === 0 ? <EmptyState title="Aucune délégation" description="Déclarez d’abord une mission." /> : <ul className="cap-list">{data.delegations.map((x) => {
        const native = ((dStates?.result.result as Array<{ delegation_reference: string; state: string; diagnostics: Diag[] }> | undefined) || []).find((n) => n.delegation_reference === x.delegation_ref);
        return <li key={x.delegation_ref} className="cap-item"><div className="cap-head">
          <span className="cap-main"><strong>{name(x.assignor_id)} → {name(x.delegatee_id)}</strong><small>{name(x.mission_ref)} · {x.scope.join(" ; ")}{x.expires_utc ? ` · jusqu’au ${d(x.expires_utc)}` : ""}</small>
            {native && <small>{native.diagnostics.map(diagText).join(" ")}</small>}</span>
          {native && <Badge tone="amber">{STATE[native.state] || native.state}</Badge>}
          <button type="button" className="icon-button danger" aria-label="Supprimer la délégation" onClick={() => void act("del", () => remove(`/api/v16/build/records/delegations/${x.delegation_ref}?environment=${environment}`), "Délégation supprimée.")}><Trash2 size={15} /></button></div></li>; })}</ul>}
    </Panel>

    <Panel title="Changements dans l’organisation" description="Que se passe-t-il si quelqu’un change de service, part ou est suspendu ? Le module natif projette l’état futur, sans rien appliquer.">
      <div className="form-grid">
        <SelectField label="Personne" value={tForm.person} onChange={(e) => setTForm({ ...tForm, person: e.target.value })}><option value="">Choisir…</option>{data.people.map((p) => <option key={p.id} value={p.id}>{p.name} · {p.service}</option>)}</SelectField>
        <SelectField label="Changement" value={tForm.kind} onChange={(e) => setTForm({ ...tForm, kind: e.target.value })}>{Object.entries(data.transition_kinds).map(([k, v]) => <option key={k} value={k}>{v}</option>)}</SelectField>
        {tForm.kind === "TRANSFER_ASSIGNMENT" && <SelectField label="Nouveau service" value={tForm.target} onChange={(e) => setTForm({ ...tForm, target: e.target.value })}><option value="">Choisir…</option>{data.units.map((u) => <option key={u.id} value={u.id}>{u.name}</option>)}</SelectField>}
        <TextField label="Date d’effet" type="date" value={tForm.effective} onChange={(e) => setTForm({ ...tForm, effective: e.target.value })} />
        {needsStart && <TextField label="Dans son poste actuel depuis le" type="date" value={tForm.start} onChange={(e) => setTForm({ ...tForm, start: e.target.value })} />}
      </div>
      {person?.assignment_start && <p className="muted small">Affectation actuelle de {person.name} déclarée depuis le {d(person.assignment_start)}.</p>}
      {needsStart && <p className="tool-hint">Le module natif refuse de projeter un changement sans la date de début de l’affectation actuelle : il ne la devine pas.</p>}
      <div className="form-actions"><Button busy={busy === "trans"} disabled={!tForm.person || !tForm.effective || (tForm.kind === "TRANSFER_ASSIGNMENT" && !tForm.target) || (needsStart && !tForm.start)}
        onClick={() => void act("trans", async () => { await post("/api/v16/build/transitions", { environment, person_id: tForm.person, transition_kind: tForm.kind, target_unit_ref: tForm.target || undefined, effective_at: tForm.effective, assignment_start: tForm.start || undefined }); setTForm({ ...tForm, effective: "", start: "" }); setProjection(null); }, "Changement déclaré (non appliqué).")}>Déclarer le changement</Button></div>
      {data.transitions.length > 0 && <ul className="cap-list">{data.transitions.map((t) => <li key={t.transition_ref} className="cap-item"><label className="cap-head">
        <input type="checkbox" checked={picked.includes(t.transition_ref)} onChange={(e) => setPicked((cur) => (e.target.checked ? [...cur, t.transition_ref] : cur.filter((x) => x !== t.transition_ref)))} />
        <span className="cap-main"><strong>{name(t.person_id)} · {data.transition_kinds[t.transition_kind]}{t.target_unit_ref ? ` → ${name(t.target_unit_ref)}` : ""}</strong><small>Prend effet le {d(t.effective_at_utc)}</small></span>
        <button type="button" className="icon-button danger" aria-label="Supprimer le changement" onClick={(e) => { e.preventDefault(); void act("del", () => remove(`/api/v16/build/records/transitions/${t.transition_ref}?environment=${environment}`), "Changement supprimé."); }}><Trash2 size={15} /></button></label></li>)}</ul>}
      {data.transitions.length > 0 && <div className="form-actions"><Button variant="secondary" busy={busy === "project"} disabled={picked.length === 0} onClick={() => void project()}>Projeter l’effet des changements cochés</Button></div>}
      {projection && proj && <div className="decision-card">
        <div className="space-between"><strong>Projection au {d(projection.project.reference_time_utc)}</strong><Badge tone={proj.status === "PROJECTED_CANDIDATE" ? "green" : "amber"}>{STATE[proj.status || ""] || proj.status}</Badge></div>
        <ul className="result-list">
          {(proj.before_after?.assignments?.added || []).map((a, i) => <li key={"a" + i}>Nouvelle affectation : <strong>{name(a.value.actor_ref)}</strong> dans « {name(a.value.unit_ref)} » dès le {d(a.value.valid_from_utc)}.</li>)}
          {(proj.before_after?.assignments?.modified || []).map((m, i) => <li key={"m" + i}>Affectation de <strong>{name(m.after.actor_ref)}</strong> : {m.after.lifecycle_state !== m.before.lifecycle_state ? `état ${m.before.lifecycle_state} → ${m.after.lifecycle_state}` : `se termine le ${d(m.after.expires_utc)}`}.</li>)}
          {(proj.applied_transition_refs || []).length === 0 && <li>Aucun changement n’a pu être projeté.</li>}
          {(proj.diagnostics || []).filter((x) => x.category !== "UNKNOWN" || x.code === "TRANSITION_FUTURE_AT_REFERENCE_TIME").map((x, i) => <li key={"d" + i}><Badge tone={tone(x.category)}>{x.category === "ERROR" ? "À corriger" : "Inconnu"}</Badge> {diagText(x)}</li>)}
        </ul>
        {missionImpacts && <p className="muted small">Missions touchées : {(missionImpacts.direct_impacts?.length || 0)} directement, {(missionImpacts.indirect_impacts?.length || 0)} indirectement, {(missionImpacts.potential_impacts?.length || 0)} potentiellement ; {(missionImpacts.unknowns?.length || 0)} inconnue(s).</p>}
        <p className="muted small">Projection documentaire : aucune réaffectation ni révocation automatique, aucune exécution.</p><EvidenceButton label="Voir la projection complète" proof={projection} /></div>}
    </Panel>

    <Panel title="Démonstration de laboratoire : identités synthétiques (BUILD06)" description="Le module d’identité est testé avec des identités fictives, créées pour la démonstration et jamais conservées. Il montre comment la porte d’identité refuse ce qui est expiré, rejoué ou hors contexte.">
      <div className="form-actions"><Button variant="secondary" busy={busy === "demo"} onClick={() => { setBusy("demo"); setError(""); void post<Demo>("/api/v16/build06/lab-demo", { environment }).then(setDemo).catch((r) => setError(friendlyError(r, "La démonstration a échoué."))).finally(() => setBusy("")); }}>Lancer la démonstration</Button></div>
      {demo && (!demo.connected ? <InlineNotice tone="warning">Le module n’est pas joignable : {demo.error}</InlineNotice> : <>
        <InlineNotice tone="success">{demo.scenario_count} scénarios exécutés. Identités fictives : aucune clé conservée, aucun jeton exporté, aucune autorité accordée.</InlineNotice>
        <ul className="cap-list">{demo.scenarios.map((s) => <li key={s.scenario} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{s.scenario.replace(/^[A-Z]_/, "").replace(/_/g, " ")}</strong>{s.identity && <small>{s.identity.replace(/_/g, " ").toLowerCase()}</small>}</span><Badge tone="amber">{s.observed_status.replace(/_/g, " ").toLowerCase()}</Badge></div></li>)}</ul>
        <EvidenceButton label="Voir le rapport complet" proof={demo} /></>)}
    </Panel>
  </>;
}
