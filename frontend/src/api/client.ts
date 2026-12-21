export type Role = "SUPER_ADMIN" | "ADMIN" | "NETWORK_OPERATOR" | "VIEWER";

export interface User {
  id: string;
  full_name: string;
  username: string;
  email: string;
  role: Role;
  is_active: boolean;
  must_change_password: boolean;
  created_at: string;
  last_login_at: string | null;
}

export interface Profile extends User {
  permissions: string[];
  csrf_token?: string | null;
}

export interface ToolSpec {
  name: string;
  description: string;
  category: "read" | "write" | "deploy" | "onboard";
  required_permission: string | null;
  actions: string[];
  allowed_actions: string[];
  allowed: boolean;
  schema: {
    type: string;
    properties: Record<string, any>;
    required: string[];
  };
}

export interface AuditEntry {
  id: string;
  created_at: string;
  user_id: string | null;
  username: string | null;
  event: string;
  ip: string | null;
  user_agent: string | null;
  details: Record<string, unknown> | null;
}

export class ApiError extends Error {
  status: number;
  detail: unknown;
  errors: string[];

  constructor(status: number, detail: unknown) {
    const message =
      typeof detail === "string"
        ? detail
        : detail && typeof detail === "object" && "message" in detail
          ? String((detail as { message: unknown }).message)
          : `Request failed (${status})`;
    super(message);
    this.status = status;
    this.detail = detail;
    this.errors =
      detail && typeof detail === "object" && "errors" in detail
        ? ((detail as { errors: string[] }).errors ?? [])
        : [];
  }
}

const UNSAFE_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

function readCookie(name: string): string | null {
  const match = document.cookie.match(new RegExp(`(?:^|; )${name}=([^;]*)`));
  return match ? decodeURIComponent(match[1]) : null;
}

export function sessionCsrf(): string | null {
  return readCookie("apstra_csrf");
}

export function preCsrf(): string | null {
  return readCookie("apstra_csrf_pre");
}

export async function ensurePreCsrf(): Promise<string | null> {
  try {
    const response = await fetch("/api/auth/csrf", { credentials: "include" });
    if (response.ok) {
      const data = await response.json();
      return data.csrf_token as string;
    }
  } catch {
    // ignore
  }
  return preCsrf();
}

export async function request<T>(path: string, options: RequestInit = {}): Promise<T> {
  const method = (options.method ?? "GET").toUpperCase();
  const headers = new Headers(options.headers ?? {});
  if (options.body && !headers.has("Content-Type")) {
    headers.set("Content-Type", "application/json");
  }
  if (UNSAFE_METHODS.has(method) && !headers.has("X-CSRF-Token")) {
    const token = sessionCsrf();
    if (token) headers.set("X-CSRF-Token", token);
  }

  let response: Response;
  try {
    response = await fetch(path, {
      ...options,
      method,
      headers,
      credentials: "include",
    });
  } catch {
    throw new ApiError(0, "Unable to reach the server. Check your connection.");
  }

  let payload: unknown = null;
  const text = await response.text();
  if (text) {
    try {
      payload = JSON.parse(text);
    } catch {
      payload = text;
    }
  }

  if (!response.ok) {
    const detail =
      payload && typeof payload === "object" && "detail" in payload
        ? (payload as { detail: unknown }).detail
        : payload;
    if (response.status === 401 && !path.startsWith("/api/auth/login")) {
      window.dispatchEvent(new CustomEvent("auth:unauthorized"));
    }
    throw new ApiError(response.status, detail);
  }

  return payload as T;
}

export const authApi = {
  async csrf() {
    return ensurePreCsrf();
  },
  setupStatus: () =>
    request<{ required: boolean; bootstrapped: boolean; csrf_token: string | null }>("/api/setup/status"),
  setup: (body: { full_name: string; username: string; email: string; password: string }, csrf: string) =>
    request<{ message: string; csrf_token: string }>("/api/setup", {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "X-CSRF-Token": csrf },
    }),
  login: (body: { username_or_email: string; password: string; remember_me: boolean }, csrf: string) =>
    request<Profile>("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(body),
      headers: { "X-CSRF-Token": csrf },
    }),
  me: () => request<Profile>("/api/auth/me"),
  logout: () => request<{ message: string }>("/api/auth/logout", { method: "POST" }),
  changePassword: (body: { current_password: string; new_password: string }) =>
    request<{ message: string }>("/api/auth/change-password", {
      method: "POST",
      body: JSON.stringify(body),
    }),
};

export const usersApi = {
  list: (params: Record<string, string>) => {
    const query = new URLSearchParams(params).toString();
    return request<{ users: User[]; total: number; page: number; page_size: number }>(
      `/api/users${query ? `?${query}` : ""}`,
    );
  },
  create: (body: Record<string, unknown>) =>
    request<User>("/api/users", { method: "POST", body: JSON.stringify(body) }),
  update: (id: string, body: Record<string, unknown>) =>
    request<User>(`/api/users/${id}`, { method: "PATCH", body: JSON.stringify(body) }),
  resetPassword: (id: string, new_password?: string) =>
    request<{ message: string; temporary_password: string }>(`/api/users/${id}/reset-password`, {
      method: "POST",
      body: JSON.stringify({ new_password: new_password || null }),
    }),
  enable: (id: string) => request<User>(`/api/users/${id}/enable`, { method: "POST" }),
  disable: (id: string) => request<User>(`/api/users/${id}/disable`, { method: "POST" }),
  remove: (id: string) => request<{ message: string }>(`/api/users/${id}`, { method: "DELETE" }),
};

export const toolsApi = {
  list: () => request<{ tools: ToolSpec[] }>("/api/tools"),
  run: (name: string, args: Record<string, unknown>) =>
    request<{ success: boolean; tool: string; result: unknown }>(`/api/tools/${name}`, {
      method: "POST",
      body: JSON.stringify({ args }),
    }),
};

export const settingsApi = {
  getApstra: () =>
    request<{ server: string; port: number; username: string; verify_tls: boolean; has_password: boolean }>(
      "/api/settings/apstra",
    ),
  saveApstra: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>("/api/settings/apstra", { method: "PUT", body: JSON.stringify(body) }),
  testApstra: () => request<{ success: boolean; message: string }>("/api/settings/apstra/test", { method: "POST" }),
  getAi: () =>
    request<{ provider: string; base_url: string; model: string; has_api_key: boolean }>("/api/settings/ai"),
  saveAi: (body: Record<string, unknown>) =>
    request<Record<string, unknown>>("/api/settings/ai", { method: "PUT", body: JSON.stringify(body) }),
};

export const auditApi = {
  list: (params: Record<string, string>) => {
    const query = new URLSearchParams(params).toString();
    return request<{ entries: AuditEntry[]; total: number; page: number; page_size: number }>(
      `/api/audit${query ? `?${query}` : ""}`,
    );
  },
};
