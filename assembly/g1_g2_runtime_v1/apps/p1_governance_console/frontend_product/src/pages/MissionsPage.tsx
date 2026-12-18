import { useMemo, useState } from "react";
import { Check, ClipboardCopy, ChevronRight, Plus } from "lucide-react";
import { SectionTabs } from "../components/SectionTabs";
import { useLoad } from "../lib/useLoad";
import { post } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Badge, Button, EmptyState, FormError, InlineNotice, Loading, PageHeader, Panel, SelectField, TextAreaField, TextField } from "../components/ui";
import { FounderDirectionPage } from "./FounderDirectionPage";

type Project = { project_id: string; name: string; description?: string };
type Finding = { code: string; severity: string; detail: string };
type Handoff = {
  handoff_id: string; project_id: string; mission_id: string; agent_target: string; tracking_state: string;
  instruction_txt?: string; instruction_json?: { objective?: string; created_at?: string };
  verification?: { technical_status?: string; blocking_count?: number; findings?: Finding[]; resume_proposal?: string };
  resume_instruction_txt?: string; returned_payload?: Record<string, unknown>;
};

const NEW_PROJECT = "__new__";
const TARGETS = ["Codex", "Claude", "AGY", "Hermes", "Autre IA ou outil"];
const STATE: Record<string, { label: string; tone: "neutral" | "blue" | "amber" | "green" }> = {
  INSTRUCTION_PREPARED: { label: "Instruction prête", tone: "blue" },
  INSTRUCTION_EXPORTED: { label: "Instruction copiée", tone: "blue" },
  EXTERNAL_TRANSMISSION_DECLARED: { label: "Envoyée à l’IA", tone: "amber" },
  RETURN_IMPORTED: { label: "Retour reçu", tone: "amber" },
  RETURN_CHECKED: { label: "Retour incomplet", tone: "amber" },
  NATIVE_VALIDATION_REQUIRED: { label: "Retour conforme · à valider par KX108", tone: "green" },
};
const STEPS = ["Objectif", "Instruction", "Retour de l’IA", "Résumé"];

const RESPONSE_FORMAT = `

---
FORMAT DE RÉPONSE ATTENDU
Terminez votre réponse par un bloc JSON unique, exactement de cette forme :
{"summary":"ce que vous avez fait, en quelques phrases","delivered_outputs":["structured_result","proof_sha256"],"proof_sha256":"empreinte SHA-256 de vos livrables (64 caractères hexadécimaux)","claimed_success":false,"touched_scope":[]}
Règles : ne renseignez proof_sha256 que si vous l’avez réellement calculée ; n’inventez aucune valeur ; si un livrable manque, retirez-le de delivered_outputs.`;

function stepFor(state: string) {
  if (state === "INSTRUCTION_PREPARED" || state === "INSTRUCTION_EXPORTED") return 2;
  if (state === "EXTERNAL_TRANSMISSION_DECLARED") return 3;
  return 4;
}

// Extrait le dernier objet JSON de la réponse collée ; à défaut, garde le texte tel quel (rien n'est inventé).
function extractReturnPayload(text: string): Record<string, unknown> {
  for (let start = text.lastIndexOf("{"); start >= 0; start = text.lastIndexOf("{", start - 1)) {
    let depth = 0;
    for (let i = start; i < text.length; i++) {
      if (text[i] === "{") depth++;
      else if (text[i] === "}" && --depth === 0) {
        try {
          const parsed: unknown = JSON.parse(text.slice(start, i + 1));
          if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) return { ...(parsed as Record<string, unknown>), raw_text: text.slice(0, 20000) };
        } catch { /* essayer le bloc précédent */ }
        break;
      }
    }
    if (start === 0) break;
  }
  return { summary: text.slice(0, 2000), delivered_outputs: [], raw_text: text.slice(0, 20000) };
}

const slug = (text: string) => text.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toUpperCase().replace(/[^A-Z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 24) || "MISSION";

export function MissionsPage() {
  const projects = useLoad<{ projects: Project[] }>("/api/projects");
  const handoffs = useLoad<{ handoffs: Handoff[] }>("/api/gateway/handoffs");
  const [step, setStep] = useState(1);
  const [current, setCurrent] = useState<Handoff | null>(null);
  const [projectId, setProjectId] = useState("");
  const [newProject, setNewProject] = useState("");
  const [title, setTitle] = useState("");
  const [objective, setObjective] = useState("");
  const [target, setTarget] = useState("Codex");
  const [reply, setReply] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const list = useMemo(() => [...(handoffs.data?.handoffs || [])].sort((a, b) => (b.instruction_json?.created_at || "").localeCompare(a.instruction_json?.created_at || "")), [handoffs.data]);
  const projectName = (id: string) => projects.data?.projects.find((p) => p.project_id === id)?.name || id;

  async function run(action: () => Promise<void>, fallback: string) {
    setBusy(true); setError(""); setNotice("");
    try { await action(); } catch (reason) { setError(friendlyError(reason, fallback)); } finally { setBusy(false); }
  }

  const prepare = () => run(async () => {
    let id = projectId;
    if (id === NEW_PROJECT || !id) {
      if (!newProject.trim()) throw new Error("Donnez un nom au projet.");
      id = (await post<{ project: Project }>("/api/projects", { name: newProject.trim(), description: objective.trim().slice(0, 200) })).project.project_id;
      setProjectId(id); setNewProject(""); projects.refresh();
    }
    const missionId = `M-${slug(title)}-${Math.random().toString(16).slice(2, 6).toUpperCase()}`;
    const result = await post<{ handoff: Handoff }>("/api/gateway/prepare", { project_id: id, mission_id: missionId, agent_target: target, objective: objective.trim() });
    setCurrent(result.handoff); setStep(2); handoffs.refresh();
  }, "Préparation impossible.");

  async function copyText(text: string, done: string) {
    try { await navigator.clipboard.writeText(text); setNotice(done); }
    catch { setError("La copie automatique est bloquée : sélectionnez le texte dans la zone et copiez-le avec Ctrl+C."); }
  }

  const copyInstruction = () => run(async () => {
    if (!current) return;
    const exported = await post<{ handoff: Handoff; txt: string }>(`/api/gateway/${encodeURIComponent(current.handoff_id)}/export`, {});
    setCurrent(exported.handoff); handoffs.refresh();
    await copyText((exported.txt || "") + RESPONSE_FORMAT, "Instruction copiée. Collez-la dans votre IA (Codex, Claude, AGY…).");
  }, "Export impossible.");

  const declareSent = () => run(async () => {
    if (!current) return;
    const result = await post<{ handoff: Handoff }>(`/api/gateway/${encodeURIComponent(current.handoff_id)}/declare-transmission`, {});
    setCurrent(result.handoff); setStep(3); handoffs.refresh();
  }, "Enregistrement impossible.");

  const analyze = () => run(async () => {
    if (!current) return;
    const result = await post<{ handoff: Handoff }>(`/api/gateway/${encodeURIComponent(current.handoff_id)}/import-return`, { returned_payload: extractReturnPayload(reply) });
    setCurrent(result.handoff); setReply(""); setStep(4); handoffs.refresh();
  }, "Analyse impossible.");

  function open(h: Handoff) { setCurrent(h); setStep(stepFor(h.tracking_state)); setError(""); setNotice(""); }
  function restart() { setCurrent(null); setStep(1); setTitle(""); setObjective(""); setReply(""); setError(""); setNotice(""); }

  if ((projects.loading && !projects.data) || (handoffs.loading && !handoffs.data)) return <Loading label="Chargement des missions…" />;
  const verification = current?.verification;
  const blocking = (verification?.findings || []).filter((f) => f.severity === "BLOCKING");
  const payloadSummary = String((current?.returned_payload?.summary as string | undefined) || "").trim();
  const ready = (projectId && projectId !== NEW_PROJECT ? true : newProject.trim().length > 0) && title.trim() && objective.trim();

  return <>
    <SectionTabs group="ia" />
    <PageHeader eyebrow="ESPACE FONDATEUR" title="Missions" help={{"purpose": "Une mission, c’est un travail que vous confiez à une IA (Codex, Claude, AGY…). Obsidia prépare la consigne, puis vérifie le compte rendu que l’IA vous rend. Il ne pilote aucune IA à votre place.", "steps": ["Décrivez le travail voulu.", "Copiez la consigne préparée et donnez-la à l’IA, dans son propre outil.", "Collez ici ce que l’IA a répondu.", "Lisez le contrôle : Obsidia signale ce qui manque ou ne tient pas."], "note": "Le contrôle n’est pas une validation : la décision finale appartient au noyau KX108."}} description="Confiez un travail à une IA (Codex, Claude, AGY…), puis importez son retour pour le vérifier. Obsidia prépare et contrôle ; il ne pilote aucune session à votre place." action={step > 1 ? <Button variant="ghost" onClick={restart}><Plus size={14} />Nouvelle mission</Button> : undefined} />
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}<FormError>{error}</FormError>

    <Panel>
      <ol className="mission-steps">{STEPS.map((label, i) => <li key={label} className={`mission-step ${step === i + 1 ? "current" : ""} ${step > i + 1 ? "done" : ""}`}><span className="wizard-num">{step > i + 1 ? <Check size={14} /> : i + 1}</span>{label}</li>)}</ol>

      {step === 1 && <div className="stack">
        <SelectField label="Projet" value={projectId} onChange={(e) => setProjectId(e.target.value)}>
          <option value="">Choisir un projet…</option>
          {(projects.data?.projects || []).map((p) => <option key={p.project_id} value={p.project_id}>{p.name}</option>)}
          <option value={NEW_PROJECT}>+ Nouveau projet</option>
        </SelectField>
        {projectId === NEW_PROJECT && <TextField label="Nom du nouveau projet" value={newProject} onChange={(e) => setNewProject(e.target.value)} placeholder="Ex. Interface P1" />}
        <div className="form-grid">
          <TextField label="Titre de la mission" value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Ex. Corriger la page Processus" />
          <SelectField label="À confier à" value={target} onChange={(e) => setTarget(e.target.value)}>{TARGETS.map((t) => <option key={t}>{t}</option>)}</SelectField>
        </div>
        <TextAreaField label="Objectif : que doit-il faire ?" value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="Décrivez le résultat attendu en quelques phrases." />
        <div className="form-actions"><Button busy={busy} disabled={!ready} onClick={() => void prepare()}>Préparer l’instruction<ChevronRight size={14} /></Button></div>
      </div>}

      {step === 2 && current && <div className="stack">
        <p className="muted">Mission <strong>{current.mission_id}</strong> pour <strong>{current.agent_target}</strong>. Copiez ce texte, collez-le dans l’IA choisie, et laissez-la travailler.</p>
        <TextAreaField label="Instruction (avec le format de réponse attendu)" readOnly rows={12} value={(current.instruction_txt || "") + RESPONSE_FORMAT} />
        <div className="form-actions"><Button variant="secondary" busy={busy} onClick={() => void copyInstruction()}><ClipboardCopy size={14} />Copier l’instruction</Button><Button busy={busy} onClick={() => void declareSent()}>Je l’ai envoyée à l’IA<ChevronRight size={14} /></Button></div>
      </div>}

      {step === 3 && current && <div className="stack">
        <p className="muted">Quand l’IA a terminé, collez ici <strong>toute sa réponse</strong>. Obsidia en lit le bloc JSON final et vérifie les livrables et la preuve.</p>
        <TextAreaField label="Réponse de l’IA" rows={12} value={reply} onChange={(e) => setReply(e.target.value)} placeholder="Collez la réponse complète ici…" />
        <div className="form-actions"><Button variant="ghost" onClick={() => setStep(2)}>Revoir l’instruction</Button><Button busy={busy} disabled={!reply.trim()} onClick={() => void analyze()}>Analyser le retour<ChevronRight size={14} /></Button></div>
      </div>}

      {step === 4 && current && <div className="stack">
        <div className="space-between"><strong>{current.mission_id} · {current.agent_target}</strong><Badge tone={(STATE[current.tracking_state] || STATE.RETURN_IMPORTED).tone}>{(STATE[current.tracking_state] || STATE.RETURN_IMPORTED).label}</Badge></div>
        {payloadSummary && <div><div className="field-label">Ce que l’IA dit avoir fait</div><p className="mission-summary">{payloadSummary}</p></div>}
        {blocking.length > 0 ? <>
          <InlineNotice tone="warning">Le retour est incomplet. Obsidia n’a pas pu le valider :</InlineNotice>
          <ul className="result-list">{blocking.map((f) => <li key={f.code}>{f.detail}</li>)}</ul>
          {current.resume_instruction_txt && <><TextAreaField label="Instruction de reprise à renvoyer à l’IA" readOnly rows={6} value={current.resume_instruction_txt} />
            <div className="form-actions"><Button variant="secondary" onClick={() => void copyText(current.resume_instruction_txt || "", "Instruction de reprise copiée.")}><ClipboardCopy size={14} />Copier la reprise</Button><Button onClick={() => setStep(3)}>Coller une nouvelle réponse</Button></div></>}
        </> : <InlineNotice tone="success">Aucun problème bloquant détecté. Ce contrôle n’est pas une validation : la décision finale appartient à KX108.</InlineNotice>}
      </div>}
    </Panel>

    <Panel title="Missions précédentes" description="Cliquez sur une mission pour la reprendre ou relire son résumé.">
      {list.length === 0 ? <EmptyState title="Aucune mission" description="Votre première mission apparaîtra ici." /> :
        <ul className="cap-list">{list.map((h) => <li key={h.handoff_id} className="cap-item"><button type="button" className="cap-head" onClick={() => open(h)}>
          <span className="cap-main"><strong>{h.mission_id}</strong><small>{projectName(h.project_id)} · {h.agent_target}{h.instruction_json?.objective ? ` · ${h.instruction_json.objective.slice(0, 80)}` : ""}</small></span>
          <Badge tone={(STATE[h.tracking_state] || STATE.RETURN_IMPORTED).tone}>{(STATE[h.tracking_state] || STATE.RETURN_IMPORTED).label}</Badge></button></li>)}</ul>}
    </Panel>

    <details className="advanced-block"><summary>Options avancées : projets, ressources, campagnes</summary>
      <FounderDirectionPage embedded />
    </details>
  </>;
}
