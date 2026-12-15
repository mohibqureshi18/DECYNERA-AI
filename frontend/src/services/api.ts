const BASE_URL = import.meta.env.VITE_API_BASE_URL ?? "";
const TOKEN_KEY = "decynera.token";

export type Role = "owner" | "manager" | "member";

export interface HealthResponse {
  status: "ok" | "degraded";
  app: string;
  version: string;
  environment: string;
  mock_mode: boolean;
  database: "up" | "down";
}

export interface User {
  user_id: number;
  tenant_id: number;
  organization_name: string | null;
  name: string;
  email: string;
  role: Role;
}

export interface LoginResponse {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  user: User;
}

export interface UploadReport {
  rows_received?: number;
  rows_loaded?: number;
  rows_rejected?: number;
  column_mapping?: Record<string, string>;
  unmapped_columns?: string[];
  missing_values?: Record<string, number>;
  invalid_values?: Record<string, number>;
  duplicate_rows?: number;
  rejection_reasons?: Record<string, number>;
  rejected_sample?: { row: number; reasons: string[] }[];
  warnings?: string[];
  date_range?: { from: string; to: string };
  missing_required_columns?: string[];
}

export interface Upload {
  upload_id: string;
  filename: string;
  file_type: string;
  status: "processing" | "completed" | "failed";
  rows_received: number;
  rows_loaded: number;
  rows_rejected: number;
  customers_updated?: number;
  error_message?: string | null;
  report?: UploadReport | null;
  created_at: string;
}

export interface Page<T> {
  items: T[];
  meta: { page: number; page_size: number; total: number };
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message);
  }
}

export const tokenStore = {
  get: () => localStorage.getItem(TOKEN_KEY),
  set: (t: string) => localStorage.setItem(TOKEN_KEY, t),
  clear: () => localStorage.removeItem(TOKEN_KEY),
};

let onUnauthorized: (() => void) | null = null;
export const setUnauthorizedHandler = (fn: () => void) => (onUnauthorized = fn);

export async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  const token = tokenStore.get();
  if (token) headers.set("Authorization", `Bearer ${token}`);

  const res = await fetch(`${BASE_URL}/api${path}`, { ...init, headers });
  if (res.status === 204) return undefined as T;
  const body = await res.json().catch(() => null);
  if (!res.ok) {
    if (res.status === 401 && token) onUnauthorized?.();
    const err = body?.error;
    throw new ApiError(res.status, err?.code ?? "error", err?.message ?? `Request failed (${res.status})`);
  }
  return body as T;
}

export const api = {
  health: () => request<HealthResponse>("/health"),
  login: (email: string, password: string) =>
    request<LoginResponse>("/auth/login", { method: "POST", body: JSON.stringify({ email, password }) }),
  me: () => request<User>("/auth/me"),
  uploadData: (file: File) => {
    const form = new FormData();
    form.append("file", file);
    return request<Upload>("/data/upload", { method: "POST", body: form });
  },
  listUploads: (page = 1, pageSize = 10) => request<Page<Upload>>(`/data/uploads?page=${page}&page_size=${pageSize}`),
  getUpload: (id: string) => request<Upload>(`/data/uploads/${id}`),
};

