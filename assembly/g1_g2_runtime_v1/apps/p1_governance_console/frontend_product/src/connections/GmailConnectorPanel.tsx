import { useEffect, useState } from "react";
import { Copy, ExternalLink, FileUp, Mail, RefreshCw, Unplug } from "lucide-react";
import { Badge, Button, FormError, InlineNotice, Loading, Panel, TextField } from "../components/ui";
import { get, post, remove } from "../lib/api";
import { useLoad } from "../lib/useLoad";
import { friendlyError } from "../lib/friendlyErrors";
import type { Environment } from "../lib/api";

type GmailConnection = {
  environment: Environment; configured: boolean; client_id: string; client_secret_configured: boolean;
  redirect_uri: string; connected: boolean; requested_scopes: string[];
  connection: { status?: string; email_address?: string; messages_total?: number; connected_at?: string; last_verified_at?: string };
};
type GmailMessage = { id: string; from: string; subject: string; date: string; snippet: string };
type GmailMessages = { messages: GmailMessage[]; read_only: boolean; real_gmail_api: boolean };

const oauthResultText: Record<string, { tone: "success" | "warning"; text: string }> = {
  connected: { tone: "success", text: "Gmail est connecté. Vous pouvez maintenant lire vos derniers e-mails ci-dessous." },
  denied: { tone: "warning", text: "Vous avez refusé l’autorisation sur la page Google. Rien n’est connecté. Vous pouvez recommencer quand vous voulez." },
  failed: { tone: "warning", text: "Google n’a pas terminé la connexion. Vérifiez que l’adresse de retour est bien ajoutée dans Google Cloud (étape 1) et que votre adresse e-mail est dans les utilisateurs de test, puis réessayez." },
  storage_failed: { tone: "warning", text: "Google a répondu, mais l’accès n’a pas pu être gardé en sécurité sur cet ordinateur. Rien n’est connecté." },
};

const failureReasonText: Record<string, string> = {
  invalid_client: "Google a refusé l’identifiant ou le secret du client. Téléchargez à nouveau le fichier JSON depuis le bon projet Google Cloud, puis utilisez « Remplacer par un autre fichier » (étape 2).",
  GOOGLE_TOKEN_EXCHANGE_FAILED: "Google a refusé l’échange final. Le plus souvent le fichier JSON ne correspond pas au client utilisé : téléchargez-le à nouveau et remplacez-le (étape 2), puis recommencez l’étape 3.",
  invalid_grant: "Le code de Google a expiré ou a déjà servi. Recommencez simplement l’étape 3.",
  unauthorized_client: "Ce client Google n’est pas autorisé pour cette connexion. Vérifiez que c’est bien un client de type « Application Web ».",
  GMAIL_READONLY_SCOPE_NOT_GRANTED: "Sur la page Google, la case « Lire vos e-mails » n’était pas cochée. Recommencez et laissez-la cochée.",
  GMAIL_READ_FAILED: "Google vous a bien identifié, mais Gmail ne répond pas : l’API Gmail n’est sans doute pas activée dans ce projet. Faites le premier lien de l’étape 1 (« Activer l’API Gmail ») sur le bon projet, attendez une minute, puis recommencez l’étape 3.",
  GOOGLE_REFRESH_TOKEN_NOT_ISSUED_REAUTHORIZE_WITH_CONSENT: "Google n’a pas donné d’accès durable. Retirez Obsidia sur myaccount.google.com/permissions, puis recommencez l’étape 3.",
  unexpected: "Une erreur inattendue est survenue côté Obsidia. Réessayez ; si cela continue, dites-le moi.",
  unknown: "Google n’a pas terminé la connexion pour une raison non identifiée. Vérifiez l’adresse de retour et les utilisateurs test (étape 1), puis réessayez.",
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
  const [copied, setCopied] = useState(false);
  const [replacing, setReplacing] = useState(false);
  const urlParams = new URLSearchParams(window.location.search);
  const failureReason = urlParams.get("reason") || "";
  const oauthResult = oauthResultText[urlParams.get("gmail_oauth") || ""] && urlParams.get("gmail_oauth") === "failed" && failureReasonText[failureReason]
    ? { tone: "warning" as const, text: failureReasonText[failureReason] }
    : oauthResultText[urlParams.get("gmail_oauth") || ""];

  useEffect(() => { if (!clientId && query.data?.client_id) setClientId(query.data.client_id); }, [clientId, query.data?.client_id]);

  async function saveConfiguration(id = clientId.trim(), secret = clientSecret) {
    setBusy(true); setError(""); setNotice("");
    try {
      const saved = await post<GmailConnection>("/api/v16/gmail/config", { environment, client_id: id, client_secret: secret });
      setClientSecret(""); setReplacing(false); query.refresh();
      setNotice(saved.client_secret_configured ? "Fichier Google enregistré. Passez à l’étape 3." : "Configuration enregistrée.");
    } catch (reason) { setError(friendlyError(reason, "Enregistrement impossible.")); }
    finally { setBusy(false); }
  }

  async function importOAuthJson(file?: File) {
    if (!file) return;
    setError(""); setNotice("");
    try {
      if (file.size > 256 * 1024) throw new Error("Ce fichier est trop gros pour être un fichier Google.");
      const parsed: unknown = JSON.parse(await file.text());
      const web = parsed && typeof parsed === "object" ? (parsed as Record<string, unknown>).web : undefined;
      if (!web || typeof web !== "object") throw new Error("Ce fichier ne convient pas. Dans Google Cloud, créez un client de type « Application Web » (pas « Ordinateur »), puis téléchargez son fichier JSON.");
      const client = web as Record<string, unknown>;
      const id = typeof client.client_id === "string" ? client.client_id.trim() : "";
      const secret = typeof client.client_secret === "string" ? client.client_secret : "";
      if (!id.endsWith(".apps.googleusercontent.com") || !secret) throw new Error("Ce fichier ne contient pas d’identifiant Google valide. Téléchargez-le à nouveau depuis Google Cloud.");
      setClientId(id);
      await saveConfiguration(id, secret); // le fichier est lu sur votre ordinateur, il n’est pas envoyé ailleurs
    } catch (reason) { setError(friendlyError(reason, "Fichier invalide.")); }
  }

  async function beginAuthorization() {
    setBusy(true); setError("");
    try {
      const result = await post<{ authorization_url: string }>("/api/v16/gmail/authorize", { environment });
      window.location.assign(result.authorization_url);
    } catch (reason) { setError(friendlyError(reason, "Impossible de démarrer la connexion Google.")); setBusy(false); }
  }

  async function verify() {
    setBusy(true); setError(""); setNotice("");
    try {
      const result = await post<{ connection: GmailConnection["connection"]; observed_from_google: boolean }>("/api/v16/gmail/verify", { environment });
      query.refresh(); setNotice(result.observed_from_google ? `Connexion vérifiée : ${result.connection.email_address}.` : "Vérification indisponible.");
    } catch (reason) { setError(friendlyError(reason, "Vérification impossible.")); }
    finally { setBusy(false); }
  }

  async function readMessages() {
    setBusy(true); setError(""); setNotice("");
    try {
      const params = new URLSearchParams({ environment, max_results: "10" });
      if (search.trim()) params.set("q", search.trim());
      const result = await get<GmailMessages>(`/api/v16/gmail/messages?${params}`);
      if (!result.real_gmail_api || !result.read_only) throw new Error("Réponse Gmail non reconnue.");
      setMessages(result); setNotice(`${result.messages.length} message(s) lus sur Gmail (lecture seule).`);
    } catch (reason) { setError(friendlyError(reason, "Lecture de Gmail impossible.")); }
    finally { setBusy(false); }
  }

  async function disconnect() {
    if (!window.confirm("Déconnecter Gmail ? L’accès sera retiré chez Google et sur cet ordinateur.")) return;
    setBusy(true); setError("");
    try { await remove(`/api/v16/gmail/connection?environment=${environment}`); setMessages(null); query.refresh(); setNotice("Gmail est déconnecté."); }
    catch (reason) { setError(friendlyError(reason, "La déconnexion n’a pas pu être confirmée.")); }
    finally { setBusy(false); }
  }

  if (query.loading && !query.data) return <Loading label="Chargement de Gmail…" />;
  const data = query.data;
  const redirectUri = data?.redirect_uri || "http://localhost:8413/api/v16/gmail/oauth/callback";
  const fileSaved = Boolean(data?.configured && data?.client_secret_configured);
  const needsReauth = data?.connection?.status === "REAUTHORIZATION_REQUIRED";

  const banners = <>
    {oauthResult && <InlineNotice tone={oauthResult.tone}>{oauthResult.text}</InlineNotice>}
    {notice && <InlineNotice tone="success">{notice}</InlineNotice>}
    {error && <FormError>{error}</FormError>}
  </>;

  if (data?.connected) return <div className="stack">
    {banners}
    <Panel title="Gmail est connecté" description="Obsidia peut lire vos e-mails. Il ne peut rien envoyer, supprimer ni modifier.">
      <div className="connection-row"><div className="connection-primary"><strong><Mail size={15} /> {data.connection.email_address}</strong><small>lecture seule · {data.connection.messages_total ?? 0} messages dans la boîte</small></div><Badge tone="green">Connecté</Badge></div>
    </Panel>
    <Panel title="Lire mes derniers e-mails" description="Affiche les 10 derniers messages, ou ceux qui correspondent à votre recherche.">
      <div className="form-grid"><TextField label="Recherche (facultatif)" value={search} onChange={(e) => setSearch(e.target.value)} placeholder="Ex. is:unread ou from:alice@exemple.fr" /><div className="form-actions"><Button busy={busy} onClick={() => void readMessages()}>Lire mes e-mails</Button></div></div>
      {messages && <div className="stack">{messages.messages.length === 0 && <p className="muted small">Aucun message ne correspond.</p>}{messages.messages.map((m) => <article className="connection-row" key={m.id}><div className="connection-primary"><strong>{m.subject || "(sans objet)"}</strong><small>{m.from} · {m.date}</small><small>{m.snippet}</small></div></article>)}</div>}
    </Panel>
    <div className="disconnect-row">
      <button type="button" className="link-button" disabled={busy} onClick={() => void verify()}><RefreshCw size={13} /> Vérifier la connexion</button>
      <button type="button" className="link-button" disabled={busy} onClick={() => void disconnect()}><Unplug size={13} /> Déconnecter Gmail</button>
    </div>
  </div>;

  return <div className="stack wizard">
    {banners}
    {needsReauth && <InlineNotice tone="warning">Google demande de confirmer à nouveau votre accord. Faites simplement l’étape 3.</InlineNotice>}
    <ol className="wizard-steps">
      <li className={`wizard-step ${fileSaved ? "wizard-step-future" : ""}`}>
        <span className="wizard-num">1</span>
        <div className="wizard-body">
          <strong>Préparez Google (une seule fois, environ 5 minutes)</strong>
          <p>Gmail demande une autorisation que vous créez vous-même chez Google. Suivez ces 3 liens dans l’ordre :</p>
          <ol className="mini-steps">
            <li><a href="https://console.cloud.google.com/apis/library/gmail.googleapis.com" target="_blank" rel="noreferrer">Activer l’API Gmail <ExternalLink size={12} /></a> — choisissez ou créez un projet, puis cliquez sur « Activer ».</li>
            <li><a href="https://console.cloud.google.com/auth/overview" target="_blank" rel="noreferrer">Configurer l’écran de consentement <ExternalLink size={12} /></a> — type « Externe », et dans « Utilisateurs test » ajoutez votre adresse Gmail.</li>
            <li><a href="https://console.cloud.google.com/auth/clients" target="_blank" rel="noreferrer">Créer un client <ExternalLink size={12} /></a> — type « Application Web ». Dans « URI de redirection autorisés », collez l’adresse ci-dessous, puis téléchargez le fichier JSON.</li>
          </ol>
          <div className="copy-box"><code>{redirectUri}</code><Button variant="ghost" onClick={() => { void navigator.clipboard.writeText(redirectUri); setCopied(true); setTimeout(() => setCopied(false), 2000); }}><Copy size={13} />{copied ? "Copié" : "Copier"}</Button></div>
        </div>
      </li>
      <li className={`wizard-step ${fileSaved ? "wizard-step-future" : ""}`}>
        <span className="wizard-num">2</span>
        <div className="wizard-body">
          <strong>Donnez le fichier à Obsidia</strong>
          <p>Choisissez le fichier JSON téléchargé. Il est lu sur votre ordinateur, jamais envoyé ailleurs, et le secret est gardé chiffré.</p>
          {fileSaved && !replacing
            ? <div className="row"><Badge tone="green">Fichier Google enregistré</Badge><small className="muted">client {data?.client_id.slice(0, 14)}…</small><button type="button" className="link-button" onClick={() => setReplacing(true)}>Remplacer par un autre fichier</button></div>
            : <div className="row"><label className="button button-secondary wizard-link file-pick"><FileUp size={14} />{replacing ? "Choisir le nouveau fichier JSON" : "Choisir le fichier JSON"}<input type="file" accept=".json,application/json" aria-label="Importer le fichier OAuth Google JSON" hidden onChange={(e) => { void importOAuthJson(e.target.files?.[0]); e.target.value = ""; }} /></label>{replacing && <button type="button" className="link-button" onClick={() => setReplacing(false)}>Annuler</button>}</div>}
          <details className="step-options"><summary>Je préfère saisir les deux valeurs à la main</summary>
            <div className="form-grid">
              <TextField label="ID client" value={clientId} onChange={(e) => setClientId(e.target.value)} placeholder="…apps.googleusercontent.com" autoComplete="off" />
              <TextField label="Secret client" type="password" value={clientSecret} onChange={(e) => setClientSecret(e.target.value)} autoComplete="new-password" />
            </div>
            <div className="form-actions"><Button variant="secondary" busy={busy} disabled={!clientId.trim() || !clientSecret} onClick={() => void saveConfiguration()}>Enregistrer</Button></div>
          </details>
        </div>
      </li>
      <li className={`wizard-step ${fileSaved ? "" : "wizard-step-future"}`}>
        <span className="wizard-num">3</span>
        <div className="wizard-body">
          <strong>Autorisez la lecture sur Google</strong>
          <p>Vous allez sur une page Google, vous choisissez votre compte et vous acceptez « Lire vos e-mails ». Vous revenez ici automatiquement.</p>
          <div className="form-actions"><Button busy={busy} disabled={!fileSaved} onClick={() => void beginAuthorization()}><Mail size={14} />Continuer avec Google</Button></div>
          <p className="muted small">Pendant la phase de test chez Google, l’autorisation peut être redemandée environ tous les 7 jours.</p>
        </div>
      </li>
    </ol>
  </div>;
}
