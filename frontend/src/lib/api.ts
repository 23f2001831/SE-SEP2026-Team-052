import axios, { AxiosError, AxiosRequestConfig } from "axios";

const BASE = (import.meta.env.VITE_API_BASE as string) || "http://localhost:8000";
export const API_PREFIX = "/api/v1";

export const api = axios.create({
  baseURL: `${BASE}${API_PREFIX}`,
  headers: { "Content-Type": "application/json" },
});

function getAccess() {
  return localStorage.getItem("studio.access") || "";
}
function getRefresh() {
  return localStorage.getItem("studio.refresh") || "";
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

let refreshing: Promise<string | null> | null = null;

api.interceptors.response.use(
  (r) => r,
  async (error: AxiosError) => {
    const original = error.config as (AxiosRequestConfig & { _retried?: boolean }) | undefined;
    if (error.response?.status === 401 && original && !original._retried) {
      original._retried = true;
      try {
        if (!refreshing) {
          refreshing = (async () => {
            const rt = getRefresh();
            if (!rt) return null;
            const res = await axios.post(`${BASE}${API_PREFIX}/auth/refresh`, {
              refresh_token: rt,
            });
            const access = (res.data as { access_token: string }).access_token;
            localStorage.setItem("studio.access", access);
            return access;
          })().finally(() => {
            refreshing = null;
          });
        }
        const access = await refreshing;
        if (access && original.headers) {
          (original.headers as Record<string, string>).Authorization = `Bearer ${access}`;
        } else if (access) {
          original.headers = { Authorization: `Bearer ${access}` } as never;
        }
        return api.request(original);
      } catch {
        clearTokens();
      }
    }
    throw error;
  }
);

/* ---------- types ---------- */
export interface User {
  id: string;
  email: string;
  role: string;
  created_at: string;
}
export interface TokenPair {
  access_token: string;
  refresh_token: string;
  token_type: string;
  user: User;
}
export interface BrandKit {
  id: string;
  name: string;
  tone?: string | null;
  banned_words: string[];
  glossary: Record<string, unknown>;
  hashtags: string[];
  cta_style?: string | null;
  created_by: string;
  created_at: string;
}
export interface Campaign {
  id: string;
  title: string;
  brief?: string | null;
  objectives?: string | null;
  channels: string[];
  brand_kit_id?: string | null;
  context: Record<string, unknown>;
  owner_id: string;
  created_at: string;
}
export interface ChatMessage {
  id: string;
  campaign_id: string;
  role: string;
  content: string;
  created_at: string;
}
export interface Piece {
  id: string;
  campaign_id: string;
  channel: string;
  status: string;
  current_version_id?: string | null;
  scheduled_at?: string | null;
  created_at: string;
  updated_at: string;
  body_preview?: string | null;
  flag_count?: number;
}
export interface Flag {
  code: string;
  severity: "error" | "warn";
  message: string;
  fix: string;
}
export interface CoreMessage {
  text?: string;
  headline?: string;
  key_points?: string[];
  facts?: string[];
  audience?: string;
  cta?: string;
}
export interface Job {
  id: string;
  status: "queued" | "running" | "done" | "failed";
  steps: Record<string, string>;
  result?: { core_message: CoreMessage; piece_ids: string[] } | null;
  error?: string | null;
}
export interface Version {
  id: string;
  piece_id: string;
  version_number: number;
  body: string;
  core_message?: Record<string, unknown> | null;
  grounding?: Record<string, unknown> | null;
  created_by?: string | null;
  created_at: string;
}
export interface ReviewComment {
  id: string;
  piece_id: string;
  author_id: string;
  body: string;
  created_at: string;
}
export interface PieceDetail extends Piece {
  versions: Version[];
  comments: ReviewComment[];
  audit: AuditEntry[];
}
export interface AuditEntry {
  id: string;
  piece_id?: string | null;
  campaign_id?: string | null;
  actor_id?: string | null;
  from_status?: string | null;
  to_status: string;
  comment?: string | null;
  created_at: string;
}
export interface LLMHealth {
  mode: string;
  tiers: { provider: string; model: string; cooling: boolean; healthy: boolean }[];
}
export interface LLMCall {
  id: string;
  provider: string;
  model: string;
  tokens: number;
  latency_ms: number;
  fallback_used: boolean;
  campaign_id?: string | null;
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

/* ---------- brand kits ---------- */
export async function listBrandKits() {
  const { data } = await api.get<BrandKit[]>("/brandkits");
  return data;
}
export async function createBrandKit(payload: Partial<BrandKit> & { name: string }) {
  const { data } = await api.post<BrandKit>("/brandkits", payload);
  return data;
}
export async function updateBrandKit(id: string, payload: Partial<BrandKit>) {
  const { data } = await api.put<BrandKit>(`/brandkits/${id}`, payload);
  return data;
}
export async function deleteBrandKit(id: string) {
  await api.delete(`/brandkits/${id}`);
}

/* ---------- campaigns ---------- */
export async function listCampaigns() {
  const { data } = await api.get<Campaign[]>("/campaigns");
  return data;
}
export async function createCampaign(payload: {
  title: string;
  brief?: string;
  objectives?: string;
  channels: string[];
  brand_kit_id?: string | null;
}) {
  const { data } = await api.post<Campaign>("/campaigns", payload);
  return data;
}
export async function getCampaign(id: string) {
  const { data } = await api.get<Campaign>(`/campaigns/${id}`);
  return data;
}
export async function deleteCampaign(id: string) {
  await api.delete(`/campaigns/${id}`);
}
export async function chatCampaign(id: string, message: string, source_material?: string) {
  const { data } = await api.post<{ reply: string; core_message: Record<string, unknown>; pieces: { id: string; channel: string; status: string }[] }>(
    `/campaigns/${id}/chat`,
    { message, source_material: source_material || undefined }
  );
  return data;
}
export async function campaignMessages(id: string) {
  const { data } = await api.get<ChatMessage[]>(`/campaigns/${id}/messages`);
  return data;
}
export async function startGeneration(id: string, channels?: string[]) {
  const { data } = await api.post<Job>(`/campaigns/${id}/generate/jobs`, { channels: channels || undefined });
  return data;
}
export async function getJob(id: string) {
  const { data } = await api.get<Job>(`/jobs/${id}`);
  return data;
}
export async function generateCampaign(id: string, channels?: string[]) {
  const { data } = await api.post<{ core_message: Record<string, unknown>; pieces: Piece[] }>(
    `/campaigns/${id}/generate`,
    { channels: channels || undefined }
  );
  return data;
}

/* ---------- content ---------- */
export async function listContent(params?: { campaign_id?: string; status?: string; channel?: string }) {
  const { data } = await api.get<Piece[]>("/content", { params });
  return data;
}
export async function getContent(id: string) {
  const { data } = await api.get<PieceDetail>(`/content/${id}`);
  return data;
}
export async function regenerateContent(id: string, feedback?: string) {
  const { data } = await api.post<PieceDetail>(`/content/${id}/regenerate`, {
    feedback: feedback || undefined,
  });
  return data;
}

export interface Visual {
  gradient: number;
  text: string;
}
export async function selectOption(id: string, payload: { index?: number; visual?: Partial<Visual> }) {
  const { data } = await api.post<PieceDetail>(`/content/${id}/select`, payload);
  return data;
}

export async function tweakContent(id: string, instruction: string) {
  const { data } = await api.post<PieceDetail>(`/content/${id}/tweak`, { instruction });
  return data;
}
export async function editContentBody(id: string, body: string) {
  const { data } = await api.post<PieceDetail>(`/content/${id}/select`, { body });
  return data;
}
export async function downloadVisual(id: string) {
  const { data, headers } = await api.get<Blob>(`/content/${id}/visual.png`, { responseType: "blob" });
  const name = /filename="([^"]+)"/.exec(String(headers["content-disposition"] || ""))?.[1] || "visual.png";
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/* ---------- review ---------- */
export async function submitReview(id: string) {
  const { data } = await api.post<Piece>(`/review/${id}/submit`);
  return data;
}
export async function approveReview(id: string) {
  const { data } = await api.post<Piece>(`/review/${id}/approve`);
  return data;
}
export async function rejectReview(id: string) {
  const { data } = await api.post<Piece>(`/review/${id}/reject`);
  return data;
}
export async function requestChanges(id: string, comment: string) {
  const { data } = await api.post<Piece>(`/review/${id}/request-changes`, { comment });
  return data;
}
export async function addComment(id: string, body: string) {
  const { data } = await api.post<ReviewComment>(`/review/${id}/comments`, { body });
  return data;
}
export async function listComments(id: string) {
  const { data } = await api.get<ReviewComment[]>(`/review/${id}/comments`);
  return data;
}

/* ---------- schedule ---------- */
export async function schedulePiece(id: string, scheduled_at: string) {
  const { data } = await api.post<Piece>(`/schedule/${id}`, { scheduled_at });
  return data;
}
export async function cancelSchedule(id: string) {
  const { data } = await api.post<Piece>(`/schedule/${id}/cancel`);
  return data;
}
export async function listScheduled() {
  const { data } = await api.get<Piece[]>("/schedule");
  return data;
}

/* ---------- audit / admin ---------- */
export async function listAudit(params?: { piece_id?: string; campaign_id?: string }) {
  const { data } = await api.get<AuditEntry[]>("/audit", { params });
  return data;
}
export async function llmHealth() {
  const { data } = await api.get<LLMHealth>("/admin/llm-health");
  return data;
}
export async function llmCalls(limit = 100) {
  const { data } = await api.get<LLMCall[]>("/admin/llm-calls", { params: { limit } });
  return data;
}
export async function health() {
  const { data } = await axios.get(`${BASE}/health`);
  return data as { status: string };
}

/* ---------- team & organisation ---------- */
export interface Teammate {
  id: string;
  email: string;
  role: string;
  created_at: string;
  campaigns_count: number;
  pieces_count: number;
  reviews_count: number;
}

export interface PostToReview {
  id: string;
  campaign_id: string;
  campaign_title: string;
  channel: string;
  status: string;
  body_snippet: string;
  version_number: number;
  created_by_email: string;
  updated_at?: string;
}

export interface TeamActivity {
  id: string;
  actor_email: string;
  actor_role: string;
  action_type: string;
  channel?: string | null;
  campaign_title?: string | null;
  piece_id?: string | null;
  comment?: string | null;
  created_at: string;
}

export interface TeamOverview {
  organisation_name: string;
  total_members: number;
  roles: Record<string, number>;
  active_campaigns: number;
  posts_in_review: number;
  posts_changes_requested: number;
  posts_approved: number;
  posts_scheduled: number;
  posts_published: number;
}

export async function getTeamOverview() {
  const { data } = await api.get<TeamOverview>("/team/overview");
  return data;
}
export async function listTeammates() {
  const { data } = await api.get<Teammate[]>("/team/members");
  return data;
}
export async function addTeammate(payload: { email: string; role: string; password?: string }) {
  const { data } = await api.post<Teammate>("/team/members", payload);
  return data;
}
export async function updateTeammateRole(id: string, role: string) {
  const { data } = await api.patch<Teammate>(`/team/members/${id}`, { role });
  return data;
}
export async function listPostsToReview() {
  const { data } = await api.get<PostToReview[]>("/team/posts-to-review");
  return data;
}
export async function listTeamActivity(limit = 30) {
  const { data } = await api.get<TeamActivity[]>("/team/activity", { params: { limit } });
  return data;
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

/* ---------- insights ---------- */
export interface Notification {
  id: string;
  message: string;
  kind: string;
  piece_id?: string | null;
  campaign_id?: string | null;
  created_at: string;
}
export async function listNotifications() {
  const { data } = await api.get<Notification[]>("/notifications");
  return data;
}
export interface AnalyticsSummary {
  pieces: number;
  by_status: Record<string, number>;
  by_channel: Record<string, number>;
  approval_rate: number | null;
  decisions: Record<string, number>;
  avg_hours_to_approval: number | null;
  engagement: {
    total_impressions: number;
    total_clicks: number;
    by_channel: Record<string, { posts: number; impressions: number; likes: number; clicks: number }>;
    top_posts: { piece_id: string; channel: string; impressions: number; likes: number; clicks: number }[];
    note: string;
  };
  llm: { calls: number; avg_latency_ms: number; fallback_rate: number; tokens: number } | null;
}
export async function analyticsSummary() {
  const { data } = await api.get<AnalyticsSummary>("/analytics/summary");
  return data;
}
