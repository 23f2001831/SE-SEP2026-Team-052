import { api, type User } from "../../lib/api";

export interface PlatformOverview {
  workspaces: { active: number; suspended: number };
  users: { total: number; suspended: number };
  content_by_channel: { key: string; count: number }[];
  first_pass_approval_rate: number;
  regeneration_rate: number;
  brand_flag_rate: number;
  llm: { calls_30d: number; tokens_30d: number; avg_latency_ms: number; fallback_rate: number };
  publish_success_rate: number | null; // null until something has been published
  sample: boolean;
}
export interface PlatformUser extends User {
  name: string;
  status: "active" | "suspended";
  workspace_name: string;
}
export interface PlatformWorkspace {
  id: string;
  name: string;
  status: "active" | "suspended";
  plan: string;
  generation_quota: number;
  generations_used: number;
  members: number;
  campaigns: number;
  created_at: string;
}
export interface AuditRow {
  id: string;
  at: string;
  actor: string;
  verb: string;
  workspace: string;
  subject: string;
  from_status: string | null;
  to_status: string | null;
}
export interface Health {
  providers: { name: string; model: string; status: string; latency_ms: number; calls_24h: number; failures_24h: number }[];
  scheduler: { status: string; last_run: string | null; due_now: number; next_post: string | null };
  publisher: { name: string; status: string; attempts_30d: number; success_rate: number | null };
  sample: boolean;
}

export const getOverview = async () => (await api.get<PlatformOverview>("/platform/overview")).data;
export const listUsers = async () => (await api.get<PlatformUser[]>("/platform/users")).data;
export const setUserStatus = async (id: string, status: "active" | "suspended") =>
  (await api.post<PlatformUser>(`/platform/users/${id}/status`, { status })).data;
export const listWorkspaces = async () => (await api.get<PlatformWorkspace[]>("/platform/workspaces")).data;
export const updateWorkspace = async (id: string, body: { status?: string; generation_quota?: number }) =>
  (await api.patch<PlatformWorkspace>(`/platform/workspaces/${id}`, body)).data;
export const listAudit = async () => (await api.get<AuditRow[]>("/platform/audit")).data;
export const getHealth = async () => (await api.get<Health>("/platform/health")).data;

/** Builds a CSV in the browser and hands it to the viewer as a download. */
export function downloadCsv(name: string, rows: (string | number)[][]) {
  const esc = (v: string | number) => {
    const s = String(v);
    return /[",\n]/.test(s) ? `"${s.replace(/"/g, '""')}"` : s;
  };
  const blob = new Blob([rows.map((r) => r.map(esc).join(",")).join("\n")], { type: "text/csv" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
