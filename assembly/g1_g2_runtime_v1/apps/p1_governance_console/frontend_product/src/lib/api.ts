export type Environment = "CLIENT" | "FOUNDER";

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly detail?: unknown) {
    super(message);
    this.name = "ApiError";
  }
}

const apiErrorLabels: Record<string, string> = {
  GOOGLE_WEB_OAUTH_CLIENT_ID_REQUIRED: "Entrez un ID client OAuth Google de type Application Web.",
  GOOGLE_WEB_OAUTH_CLIENT_SECRET_REQUIRED: "Entrez le secret client Google ou importez le fichier OAuth Web.",
  GOOGLE_WEB_OAUTH_CLIENT_SECRET_INVALID_LENGTH: "Le secret OAuth semble incomplet. Vérifiez la valeur fournie par Google.",
  OS_SECRET_STORE_UNAVAILABLE: "Le coffre DPAPI Windows n’est pas disponible dans ce processus.",
  OS_SECRET_STORE_OPERATION_FAILED: "Windows n’a pas pu chiffrer le secret avec DPAPI.",
  SECRET_VAULT_UNREADABLE: "Le coffre local est illisible. Aucun nouveau secret n’a été confirmé.",
  LEGACY_PLAINTEXT_VAULT_MIGRATION_REQUIRED: "Le coffre contient un ancien format. Une migration sécurisée est requise avant d’enregistrer un secret.",
  SECRET_STORE_WRITE_FAILED: "Le coffre Windows a refusé l’enregistrement du secret.",
  SECRET_VAULT_WRITE_FAILED: "Le coffre a chiffré le secret, mais n’a pas pu enregistrer son fichier.",
  WINDOWS_DPAPI_SECRET_STORE_UNAVAILABLE: "Le coffre DPAPI Windows n’a pas pu enregistrer le secret.",
  GOOGLE_OAUTH_CONFIGURATION_REGISTRY_WRITE_FAILED: "Le secret a été chiffré, mais le registre local n’a pas confirmé la configuration. Réessayez et vérifiez l’état avant de continuer.",
  GOOGLE_OAUTH_CONFIGURATION_REQUIRED: "Enregistrez d’abord le client OAuth et son secret.",
  GMAIL_OAUTH_REQUIRES_LOCAL_LOOPBACK_ORIGIN: "La configuration OAuth locale exige d’ouvrir Obsidia sur localhost ou 127.0.0.1.",
  GMAIL_OAUTH_REQUIRES_LOCAL_LOOPBACK_CLIENT: "La requête doit provenir du navigateur local de cette machine.",
};

function currentEnvironment(): Environment {
  return localStorage.getItem("obsidia.product.environment") === "FOUNDER" ? "FOUNDER" : "CLIENT";
}

// Le navigateur n'ouvre que six connexions vers la même adresse. Trois au plus vont au service P1, lent à son réveil : le reste de l'ordinateur ne l'attend jamais.
let busy = 0; const queue: Array<() => void> = [];
const enter = () => new Promise<void>((go) => { if (busy < 3) { busy++; go(); } else queue.push(go); });
const leave = () => { const next = queue.shift(); if (next) next(); else busy--; };

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  if (path.startsWith("/api/ws/") && !/^\/api\/ws\/(projects|interventions|uwg)/.test(path)) return call<T>(path, init);
  await enter(); try { return await call<T>(path, init); } finally { leave(); }
}

async function call<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: { ...(init?.body ? { "Content-Type": "application/json" } : {}), "X-Obsidia-Environment": currentEnvironment(), ...init?.headers },
    });
  } catch (error) {
    throw new ApiError(error instanceof Error ? error.message : "Serveur indisponible", 0);
  }
  const contentType = response.headers.get("content-type") || "";
  const payload: unknown = contentType.includes("application/json") ? await response.json() : await response.text();
  if (!response.ok) {
    const body = payload as { detail?: unknown; reason?: string };
    const detail = body?.detail ?? body?.reason ?? payload;
    const reason = typeof detail === "string" ? detail : (detail as { reason?: string })?.reason;
    throw new ApiError((reason && apiErrorLabels[reason]) || reason || `Erreur serveur (${response.status})`, response.status, detail);
  }
  return payload as T;
}

export const get = <T,>(path: string) => api<T>(path);
export const post = <T,>(path: string, body: unknown) => api<T>(path, { method: "POST", body: JSON.stringify(body) });
export const remove = <T,>(path: string) => api<T>(path, { method: "DELETE" });

export function environmentQuery(environment: Environment) {
  return `environment=${encodeURIComponent(environment)}`;
}

export type OperationParameter = {
  name: string;
  in: "query" | "header" | string;
  required: boolean;
  type?: string;
  description?: string;
  enum?: string[];
};

export type ApiOperation = {
  operation_id: string;
  method: string;
  path: string;
  summary?: string;
  parameters?: OperationParameter[];
  request_schema?: Record<string, unknown> | null;
  request_body_required?: boolean;
  response_schemas?: Record<string, unknown>;
  status?: string;
};

export type McpTool = {
  name: string;
  description?: string;
  input_schema?: Record<string, unknown>;
};

export type McpServer = {
  server_id: string;
  environment: Environment;
  name: string;
  transport: string;
  command?: string;
  args?: string[];
  url?: string;
  status: string;
  tools: McpTool[];
  selected_tools?: string[];
  protocol_version?: string;
  auth_mode?: string;
  header_name?: string;
  has_secret?: boolean;
};

export type ApiService = {
  service_id: string;
  environment: Environment;
  name: string;
  base_url: string;
  interface_type: string;
  auth_mode: string;
  header_name?: string;
  has_secret: boolean;
  operations: ApiOperation[];
  observed_status: string;
};

export type NovaOrganization = {
  id?: string;
  organization_id?: string;
  name?: string;
  company: { name: string; activity: string; services_count: number; collaborators_count: number; agents_count: number; apps_count: number; workflows_count: number; situations_count: number };
  services: Array<{ id: string; name: string; lead?: string; mission?: string; record_state?: string }>;
  collaborators: Array<{ id: string; name: string; role: string; service: string; hats?: string[]; transversal_responsibility?: string; mandate_candidate?: string; record_state?: string }>;
  agents: Array<{ id: string; name: string; role?: string; objective?: string; active_mission?: string; restrictions?: string; usable_tools?: string[]; state?: string }>;
  workflows: Array<{ id: string; name: string; objective: string; steps?: string[]; graph_nodes?: WorkflowNode[]; graph_edges?: WorkflowEdge[]; record_state?: string }>;
  is_synthetic_demo: boolean;
};

export type WorkflowNode = {
  node_id: string;
  label: string;
  capability_id?: string;
  agent_id?: string;
  responsible?: string;
  condition?: string;
  inputs?: string;
  outputs?: string;
};

export type WorkflowEdge = { edge_id: string; source: string; target: string; condition?: string };
