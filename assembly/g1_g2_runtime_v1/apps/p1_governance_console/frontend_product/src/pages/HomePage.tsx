import { ArrowRight, Boxes, Link2, ShieldCheck, Workflow } from "lucide-react";
import { Link } from "react-router-dom";
import { useLoad } from "../lib/useLoad";
import type { NovaOrganization } from "../lib/api";
import { Loading, PageHeader, Panel } from "../components/ui";

type NovaResponse = NovaOrganization;

export function HomePage() {
  const organization = useLoad<NovaResponse>("/api/v13/nova");
  if (organization.loading) return <Loading label="Préparation de votre espace…" />;
  const org = organization.data;
  const cards = [
    { to: "/connections", title: "Connecter une application", text: "GitHub, Gmail, Ollama… en quelques clics.", icon: Link2 },
    { to: "/workflows", title: "Créer un processus", text: "Enchaînez des étapes de travail avec vos applications.", icon: Workflow },
    { to: "/organization", title: "Décrire mon équipe", text: "Ajoutez vos collaborateurs et leurs responsabilités.", icon: Boxes },
  ];
  return <>
    <PageHeader eyebrow="ACCUEIL" title={`Bonjour${org?.company?.name ? ` · ${org.company.name}` : ""}`} description="Que voulez-vous faire ?" />
    <Panel>
      <div className="grid grid-3">{cards.map(({ to, title, text, icon: Icon }) => <Link className="action-card" to={to} key={to}><div className="action-icon"><Icon size={18} /></div><div className="action-copy"><strong>{title}</strong><span>{text}</span></div><ArrowRight size={16} className="action-arrow" /></Link>)}</div>
    </Panel>
    <div className="home-security"><ShieldCheck size={15} />Vos données restent sur votre ordinateur. Aucune action réelle n’est faite sans votre validation.</div>
  </>;
}
