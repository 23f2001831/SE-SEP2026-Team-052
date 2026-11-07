import axios from "axios";
import { DEMO_MODE } from "../demo/config";
import { demoAdapter } from "../demo/adapter";

const BASE = (import.meta.env.VITE_API_BASE as string) || "http://localhost:8000";
export const API_PREFIX = "/api/v1";

export const api = axios.create({
  baseURL: DEMO_MODE ? API_PREFIX : `${BASE}${API_PREFIX}`,
  headers: { "Content-Type": "application/json" },
  // Demo mode answers every call in the browser; no backend needed.
  ...(DEMO_MODE ? { adapter: demoAdapter } : {}),
});

function getAccess() {
  return localStorage.getItem("studio.access") || "";
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem("studio.access", access);
  localStorage.setItem("studio.refresh", refresh);
}
export function clearTokens() {
  localStorage.removeItem("studio.access");
  localStorage.removeItem("studio.refresh");
}

api.interceptors.request.use((config) => {
  const t = getAccess();
  if (t) config.headers.Authorization = `Bearer ${t}`;
  return config;
});

/* ---------- types ---------- */
export interface User {
  id: string;
  email: string;
  role: string;
  workspace_id?: string | null;
  is_platform_admin?: boolean;
  is_active?: boolean;
  created_at: string;
}
export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}
export interface Campaign {
  id: string;
  title: string;
  brief?: string | null;
  channels: string[];
  owner_id: string;
  created_at: string;
}
export interface Piece {
  id: string;
  campaign_id: string;
  channel: string;
  status: string;
  body_preview?: string | null;
  scheduled_at?: string | null;
  created_at: string;
}

/* ---------- auth ---------- */
export async function register(payload: { email: string; password: string; role?: string }) {
  const { data } = await api.post<TokenPair>("/auth/register", payload);
  setTokens(data.access_token, data.refresh_token);
  return data;
}
export async function login(email: string, password: string) {
  const { data } = await api.post<TokenPair>("/auth/login", { email, password });
  setTokens(data.access_token, data.refresh_token);
  return data;
}
export async function me() {
  const { data } = await api.get<User>("/auth/me");
  return data;
}
export function logout() {
  clearTokens();
}

/* ---------- campaigns & content (stub data) ---------- */
export async function listCampaigns() {
  const { data } = await api.get<Campaign[]>("/campaigns");
  return data;
}
export async function listContent(params?: { campaign_id?: string; status?: string }) {
  const { data } = await api.get<Piece[]>("/content", { params });
  return data;
}

export async function health() {
  const { data } = await axios.get(`${BASE}/health`);
  return data as { status: string };
}

export function errMsg(e: unknown): string {
  if (axios.isAxiosError(e)) {
    const d = e.response?.data as { detail?: unknown } | undefined;
    if (typeof d?.detail === "string") return d.detail;
    if (Array.isArray(d?.detail)) {
      return d.detail.map((x: { msg?: string }) => x.msg || "Invalid input").join("; ");
    }
    return e.message;
  }
  return e instanceof Error ? e.message : "Something went wrong";
}
