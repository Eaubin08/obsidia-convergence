import { useState } from "react";
import { Link } from "react-router-dom";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { useEnvironment } from "../App";
import { Badge, Button, EmptyState, EvidenceButton, FormError, InlineNotice, Loading, PageHeader, Panel, TextAreaField } from "../components/ui";
import type { NovaOrganization } from "../lib/api";

type Intake = {
  contract_candidate: { mission_id: string; objective: string; scope: string[]; agent: string; environment: string };
  build07_validation: { native_result: { valid: boolean; contract_sha256?: string } };
  ux_4_questions: { what_can_i_do: string; how: string; what_system_did: string; next_action: string };
  authorization: string;
};
type Strategies = { gains_fabricated: boolean; options: Array<{ strategy: string; label: string; summary: string; reversible: boolean; native_support: string; authorization: string }> };
type Analysis = { connected: boolean; findings: Array<{ kind: string; status: string }> };

const AUTH: Record<string, string> = {
  HOLD_EAH_REQUIRED_FOR_EXECUTION: "Exécution : une autorisation humaine exacte est requise.",
  NOT_CONNECTED_EXTERNAL_SAAS: "Le connecteur externe n’est pas connecté.",
  "NOT_GRANTED / NOT_APPLIED": "Rien n’est accordé ni appliqué.",
};
const KIND: Record<string, string> = { RESPONSIBILITY_UNASSIGNED: "étape(s) sans responsable", DEPENDENCY_CYCLE: "boucle(s)", PROVENANCE_MISSING: "information(s) sans origine", TASK_BLOCKED: "étape(s) bloquée(s)",
  RESOURCE_UNAVAILABLE: "ressource(s) indisponible(s)", CONTRADICTORY_INFORMATION: "contradiction(s)", POSSIBLE_REDUNDANCY: "doublon(s) possible(s)" };

// « Améliorer » : objectifs, stratégies et analyse de vos processus, tous issus des modules natifs. Aucun gain n'est estimé.
export function ImprovePage() {
  const { environment } = useEnvironment();
  const org = useLoad<NovaOrganization>("/api/v13/nova");
  const [goal, setGoal] = useState("");
  const [need, setNeed] = useState("");
  const [intake, setIntake] = useState<Intake | null>(null);
  const [strategies, setStrategies] = useState<Strategies | null>(null);
  const [analyses, setAnalyses] = useState<Record<string, Analysis>>({});
  const [created, setCreated] = useState("");
  const [busy, setBusy] = useState("");
  const [error, setError] = useState("");
  const run = async (name: string, fn: () => Promise<void>, fallback: string) => { setBusy(name); setError(""); try { await fn(); } catch (r) { setError(friendlyError(r, fallback)); } finally { setBusy(""); } };

  if (!org.data) return org.loading ? <Loading label="Chargement…" /> : <InlineNotice tone="error">{org.error || "Indisponible."}</InlineNotice>;
  const workflows = org.data.workflows;

  return <>
    <PageHeader eyebrow={environment === "FOUNDER" ? "ESPACE FONDATEUR" : "ESPACE CLIENT"} title="Améliorer" help={{"purpose": "Pour réfléchir à une amélioration : transformer un objectif en contrat vérifiable, comparer des stratégies, et repérer les faiblesses de vos processus.", "steps": ["Décrivez votre objectif en une phrase.", "Comparez les stratégies proposées.", "Lancez l’analyse de vos processus pour voir ce qui cloche."], "note": "Aucun gain n’est inventé et rien n’est appliqué automatiquement."}} description="Décrivez un objectif, comparez les façons d’y arriver, et repérez ce qui cloche dans vos processus. Les modules natifs répondent ; ils n’estiment aucun gain et n’appliquent rien." />
    <FormError>{error}</FormError>

    <Panel title="1 · Décrire un objectif" description="Votre objectif est transformé en contrat de mission candidat, puis vérifié par le module d’exécution gouvernée.">
      <TextAreaField label="Que voulez-vous obtenir ?" rows={2} value={goal} onChange={(e) => setGoal(e.target.value)} placeholder="Ex. Réduire le temps de réponse au support." />
      <div className="form-actions"><Button busy={busy === "goal"} disabled={!goal.trim()} onClick={() => void run("goal", async () => { setCreated(""); setIntake(await post<Intake>("/api/v11/client/goal-intake", { goal_text: goal.trim() })); }, "L’objectif n’a pas pu être préparé.")}>Préparer le contrat</Button></div>
      {intake && <div className="decision-card">
        <div className="space-between"><strong>Contrat candidat {intake.contract_candidate.mission_id}</strong><Badge tone={intake.build07_validation.native_result.valid ? "green" : "red"}>{intake.build07_validation.native_result.valid ? "Contrat valide" : "Contrat refusé"}</Badge></div>
        <ul className="result-list">
          <li><strong>Ce que je peux faire :</strong> {intake.ux_4_questions.what_can_i_do}</li><li><strong>Comment :</strong> {intake.ux_4_questions.how}</li>
          <li><strong>Ce que le système a fait :</strong> {intake.ux_4_questions.what_system_did}</li><li><strong>Prochaine action :</strong> {intake.ux_4_questions.next_action}</li>
          <li>Autorisation : <strong>{intake.authorization === "NOT_GRANTED" ? "non accordée" : intake.authorization}</strong> · aucun effet réel chez un client</li>
        </ul>
        <div className="form-actions"><Button variant="secondary" busy={busy === "wf"} onClick={() => void run("wf", async () => { const r = await post<{ workflow: { id: string; name: string } }>("/api/v13/nova/workflows", { name: goal.trim().slice(0, 120), objective: goal.trim() }); setCreated(r.workflow.name); org.refresh(); }, "Le processus n’a pas pu être créé.")}>Créer un processus pour cet objectif</Button>
          <EvidenceButton label="Voir le contrat" proof={intake} /></div>
        {created && <InlineNotice tone="success">Processus « {created} » créé. <Link to="/workflows">Ouvrir Processus</Link> pour y ajouter des étapes.</InlineNotice>}
      </div>}
    </Panel>

    <Panel title="2 · Comparer les stratégies" description="Réutiliser, intégrer, adapter ou construire : ce que chaque voie suppose et ce qui n’est pas encore autorisé.">
      <TextAreaField label="Quel besoin ?" rows={2} value={need} onChange={(e) => setNeed(e.target.value)} placeholder="Ex. Suivre les commandes clients et relancer les impayés." />
      <div className="form-actions"><Button variant="secondary" busy={busy === "need"} disabled={!need.trim()} onClick={() => void run("need", async () => setStrategies(await post<Strategies>("/api/v12/compare-strategies", { need: need.trim() })), "La comparaison a échoué.")}>Comparer</Button></div>
      {strategies && <><ul className="cap-list">{strategies.options.map((o) => <li key={o.strategy} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{o.label}</strong><small>{o.summary}</small><small>Appui : {o.native_support} · {o.reversible ? "réversible" : "non réversible"}</small></span><Badge tone="amber">{AUTH[o.authorization] || o.authorization}</Badge></div></li>)}</ul>
        <InlineNotice tone="info">{strategies.gains_fabricated ? "Des gains ont été estimés." : "Aucun gain n’est estimé ni inventé : ces options décrivent des possibilités, pas des résultats."}</InlineNotice></>}
    </Panel>

    <Panel title="3 · Analyser mes processus" description="Le module d’analyse structurelle examine chaque processus enregistré (étapes sans responsable, boucles, informations sans origine).">
      {workflows.length === 0 ? <EmptyState title="Aucun processus" description="Créez un processus pour pouvoir l’analyser." /> : <>
        <div className="form-actions"><Button variant="secondary" busy={busy === "all"} onClick={() => void run("all", async () => { const entries = await Promise.all(workflows.map(async (w) => [w.id, await post<Analysis>(`/api/v16/workflows/${encodeURIComponent(w.id)}/analysis`, { environment })] as const)); setAnalyses(Object.fromEntries(entries)); }, "L’analyse a échoué.")}>Analyser tous mes processus</Button></div>
        <ul className="cap-list">{workflows.map((w) => { const a = analyses[w.id]; const counts: Record<string, number> = {}; a?.findings.forEach((f) => { counts[f.kind] = (counts[f.kind] || 0) + 1; });
          return <li key={w.id} className="cap-item"><div className="cap-head"><span className="cap-main"><strong>{w.name}</strong><small>{(w.graph_nodes || []).length} étape(s)</small>
            {a && <small>{a.findings.length === 0 ? "Rien à signaler sur ce qui est déclaré." : Object.entries(counts).map(([k, n]) => `${n} ${KIND[k] || k}`).join(" · ")}</small>}</span>
            {a && <Badge tone={a.findings.length === 0 ? "green" : "amber"}>{a.findings.length === 0 ? "Rien à signaler" : `${a.findings.length} point(s)`}</Badge>}
            <Link className="button button-ghost" to="/workflows">Ouvrir</Link></div></li>; })}</ul></>}
    </Panel>
  </>;
}
