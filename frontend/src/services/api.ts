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

export type PeriodName = "30d" | "90d" | "12m" | "all";

export interface Period {
  date_from: string;
  date_to: string;
  days: number;
  data_from: string;
  data_to: string;
}

export interface KpiValues {
  total_revenue: number;
  total_orders: number;
  active_customers: number;
  avg_order_value: number;
  items_sold: number;
  cancellation_rate: number;
}

export interface Insight {
  severity: "good" | "warning" | "critical";
  type: string;
  message: string;
}

export interface KpiResponse {
  is_simulated: boolean;
  currency: string;
  period: Period;
  kpis: KpiValues;
  previous: KpiValues | null;
  change_pct: Record<"total_revenue" | "total_orders" | "active_customers" | "avg_order_value", number | null>;
  insights: Insight[];
}

export interface SalesResponse {
  is_simulated: boolean;
  currency: string;
  period: Period;
  granularity: "day" | "week" | "month";
  series: { period: string; revenue: number; orders: number; partial: boolean }[];
  by_category: { category: string; revenue: number; orders: number; items: number; revenue_share: number }[];
  by_payment_method: { payment_method: string; orders: number }[];
  by_order_status: { order_status: string; orders: number }[];
}

export interface Customer {
  customer_id: string;
  customer_since: string | null;
  first_order_date: string | null;
  last_order_date: string | null;
  recency: number | null;
  frequency: number | null;
  monetary: number | null;
  avg_order_value: number | null;
  tenure_days: number | null;
  cancellation_rate: number | null;
  r_score: number | null;
  f_score: number | null;
  m_score: number | null;
  customer_segment: string | null;
  churn_score: number | null;
  risk_level: "low" | "medium" | "high" | null;
}

export interface Segment {
  segment: string;
  description: string;
  customers: number;
  customer_share: number;
  revenue_share: number;
  avg_recency: number;
  avg_frequency: number;
  avg_monetary: number;
}

export interface RfmSummary {
  is_simulated: boolean;
  snapshot_date: string | null;
  customers: number;
  averages: { recency: number; frequency: number; monetary: number } | null;
  segments: Segment[];
  churn: {
    scored_customers: number;
    high_risk: number;
    medium_risk: number;
    low_risk: number;
    distribution: { from: number; to: number; customers: number }[];
  } | null;
  churn_model_version: number | null;
}

export interface ModelScores {
  precision: number;
  recall: number;
  f1: number;
  f1_macro?: number;
  accuracy: number;
  balanced_accuracy?: number;
  roc_auc?: number;
  pr_auc?: number;
}

export interface ChurnModel {
  model_run_id: number;
  version: number;
  algorithm: string;
  horizon_days: number | null;
  cutoff_date: string | null;
  n_customers: number;
  churn_rate: number | null;
  metrics: {
    evaluation: string;
    train_customers: number;
    test_customers: number;
    selection_metric?: string;
    test_churn_rate?: number;
    baseline_recency_rule: ModelScores;
    baseline_everyone_churns?: ModelScores;
    models: Record<string, ModelScores>;
    selected_model: string;
  };
  feature_importance: { feature: string; importance: number }[] | null;
  created_at: string;
  target_definition: string;
}

export interface CustomerQuery {
  page?: number;
  page_size?: number;
  segment?: string;
  min_churn_score?: number;
  search?: string;
  sort?: string;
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
  kpis: (period: PeriodName) => request<KpiResponse>(`/dashboard/kpis?period=${period}`),
  sales: (period: PeriodName, granularity: "day" | "week" | "month") =>
    request<SalesResponse>(`/dashboard/sales?period=${period}&granularity=${granularity}`),
  rfm: () => request<RfmSummary>("/customers/rfm"),
  customers: (q: CustomerQuery) => {
    const params = new URLSearchParams();
    Object.entries(q).forEach(([k, v]) => v !== undefined && v !== "" && params.set(k, String(v)));
    return request<Page<Customer> & { is_simulated: boolean }>(`/customers?${params}`);
  },
  churnModel: () => request<ChurnModel>("/customers/churn/model"),
  trainChurn: () => request<ChurnModel>("/customers/churn/train", { method: "POST" }),
};

