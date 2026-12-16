import { useMemo, useState } from "react";
import { FileUp, RefreshCw, Trash2, Wrench } from "lucide-react";
import { z } from "zod";
import { useEnvironment } from "../App";
import { Badge, Button, Dialog, EmptyState, EvidenceButton, FormError, InlineNotice, Loading, Panel, SelectField, TextField } from "../components/ui";
import type { McpServer, McpTool } from "../lib/api";
import { environmentQuery, post, remove } from "../lib/api";
import { useLoad } from "../lib/useLoad";

const mcpFormSchema = z.object({
  name: z.string().trim().min(2, "Donnez un nom au serveur.").max(120),
  transport: z.enum(["stdio", "sse", "streamable_http"]),
  script: z.string().trim().optional(),
  url: z.string().trim().optional(),
  authMode: z.enum(["none", "bearer", "api_key_header"]),
  headerName: z.string().trim().max(100),
});

type McpResult = { ok: boolean; error?: string; detail?: string; real_mcp_negotiation?: boolean; protocol_version?: string; server_name?: string; server_version?: string; tools_count?: number; tools?: McpTool[]; resources?: unknown[]; prompts?: unknown[]; tool_call_output?: { tool: string; is_error: boolean; content: string[] }; saved_server?: McpServer };
type ServerList = { servers: McpServer[] };
type ArgumentState = Record<string, string | boolean>;

function parseImportedConfig(value: unknown): { name: string; transport: string; script?: string; args?: string[]; url?: string; auth_mode?: string; header_name?: string } {
  if (!value || typeof value !== "object") throw new Error("Le fichier ne contient pas une configuration JSON valide.");
  const record = value as Record<string, unknown>;
  const transport = String(record.transport || "");
  if (!["stdio", "sse", "streamable_http"].includes(transport)) throw new Error("Transport absent ou non pris en charge.");
  if (record.command && !["python", "python.exe", "python3"].includes(String(record.command).toLowerCase())) throw new Error("Une configuration importée ne peut pas lancer une commande arbitraire.");
  const rawArgs = Array.isArray(record.args) ? record.args.map(String) : [];
  const script = String(record.script_path || rawArgs.find((arg) => arg.toLowerCase().endsWith(".py")) || "");
  if (transport === "stdio" && (!script || !script.toLowerCase().endsWith(".py"))) throw new Error("La configuration locale doit référencer un script Python.");
  return {
    name: String(record.name || record.server_name || "Serveur importé"),
    transport,
    script,
    args: rawArgs.filter((arg) => arg !== script && !arg.toLowerCase().endsWith(".py")),
    url: typeof record.url === "string" ? record.url : "",
    auth_mode: typeof record.auth_mode === "string" ? record.auth_mode : "none",
    header_name: typeof record.header_name === "string" ? record.header_name : "Authorization",
  };
}

function toolFields(tool: McpTool, values: ArgumentState, setValues: (v: ArgumentState) => void) {
  const schema = tool.input_schema || {};
  const properties = (schema.properties || {}) as Record<string, Record<string, unknown>>;
  const required = new Set((schema.required as string[] | undefined) || []);
  const entries = Object.entries(properties);
  if (!entries.length) return <div className="field-hint">Cet outil n’a aucun paramètre d’entrée requis.</div>;
  return <div className="grid grid-2">{entries.map(([key, spec]) => {
    const type = String(spec.type || "string");
    const label = `${key}${required.has(key) ? " · requis" : " · facultatif"}`;
    if (type === "boolean") return <label className="toggle-row" key={key}><input type="checkbox" checked={Boolean(values[key])} onChange={(e) => setValues({ ...values, [key]: e.target.checked })} /><span><strong>{label}</strong><small>{String(spec.description || "")}</small></span></label>;
    if (Array.isArray(spec.enum)) return <SelectField key={key} label={label} value={String(values[key] ?? spec.enum[0] ?? "")} onChange={(e) => setValues({ ...values, [key]: e.target.value })}><option value="">Sélectionner…</option>{spec.enum.map((entry) => <option key={String(entry)} value={String(entry)}>{String(entry)}</option>)}</SelectField>;
    if (type === "object" || type === "array") return <div className="unsupported-schema" key={key}><strong>{label}</strong><small>Ce paramètre imbriqué n’est pas encore éditable depuis le formulaire.</small></div>;
    return <TextField key={key} label={label} type={type === "integer" || type === "number" ? "number" : "text"} required={required.has(key)} value={String(values[key] ?? spec.default ?? "")} placeholder={String(spec.description || "")}
      onChange={(e) => setValues({ ...values, [key]: e.target.value })} />;
  })}</div>;
}

export function McpTab() {
  const { environment } = useEnvironment();
  const query = environmentQuery(environment);
  const { data, loading, error, refresh } = useLoad<ServerList>(`/api/v15/mcp/servers?${query}`);
  const servers = data?.servers || [];
  const [selectedId, setSelectedId] = useState("");
  const selected = servers.find((item) => item.server_id === selectedId);
  const [name, setName] = useState("");
  const [transport, setTransport] = useState<"stdio" | "sse" | "streamable_http">("stdio");
  const [script, setScript] = useState("assembly/g1_g2_runtime_v1/apps/p1_governance_console/tests/lab_mcp_server_v15.py");
  const [args, setArgs] = useState("");
  const [url, setUrl] = useState("");
  const [authMode, setAuthMode] = useState<"none" | "bearer" | "api_key_header">("none");
  const [headerName, setHeaderName] = useState("Authorization");
  const [secret, setSecret] = useState("");
  const [busy, setBusy] = useState(false);
  const [errorText, setErrorText] = useState("");
  const [notice, setNotice] = useState("");
  const [receipt, setReceipt] = useState<McpResult | null>(null);
  const [selectedTools, setSelectedTools] = useState<string[]>([]);
  const [tool, setTool] = useState<McpTool | null>(null);
  const [toolValues, setToolValues] = useState<ArgumentState>({});
  const [labConfirmed, setLabConfirmed] = useState(false);
  const [callResult, setCallResult] = useState<McpResult | null>(null);
  const [editorOpen, setEditorOpen] = useState(false);

  const availableTools = useMemo(() => receipt?.tools || selected?.tools || [], [receipt?.tools, selected?.tools]);

  function applySelected(server: McpServer | undefined) {
    setSelectedId(server?.server_id || "");
    setName(server?.name || "");
    setTransport((server?.transport as typeof transport) || "stdio");
    setScript((server?.args || []).find((item) => item.toLowerCase().endsWith(".py")) || "assembly/g1_g2_runtime_v1/apps/p1_governance_console/tests/lab_mcp_server_v15.py");
    setArgs((server?.args || []).filter((item) => !item.toLowerCase().endsWith(".py")).join(" "));
    setUrl(server?.url || "");
    setAuthMode((server?.auth_mode as typeof authMode) || "none");
    setHeaderName(server?.header_name || "Authorization");
    setSecret("");
    setSelectedTools(server?.selected_tools || server?.tools?.map((t) => t.name) || []);
    setReceipt(null); setCallResult(null); setErrorText(""); setNotice("");
  }

  async function connect(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault(); setErrorText(""); setNotice(""); setReceipt(null);
    const parsed = mcpFormSchema.safeParse({ name, transport, script, url, authMode, headerName });
    if (!parsed.success) { setErrorText(parsed.error.issues[0]?.message || "Vérifiez les champs."); return; }
    if (transport === "stdio" && !script.trim().toLowerCase().endsWith(".py")) { setErrorText("Le transport stdio autorise un script Python dans l’espace produit."); return; }
    if (transport !== "stdio" && !url.trim()) { setErrorText("Renseignez l’adresse HTTP du serveur MCP."); return; }
    if (transport !== "stdio" && authMode !== "none" && !secret && !selected?.has_secret) { setErrorText("Le serveur requiert un secret d’authentification."); return; }
    setBusy(true);
    try {
      const result = await post<McpResult>("/api/v15/mcp/connect", {
        environment,
        server_id: selectedId || undefined,
        name: name.trim(),
        transport,
        command: "python",
        args: transport === "stdio" ? [script.trim(), ...args.trim().split(/\s+/).filter(Boolean)] : [],
        url: transport === "stdio" ? "" : url.trim(),
        auth_mode: transport === "stdio" ? "none" : authMode,
        header_name: headerName.trim() || "Authorization",
        secret_value: secret,
        save: true,
      });
      setSecret(""); setReceipt(result);
      if (!result.ok || !result.saved_server) {
        setErrorText(result.error || result.detail || "Le client MCP n’a pas établi de connexion.");
        refresh(); return;
      }
      setSelectedId(result.saved_server.server_id);
      const selectedNames = result.saved_server.selected_tools || (result.tools || []).map((item) => item.name);
      setSelectedTools(selectedNames);
      setNotice(`Négociation MCP réelle : ${result.server_name || name}, protocole ${result.protocol_version}, ${result.tools_count || 0} outil(s) découvert(s).`);
      setEditorOpen(false);
      refresh();
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Négociation MCP impossible"); }
    finally { setBusy(false); }
  }

  async function saveToolSelection() {
    if (!selectedId) return;
    setBusy(true); setErrorText("");
    try {
      await post(`/api/v15/mcp/servers/${encodeURIComponent(selectedId)}/selection`, { environment, selected_tools: selectedTools });
      setNotice(`${selectedTools.length} capacité(s) découverte(s) sélectionnée(s) pour cet environnement.`);
      refresh();
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Sélection non enregistrée"); }
    finally { setBusy(false); }
  }

  async function invokeTool() {
    if (!selectedId || !tool || !labConfirmed) return;
    const output: Record<string, unknown> = {};
    for (const [key, spec] of Object.entries((tool.input_schema?.properties || {}) as Record<string, Record<string, unknown>>)) {
      const value = toolValues[key];
      if (value === undefined || value === "") continue;
      const type = String(spec.type || "string");
      output[key] = type === "integer" || type === "number" ? Number(value) : value;
    }
    setBusy(true); setCallResult(null); setErrorText("");
    try {
      const result = await post<McpResult>("/api/v15/mcp/call-tool", { environment, server_id: selectedId, tool_name: tool.name, arguments: output, lab_authorized: true });
      setCallResult(result);
      if (!result.ok || result.tool_call_output?.is_error) setErrorText(result.error || "L’outil a retourné une erreur.");
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Invocation MCP impossible"); }
    finally { setBusy(false); }
  }

  async function disconnect(server: McpServer) {
    if (!window.confirm(`Déconnecter ${server.name} de l’environnement ${environment} ?`)) return;
    setBusy(true);
    try { await remove(`/api/v15/mcp/servers/${encodeURIComponent(server.server_id)}?${query}`); if (selectedId === server.server_id) applySelected(undefined); setNotice(`Configuration ${server.name} supprimée.`); refresh(); }
    catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Déconnexion impossible"); }
    finally { setBusy(false); }
  }

  async function importConfig(file: File | undefined) {
    if (!file) return;
    try {
      const value = parseImportedConfig(JSON.parse(await file.text()));
      setName(value.name); setTransport(value.transport as typeof transport); setScript(value.script || script); setArgs(value.args?.join(" ") || ""); setUrl(value.url || ""); setAuthMode((value.auth_mode as typeof authMode) || "none"); setHeaderName(value.header_name || "Authorization"); setSelectedId(""); setSecret("");
      setNotice("Configuration importée dans le formulaire et validée localement. Le serveur n’est pas lancé ; son script sera contrôlé par l’API avant tout démarrage."); setErrorText("");
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Import impossible"); }
  }

  if (loading) return <Loading label="Chargement des serveurs MCP…" />;
  return <div className="stack">
    <div className="connection-toolbar"><span>Ajoutez un serveur, importez sa configuration ou reprenez un serveur connecte.</span><Button onClick={() => { applySelected(undefined); setEditorOpen(true); }}>Ajouter un serveur MCP</Button></div>
    <Dialog open={editorOpen} onClose={() => setEditorOpen(false)} title={selectedId ? "Modifier un serveur MCP" : "Ajouter un serveur MCP"} description="Choisissez le transport. Les champs et controles requis sadaptent ensuite.">
    <Panel title="Ajouter ou modifier un serveur MCP" description="La configuration locale n’accepte que Python et un script situé dans le dépôt. Les transports distants sont testés par le client MCP réel.">
      <form className="stack" onSubmit={(event) => void connect(event)}>
        <div className="connection-edit-bar"><SelectField label="Configuration enregistrée" value={selectedId} onChange={(event) => applySelected(servers.find((server) => server.server_id === event.target.value))}><option value="">Nouvelle configuration…</option>{servers.map((server) => <option key={server.server_id} value={server.server_id}>{server.name} · {server.status}</option>)}</SelectField><label className="file-button"><FileUp size={15} />Importer une configuration<input type="file" accept="application/json,.json" onChange={(event) => void importConfig(event.target.files?.[0])} /></label></div>
        <div className="form-grid">
          <TextField label="Nom du serveur" required value={name} onChange={(event) => setName(event.target.value)} placeholder="Ex. Outil logistique interne" />
          <SelectField label="Transport" value={transport} onChange={(event) => setTransport(event.target.value as typeof transport)}><option value="stdio">Processus local · stdio</option><option value="streamable_http">HTTP streamable</option><option value="sse">SSE</option></SelectField>
          {transport === "stdio" ? <><TextField className="span-2" label="Script Python autorisé" required value={script} onChange={(event) => setScript(event.target.value)} placeholder="Chemin relatif dans le dépôt ou l’application" help="Le serveur vérifie le chemin et n’exécute que Python dans le périmètre autorisé." /><TextField className="span-2" label="Arguments complémentaires" value={args} onChange={(event) => setArgs(event.target.value)} placeholder="Arguments séparés par des espaces" /></> : <><TextField className="span-2" label="Adresse du serveur MCP" required type="url" value={url} onChange={(event) => setUrl(event.target.value)} placeholder="https://mcp.exemple.fr/mcp" help="Les adresses de métadonnées et les liens locaux sont refusés ; les infrastructures privées autorisées restent possibles."/><SelectField label="Authentification" value={authMode} onChange={(event) => setAuthMode(event.target.value as typeof authMode)}><option value="none">Aucune</option><option value="bearer">Bearer</option><option value="api_key_header">Clé API dans un en-tête</option></SelectField>{authMode === "api_key_header" && <TextField label="Nom de l’en-tête" value={headerName} onChange={(event) => setHeaderName(event.target.value)} placeholder="X-API-Key" />}<TextField className="span-2" label={`Secret ${selected?.has_secret ? "· déjà enregistré dans le coffre" : ""}`} type="password" autoComplete="new-password" value={secret} onChange={(event) => setSecret(event.target.value)} placeholder={selected?.has_secret ? "Laisser vide pour réutiliser le secret lié à la même adresse" : "Saisi temporairement · stocké dans le coffre système"} />{selected?.has_secret && <div className="field-hint span-2">Le secret existant est lié à cette destination. Une nouvelle adresse exigera un nouveau secret.</div>}</>}
        </div>
        <FormError>{error || errorText}</FormError>
        {notice && <InlineNotice tone={receipt?.ok ? "success" : errorText ? "error" : "info"}>{notice}</InlineNotice>}
        <div className="form-actions">{selectedId && <Button type="button" variant="ghost" onClick={() => applySelected(undefined)}>Nouvelle configuration</Button>}<Button type="submit" busy={busy}><RefreshCw size={14} />Tester, négocier et enregistrer</Button></div>
      </form>
    </Panel></Dialog>

    {receipt?.ok && <Panel title="Capacités réellement découvertes" description={`${receipt.server_name || "Serveur MCP"} · protocole ${receipt.protocol_version || "non indiqué"} · ${receipt.resources?.length || 0} ressource(s) · ${receipt.prompts?.length || 0} prompt(s)`} action={<EvidenceButton label="Preuve de négociation" proof={receipt} />}>
      <div className="selection-list">{availableTools.map((item) => <div className="selection-item" key={item.name}><label className="selection-label"><input type="checkbox" checked={selectedTools.includes(item.name)} onChange={(event) => setSelectedTools((current) => event.target.checked ? [...current, item.name] : current.filter((value) => value !== item.name))} /><span><strong>{item.name}</strong><small>{item.description || "Aucune description publiee par le serveur."}</small></span></label><Button type="button" variant="ghost" onClick={() => { setTool(item); setToolValues({}); setCallResult(null); }}><Wrench size={14} />Examiner / tester</Button></div>)}</div>
      <div className="form-actions" style={{ marginTop: 12 }}><Button variant="secondary" busy={busy} onClick={() => void saveToolSelection()}>Enregistrer la sélection</Button></div>
    </Panel>}

    {tool && <Panel title={`Tester « ${tool.name} »`} description="L’appel est renégocié avec le serveur et nécessite votre confirmation de laboratoire.">
      <div className="stack">{toolFields(tool, toolValues, setToolValues)}<label className="toggle-row"><input type="checkbox" checked={labConfirmed} onChange={(event) => setLabConfirmed(event.target.checked)} /><span><strong>Autoriser cet appel de laboratoire</strong><small>Les réponses synthétiques de laboratoire ne constituent pas une permission sur des ressources Client.</small></span></label><div className="form-actions"><Button variant="ghost" onClick={() => setTool(null)}>Fermer</Button><Button busy={busy} disabled={!labConfirmed} onClick={() => void invokeTool()}>Appeler l’outil découvert</Button></div>{callResult?.tool_call_output && <InlineNotice tone={callResult.tool_call_output.is_error ? "error" : "success"}>{callResult.tool_call_output.content.join("\n") || "L’outil a répondu sans contenu texte."}</InlineNotice>}{callResult && <EvidenceButton proof={callResult} />}</div>
    </Panel>}

    <Panel title={`Serveurs enregistrés · ${environment}`} description="Les secrets ne sont jamais renvoyés par cette liste. Chaque environnement conserve son propre inventaire.">
      {error && <InlineNotice tone="error">{error}</InlineNotice>}
      {servers.length === 0 ? <EmptyState title="Aucun serveur MCP connecté" description="Ajoutez un serveur, puis négociez le protocole pour enregistrer ses outils découverts." /> : servers.map((server) => <div className="connection-row" key={server.server_id}><div className="connection-primary"><strong>{server.name}</strong><small>{server.transport} · {server.tools.length} outils découverts · sélectionnés {server.selected_tools?.length ?? server.tools.length}</small></div><div className="row"><Badge tone={server.status === "CONNECTED_DISCOVERED" ? "green" : "amber"}>{server.status}</Badge><Button variant="ghost" onClick={() => { applySelected(server); setEditorOpen(true); }}>Modifier / reconnecter</Button><Button variant="danger" onClick={() => void disconnect(server)}><Trash2 size={14} />Supprimer</Button></div></div>)}
    </Panel>
    {errorText && <InlineNotice tone="error">{errorText}</InlineNotice>}
  </div>;
}
