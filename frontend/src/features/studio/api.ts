import { api, wireId } from "../../lib/api";

export type Channel = "blog" | "linkedin" | "facebook" | "instagram";
export const CHANNELS: Channel[] = ["blog", "linkedin", "facebook", "instagram"];

export interface BrandKit {
  id: string;
  name: string;
  tone: string;
  hashtags: string[];
  banned_words: string[];
  palette: string[];
  cta_style: string;
}
export interface CoreMessage {
  headline: string;
  key_points: string[];
  audience: string;
  cta: string;
}
export interface Version {
  number: number;
  body: string;
  note: string;
  created_by: string | null;
  created_at: string;
}
export interface Comment {
  id: string;
  version: number;
  author: string | null;
  body: string;
  suggestion?: string | null; // a reviewer's suggested edit: the whole new text
  applied_in?: number | null; // the version that applied it
  at: string;
}
export interface Decision {
  action: "approve" | "request_changes" | "reject";
  status: string;
  reason: string;
  by: string;
  at: string;
  version: number;
}
export interface BrandFlag {
  kind: string;
  message: string;
}
/** The writer-critic loop's verdict on one draft: the critic's 1-5 scores plus the code checks. */
export interface Scorecard {
  provider: string; // "fake" when no model scored it
  model: string;
  scores: Record<string, number> | null; // null when only the code checks ran
  score: number | null; // out of 100
  passed: boolean;
  fix: string[];
  flags: BrandFlag[];
  notes: string;
}
export interface AiRound {
  round: number;
  writer: { provider: string; model: string; text: string };
  critic: Scorecard;
}
/** One click of "write with AI": up to three rounds of write, check and critique. */
export interface AiRun {
  run: number;
  feedback: string;
  rounds: AiRound[];
  kept_round: number | null;
  version: number | null;
  passed: boolean;
  stopped: "passed" | "max_rounds" | "offline" | "quota";
  created_at: string;
}
export interface AiDraftResult {
  post: PieceDetail;
  run: AiRun;
  notice: string | null; // set when the offline writer stood in for the AI
}
export interface PieceDetail {
  id: string;
  campaign_id: string;
  campaign_title: string;
  channel: Channel;
  status: string;
  author: string | null;
  body: string;
  current_version: number;
  options: string[];
  selected_option: number | null;
  versions: Version[];
  comments: Comment[];
  history: Decision[];
  flags: BrandFlag[];
  scorecard?: Scorecard | null; // the critic's verdict on the current version, if the loop wrote it
  ai_notice?: string | null; // set when this request's text came from the offline writer
  image_url?: string | null;
  publish_targets?: string[] | null;
  submitted_at: string;
  scheduled_at: string | null;
}
export type BriefField = "brief" | "objectives" | "audience" | "offer" | "cta";
/** A brief field the copilot suggests filling from what was said in the chat. */
export interface BriefSuggestion {
  field: BriefField;
  value: string;
}
export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  suggestions?: BriefSuggestion[];
  at: string;
}
export interface BriefCheck {
  ready: boolean; // true when generation has everything it needs
  missing: string[];
  messages: string[];
}
export interface CampaignDetail {
  id: string;
  title: string;
  brief: string;
  objectives: string;
  audience: string;
  offer: string;
  cta: string;
  channels: Channel[];
  owner_id: string;
  owner_email: string;
  notes?: string; // the Manager's notes for the Creator
  brand_kit: BrandKit | null;
  core_message: CoreMessage | null;
  chat: ChatMessage[];
  pinned: string[];
  can_edit: boolean;
  brief_check?: BriefCheck; // the real API sends it; demo mode doesn't
  pieces: PieceDetail[];
  ai_notice?: string | null; // set when generation fell back to the offline writer
  created_at: string;
}
export interface NewCampaign {
  title: string;
  brief: string;
  objectives: string;
  audience: string;
  offer: string; // generation needs it, with the brief, audience and CTA
  cta: string;
  channels: Channel[];
  brand_kit_id: string | null;
  // Set by the Manager who briefs the campaign:
  creator_id?: string | null; // who drafts the posts
  notes?: string; // notes for that Creator
  constraints?: string[]; // lines every draft must keep (they start as the pinned context)
}

export const listBrandKits = async () => (await api.get<BrandKit[]>("/brand-kits")).data;
export const createCampaign = async (body: NewCampaign) =>
  (await api.post<CampaignDetail>("/campaigns", { ...body, brand_kit_id: wireId(body.brand_kit_id), creator_id: wireId(body.creator_id) })).data;
export const getCampaign = async (id: string) => (await api.get<CampaignDetail>(`/campaigns/${id}`)).data;
export const generate = async (id: string) => (await api.post<CampaignDetail>(`/campaigns/${id}/generate`)).data;
// Editing sends only the fields that changed; the API answers with the whole campaign.
export type BriefFields = Pick<NewCampaign, "title" | "brief" | "objectives" | "audience" | "offer" | "cta" | "channels">;
/** What only a Manager changes: who drafts the campaign and the notes for them. */
export type ManagerFields = { creator_id?: string; notes?: string };
export const updateCampaign = async (id: string, changes: Partial<BriefFields> & ManagerFields) =>
  (await api.patch<CampaignDetail>(`/campaigns/${id}`, { ...changes, creator_id: wireId(changes.creator_id) })).data;
export const deleteCampaign = async (id: string) => {
  await api.delete(`/campaigns/${id}`);
};

// Chat and pins answer with only what changed, so the copilot panel reloads the campaign afterwards.
export const chat = async (id: string, message: string) => (await api.post(`/campaigns/${id}/chat`, { message })).data;
export const addPin = async (id: string, text: string) => (await api.post(`/campaigns/${id}/pins`, { text })).data;
export const removePin = async (id: string, position: number) =>
  (await api.delete(`/campaigns/${id}/pins/${position}`)).data;

export const selectOption = async (id: string, option: number) => (await api.post<PieceDetail>(`/pieces/${id}/select`, { option })).data;
export const editPiece = async (id: string, body: string) => (await api.post<PieceDetail>(`/pieces/${id}/edit`, { body })).data;
export const refinePiece = async (id: string, kind: string) => (await api.post<PieceDetail>(`/pieces/${id}/refine`, { kind })).data;
export const regeneratePiece = async (id: string, feedback: string) =>
  (await api.post<PieceDetail>(`/pieces/${id}/regenerate`, { feedback })).data;
export const aiDraft = async (id: string, feedback: string) =>
  (await api.post<AiDraftResult>(`/pieces/${id}/ai-draft`, { feedback })).data;
export const aiSteps = async (id: string) => (await api.get<AiRun[]>(`/pieces/${id}/ai-steps`)).data;
export const submitPiece = async (id: string) => (await api.post<PieceDetail>(`/pieces/${id}/submit`)).data;
export const addComment = async (id: string, body: string) =>
  (await api.post<PieceDetail>(`/review/posts/${id}/comments`, { body })).data;

export const generatePieceImage = async (id: string, style = "") =>
  (await api.post<PieceDetail>(`/pieces/${id}/image`, { style })).data;

export const uploadPieceImage = async (id: string, file: Blob) => {
  const form = new FormData();
  form.append("file", file, "post.png");
  return (await api.put<PieceDetail>(`/pieces/${id}/image`, form, { headers: { "Content-Type": "multipart/form-data" } })).data;
};

export const deletePieceImage = async (id: string) =>
  (await api.delete<PieceDetail>(`/pieces/${id}/image`)).data;

export const generatePieceBackground = async (id: string, style = "") => {
  const { data } = await api.post<Blob>(`/pieces/${id}/image/background`, { style }, { responseType: "blob" });
  return await new Promise<string>((resolve, reject) => {
    const reader = new FileReader();
    reader.onload = () => resolve(String(reader.result));
    reader.onerror = () => reject(new Error("Failed to read background image"));
    reader.readAsDataURL(data);
  });
};

// A dropped post (rejected) is final, so it isn't here.
export const EDITABLE = ["draft", "changes_requested"];

/** The cache key for one campaign. The URL gives the id as text and the API as a number, so always use text. */
export const campaignKey = (id: string | number) => ["campaign", String(id)];
