import { useMemo, useState } from "react";
import { ClipboardCheck, FileJson2, Save, Trash2 } from "lucide-react";
import { z } from "zod";
import { useEnvironment } from "../App";
import { Badge, Button, Dialog, EmptyState, EvidenceButton, FormError, InlineNotice, Loading, Panel, SelectField, TextAreaField, TextField } from "../components/ui";
import type { ApiOperation, ApiService, OperationParameter } from "../lib/api";
import { environmentQuery, post, remove } from "../lib/api";
import { useLoad } from "../lib/useLoad";

type ServiceList = { services: ApiService[] };
type OpenApiResult = { ok: boolean; title?: string; version?: string; operations_count?: number; operations?: ApiOperation[]; error?: string; detail?: string };
type ApiResult = { ok: boolean; error?: string; reason?: string; status_code?: number; latency_ms?: number; url?: string; method?: string; body_preview?: unknown; real_network_called?: boolean; content_type?: string };
type ParamValues = Record<string, string>;

const apiFormSchema = z.object({
  name: z.string().trim().min(2, "Donnez un nom au service API.").max(160),
  baseUrl: z.string().trim().url("Saisissez une URL complète, par exemple http://127.0.0.1:8430."),
  interfaceType: z.enum(["REST", "OPENAPI"]),
  authMode: z.enum(["none", "bearer", "api_key_header"]),
  headerName: z.string().trim().max(100),
});

function RequestSchemaFields({ schema, values, onChange }: { schema?: Record<string, unknown> | null; values: Record<string, unknown>; onChange: (value: Record<string, unknown>) => void }) {
  const properties = (schema?.properties || {}) as Record<string, Record<string, unknown>>;
  const required = new Set((schema?.required as string[] | undefined) || []);
  const entries = Object.entries(properties);
  if (!schema) return null;
  if (!entries.length) return <InlineNotice tone="warning">Le schéma de corps est déclaré, mais il n’a pas de propriétés primitives éditables.</InlineNotice>;
  return <div className="grid grid-2">{entries.map(([key, property]) => {
    const type = String(property.type || "string");
    if (type === "object" || type === "array") return <div key={key} className="unsupported-schema"><strong>{key}{required.has(key) ? " · requis" : ""}</strong><small>La saisie de structures imbriquées n’est pas encore prise en charge.</small></div>;
    if (type === "boolean") return <label key={key} className="toggle-row"><input type="checkbox" checked={Boolean(values[key])} onChange={(event) => onChange({ ...values, [key]: event.target.checked })} /><span><strong>{key}{required.has(key) ? " · requis" : ""}</strong><small>{String(property.description || "")}</small></span></label>;
    return <TextField key={key} label={`${key}${required.has(key) ? " · requis" : ""}`} type={type === "integer" || type === "number" ? "number" : "text"} value={String(values[key] ?? property.default ?? "")} required={required.has(key)} onChange={(event) => onChange({ ...values, [key]: type === "integer" || type === "number" ? Number(event.target.value) : event.target.value })} placeholder={String(property.description || "")} />;
  })}</div>;
}

function ParameterFields({ parameters, values, onChange }: { parameters: OperationParameter[]; values: ParamValues; onChange: (v: ParamValues) => void }) {
  if (!parameters.length) return <div className="field-hint">Cette opération ne déclare pas de paramètre de requête ou d’en-tête.</div>;
  return <div className="grid grid-2">{parameters.map((parameter) => <TextField key={`${parameter.in}:${parameter.name}`} label={`${parameter.in === "header" ? "En-tête" : "Paramètre"} · ${parameter.name}${parameter.required ? " · requis" : ""}`} required={parameter.required} value={values[`${parameter.in}:${parameter.name}`] || ""} onChange={(event) => onChange({ ...values, [`${parameter.in}:${parameter.name}`]: event.target.value })} placeholder={parameter.description || ""} />)}</div>;
}

export function ApiTab() {
  const { environment } = useEnvironment();
  const query = environmentQuery(environment);
  const { data, loading, error, refresh } = useLoad<ServiceList>(`/api/v15/api-client/services?${query}`);
  const services = data?.services || [];
  const [serviceId, setServiceId] = useState("");
  const [name, setName] = useState("");
  const [baseUrl, setBaseUrl] = useState("");
  const [interfaceType, setInterfaceType] = useState<"REST" | "OPENAPI">("OPENAPI");
  const [authMode, setAuthMode] = useState<"none" | "bearer" | "api_key_header">("none");
  const [secret, setSecret] = useState("");
  const [headerName, setHeaderName] = useState("X-API-Key");
  const [specText, setSpecText] = useState("");
  const [operations, setOperations] = useState<ApiOperation[]>([]);
  const [method, setMethod] = useState("GET");
  const [path, setPath] = useState("/");
  const [parameters, setParameters] = useState<OperationParameter[]>([]);
  const [parameterValues, setParameterValues] = useState<ParamValues>({});
  const [bodyValues, setBodyValues] = useState<Record<string, unknown>>({});
  const [labAuthorized, setLabAuthorized] = useState(false);
  const [busy, setBusy] = useState(false);
  const [errorText, setErrorText] = useState("");
  const [notice, setNotice] = useState("");
  const [parseReceipt, setParseReceipt] = useState<OpenApiResult | null>(null);
  const [httpReceipt, setHttpReceipt] = useState<ApiResult | null>(null);
  const [editorOpen, setEditorOpen] = useState(false);

  const selectedOperation = useMemo(() => operations.find((operation) => operation.method.toUpperCase() === method && operation.path === path), [operations, method, path]);
  const hasSavedSecret = services.find((service) => service.service_id === serviceId)?.has_secret || false;

  function chooseService(service: ApiService | undefined) {
    setServiceId(service?.service_id || ""); setName(service?.name || ""); setBaseUrl(service?.base_url || ""); setInterfaceType((service?.interface_type as typeof interfaceType) || "REST"); setAuthMode((service?.auth_mode as typeof authMode) || "none"); setHeaderName(service?.header_name || "X-API-Key"); setSecret(""); setOperations(service?.operations || []);
    const operation = service?.operations?.[0]; setMethod(operation?.method?.toUpperCase() || "GET"); setPath(operation?.path || "/"); setParameters(operation?.parameters || []); setParameterValues({}); setBodyValues({}); setErrorText(""); setNotice(""); setParseReceipt(null); setHttpReceipt(null);
  }

  async function parseOpenApi() {
    setBusy(true); setErrorText(""); setNotice(""); setParseReceipt(null);
    try {
      const result = await post<OpenApiResult>("/api/v15/api-client/parse-openapi", { spec_text: specText });
      setParseReceipt(result);
      if (!result.ok) { setErrorText(result.error || result.detail || "Spécification OpenAPI invalide."); return; }
      const found = result.operations || [];
      setOperations(found); setNotice(`${result.title || "OpenAPI"} · ${found.length} opération(s) déclarée(s). Rien n’a été appelé par cette analyse.`);
      if (found[0]) { setMethod(found[0].method.toUpperCase()); setPath(found[0].path); setParameters(found[0].parameters || []); setBodyValues({}); }
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Analyse OpenAPI impossible"); }
    finally { setBusy(false); }
  }

  function updateOperation(methodValue: string, pathValue: string, fromList = false) {
    setMethod(methodValue.toUpperCase()); setPath(pathValue);
    const match = fromList ? operations.find((operation) => operation.method.toUpperCase() === methodValue.toUpperCase() && operation.path === pathValue) : undefined;
    setParameters(match?.parameters || []); setParameterValues({}); setBodyValues({});
  }

  function operationsToSave() {
    const list = [...operations];
    if (!list.some((item) => item.method.toUpperCase() === method.toUpperCase() && item.path === path)) list.push({
      operation_id: `manual_${method.toLowerCase()}_${path.replace(/[^a-z0-9]+/gi, "_")}`,
      method: method.toUpperCase(), path, summary: "Opération déclarée manuellement", parameters,
      status: "USER_DECLARED_NOT_YET_OBSERVED",
    });
    return list;
  }

  async function saveConfiguration() {
    setErrorText(""); setNotice(""); setHttpReceipt(null);
    const validation = apiFormSchema.safeParse({ name, baseUrl, interfaceType, authMode, headerName });
    if (!validation.success) { setErrorText(validation.error.issues[0]?.message || "Vérifiez les champs."); return null; }
    if (authMode !== "none" && !secret && !hasSavedSecret) { setErrorText("Renseignez le jeton ou la clé API. La valeur n’est pas renvoyée après enregistrement."); return null; }
    setBusy(true);
    try {
      const result = await post<{ ok: boolean; service: ApiService }>("/api/v15/api-client/save", {
        environment, service_id: serviceId || undefined, name: name.trim(), base_url: baseUrl.trim(), interface_type: interfaceType,
        auth_mode: authMode, header_name: headerName.trim() || "X-API-Key", secret_value: secret, operations: operationsToSave(),
      });
      setServiceId(result.service.service_id); setSecret(""); setOperations(result.service.operations || operationsToSave()); refresh();
      setNotice("Configuration enregistrée. Le secret reste dans le coffre système et sa destination est liée au service.");
      return result.service;
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Enregistrement du service impossible"); return null; }
    finally { setBusy(false); }
  }

  async function testConnection() {
    if (!labAuthorized) { setErrorText("Confirmez d’abord l’autorisation du test dans l’environnement de laboratoire."); return; }
    if (!path.startsWith("/")) { setErrorText("Le chemin doit être relatif au service et commencer par /."); return; }
    setErrorText(""); setNotice(""); setHttpReceipt(null);
    const saved = await saveConfiguration(); if (!saved) return;
    const queryParams: Record<string, string> = {}; const requestHeaders: Record<string, string> = {};
    for (const parameter of parameters) {
      const value = parameterValues[`${parameter.in}:${parameter.name}`];
      if (value !== undefined && value !== "") (parameter.in === "header" ? requestHeaders : queryParams)[parameter.name] = value;
    }
    if (selectedOperation?.request_body_required && !Object.keys(bodyValues).length) { setErrorText("Cette opération exige un corps conforme au schéma déclaré."); return; }
    setBusy(true);
    try {
      const receipt = await post<ApiResult>("/api/v15/api-client/request", {
        environment, service_id: saved.service_id, method: method.toUpperCase(), path, query_params: queryParams,
        request_headers: requestHeaders, json_body: Object.keys(bodyValues).length ? bodyValues : undefined, lab_authorized: true,
      });
      setHttpReceipt(receipt);
      if (receipt.ok && receipt.real_network_called) setNotice(`Échange HTTP réel réussi · ${receipt.status_code} · ${receipt.latency_ms} ms.`);
      else setErrorText(receipt.error || receipt.reason || "Le service a répondu par un refus ou une erreur.");
    } catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Requête HTTP impossible"); }
    finally { setBusy(false); }
  }

  async function deleteService(service: ApiService) {
    if (!window.confirm(`Supprimer la configuration « ${service.name} » et son secret lié ?`)) return;
    setBusy(true); setErrorText("");
    try { await remove(`/api/v15/api-client/services/${encodeURIComponent(service.service_id)}?${query}`); if (serviceId === service.service_id) chooseService(undefined); setNotice(`La configuration ${service.name} a été supprimée.`); refresh(); }
    catch (reason) { setErrorText(reason instanceof Error ? reason.message : "Suppression impossible"); }
    finally { setBusy(false); }
  }

  if (loading) return <Loading label="Chargement des services API…" />;
  return <div className="stack">
    <div className="connection-toolbar"><span>Ajoutez une API ou reprenez une configuration enregistree.</span><Button onClick={() => { chooseService(undefined); setEditorOpen(true); }}>Ajouter une API</Button></div>
    <Dialog open={editorOpen} onClose={() => setEditorOpen(false)} title={serviceId ? "Modifier une API" : "Ajouter une API"} description="Configurez progressivement la destination, son authentification, ses operations et un eventuel test autorise.">
    <Panel title="Ajouter ou modifier une API" description="Les secrets sont protégés par DPAPI et liés à l’adresse et au mode d’authentification. Aucun appel n’est émis lors de l’import OpenAPI.">
      <form className="stack" onSubmit={(event) => { event.preventDefault(); void saveConfiguration(); }}>
        <SelectField label="Service enregistré à modifier" value={serviceId} onChange={(event) => chooseService(services.find((service) => service.service_id === event.target.value))}><option value="">Nouvelle API…</option>{services.map((service) => <option key={service.service_id} value={service.service_id}>{service.name} · {service.observed_status}</option>)}</SelectField>
        <div className="form-grid">
          <TextField label="Nom du service" required value={name} onChange={(event) => setName(event.target.value)} placeholder="Ex. API catalogue local" />
          <TextField label="URL de base" required type="url" value={baseUrl} onChange={(event) => setBaseUrl(event.target.value)} placeholder="http://127.0.0.1:8430" help="Les métadonnées sont bloquées ; les destinations privées sont autorisées pour les laboratoires locaux." />
          <SelectField label="Type d’interface" value={interfaceType} onChange={(event) => setInterfaceType(event.target.value as typeof interfaceType)}><option value="OPENAPI">OpenAPI 3.x</option><option value="REST">REST manuel</option></SelectField>
          <SelectField label="Authentification" value={authMode} onChange={(event) => setAuthMode(event.target.value as typeof authMode)}><option value="none">Aucune</option><option value="bearer">Bearer Token</option><option value="api_key_header">Clé API · header personnalisé</option></SelectField>
          {authMode === "api_key_header" && <TextField label="Nom du header d’authentification" required value={headerName} onChange={(event) => setHeaderName(event.target.value)} placeholder="X-API-Key" />}
          {authMode !== "none" && <TextField label={`Clé ou jeton ${hasSavedSecret ? "· coffre déjà configuré" : ""}`} type="password" autoComplete="new-password" value={secret} onChange={(event) => setSecret(event.target.value)} placeholder={hasSavedSecret ? "Laisser vide pour conserver le secret lié" : "Saisi temporairement · jamais affiché ensuite"} help="Enregistré dans le coffre Windows, lié à cette destination et jamais inclus dans les reçus." />}
        </div>
        <div className="openapi-import">
          <div className="openapi-head"><div><strong>Spécification OpenAPI</strong><small>Collez le contrat pour découvrir opérations, paramètres et schémas.</small></div><Badge tone="blue">Déclaration · pas encore observée</Badge></div>
          <TextAreaField label="Document JSON ou YAML" value={specText} onChange={(event) => setSpecText(event.target.value)} placeholder={'openapi: 3.0.3\ninfo:\n  title: API laboratoire\n  version: 1.0.0\npaths:\n  /health:\n    get:\n      operationId: readHealth'} />
          <div className="form-actions"><Button type="button" variant="secondary" busy={busy} onClick={() => void parseOpenApi()}><FileJson2 size={14} />Importer et découvrir</Button></div>
        </div>
        {parseReceipt?.ok && <InlineNotice tone="success">{parseReceipt.title} · {parseReceipt.operations_count} opération(s) découvertes. Sélectionnez-en une ou définissez une opération REST manuelle ci-dessous.</InlineNotice>}
        {operations.length > 0 && <div className="operation-list"><div className="field-label">Opérations déclarées</div>{operations.map((operation) => <button type="button" key={`${operation.method}:${operation.path}`} className={`operation-chip ${method === operation.method.toUpperCase() && path === operation.path ? "active" : ""}`} onClick={() => updateOperation(operation.method, operation.path, true)}><span>{operation.method.toUpperCase()}</span>{operation.path}<small>{operation.summary || operation.operation_id}</small></button>)}</div>}
        <div className="panel-inset"><div className="field-label">Opération à préparer</div><div className="grid grid-2" style={{ marginTop: 10 }}><SelectField label="Méthode" value={method} onChange={(event) => updateOperation(event.target.value, path)}>{["GET", "HEAD", "OPTIONS", "POST", "PUT", "PATCH", "DELETE"].map((value) => <option key={value}>{value}</option>)}</SelectField><TextField label="Chemin relatif" value={path} onChange={(event) => updateOperation(method, event.target.value)} placeholder="/health" /></div>{selectedOperation?.status && <div style={{ marginTop: 10 }}><Badge tone={selectedOperation.status.includes("OBSERVED") ? "amber" : "neutral"}>{selectedOperation.status}</Badge></div>}</div>
        {(selectedOperation?.parameters || parameters).length > 0 && <Panel title="Paramètres déclarés" description="Seuls les paramètres de l’opération sélectionnée seront envoyés."><ParameterFields parameters={selectedOperation?.parameters || parameters} values={parameterValues} onChange={setParameterValues} /></Panel>}
        {selectedOperation?.request_schema && <Panel title="Corps de la requête" description="Les champs visibles viennent du schéma OpenAPI déclaré."><RequestSchemaFields schema={selectedOperation.request_schema} values={bodyValues} onChange={setBodyValues} /></Panel>}
        <label className="toggle-row"><input type="checkbox" checked={labAuthorized} onChange={(event) => setLabAuthorized(event.target.checked)} /><span><strong>Autoriser un échange réseau de laboratoire vers cette destination</strong><small>Chaque requête reste liée au service enregistré. Les méthodes modificatrices exigent en plus une destination privée et un schéma de corps.</small></span></label>
        <FormError>{error || errorText}</FormError>
        {notice && <InlineNotice tone={httpReceipt?.ok ? "success" : errorText ? "error" : "info"}>{notice}</InlineNotice>}
        {httpReceipt && <div className="http-result"><div className="space-between"><div><strong>{httpReceipt.ok ? `HTTP ${httpReceipt.status_code}` : httpReceipt.error || "Échange refusé"}</strong><small>{httpReceipt.method} {httpReceipt.url}{httpReceipt.latency_ms != null ? ` · ${httpReceipt.latency_ms} ms` : ""}</small></div><Badge tone={httpReceipt.real_network_called ? "green" : "amber"}>{httpReceipt.real_network_called ? "RÉSEAU ÉMIS" : "AUCUN APPEL"}</Badge></div>{httpReceipt.body_preview != null && <div className="http-body-preview">{typeof httpReceipt.body_preview === "string" ? httpReceipt.body_preview : Object.entries(httpReceipt.body_preview as Record<string, unknown>).map(([key, value]) => <div key={key}><span>{key}</span><strong>{String(value)}</strong></div>)}</div>}<EvidenceButton proof={httpReceipt} /></div>}
        {errorText && <EvidenceButton label="Détails du refus" proof={{ reason: errorText, authority: "KX108_ONLY", release: "HOLD" }} />}
        <div className="form-actions"><Button type="button" variant="ghost" onClick={() => chooseService(undefined)}>Nouvelle configuration</Button><Button type="submit" variant="secondary" busy={busy}><Save size={14} />Enregistrer</Button><Button type="button" busy={busy} disabled={!labAuthorized} onClick={() => void testConnection()}><ClipboardCheck size={14} />Enregistrer et tester réellement</Button></div>
      </form>
    </Panel></Dialog>
    <Panel title={`Services enregistrés · ${environment}`} description="Un service configuré n’est pas un connecteur fournisseur qualifié. Les résultats d’échange sont conservés sans secrets.">
      {error && <InlineNotice tone="error">{error}</InlineNotice>}
      {services.length === 0 ? <EmptyState title="Aucune API enregistrée" description="Ajoutez un service, déclarez une opération puis autorisez un diagnostic de laboratoire." /> : services.map((service) => <div className="connection-row" key={service.service_id}><div className="connection-primary"><strong>{service.name}</strong><small>{service.base_url} · {service.operations.length} opération(s) · secret {service.has_secret ? "dans le coffre" : "absent"}</small></div><div className="row"><Badge tone={service.observed_status === "CONNECTED" ? "green" : "amber"}>{service.observed_status}</Badge><Button variant="ghost" onClick={() => { chooseService(service); setEditorOpen(true); }}>Modifier</Button><Button variant="danger" onClick={() => void deleteService(service)}><Trash2 size={14} />Supprimer</Button></div></div>)}
    </Panel>
  </div>;
}
