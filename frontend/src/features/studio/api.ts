import { api, wireId, type Helper } from "../../lib/api";

export type Channel = "blog" | "linkedin" | "facebook" | "instagram" | "bluesky";
export const CHANNELS: Channel[] = ["blog", "linkedin", "facebook", "instagram", "bluesky"];

export interface BrandKit {
  id: string;
  name: string;
  tone: string;
  hashtags: string[];
  banned_words: string[];
  palette: string[];
  cta_style: string;
  fonts?: string[]; // the brand's font names, offered first in the image editor
  heading_font?: string; // the font new headlines start in
  body_font?: string; // the font new lines of text and buttons start in
  font_files?: { family: string; url: string }[]; // the brand's own font files, loaded before drawing
  logos?: { id: string; label: string }[]; // the kit's logos, so the brief can pick one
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
/** One round of the image critic: who drew it and how a vision model scored it (null scores: not checked). */
export interface ImageRound {
  round: number;
  maker: string;
  maker_model: string;
  critic_model: string | null;
  scores: Record<string, number> | null;
  score: number | null;
  passed: boolean | null;
  fix: string[];
}
/** The image critic's verdict on the kept image, with every round. */
export interface ImageCritique {
  rounds: ImageRound[];
  kept_round: number;
  checked: boolean; // false when no vision model answered
  critic_model?: string | null;
  scores?: Record<string, number> | null;
  score?: number | null;
  passed?: boolean | null;
  fix?: string[];
  notes?: string;
  asked?: string;
}
/** One image made for a post: by an AI service, or drawn in the browser as a gradient or a template. */
export interface PostImage {
  id: string;
  number: number;
  kind: "ai" | "gradient" | "template" | "edited";
  prompt: string; // AI only
  provider: string; // AI only: the service that made it
  model: string;
  spec: Record<string, unknown> | null; // gradient and template only: what it was drawn from
  critique?: ImageCritique | null; // AI only: the image critic's verdict and rounds
  content_type: string;
  url: string; // "/api/v1/pieces/{id}/images/{id}/file"; needs the sign-in, so it's fetched as a blob
  created_by: string | null;
  created_at: string;
}
export type ImageStyle = "photo" | "illustration" | "3d" | "minimal";
export interface ImageIdea {
  angle: "people" | "product" | "idea";
  description: string;
}
export interface AiImageResult {
  post: PieceDetail;
  image: PostImage | null;
  notice: string | null; // set when a fallback service made it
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
  versions: Version[];
  comments: Comment[];
  history: Decision[];
  flags: BrandFlag[];
  scorecard?: Scorecard | null; // the critic's verdict on the current version, if the loop wrote it
  ai_notice?: string | null; // set when this request's text came from the offline writer
  image_url?: string | null;
  publish_targets?: string[] | null;
  image?: PostImage | null; // the image that goes out with the post
  images?: PostImage[]; // every image made for it, oldest first (only for who can still change it)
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
  owner_id: string; // the main Creator
  owner_email: string;
  approver_id?: string | null; // the main Approver; none on older campaigns, whose posts go to the Managers
  approver_email?: string;
  helpers?: Helper[]; // helping Creators and Approvers
  assigned?: boolean;
  logo_id?: string | null; // which brand-kit logo the campaign uses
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
  creator_id?: string | null; // the main Creator, who drafts the posts
  approver_id: string; // the main Approver, who reviews them
  notes?: string; // notes for that Creator
  constraints?: string[]; // lines every draft must keep (they start as the pinned context)
}

export const listBrandKits = async () => (await api.get<BrandKit[]>("/brand-kits")).data;
export const createCampaign = async (body: NewCampaign) =>
  (await api.post<CampaignDetail>("/campaigns", {
    ...body,
    brand_kit_id: wireId(body.brand_kit_id),
    creator_id: wireId(body.creator_id),
    approver_id: wireId(body.approver_id),
  })).data;
export const getCampaign = async (id: string) => (await api.get<CampaignDetail>(`/campaigns/${id}`)).data;
export const generate = async (id: string) => (await api.post<CampaignDetail>(`/campaigns/${id}/generate`)).data;
// Editing sends only the fields that changed; the API answers with the whole campaign.
export type BriefFields = Pick<NewCampaign, "title" | "brief" | "objectives" | "audience" | "offer" | "cta" | "channels">;
/** What only a Manager changes: who is assigned (main and helping hands) and the notes for the Creator. */
export type ManagerFields = {
  creator_id?: string;
  approver_id?: string;
  helper_creator_ids?: string[];
  helper_approver_ids?: string[];
  notes?: string;
};
/** Which of the brand kit's logos the campaign uses. */
export type LogoField = { logo_id?: string | null };
export const updateCampaign = async (id: string, changes: Partial<BriefFields> & ManagerFields & LogoField) =>
  (await api.patch<CampaignDetail>(`/campaigns/${id}`, {
    ...changes,
    creator_id: wireId(changes.creator_id),
    approver_id: wireId(changes.approver_id),
    helper_creator_ids: changes.helper_creator_ids?.map(wireId),
    helper_approver_ids: changes.helper_approver_ids?.map(wireId),
    logo_id: wireId(changes.logo_id),
  })).data;
export const deleteCampaign = async (id: string) => {
  await api.delete(`/campaigns/${id}`);
};

// Chat and pins answer with only what changed, so the copilot panel reloads the campaign afterwards.
export const chat = async (id: string, message: string) => (await api.post(`/campaigns/${id}/chat`, { message })).data;
export const addPin = async (id: string, text: string) => (await api.post(`/campaigns/${id}/pins`, { text })).data;
export const removePin = async (id: string, position: number) =>
  (await api.delete(`/campaigns/${id}/pins/${position}`)).data;

export const editPiece = async (id: string, body: string) => (await api.post<PieceDetail>(`/pieces/${id}/edit`, { body })).data;
export const refinePiece = async (id: string, kind: string) => (await api.post<PieceDetail>(`/pieces/${id}/refine`, { kind })).data;
export const regeneratePiece = async (id: string, feedback: string) =>
  (await api.post<PieceDetail>(`/pieces/${id}/regenerate`, { feedback })).data;
export const aiDraft = async (id: string, feedback: string) =>
  (await api.post<AiDraftResult>(`/pieces/${id}/ai-draft`, { feedback })).data;
export const aiSteps = async (id: string) => (await api.get<AiRun[]>(`/pieces/${id}/ai-steps`)).data;
export const suggestImageIdeas = async (id: string) =>
  (await api.post<{ ideas: ImageIdea[]; notice: string | null }>(`/pieces/${id}/images/ideas`)).data;
export const makeAiImage = async (id: string, body: { description?: string; style?: ImageStyle; change_of?: string; change?: string }) =>
  (await api.post<AiImageResult>(`/pieces/${id}/images/ai`, body)).data;
/** Send a gradient or template drawn in the browser, with the settings it was drawn from. */
export async function uploadImage(id: string, kind: "gradient" | "template" | "edited", file: Blob, spec: object) {
  const form = new FormData();
  form.append("kind", kind);
  form.append("spec", JSON.stringify(spec));
  form.append("file", file, file.type === "image/jpeg" ? `${kind}.jpg` : `${kind}.png`);
  // The client sends JSON by default, which would flatten the form; this keeps it a real file upload.
  return (await api.post<PieceDetail>(`/pieces/${id}/images`, form, { headers: { "Content-Type": "multipart/form-data" } })).data;
}
export const pickImage = async (id: string, imageId: string) => (await api.post<PieceDetail>(`/pieces/${id}/images/${imageId}/use`)).data;
export const removeImage = async (id: string) => (await api.delete<PieceDetail>(`/pieces/${id}/images/current`)).data;
/** An image file as a blob (image URLs need the sign-in header, so an <img src> can't load them directly). */
export const imageBlob = async (url: string) => (await api.get<Blob>(url.replace(/^\/api\/v1/, ""), { responseType: "blob" })).data;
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
