import { useEffect, useState } from "react";
import { ArrowRight, CircleCheck, Circle, ShieldCheck } from "lucide-react";
import { Link } from "react-router-dom";
import { useLoad } from "../lib/useLoad";
import { get } from "../lib/api";
import type { NovaOrganization } from "../lib/api";
import { Loading, PageHeader, Panel } from "../components/ui";
import { useEnvironment } from "../App";

type Task = { to: string; title: string; text: string; done: boolean; optional?: boolean };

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
