import { useEffect, useState } from "react";
import { ExternalLink, Mail, RefreshCw, ShieldCheck, Unplug } from "lucide-react";
import { Badge, Button, FormError, InlineNotice, Loading, Panel, TextField } from "../components/ui";
import { get, post, remove } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import type { Environment } from "../lib/api";

type GmailConnection = {
  environment: Environment; configured: boolean; client_id: string; client_secret_configured: boolean;
  redirect_uri: string; connected: boolean; requested_scopes: string[];
  connection: { status?: string; email_address?: string; messages_total?: number; threads_total?: number; connected_at?: string; last_verified_at?: string; scopes?: string[] };
};
type GmailMessage = { id: string; from: string; subject: string; date: string; snippet: string };
type GmailMessages = { messages: GmailMessage[]; next_page_token?: string; result_size_estimate: number; read_only: boolean; real_gmail_api: boolean };

const oauthResultText: Record<string, string> = {
  connected: "Google a autorisé l'accès. Le profil Gmail a été lu depuis l'API et le jeton est conservé dans le coffre Windows.",
  denied: "Le consentement Google a été refusé. Aucun compte Gmail n'est connecté.",
  failed: "Google n'a pas terminé l'authentification. Vérifiez le client OAuth, le callback et l'écran de consentement, puis réessayez.",
  storage_failed: "Google a répondu, mais le jeton n'a pas pu être conservé dans le coffre Windows. Rien n'est déclaré connecté.",
};

export function GmailConnectorPanel({ environment }: { environment: Environment }) {
  const query = useLoad<GmailConnection>(`/api/v16/gmail/connection?environment=${environment}`);
  const [clientId, setClientId] = useState("");
  const [clientSecret, setClientSecret] = useState("");
  const [search, setSearch] = useState("");
  const [messages, setMessages] = useState<GmailMessages | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [oauthNotice, setOauthNotice] = useState("");
  const [savedConfig, setSavedConfig] = useState<GmailConnection | null>(null);

  useEffect(() => {
    if (!clientId && query.data?.client_id) setClientId(query.data.client_id);
  }, [clientId, query.data?.client_id]);
  useEffect(() => {
    const result = new URLSearchParams(window.location.search).get("gmail_oauth");
    if (result && oauthResultText[result]) setOauthNotice(oauthResultText[result]);
  }, []);

  async function saveConfiguration() {
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await post<GmailConnection & { ok: boolean }>("/api/v16/gmail/config", { environment, client_id: clientId.trim(), client_secret: clientSecret });
      setClientSecret(""); setSavedConfig(saved); await query.refresh();
      setNotice(saved.client_secret_configured ? "Client OAuth enregistré; le secret reste chiffré dans le coffre Windows." : "Configuration enregistrée.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Configuration OAuth impossible"); }
    finally { setBusy(false); }
  }

  async function importOAuthJson(file?: File) {
    if (!file) return;
    setError(""); setNotice(""); setSavedConfig(null);
    try {
      if (file.size > 256 * 1024) throw new Error("Le fichier OAuth dépasse la taille maximale de 256 Ko.");
      const parsed: unknown = JSON.parse(await file.text());
      const web = parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>).web : undefined;
      if (!web || typeof web !== "object") throw new Error("Choisissez le JSON d’un client OAuth Google de type Application Web (objet web). Les clients Desktop ne conviennent pas à ce callback serveur.");
      const client = web as Record<string, unknown>;
      const importedId = typeof client.client_id === "string" ? client.client_id.trim() : "";
      const importedSecret = typeof client.client_secret === "string" ? client.client_secret : "";
      if (!importedId.endsWith(".apps.googleusercontent.com") || !importedSecret) throw new Error("Le fichier Web doit contenir client_id et client_secret Google valides.");
      setClientId(importedId); setClientSecret(importedSecret);
      setNotice("Fichier lu localement et champs remplis. Il n’a pas été téléversé. Vérifiez que l’URI affichée ci-dessous est autorisée dans Google Cloud, puis enregistrez.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Fichier OAuth invalide"); }
  }

  async function beginAuthorization() {
    setBusy(true); setError("");
    try {
      const result = await post<{ authorization_url: string }>("/api/v16/gmail/authorize", { environment });
      window.location.assign(result.authorization_url);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Démarrage OAuth impossible"); setBusy(false); }
  }

  async function verify() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ connection: GmailConnection["connection"]; observed_from_google: boolean }>("/api/v16/gmail/verify", { environment });
      await query.refresh(); setNotice(result.observed_from_google ? `Connexion vérifiée auprès de Gmail pour ${result.connection.email_address}.` : "Vérification indisponible.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Vérification Gmail impossible"); }
    finally { setBusy(false); }
  }

  async function readMessages() {
    setBusy(true); setError(""); setNotice("");
    try {
      const params = new URLSearchParams({ environment, max_results: "10" });
      if (search.trim()) params.set("q", search.trim());
      const result = await get<GmailMessages>(`/api/v16/gmail/messages?${params}`);
      if (!result.real_gmail_api || !result.read_only) throw new Error("Résultat Gmail non qualifié");
      setMessages(result); setNotice(`${result.messages.length} message(s) réellement reçus de Gmail, en lecture seule.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Lecture Gmail impossible"); }
    finally { setBusy(false); }
  }

  async function disconnect() {
    if (!window.confirm("Révoquer l'accès Gmail de cette configuration et supprimer ses jetons du coffre ?")) return;
    setBusy(true); setError("");
    try { await remove(`/api/v16/gmail/connection?environment=${environment}`); setMessages(null); await query.refresh(); setNotice("Jetons Google révoqués et supprimés du coffre local."); }
    catch (reason) { setError(reason instanceof Error ? reason.message : "Révocation non confirmée"); }
    finally { setBusy(false); }
  }

  if (query.loading) return <Loading label="Chargement de la connexion Gmail…" />;
  const state = query.data?.connection?.status || "NOT_CONNECTED";
  const redirectUri = query.data?.redirect_uri || "http://localhost:8413/api/v16/gmail/oauth/callback";
  const configuredId = savedConfig?.client_id || query.data?.client_id || "";
  const hasSavedSecret = savedConfig?.client_secret_configured ?? query.data?.client_secret_configured ?? false;
  const canRetainSecret = hasSavedSecret && clientId.trim() === configuredId;
  const canContinue = Boolean((savedConfig?.configured || query.data?.configured) && hasSavedSecret && clientId.trim() === configuredId);

  return <div className="stack">
    <Panel title="Connecter Gmail" description="Accordez une autorisation Google explicite; Obsidia demande uniquement la lecture Gmail et ne peut ni envoyer ni classer des messages avec cette connexion.">
      {oauthNotice && <InlineNotice tone={oauthNotice.includes("autorisé") ? "success" : "warning"}>{oauthNotice}</InlineNotice>}
      {notice && <InlineNotice tone="success">{notice}</InlineNotice>}{error && <FormError>{error}</FormError>}{query.error && <FormError>{query.error}</FormError>}
      {query.data?.connected ? <div className="stack">
        <div className="connection-row"><div className="connection-primary"><strong>{query.data.connection.email_address}</strong><small>Compte authentifié · Gmail en lecture seule · {query.data.connection.messages_total ?? 0} messages dans le profil</small></div><Badge tone="green">AUTHENTIFIÉ</Badge></div>
        <div className="form-actions"><Button variant="secondary" busy={busy} onClick={() => void verify()}><RefreshCw size={14} />Vérifier la connexion</Button><Button variant="danger" busy={busy} onClick={() => void disconnect()}><Unplug size={14} />Révoquer Gmail</Button></div>
        <Panel title="Consulter Gmail" description="Cette action lit les 10 messages les plus récents ou les résultats de la recherche. Aucun message n'est modifié.">
          <div className="form-grid"><TextField label="Recherche Gmail facultative" value={search} onChange={(event) => setSearch(event.target.value)} placeholder="Ex. from:contact@example.com is:unread" /><div className="form-actions"><Button busy={busy} onClick={() => void readMessages()}><Mail size={14} />Lire les messages</Button></div></div>
          {messages && <div className="stack" style={{ marginTop: 16 }}>{messages.messages.map((message) => <article className="connection-row" key={message.id}><div className="connection-primary"><strong>{message.subject}</strong><small>{message.from} · {message.date}</small><span>{message.snippet}</span></div></article>)}{messages.messages.length === 0 && <p className="muted">Aucun résultat pour cette recherche Gmail.</p>}</div>}
        </Panel>
      </div> : <div className="stack">
        <ol className="gmail-setup-steps">
          <li>Dans Google Cloud, créez un projet ou choisissez celui qui appartient à votre organisation, puis activez <strong>Gmail API</strong>.</li>
          <li>Dans Google Auth Platform, configurez l'écran de consentement. En mode test, ajoutez votre compte comme utilisateur test.</li>
          <li>Créez un client OAuth de type <strong>Application Web</strong> et enregistrez exactement l'URI de redirection ci-dessous.</li>
        </ol>
        <div className="notice notice-info"><span>Callback à autoriser dans Google Cloud</span><code>{redirectUri}</code><Button variant="ghost" onClick={() => void navigator.clipboard.writeText(redirectUri)}>Copier</Button></div>
        <div className="notice notice-warning"><span>Google classe Gmail readonly parmi ses scopes restreints. Un compte test peut être limité par le mode de publication; la mise en production peut nécessiter la vérification Google et les contrôles exigés par leurs règles.</span></div>
        <a className="external-doc-link" href="https://console.cloud.google.com/apis/library/gmail.googleapis.com" target="_blank" rel="noreferrer"><ExternalLink size={14} />Activer Gmail API dans Google Cloud</a>
        <a className="external-doc-link" href="https://console.cloud.google.com/auth/clients" target="_blank" rel="noreferrer"><ExternalLink size={14} />Créer le client OAuth Google</a>
        <label className="field"><span className="field-label">Importer le fichier OAuth Google (.json)</span><input type="file" accept=".json,application/json" aria-label="Importer le fichier OAuth Google JSON" onChange={(event) => { void importOAuthJson(event.currentTarget.files?.[0]); event.currentTarget.value = ""; }} /><small>Le fichier reste dans le navigateur : seuls l’ID client et le secret sont repris dans les champs ci-dessous.</small></label>
        <div className="form-grid">
          <TextField label="ID client OAuth Google" value={clientId} onChange={(event) => { setClientId(event.target.value); setSavedConfig(null); }} placeholder="…apps.googleusercontent.com" autoComplete="off" />
          <TextField label={canRetainSecret ? "Secret client OAuth (laisser vide pour conserver)" : "Secret client OAuth"} type="password" value={clientSecret} onChange={(event) => { setClientSecret(event.target.value); setSavedConfig(null); }} autoComplete="new-password" help="Chiffré avec DPAPI dans le coffre local. Jamais retourné par l'API." />
        </div>
        <InlineNotice tone="info">La saisie reste dans ce formulaire. Choisissez Enregistrer pour la conserver dans l’environnement {environment === "CLIENT" ? "Client" : "Fondateur"}; le bouton de reprise Google apparaîtra après confirmation du coffre.</InlineNotice>
        <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!clientId.trim() || (!clientSecret && !canRetainSecret)} onClick={() => void saveConfiguration()}><ShieldCheck size={14} />Enregistrer la configuration sécurisée</Button>{canContinue && <Button busy={busy} onClick={() => void beginAuthorization()}>Continuer vers Google et consentir</Button>}</div>
        {state === "REAUTHORIZATION_REQUIRED" && <InlineNotice tone="warning">Google a refusé le renouvellement. Recommencez le consentement pour restaurer la connexion.</InlineNotice>}
      </div>}
    </Panel>
  </div>;
}
