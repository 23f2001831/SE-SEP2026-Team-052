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

/*
 * Staying signed in. The access token lasts 30 minutes. When a call comes back
 * 401, swap the refresh token for a new pair once, then repeat the call. If
 * that fails too, sign out and go to the login page. Calls that arrive while a
 * refresh is running wait for the same one, because a refresh token works once.
 */
let refreshing: Promise<string> | null = null;

async function renewTokens(): Promise<string> {
  const refresh_token = localStorage.getItem("studio.refresh");
  if (!refresh_token) throw new Error("No refresh token");
  const { data } = await axios.post<TokenPair>(`${BASE}${API_PREFIX}/auth/refresh`, { refresh_token });
  setTokens(data.access_token, data.refresh_token);
  return data.access_token;
}

api.interceptors.response.use(undefined, async (error) => {
  const original = error.config;
  // A wrong password or a used-up refresh token is a real 401: don't try to renew those.
  const isSignInCall = ["/auth/login", "/auth/google", "/auth/register", "/auth/refresh", "/auth/logout"].includes(original?.url);
  if (DEMO_MODE || error.response?.status !== 401 || isSignInCall || original._retried) throw error;
  original._retried = true;
  try {
    refreshing ??= renewTokens().finally(() => (refreshing = null));
    original.headers.Authorization = `Bearer ${await refreshing}`;
    return api(original);
  } catch {
    clearTokens();
    window.location.assign("/login");
    throw error;
  }
});

/* ---------- types ---------- */
export interface User {
  id: string;
  email: string;
  role: string;
  workspace_id?: string | null;
  is_platform_admin?: boolean;
  workspace_name?: string | null;
  is_active?: boolean;
  guide_seen?: boolean; // false until they take or skip the welcome guide
  created_at: string;
}
export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}
/** A helping hand on a campaign, added by a Manager. */
export interface Helper {
  id: string;
  email: string;
  role: "creator" | "approver";
}
export interface Campaign {
  id: string;
  title: string;
  brief?: string | null;
  channels: string[];
  owner_id: string; // the main Creator
  owner_email?: string;
  approver_id?: string | null; // the main Approver; none on older campaigns
  approver_email?: string;
  helpers?: Helper[];
  assigned?: boolean; // whether you can open it; everyone sees the list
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
/** Sign in with the ID token Google's button gave us; works only for an existing account with that email. */
export async function googleLogin(credential: string) {
  const { data } = await api.post<TokenPair>("/auth/google", { credential });
  setTokens(data.access_token, data.refresh_token);
  return data;
}
/** Accept a workspace invite with its one-time token; signs the person in. */
export async function acceptInvite(payload: { token: string; password: string; name?: string }) {
  const { data } = await api.post<TokenPair>("/team/invites/accept", payload);
  setTokens(data.access_token, data.refresh_token);
  return data;
}
export async function me() {
  const { data } = await api.get<User>("/auth/me");
  return data;
}
/** Note that the welcome guide was taken or skipped, so it doesn't greet them again. */
export async function markGuideSeen() {
  const { data } = await api.post<User>("/auth/me/guide-seen");
  return data;
}
export function logout() {
  // Tell the API to cancel the refresh token too, then forget both tokens. Signing out never waits or fails.
  const refresh_token = localStorage.getItem("studio.refresh");
  if (refresh_token && !DEMO_MODE) void api.post("/auth/logout", { refresh_token }).catch(() => undefined);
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

/** The API takes ids in a request body as JSON numbers, so "3" is sent as 3. Demo mode's ids ("bk_1") stay as they are. */
export function wireId<T extends string | number | null | undefined>(id: T): T | number {
  return typeof id === "string" && /^\d+$/.test(id) ? Number(id) : id;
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
