import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ReactFlow, Background, type Edge, type Node } from "@xyflow/react";
import { ArrowDown, ArrowUp, Plus, Trash2 } from "lucide-react";
import { useLoad } from "../lib/useLoad";
import { environmentQuery, post } from "../lib/api";
import type { ApiService, McpServer, NovaOrganization, WorkflowEdge, WorkflowNode } from "../lib/api";
import { friendlyError } from "../lib/friendlyErrors";
import { Button, EmptyState, InlineNotice, Loading, PageHeader, Panel, SelectField, TextField } from "../components/ui";
import { useEnvironment } from "../App";
import { CompositionPanel } from "../components/CompositionPanel";
import { GithubStepTest } from "../components/GithubStepTest";
import { WorkflowRunPanel } from "../components/WorkflowRunPanel";
import { WorkflowAnalysisPanel } from "../components/WorkflowAnalysisPanel";

type Org = NovaOrganization & { active_organization_id: string };
type GmailCapabilities = { capabilities: Array<{ id: string; label: string; read_only: boolean }> };
type Step = { id: string; label: string; capability_id: string; agent_id: string; responsible: string; condition: string; inputs: string; outputs: string };
type Tool = { id: string; label: string };

const NEW = "NEW";
const newId = () => crypto.randomUUID();
const blankStep = (label = "", capability_id = ""): Step => ({ id: newId(), label, capability_id, agent_id: "", responsible: "", condition: "", inputs: "", outputs: "" });

function githubLabel(id: string) {
  return id.endsWith("/LIST_REPOSITORIES") ? "Lister mes dépôts GitHub" : "Lire un fichier ou un dossier GitHub";
}

// Ordre d'exécution : tri topologique des liens ; à défaut, ordre d'enregistrement.
function orderNodes(nodes: WorkflowNode[], edges: WorkflowEdge[]): WorkflowNode[] {
  const byId = new Map(nodes.map((n) => [n.node_id, n]));
  const indegree = new Map(nodes.map((n) => [n.node_id, 0]));
  const out = new Map<string, string[]>(nodes.map((n) => [n.node_id, []]));
  for (const e of edges) if (byId.has(e.source) && byId.has(e.target)) { out.get(e.source)!.push(e.target); indegree.set(e.target, (indegree.get(e.target) || 0) + 1); }
  const ready = nodes.filter((n) => !indegree.get(n.node_id)).map((n) => n.node_id);
  const ordered: string[] = [];
  while (ready.length) {
    const id = ready.shift()!; ordered.push(id);
    for (const next of out.get(id) || []) { indegree.set(next, (indegree.get(next) || 1) - 1); if (!indegree.get(next)) ready.push(next); }
  }
  return ordered.length === nodes.length ? ordered.map((id) => byId.get(id)!) : nodes;
}

const chainEdges = (steps: Step[]): WorkflowEdge[] => steps.slice(1).map((s, i) => ({ edge_id: `E-${steps[i].id}-${s.id}`, source: steps[i].id, target: s.id, condition: "" }));
const isChain = (steps: Step[], edges: WorkflowEdge[]) => edges.length === Math.max(steps.length - 1, 0) && steps.slice(1).every((s, i) => edges.some((e) => e.source === steps[i].id && e.target === s.id));

export function WorkflowsPage() {
  const { environment } = useEnvironment();
  const [params, setParams] = useSearchParams();
  const org = useLoad<Org>("/api/v13/nova");
  const mcp = useLoad<{ servers: McpServer[] }>(`/api/v15/mcp/servers?${environmentQuery(environment)}`);
  const apis = useLoad<{ services: ApiService[] }>(`/api/v15/api-client/services?${environmentQuery(environment)}`);
  const gmail = useLoad<GmailCapabilities>(`/api/v16/gmail/capabilities?${environmentQuery(environment)}`);
  const github = useLoad<{ capabilities: string[] }>(`/api/v16/github/connection?${environmentQuery(environment)}`);

  const [selected, setSelected] = useState("");
  const [name, setName] = useState("");
  const [objective, setObjective] = useState("");
  const [steps, setSteps] = useState<Step[]>([]);
  const [customEdges, setCustomEdges] = useState<WorkflowEdge[] | null>(null);
  const [picker, setPicker] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  const workflows = org.data?.workflows || [];
  const current = workflows.find((w) => w.id === selected);

  const tools = useMemo<Tool[]>(() => {
    const list: Tool[] = [
      ...(github.data?.capabilities || []).map((id) => ({ id, label: githubLabel(id) })),
      ...(gmail.data?.capabilities || []).map((c) => ({ id: c.id, label: c.label })),
      ...(mcp.data?.servers || []).flatMap((s) => (s.selected_tools || s.tools.map((t) => t.name)).map((t) => ({ id: `MCP:${s.name}/${t}`, label: `${s.name} · ${t}` }))),
      ...(apis.data?.services || []).flatMap((s) => s.operations.map((o) => ({ id: `API:${s.name}/${o.method} ${o.path}`, label: `${s.name} · ${o.method} ${o.path}` }))),
    ];
    return [...new Map(list.map((t) => [t.id, t])).values()];
  }, [github.data, gmail.data, mcp.data, apis.data, environment]);
  const toolLabel = (id: string) => (id.startsWith("GITHUB:") ? githubLabel(id) : tools.find((t) => t.id === id)?.label || id);

  function loadWorkflow(id: string) {
    setSelected(id); setNotice(""); setError(""); setPicker(false);
    const w = workflows.find((x) => x.id === id);
    if (!w) return;
    setName(w.name); setObjective(w.objective);
    const nodes = w.graph_nodes || []; const edges = w.graph_edges || [];
    const ordered = orderNodes(nodes, edges);
    const loaded: Step[] = ordered.map((n) => ({ id: n.node_id, label: n.label, capability_id: n.capability_id || "", agent_id: n.agent_id || "", responsible: n.responsible || "", condition: n.condition || "", inputs: n.inputs || "", outputs: n.outputs || "" }));
    setSteps(loaded);
    setCustomEdges(edges.length && !isChain(loaded, edges) ? edges : null);
  }

  function startNew(label = "", objectiveText = "", first?: Step) {
    setSelected(NEW); setName(label); setObjective(objectiveText); setSteps(first ? [first] : []); setCustomEdges(null); setNotice(""); setError(""); setPicker(false);
  }

  // Premier chargement : ouvre le premier processus enregistré, ou prépare un nouveau.
  useEffect(() => {
    if (!org.data || selected) return;
    if (params.get("new") === "github") return;
    if (workflows[0]) loadWorkflow(workflows[0].id); else startNew();
  }, [org.data]);

  // Arrivée depuis GitHub : processus prêt à lancer avec une étape « Lister mes dépôts ».
  useEffect(() => {
    if (params.get("new") !== "github" || !org.data || github.loading) return;
    const listId = (github.data?.capabilities || []).find((id) => id.endsWith("/LIST_REPOSITORIES"));
    startNew("Lire mes dépôts GitHub", "Lister les dépôts GitHub autorisés", blankStep("Lister mes dépôts GitHub", listId || ""));
    setNotice(listId ? "Processus prêt : cliquez sur « Lancer le processus » pour lire vos dépôts." : "GitHub n’est pas connecté : connectez-le dans Connexions pour utiliser cette étape.");
    setParams({}, { replace: true });
  }, [params, org.data, github.loading]);

  function addStep(tool?: Tool) {
    const step = blankStep(tool ? tool.label : `Étape ${steps.length + 1}`, tool?.id || "");
    setSteps((s) => [...s, step]); setCustomEdges(null); setPicker(false);
    setNotice(`Étape ${steps.length + 1} ajoutée : « ${step.label} ».`);
    setTimeout(() => document.getElementById(`step-${step.id}`)?.scrollIntoView({ behavior: "smooth", block: "center" }), 50);
  }
  const patch = (id: string, values: Partial<Step>) => setSteps((s) => s.map((x) => (x.id === id ? { ...x, ...values } : x)));
  const remove = (id: string) => { setSteps((s) => s.filter((x) => x.id !== id)); setCustomEdges(null); };
  const move = (index: number, delta: number) => setSteps((s) => { const next = [...s]; const [item] = next.splice(index, 1); next.splice(index + delta, 0, item); return next; });

  async function save(skipRefresh = false): Promise<string | undefined> {
    setError(""); setNotice("");
    try {
      let id = selected;
      if (selected === NEW || !selected) {
        if (!name.trim()) throw new Error("Donnez un nom au processus.");
        const created = await post<{ workflow: { id: string } }>("/api/v13/nova/workflows", { name, objective });
        id = created.workflow.id;
      }
      const graphNodes: WorkflowNode[] = steps.map((s) => ({ node_id: s.id, label: s.label || "Étape", capability_id: s.capability_id, agent_id: s.agent_id, responsible: s.responsible, condition: s.condition, inputs: s.inputs, outputs: s.outputs }));
      await post(`/api/v13/nova/workflows/${encodeURIComponent(id)}`, { name, objective, graph_nodes: graphNodes, graph_edges: customEdges ?? chainEdges(steps) });
      setSelected(id);
      setNotice("Processus enregistré. Aucune action réelle n’a été exécutée.");
      if (!skipRefresh) org.refresh();
      return id;
    } catch (reason) { setError(friendlyError(reason, "Enregistrement impossible.")); return undefined; }
  }

  const rfNodes: Node[] = steps.map((s, i) => ({ id: s.id, position: { x: 40 + i * 230, y: 40 }, data: { label: `${i + 1}. ${s.label || "Étape"}` } }));
  const rfEdges: Edge[] = (customEdges ?? chainEdges(steps)).map((e) => ({ id: e.edge_id, source: e.source, target: e.target }));
  const hasGithub = tools.some((t) => t.id.startsWith("GITHUB:"));

  if (!org.data && org.loading) return <Loading label="Chargement de vos processus…" />;

  return <>
    <PageHeader eyebrow={environment === "FOUNDER" ? "ESPACE FONDATEUR" : "ESPACE CLIENT"} title="Processus" help={{"purpose": "Un processus est une suite d’étapes que vous décrivez, par exemple « lire mes dépôts GitHub » puis « compter mes mails ». Vous le lancez et vous voyez le résultat étape par étape.", "steps": ["Donnez un nom au processus.", "Ajoutez des étapes en choisissant ce que chacune fait (lire GitHub, compter les mails…).", "Enregistrez, puis cliquez sur « Lancer »."], "note": "Le lancement est en lecture seule : rien n’est écrit ni modifié chez GitHub ou Gmail."}} description="Un processus est une suite d’étapes exécutées dans l’ordre. Ajoutez des étapes, puis lancez-le : seules les lectures sont exécutées." />
    <Panel>
      <div className="process-bar">
        <SelectField label="Mes processus" value={selected === NEW ? "" : selected} onChange={(e) => e.target.value && loadWorkflow(e.target.value)}>
          {selected === NEW && <option value="">Nouveau processus (non enregistré)</option>}
          {workflows.map((w) => <option key={w.id} value={w.id}>{w.name}</option>)}
        </SelectField>
        <TextField label="Nom" value={name} onChange={(e) => setName(e.target.value)} placeholder="Ex. Lire mes dépôts GitHub" />
        <TextField label="À quoi il sert" value={objective} onChange={(e) => setObjective(e.target.value)} placeholder="Ex. Vérifier mes dépôts chaque semaine" />
      </div>
      <div className="form-actions"><Button variant="ghost" onClick={() => startNew()}>Nouveau processus</Button><Button variant="secondary" onClick={() => void save()}>Enregistrer</Button></div>
    </Panel>
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <InlineNotice tone="error">{error}</InlineNotice>}

    <Panel title="Étapes" description="Les étapes s’exécutent de haut en bas." action={<Button onClick={() => setPicker(!picker)}><Plus size={14} />Ajouter une étape</Button>}>
      {picker && <div className="step-picker">
        <div className="field-label">Que doit faire cette étape ?</div>
        <div className="picker-list">
          {tools.map((t) => <button type="button" key={t.id} className="picker-item" onClick={() => addStep(t)}>{t.label}</button>)}
          <button type="button" className="picker-item picker-plain" onClick={() => addStep()}>Étape libre (une note, sans outil)</button>
        </div>
        {!hasGithub && <p className="tool-hint">Pour utiliser GitHub dans une étape, <Link to="/connections">connectez-le d’abord</Link>.</p>}
      </div>}
      {steps.length === 0 && !picker && <EmptyState title="Aucune étape" description="Cliquez sur « Ajouter une étape » pour commencer." />}
      <ol className="step-list">{steps.map((s, i) => {
        const isRead = s.capability_id.endsWith("/READ_REPOSITORY_CONTENTS");
        const [repo = "", path = ""] = [s.inputs.split(":")[0], s.inputs.includes(":") ? s.inputs.slice(s.inputs.indexOf(":") + 1) : ""];
        return <li className="step-card" id={`step-${s.id}`} key={s.id}>
          <div className="step-head"><span className="step-num">{i + 1}</span>
            <div className="step-title"><TextField label="Nom de l’étape" value={s.label} onChange={(e) => patch(s.id, { label: e.target.value })} /></div>
            <div className="step-actions">
              <button type="button" className="icon-button" aria-label="Monter l’étape" disabled={i === 0} onClick={() => move(i, -1)}><ArrowUp size={15} /></button>
              <button type="button" className="icon-button" aria-label="Descendre l’étape" disabled={i === steps.length - 1} onClick={() => move(i, 1)}><ArrowDown size={15} /></button>
              <button type="button" className="icon-button danger" aria-label="Retirer l’étape" onClick={() => remove(s.id)}><Trash2 size={15} /></button>
            </div></div>
          <SelectField label="Outil utilisé" value={s.capability_id} onChange={(e) => patch(s.id, { capability_id: e.target.value })}>
            <option value="">Aucun outil (étape libre)</option>
            {s.capability_id && !tools.some((t) => t.id === s.capability_id) && <option value={s.capability_id}>{toolLabel(s.capability_id)}</option>}
            {tools.map((t) => <option key={t.id} value={t.id}>{t.label}</option>)}
          </SelectField>
          {isRead && <div className="form-grid">
            <TextField label="Dépôt (propriétaire/nom)" value={repo} onChange={(e) => patch(s.id, { inputs: `${e.target.value}${path ? `:${path}` : ""}` })} placeholder="Eaubin08/obsidia-convergence" />
            <TextField label="Fichier ou dossier (facultatif)" value={path} onChange={(e) => patch(s.id, { inputs: `${repo}${e.target.value ? `:${e.target.value}` : ""}` })} placeholder="README.md" />
          </div>}
          <details className="step-options"><summary>Options de l’étape</summary>
            <div className="form-grid">
              <SelectField label="Assistant" value={s.agent_id} onChange={(e) => patch(s.id, { agent_id: e.target.value })}><option value="">Aucun</option>{(org.data?.agents || []).map((a) => <option key={a.id} value={a.id}>{a.name}</option>)}</SelectField>
              <SelectField label="Responsable" value={s.responsible} onChange={(e) => patch(s.id, { responsible: e.target.value })}><option value="">Aucun</option>{(org.data?.collaborators || []).map((p) => <option key={p.id} value={p.id}>{p.name} — {p.role}</option>)}</SelectField>
              <TextField label="À faire seulement si…" value={s.condition} onChange={(e) => patch(s.id, { condition: e.target.value })} />
              <TextField label="Résultat attendu" value={s.outputs} onChange={(e) => patch(s.id, { outputs: e.target.value })} />
              {!isRead && <TextField label="Informations données à l’étape" value={s.inputs} onChange={(e) => patch(s.id, { inputs: e.target.value })} />}
            </div>
            {s.capability_id.startsWith("GITHUB:") && <GithubStepTest capabilityId={s.capability_id} environment={environment} />}
          </details>
        </li>;
      })}</ol>
    </Panel>

    <WorkflowRunPanel workflowId={current?.id} environment={environment} hasSteps={steps.length > 0} beforeRun={() => save(true)} afterRun={() => org.refresh()} />

    <WorkflowAnalysisPanel workflowId={current?.id} environment={environment} hasSteps={steps.length > 0} beforeAnalyze={() => save()} />

    <details className="advanced-block"><summary>Options avancées : schéma et relations</summary>
      <p className="muted small">Réservé aux utilisateurs avancés. Le schéma est généré à partir de l’ordre des étapes.</p>
      <CompositionPanel key={current?.id ?? "none"} title="Relations de ce processus" focusId={current?.id} />
      <div className="flow-preview"><ReactFlow nodes={rfNodes} edges={rfEdges} fitView nodesDraggable={false} nodesConnectable={false} elementsSelectable={false} proOptions={{ hideAttribution: true }}><Background /></ReactFlow></div>
    </details>
  </>;
}
