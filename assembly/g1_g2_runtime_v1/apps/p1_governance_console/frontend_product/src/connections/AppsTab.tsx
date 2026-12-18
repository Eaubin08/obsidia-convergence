import { useEffect, useMemo, useState } from "react";
import { useLocation } from "react-router-dom";
import { ChevronRight, Clock, Search } from "lucide-react";
import { useEnvironment } from "../App";
import { BrandLogo } from "../components/BrandLogo";
import { Badge, Button, Dialog, FormError, InlineNotice, Loading } from "../components/ui";
import { post } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { GmailConnectorPanel } from "./GmailConnectorPanel";
import { GitHubConnectorPanel } from "./GitHubConnectorPanel";

type Provider = {
  app_id: string; name: string; family: string; logo?: string; stage?: string; readiness_state?: string;
  observed_models_count?: number;
};
type Catalog = { apps: Provider[]; total_catalog_apps: number; families: string[] };

// Seules applications dont le parcours de connexion fonctionne réellement aujourd'hui.
const READY_APPS = ["APP-GITHUB", "APP-GMAIL", "APP-OLLAMA"];

const DESCRIPTIONS: Record<string, string> = {
  "APP-GITHUB": "Lire vos dépôts de code",
  "APP-GMAIL": "Consulter vos e-mails (lecture seule)",
  "APP-OLLAMA": "Utiliser une IA qui tourne sur votre ordinateur",
};

function statusOf(app: Provider): { label: string; tone: "green" | "amber" | "neutral"; connected: boolean } {
  const state = app.readiness_state || app.stage || "";
  if (state === "AUTHENTICATED_READ_ONLY") return { label: "Connecté", tone: "green", connected: true };
  if (state === "LOCAL_SERVICE_REACHABLE_READ_ONLY") return { label: `Détecté · ${app.observed_models_count ?? 0} modèle(s)`, tone: "green", connected: true };
  if (state === "LOCAL_SERVICE_NOT_REACHABLE") return { label: "Ollama n’est pas lancé", tone: "amber", connected: false };
  if (state === "USER_CONSENT_REQUIRED") return { label: "Il reste à autoriser Google", tone: "amber", connected: false };
  if (state === "REAUTHORIZATION_REQUIRED") return { label: "Reconnexion nécessaire", tone: "amber", connected: false };
  return { label: "Pas encore connecté", tone: "neutral", connected: false };
}

function OllamaPanel({ environment }: { environment: string }) {
  const [busy, setBusy] = useState(false);
  const [ok, setOk] = useState("");
  const [err, setErr] = useState("");
  const failure = "Ollama ne répond pas. Lancez l’application Ollama sur votre ordinateur, puis réessayez.";
  async function check() {
    setBusy(true); setOk(""); setErr("");
    try {
      const result = await post<Record<string, unknown>>("/api/v13/connectors/test-lab", { app_id: "APP-OLLAMA", environment });
      if (result.ok) setOk("Ollama répond sur votre ordinateur. Il est prêt à être utilisé.");
      else setErr(failure);
    } catch { setErr(failure); }
    finally { setBusy(false); }
  }
  return <div className="stack">
    <p className="muted">Ollama fait tourner des modèles d’IA directement sur votre ordinateur. Aucun compte et aucune clé ne sont nécessaires : il suffit qu’Ollama soit lancé.</p>
    <FormError>{err}</FormError>
    {ok && <InlineNotice tone="success">{ok}</InlineNotice>}
    <div className="form-actions"><Button busy={busy} onClick={() => void check()}>Vérifier qu’Ollama est lancé</Button></div>
  </div>;
}

export function AppsTab() {
  const { environment } = useEnvironment();
  const location = useLocation();
  const { data, loading, error, refresh } = useLoad<Catalog>(`/api/v13/connectors/catalog?environment=${environment}`);
  const [query, setQuery] = useState("");
  const [selectedId, setSelectedId] = useState<string | null>(null);

  const { connected, toConnect, soon } = useMemo(() => {
    const q = query.trim().toLowerCase();
    const all = (data?.apps || []).filter((app) => !q || `${app.name} ${app.family}`.toLowerCase().includes(q));
    const ready = READY_APPS.map((id) => all.find((app) => app.app_id === id)).filter((app): app is Provider => Boolean(app));
    return {
      connected: ready.filter((app) => statusOf(app).connected),
      toConnect: ready.filter((app) => !statusOf(app).connected),
      soon: all.filter((app) => !READY_APPS.includes(app.app_id)).sort((a, b) => a.name.localeCompare(b.name, "fr")),
    };
  }, [data?.apps, query]);

  const selected = (data?.apps || []).find((app) => app.app_id === selectedId) || null;

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (params.get("provider") === "APP-GMAIL") setSelectedId("APP-GMAIL");
  }, [location.search]);

  if (loading) return <Loading label="Chargement de vos applications…" />;
  if (error) return <InlineNotice tone="error">{error}</InlineNotice>;

  const card = (app: Provider) => {
    const status = statusOf(app);
    return <article className="app-card" key={app.app_id}>
      <div className="app-brand"><BrandLogo src={app.logo} name={app.name} /><div><div className="app-name">{app.name}</div><div className="app-family">{DESCRIPTIONS[app.app_id] || app.family}</div></div></div>
      <div className="app-state"><Badge tone={status.tone}>{status.label}</Badge><Button variant={status.connected ? "secondary" : "primary"} onClick={() => setSelectedId(app.app_id)}>{status.connected ? "Gérer" : "Connecter"}<ChevronRight size={14} /></Button></div>
    </article>;
  };

  const dialogText = selected && statusOf(selected).connected ? "Votre compte est connecté. Choisissez ce que vous voulez en faire."
    : selected?.app_id === "APP-GMAIL" ? "Connectez votre compte Google pour que vos assistants puissent lire vos e-mails. Rien n’est envoyé ni modifié."
    : selected?.app_id === "APP-GITHUB" ? "Connectez votre compte GitHub en 3 étapes pour que vos assistants puissent lire vos dépôts. Rien n’est modifié."
    : "Vérifiez que l’application est disponible sur votre ordinateur.";

  return <div className="stack">
    <div className="connection-toolbar"><label className="search-box"><Search size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Rechercher une application…" aria-label="Rechercher une application" /></label></div>

    <section className="app-section"><h3 className="section-title">Connectées</h3>
      {connected.length ? <div className="grid grid-3 provider-grid">{connected.map(card)}</div> : <p className="muted small">Aucune application connectée pour l’instant.</p>}
    </section>

    <section className="app-section"><h3 className="section-title">Prêtes à connecter</h3>
      {toConnect.length ? <div className="grid grid-3 provider-grid">{toConnect.map(card)}</div> : <p className="muted small">Toutes les applications disponibles sont connectées.</p>}
    </section>

    <section className="app-section"><h3 className="section-title"><Clock size={14} /> Bientôt disponibles <span className="count-pill">{soon.length}</span></h3>
      <p className="muted small">Ces applications ne sont pas encore disponibles. Elles seront ajoutées au fur et à mesure.</p>
      <ul className="soon-list">{soon.map((app) => <li key={app.app_id} className="soon-item" title="Non disponible pour l’instant"><span className="soon-initial" aria-hidden="true">{app.name.slice(0, 1).toUpperCase()}</span><span className="soon-name">{app.name}</span><span className="soon-tag">Non disponible</span></li>)}</ul>
    </section>

    {selected && <Dialog open onClose={() => { setSelectedId(null); refresh(); }} title={selected.name} description={dialogText}>
      {selected.app_id === "APP-GMAIL" ? <GmailConnectorPanel environment={environment} />
        : selected.app_id === "APP-GITHUB" ? <GitHubConnectorPanel environment={environment} />
        : <OllamaPanel environment={environment} />}
    </Dialog>}
  </div>;
}
