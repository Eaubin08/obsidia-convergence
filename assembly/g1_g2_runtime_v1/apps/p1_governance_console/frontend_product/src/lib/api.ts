export type Environment = "CLIENT" | "FOUNDER";

export class ApiError extends Error {
  constructor(message: string, readonly status: number, readonly detail?: unknown) {
    super(message);
    this.name = "ApiError";
  }
}

export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response;
  try {
    response = await fetch(path, {
      ...init,
      headers: { ...(init?.body ? { "Content-Type": "application/json" } : {}), ...init?.headers },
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
    throw new ApiError(reason || `Erreur serveur (${response.status})`, response.status, detail);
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
