import { request } from "./client";

export interface Blueprint {
  id: string;
  label: string;
  status: string;
  raw?: Record<string, unknown>;
  device_count?: number;
  connected_count?: number;
  anomaly_count?: number;
}

export interface Device {
  id: string;
  hostname: string;
  label: string;
  management_ip: string | null;
  role: string | null;
  model: string | null;
  status: string;
  agent_status: string | null;
  management_level: string | null;
  connected: boolean;
  tags: string[];
  raw: Record<string, unknown>;
}

export interface LinkEndpoint {
  system_id: string | null;
  hostname: string | null;
  ifname: string | null;
  speed: string | null;
  raw?: Record<string, unknown>;
}

export interface NetworkLink {
  id: string;
  label: string;
  type: "p2p" | "aggregate";
  status: string;
  endpoints: LinkEndpoint[];
  raw: Record<string, unknown>;
}

export interface Anomaly {
  id: string;
  severity: string;
  device: string | null;
  description: string;
  status: string;
  timestamp: string | null;
  raw: Record<string, unknown>;
}

export interface TopologyNode {
  id: string;
  hostname: string;
  label: string;
  role: string;
  status: string;
  connected: boolean;
  management_ip: string | null;
  device: Device | null;
}

export interface TopologyEdge {
  id: string;
  source: string;
  target: string;
  label: string;
  type: "p2p" | "aggregate";
  status: string;
  endpoints: LinkEndpoint[];
  raw?: Record<string, unknown>;
}

export interface ListResponse<T> {
  items: T[];
  warnings: string[];
  message?: string;
  configured?: boolean;
}

export interface DashboardData {
  configured: boolean;
  warnings: string[];
  stats: {
    total_blueprints: number;
    active_blueprints: number;
    total_devices: number;
    connected_devices: number;
    device_health_percent: number;
    anomalies: number;
    critical_anomalies: number;
  };
  blueprints: Blueprint[];
  anomalies: Anomaly[];
  recent_activities: Array<{
    id: string;
    created_at: string | null;
    event: string;
    username: string | null;
    details: Record<string, unknown> | null;
  }>;
  deployment: {
    blueprint_id: string;
    label: string;
    status: string;
    history: DeploymentRecord[];
  } | null;
  health: { connected?: number; disconnected?: number; unknown?: number };
}

export interface DeploymentRecord {
  id: string;
  created_at: string;
  username: string | null;
  description: string | null;
  staging_version: number | null;
  success: boolean;
}

export interface TopologyData {
  nodes: TopologyNode[];
  edges: TopologyEdge[];
  unresolved: Array<{ link: string | null; reason: string }>;
  warnings: string[];
  summary: {
    nodes: number;
    edges: number;
    p2p_links: number;
    aggregate_links: number;
    roles: Record<string, number>;
    connected: number;
  };
}

export interface BlueprintDetail {
  blueprint: Blueprint;
  counts: { devices: number; connected: number; anomalies: number };
  devices: Device[];
  anomalies: Anomaly[];
  deployment_history: DeploymentRecord[];
  warnings: string[];
}

export interface ResourceItem {
  id: string;
  label: string;
  status: string | null;
  raw: Record<string, unknown>;
}

export interface TemplateItem {
  label: string;
  tags: string[];
  raw: Record<string, unknown>;
}

function qs(params: Record<string, string | undefined>): string {
  const search = new URLSearchParams();
  Object.entries(params).forEach(([key, value]) => {
    if (value !== undefined && value !== "") search.set(key, value);
  });
  const query = search.toString();
  return query ? `?${query}` : "";
}

export const networkApi = {
  dashboard: () => request<DashboardData>("/api/network/dashboard"),
  blueprints: () => request<ListResponse<Blueprint> & { configured: boolean }>("/api/network/blueprints"),
  blueprint: (id: string) => request<BlueprintDetail>(`/api/network/blueprints/${id}`),
  createBlueprint: (body: Record<string, unknown>) =>
    request<{ success: boolean; message: string; data: unknown }>("/api/network/blueprints", {
      method: "POST",
      body: JSON.stringify(body),
    }),
  deleteBlueprint: (id: string) =>
    request<{ success: boolean; message: string }>(`/api/network/blueprints/${id}`, {
      method: "DELETE",
      body: JSON.stringify({ confirm: true }),
    }),
  devices: (id: string) => request<ListResponse<Device>>(`/api/network/blueprints/${id}/devices`),
  onboard: (id: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/network/blueprints/${id}/onboard`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  topology: (id: string) => request<TopologyData>(`/api/network/blueprints/${id}/topology`),
  anomalies: (id: string, params: Record<string, string | undefined>) =>
    request<ListResponse<Anomaly>>(`/api/network/blueprints/${id}/anomalies${qs(params)}`),
  deployments: (id: string) =>
    request<{ items: DeploymentRecord[]; pending_changes_supported: boolean; note: string }>(
      `/api/network/blueprints/${id}/deployments`,
    ),
  deploy: (id: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/network/blueprints/${id}/deploy`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deviceProfiles: () => request<ListResponse<ResourceItem>>("/api/network/device-profiles"),
  importProfile: (id: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/network/blueprints/${id}/profiles/import`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  assignProfile: (id: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/network/blueprints/${id}/profiles/assign`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
};

export const configurationApi = {
  p2pLinks: (blueprintId: string) =>
    request<ListResponse<NetworkLink>>(`/api/configuration/blueprints/${blueprintId}/p2p-links`),
  createP2P: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/p2p-links`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteP2P: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/p2p-links`, {
      method: "DELETE",
      body: JSON.stringify({ ...body, confirm: true }),
    }),

  aggregateLinks: (blueprintId: string) =>
    request<ListResponse<NetworkLink>>(`/api/configuration/blueprints/${blueprintId}/aggregate-links`),
  createAggregate: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/aggregate-links`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteAggregate: (blueprintId: string, id: string) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/aggregate-links/${id}`, {
      method: "DELETE",
      body: JSON.stringify({ confirm: true }),
    }),

  resourcePools: (poolType: string) =>
    request<ListResponse<ResourceItem>>(`/api/configuration/resource-pools/${poolType}`),
  createResourcePool: (poolType: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/resource-pools/${poolType}`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteResourcePool: (poolType: string) =>
    request<{ success: boolean; message: string }>(`/api/configuration/resource-pools/${poolType}`, {
      method: "DELETE",
      body: JSON.stringify({ confirm: true }),
    }),

  resourceGroups: (blueprintId: string) =>
    request<ListResponse<ResourceItem>>(`/api/configuration/blueprints/${blueprintId}/resource-groups`),
  createResourceGroup: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/resource-groups`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteResourceGroup: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/resource-groups`, {
      method: "DELETE",
      body: JSON.stringify({ ...body, confirm: true }),
    }),

  allocations: (blueprintId: string) =>
    request<ListResponse<ResourceItem>>(`/api/configuration/blueprints/${blueprintId}/resource-allocations`),
  createAllocation: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/resource-allocations`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteAllocation: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/resource-allocations`, {
      method: "DELETE",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  allocatedResources: (blueprintId: string, params: Record<string, string | undefined>) =>
    request<ListResponse<ResourceItem>>(
      `/api/configuration/blueprints/${blueprintId}/allocated-resources${qs(params)}`,
    ),

  generators: (blueprintId: string) =>
    request<ListResponse<ResourceItem>>(`/api/configuration/blueprints/${blueprintId}/resource-generators`),
  createGenerator: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/resource-generators`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteGenerator: (blueprintId: string, id: string) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/resource-generators/${id}`, {
      method: "DELETE",
      body: JSON.stringify({ confirm: true }),
    }),

  templates: (blueprintId: string) =>
    request<ListResponse<TemplateItem>>(`/api/configuration/blueprints/${blueprintId}/config-templates`),
  template: (blueprintId: string, label: string) =>
    request<{ template: unknown; warnings: string[]; message: string }>(
      `/api/configuration/blueprints/${blueprintId}/config-templates/${encodeURIComponent(label)}`,
    ),
  createTemplate: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(`/api/configuration/blueprints/${blueprintId}/config-templates`, {
      method: "POST",
      body: JSON.stringify({ ...body, confirm: true }),
    }),
  deleteTemplate: (blueprintId: string, label: string) =>
    request<{ success: boolean; message: string }>(
      `/api/configuration/blueprints/${blueprintId}/config-templates/${encodeURIComponent(label)}`,
      { method: "DELETE", body: JSON.stringify({ confirm: true }) },
    ),
  assignTemplate: (blueprintId: string, body: Record<string, unknown>) =>
    request<{ success: boolean; message: string }>(
      `/api/configuration/blueprints/${blueprintId}/config-templates/assign`,
      { method: "POST", body: JSON.stringify({ ...body, confirm: true }) },
    ),
};

export const assistantApi = {
  status: () =>
    request<{ provider_configured: boolean; provider: string; model: string | null; fallback_available: boolean }>(
      "/api/assistant/status",
    ),
  chat: (body: { messages: Array<{ role: "user" | "assistant"; content: string }>; blueprint_id?: string }) =>
    request<{
      mode: "ai" | "fallback";
      reply: string;
      context: { blueprint?: { id: string; label: string; status: string }; configured?: boolean };
      warning: string | null;
    }>("/api/assistant/chat", { method: "POST", body: JSON.stringify(body) }),
};

export const adminApi = {
  roles: () =>
    request<{
      roles: Array<{ role: string; label: string; permissions: string[]; user_count: number }>;
      fixed_roles: boolean;
    }>("/api/admin/roles"),
  sessions: () =>
    request<{
      sessions: Array<{
        id: string;
        user_id: string;
        username: string | null;
        full_name: string | null;
        role: string | null;
        ip: string | null;
        user_agent: string | null;
        created_at: string;
        last_seen_at: string;
        idle_expires_at: string;
        absolute_expires_at: string;
        current: boolean;
      }>;
      total: number;
    }>("/api/admin/sessions"),
  revokeSession: (id: string) =>
    request<{ message: string; session_id: string }>(`/api/admin/sessions/${id}`, { method: "DELETE" }),
  applicationInfo: () =>
    request<{
      app_name: string;
      environment: string;
      session: Record<string, unknown>;
      login: Record<string, unknown>;
      password_policy: Record<string, unknown>;
      security: Record<string, boolean>;
    }>("/api/admin/application-info"),
};
