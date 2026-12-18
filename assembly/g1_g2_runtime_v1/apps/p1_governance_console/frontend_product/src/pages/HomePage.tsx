import { useEffect, useState } from "react";
import { ArrowRight, CircleCheck, Circle, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { useLoad } from "../lib/useLoad";
import { get } from "../lib/api";
import type { NovaOrganization } from "../lib/api";
import { Badge, Loading, PageHeader, Panel } from "../components/ui";
import { missionGroup } from "../lib/missions";
import { useEnvironment } from "../App";

type Task = { to: string; title: string; text: string; done: boolean; optional?: boolean };

type HMission = { id: string; title: string; owner: string; status: string; handoff_id: string };
type HHandoff = { handoff_id: string; mission_id: string; tracking_state: string; instruction_json?: { objective?: string } };
const COLS: Array<{ id: string; label: string }> = [{ id: "TODO", label: "À faire" }, { id: "DOING", label: "En cours" }, { id: "REVIEW", label: "À contrôler" }];
const DERIVED: Record<string, string> = { todo: "TODO", ai: "DOING", check: "REVIEW", done: "DONE" };

function FounderOverview() {
  const missions = useLoad<{ missions: HMission[] }>("/api/v16/missions?environment=FOUNDER");
  const handoffs = useLoad<{ handoffs: HHandoff[] }>("/api/gateway/handoffs");
  const approvals = useLoad<{ approvals: Array<{ id: string; subject: string; status: string }> }>("/api/v16/approvals?environment=FOUNDER");
  if ((missions.loading && !missions.data) || (handoffs.loading && !handoffs.data)) return null;
  const mine = missions.data?.missions || [];
  const linked = new Set(mine.map((m) => m.handoff_id).filter(Boolean));
  const loose = (handoffs.data?.handoffs || []).filter((h) => !linked.has(h.handoff_id));
  const items = [
    ...mine.map((m) => ({ key: m.id, title: m.title, status: m.status, who: m.owner })),
    ...loose.map((h) => ({ key: h.handoff_id, title: h.instruction_json?.objective?.slice(0, 80) || h.mission_id, status: DERIVED[missionGroup(h.tracking_state)], who: "confiée à une IA" })),
  ];
  const pending = (approvals.data?.approvals || []).filter((a) => a.status === "PENDING");
  const open = items.filter((i) => i.status !== "DONE");
  return <Panel title="Où j’en suis" description="Ce qu’il y a à faire et ce qui est en cours.">
    <div className="overview-counts">{COLS.map((c) => <Link key={c.id} to="/projects" className="overview-count"><strong>{items.filter((i) => i.status === c.id).length}</strong><span>{c.label}</span></Link>)}
      <Link to="/approvals" className={`overview-count ${pending.length ? "attention" : ""}`}><strong>{pending.length}</strong><span>Approbation{pending.length > 1 ? "s" : ""} à confirmer</span></Link></div>
    {open.length === 0 && pending.length === 0 ? <p className="muted">Rien en attente. Ajoutez une mission dans « Travailler avec une IA » pour suivre ce qu’il y a à faire.</p>
      : <ul className="task-list">{pending.slice(0, 3).map((a) => <li key={a.id}><Link className="task-item next" to="/approvals"><Circle size={20} className="task-open" /><span className="task-copy"><strong>À approuver : {a.subject}</strong><small>Confirmez-la dans le terminal.</small></span><ArrowRight size={16} className="action-arrow" /></Link></li>)}
        {open.slice(0, 5).map((i) => <li key={i.key}><Link className="task-item" to="/projects"><Circle size={20} className="task-open" /><span className="task-copy"><strong>{i.title}</strong><small>{i.who || "Sans responsable"}</small></span><Badge tone={i.status === "DOING" ? "amber" : i.status === "REVIEW" ? "blue" : "neutral"}>{COLS.find((c) => c.id === i.status)?.label}</Badge></Link></li>)}</ul>}
  </Panel>;
}

export function HomePage() {
  const { environment } = useEnvironment();
  const organization = useLoad<NovaOrganization>("/api/v13/nova");
  const github = useLoad<{ connected: boolean }>(`/api/v16/github/connection?environment=${environment}`);
  const ollama = useLoad<{ apps: Array<{ app_id: string; readiness_state?: string }> }>(`/api/v13/connectors/catalog?environment=${environment}`);
  const [launched, setLaunched] = useState<boolean | null>(null);
  const workflows = organization.data?.workflows;

  useEffect(() => {
    if (!workflows) return;
    let active = true;
    Promise.all(workflows.map((w) => get<{ runs: unknown[] }>(`/api/v16/workflows/${encodeURIComponent(w.id)}/runs?environment=${environment}`).then((r) => r.runs.length).catch(() => 0)))
      .then((counts) => { if (active) setLaunched(counts.some((n) => n > 0)); });
    return () => { active = false; };
  }, [workflows]);

  if ((organization.loading && !organization.data) || (github.loading && !github.data)) return <Loading label="Préparation de votre espace…" />;
  const org = organization.data;
  const appConnected = github.data?.connected === true || (ollama.data?.apps || []).some((a) => a.readiness_state === "AUTHENTICATED_READ_ONLY");
  const hasWorkflow = (org?.workflows?.length ?? 0) > 0;
  const tasks: Task[] = [
    { to: "/connections", title: "Connecter une application", text: "GitHub, Gmail, Ollama… en quelques clics.", done: appConnected },
    { to: "/workflows", title: "Créer un processus", text: "Une suite d’étapes qui utilise vos applications.", done: hasWorkflow },
    { to: "/workflows", title: "Lancer votre processus", text: "Voir le résultat de chaque étape.", done: launched === true },
    { to: "/organization", title: environment === "FOUNDER" ? "Décrire l’organisation Obsidia" : "Décrire votre équipe", text: "Ajoutez vos services et vos collaborateurs.", done: (org?.company?.collaborators_count ?? 0) > 0 && !org?.is_synthetic_demo, optional: true },
  ];
  const required = tasks.filter((t) => !t.optional);
  const doneCount = required.filter((t) => t.done).length;
  const next = tasks.find((t) => !t.done);

  return <>
    <PageHeader eyebrow={environment === "FOUNDER" ? "ESPACE FONDATEUR" : "ACCUEIL"} title={`Bonjour${org?.company?.name ? ` · ${org.company.name}` : ""}`} description={doneCount === required.length ? "Tout est en place. Vous pouvez relancer vos processus ou en créer d’autres." : "Voici les premiers pas pour démarrer."} />
    {environment === "FOUNDER" && <FounderOverview />}
    <Panel title="Premiers pas" description={`${doneCount} sur ${required.length} étapes terminées`}>
      <div className="progress-bar" aria-hidden="true"><div className="progress-fill" style={{ width: `${(doneCount / required.length) * 100}%` }} /></div>
      <ul className="task-list">{tasks.map((t) => <li key={t.title}><Link className={`task-item ${t.done ? "done" : ""} ${next === t ? "next" : ""}`} to={t.to}>
        {t.done ? <CircleCheck size={20} className="task-check" /> : <Circle size={20} className="task-open" />}
        <span className="task-copy"><strong>{t.title}{t.optional ? " (facultatif)" : ""}</strong><small>{t.text}</small></span>
        {!t.done && <ArrowRight size={16} className="action-arrow" />}
      </Link></li>)}</ul>
    </Panel>
    <div className="home-security"><ShieldCheck size={15} />Vos données restent sur votre ordinateur. Aucune action réelle n’est faite sans votre validation.</div>
  </>;
}
