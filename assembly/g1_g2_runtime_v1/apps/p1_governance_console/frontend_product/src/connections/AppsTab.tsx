import { useEffect, useMemo, useState } from "react";
import { useLocation } from "react-router-dom";
import { ArrowUpRight, ChevronRight, ExternalLink, Search } from "lucide-react";
import { useEnvironment } from "../App";
import { BrandLogo } from "../components/BrandLogo";
import { Badge, Button, Dialog, EmptyState, FormError, InlineNotice, Loading, Panel, TextField, TextAreaField } from "../components/ui";
import { get, post } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { GmailConnectorPanel } from "./GmailConnectorPanel";
import { GitHubConnectorPanel } from "./GitHubConnectorPanel";

type Provider = {
  app_id: string; name: string; family: string; logo?: string; stage?: string; readiness_state?: string;
  auth_mode?: string; scope_status?: string; permissions_required?: string[]; external_prerequisites?: string[];
  official_docs_url?: string; generic_http_client_available?: boolean; real_connection_observed?: boolean; observed_models_count?: number; operations?: Array<{ op: string; tier: string }>;
};
type Catalog = { apps: Provider[]; total_catalog_apps: number; families: string[] };
type GovernanceConfig = { config?: Record<string, unknown> };

const priorityOrder = ["APP-GMAIL", "APP-GDRIVE", "APP-GCALENDAR", "APP-GITHUB", "APP-SHOPIFY", "APP-HUBSPOT", "APP-NOTION", "APP-INSTAGRAM", "APP-FACEBOOK", "APP-TIKTOK", "APP-ODOO", "APP-N8N", "APP-OLLAMA"];

function ProviderReadiness({ app }: { app: Provider }) {
  const state = app.readiness_state || app.stage || "SOURCE_DETECTED";
  const tone = state === "REAL_LOCAL_READ_ONLY_PROBE_AVAILABLE" || state === "LOCAL_SERVICE_REACHABLE_READ_ONLY" || state === "AUTHENTICATED_READ_ONLY" ? "green" : state === "GENERIC_HTTP_CLIENT_ONLY" ? "blue" : "amber";
  const text = state === "AUTHENTICATED_READ_ONLY" ? "Authentifié - lecture seule" : state === "OAUTH_CONFIGURATION_REQUIRED" ? "Configuration OAuth requise" : state === "TOKEN_CONFIGURATION_REQUIRED" ? "Jeton limité à configurer" : state === "USER_CONSENT_REQUIRED" ? "Consentement Google requis" : state === "REAUTHORIZATION_REQUIRED" ? "Réauthentification requise" : state === "REAL_LOCAL_READ_ONLY_PROBE_AVAILABLE" ? "Sonde réelle disponible" : state === "LOCAL_SERVICE_REACHABLE_READ_ONLY" ? `Ollama joignable · ${app.observed_models_count ?? 0} modèle(s)` : state === "LOCAL_SERVICE_NOT_REACHABLE" ? "Ollama non joignable" : state === "GENERIC_HTTP_CLIENT_ONLY" ? (app.app_id === "APP-GITHUB" ? "Connecteur GitHub · jeton à configurer" : "Client HTTP générique") : state === "OAUTH_FLOW_NOT_IMPLEMENTED" ? "OAuth non configuré" : "Configuration candidate";
  return <Badge tone={tone}>{text}</Badge>;
}

export function AppsTab() {
  const { environment } = useEnvironment();
  const location = useLocation();
  const { data, loading, error, refresh } = useLoad<Catalog>(`/api/v13/connectors/catalog?environment=${environment}`);
  const [query, setQuery] = useState("");
  const [selected, setSelected] = useState<Provider | null>(null);
  const [config, setConfig] = useState<Record<string, unknown>>({});
  const [notice, setNotice] = useState("");
  const [errorText, setErrorText] = useState("");
  const [busy, setBusy] = useState(false);
  const [savedConfig, setSavedConfig] = useState<Record<string, unknown> | null>(null);
  const providers = useMemo(() => {
    const all = data?.apps || [];
    const rank = new Map(priorityOrder.map((id, i) => [id, i]));
    return all.filter((app) => !query || `${app.name} ${app.family}`.toLowerCase().includes(query.toLowerCase()))
      .sort((a, b) => (rank.get(a.app_id) ?? 100) - (rank.get(b.app_id) ?? 100));
  }, [data?.apps, query]);

  useEffect(() => {
    const params = new URLSearchParams(location.search);
    if (params.get("provider") !== "APP-GMAIL" || !data?.apps) return;
    const gmail = data.apps.find((item) => item.app_id === "APP-GMAIL");
    if (gmail) setSelected(gmail);
  }, [location.search, data?.apps]);

  async function openProvider(app: Provider) {
    setSelected(app); setNotice(""); setErrorText(""); setSavedConfig(null);
    try {
      const saved = await get<GovernanceConfig>(`/api/v14/apps/${encodeURIComponent(app.app_id)}/governance?environment=${environment}`);
      const value = saved.config || {};
      setConfig(value);
      setSavedConfig(Object.keys(value).length ? value : null);
    } catch (reason) { setConfig({}); setErrorText(reason instanceof Error ? reason.message : "Configuration indisponible"); }
  }

  async function saveProvider(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); if (!selected) return;
    const form = new FormData(event.currentTarget);
    setBusy(true); setNotice(""); setErrorText("");
    try {
      const selectedCapabilities = Array.from(event.currentTarget.querySelectorAll<HTMLInputElement>("input[name='capability']:checked"), (input) => input.value);
      const result = await post<{ config: Record<string, unknown> }>(`/api/v14/apps/${encodeURIComponent(selected.app_id)}/governance`, {
        environment,
        app_name: selected.name,
        account_instance: String(form.get("account") || "").trim(),
        selected_capabilities: selectedCapabilities,
        allowed_users: String(form.get("users") || "").trim(),
        service: String(form.get("service") || "").trim(),
        mission_scope: String(form.get("mission") || "").trim(),
        restrictions: String(form.get("restrictions") || "").trim(),
        auth_mechanism: selected.auth_mode || "",
      });
      setSavedConfig(result.config);
      setNotice("Configuration candidate enregistrée dans le registre de cet environnement. Aucun compte externe n’a été connecté.");
      refresh();
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Enregistrement impossible"); }
    finally { setBusy(false); }
  }

  async function checkProvider() {
    if (!selected) return;
    setBusy(true); setNotice(""); setErrorText("");
    try {
      const result = await post<Record<string, unknown>>("/api/v13/connectors/test-lab", { app_id: selected.app_id, environment });
      if (result.ok) setNotice(`Sonde réelle réussie : ${selected.name}. Résultat observé dans le laboratoire.`);
      else setErrorText(String(result.error || result.readiness_state || "Aucune connexion fournisseur établie."));
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Diagnostic impossible"); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading label="Chargement du catalogue d’applications…" />;
  if (error) return <InlineNotice tone="error">{error}</InlineNotice>;

  return <div className="stack">
    <div className="connection-toolbar"><label className="search-box"><Search size={16} /><input value={query} onChange={(e) => setQuery(e.target.value)} placeholder="Rechercher Gmail, GitHub, Shopify…" aria-label="Rechercher une application" /></label><span className="small muted">{providers.length} applications · {environment === "CLIENT" ? "périmètre Client" : "périmètre Fondateur"}</span></div>
    <div className="notice notice-info"><span>Les logos identifient les fournisseurs. Leur présence au catalogue ne signifie pas que le compte est raccordé : le panneau indique les prérequis réels et l’état supporté.</span></div>
    <div className="grid grid-3 provider-grid">{providers.map((app) => <article className="app-card" key={app.app_id}>
      <div className="app-brand"><BrandLogo src={app.logo} name={app.name} /><div><div className="app-name">{app.name}</div><div className="app-family">{app.family}</div></div></div>
      <div className="app-state"><ProviderReadiness app={app} /><Button variant="secondary" onClick={() => void openProvider(app)}>Configurer<ChevronRight size={14} /></Button></div>
    </article>)}</div>
    {providers.length === 0 && <EmptyState title="Aucune application trouvée" description="Essayez un autre nom ou une autre famille." />}

    {selected && <Dialog open={Boolean(selected)} onClose={() => setSelected(null)} title={`Configuration - ${selected.name}`} description={selected.app_id === "APP-GMAIL" ? "Configurez votre client OAuth Google, donnez votre consentement et consultez Gmail en lecture seule." : selected.app_id === "APP-GITHUB" ? "Vérifiez votre compte avec un jeton limité, puis consultez et reliez les dépôts autorisés." : "Vérifiez les prérequis officiels et définissez un périmètre candidat. Les parcours externes non pris en charge restent explicitement bloqués."}>{selected.app_id === "APP-GMAIL" ? <GmailConnectorPanel environment={environment} /> : selected.app_id === "APP-GITHUB" ? <GitHubConnectorPanel environment={environment} /> : <Panel title={`${selected.name} · Configuration`} description="Enregistrez un périmètre d’usage candidat. La connexion fournisseur et ses permissions restent à établir séparément.">
      <form className="stack" onSubmit={(event) => void saveProvider(event)}>
        <div className="provider-detail-heading"><BrandLogo src={selected.logo} name={selected.name} size={44} /><div><strong>{selected.name}</strong><small>{selected.auth_mode || "Authentification à qualifier"}</small></div><ProviderReadiness app={selected} /></div>
        {selected.readiness_state === "OAUTH_FLOW_NOT_IMPLEMENTED" && <InlineNotice tone="warning">Le parcours OAuth officiel n’est pas construit. Cette configuration peut être conservée comme candidate ; aucun bouton ne simulera une connexion.</InlineNotice>}
        {selected.generic_http_client_available && <InlineNotice tone="info">Le client HTTP générique est disponible dans l’onglet API. Ce service n’est pas un connecteur fournisseur qualifié.</InlineNotice>}
        {selected.official_docs_url && <a className="external-doc-link" href={selected.official_docs_url} target="_blank" rel="noreferrer"><ExternalLink size={14} />Documentation officielle<ArrowUpRight size={13} /></a>}
        <div className="grid grid-2">
          <TextField name="account" label="Compte, instance ou espace" defaultValue={String(config.account_instance || "")} placeholder="Ex. boutique.nova-commerce.fr" />
          <TextField name="users" label="Équipe autorisée à préparer des demandes" defaultValue={String(config.allowed_users || "")} placeholder="Ex. Équipe support" />
          <TextField name="service" label="Service de l’organisation" defaultValue={String(config.service || "")} placeholder="Ex. Support client" />
          <TextField name="mission" label="Périmètre de mission candidat" defaultValue={String(config.mission_scope || "")} placeholder="Ex. Lecture des commandes" />
          <TextAreaField className="span-2" name="restrictions" label="Restrictions et contrôles humains" defaultValue={String(config.restrictions || "Validation KX108 requise avant tout effet réel")}/>
        </div>
        <div><div className="field-label" style={{ marginBottom: 8 }}>Opérations visées · sélection candidate</div><div className="selection-list">{(selected.operations || []).map((operation) => <label className="selection-item" key={operation.op}><input type="checkbox" name="capability" value={operation.op} defaultChecked={(config.selected_capabilities as string[] | undefined)?.includes(operation.op) ?? operation.tier === "LECTURE"} /><span><strong>{operation.op}</strong><small>{operation.tier}</small></span></label>)}</div></div>
        <div className="notice notice-warning"><span>Ne collez pas de secret dans les notes ou ces champs. Les secrets API doivent être configurés dans l’onglet API, où ils sont liés à une destination et stockés dans le coffre du système.</span></div>
        {savedConfig && <Badge tone="blue">Configuration candidate enregistrée</Badge>}
        <FormError>{errorText}</FormError>
        {notice && <InlineNotice tone="success">{notice}</InlineNotice>}
        <div className="form-actions"><Button type="button" variant="ghost" onClick={() => setSelected(null)}>Fermer</Button>{selected.app_id === "APP-OLLAMA" && <Button type="button" variant="secondary" busy={busy} onClick={() => void checkProvider()}>Tester la sonde locale</Button>}<Button type="submit" busy={busy}>Enregistrer la configuration</Button></div>
      </form>
    </Panel>}</Dialog>}
  </div>;
}
