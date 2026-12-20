import { api } from "../../lib/api";
import type { PostImage, Scorecard } from "../studio/api";

export type ReviewStatus = "in_review" | "awaiting_signoff" | "changes_requested" | "approved" | "rejected";
export type ReviewAction = "approve" | "request_changes" | "reject";

export interface ReviewEvent {
  action: ReviewAction;
  status: ReviewStatus;
  reason: string;
  by: string;
  at: string;
  version?: number;
}
export interface ReviewVersion {
  number: number;
  body: string;
  note: string;
  created_by: string | null;
  created_at: string;
}
export interface ReviewComment {
  id: string;
  version: number;
  author: string | null;
  body: string;
  /** A suggested edit: the whole new text the commenter proposes. */
  suggestion?: string | null;
  /** The version that applied the suggestion, once the author applies it. */
  applied_in?: number | null;
  at: string;
}
export interface ReviewPost {
  image?: PostImage | null; // the image that goes out with the post
  id: string;
  campaign_id: string;
  campaign_title: string;
  channel: string;
  status: ReviewStatus;
  author: string | null;
  body: string;
  submitted_at: string;
  history: ReviewEvent[];
  /** Present in demo mode and from M3 on; the M2 stub API leaves them out. */
  current_version?: number;
  image_url?: string | null;
  scheduled_at?: string | null;
  publish_targets?: string[] | null;
  scorecard?: Scorecard | null; // the AI critic's verdict on this version, if the writer-critic loop wrote it
  versions?: ReviewVersion[];
  comments?: ReviewComment[];
  flags?: { kind: string; message: string }[];
  /** The campaign's Approvers, main and helping; empty means its posts go to the Managers. */
  approvers?: string[];
  /** Whether you can approve, send back or drop it right now (the API's rule). */
  can_decide?: boolean;
  /** Whether it waits on you: what the "for you" tab and Home's queue show. */
  to_do?: boolean;
}

// The board's tabs. Approvers have no Dropped tab (rejected); Managers and Creators see dropped posts, read-only.
export const REVIEW_STATUSES: ReviewStatus[] = ["in_review", "awaiting_signoff", "changes_requested", "approved", "rejected"];
export const boardStatuses = (role: string): ReviewStatus[] =>
  role === "approver" ? REVIEW_STATUSES.filter((s) => s !== "rejected") : REVIEW_STATUSES;

export async function listReviewPosts(status?: ReviewStatus) {
  const { data } = await api.get<ReviewPost[]>("/review/posts", { params: status ? { status } : undefined });
  return data;
}
/** A decision; a request for changes can carry a suggested edit (the whole new text). */
export async function decideReviewPost(id: string, action: ReviewAction, reason: string, suggestion?: string) {
  const { data } = await api.post<ReviewPost>(`/review/posts/${id}/decision`, { action, reason, ...(suggestion ? { suggestion } : {}) });
  return data;
}
export async function commentOnPost(id: string, body: string) {
  const { data } = await api.post<ReviewPost>(`/review/posts/${id}/comments`, { body });
  return data;
}
/** The author applies a suggested edit; it becomes the post's next version. */
export async function applySuggestion(postId: string, commentId: string) {
  const { data } = await api.post<ReviewPost>(`/pieces/${postId}/suggestions/${commentId}/apply`);
  return data;
}
/** One post with its versions, comments, decisions and the critic's scorecard. */
export async function getReviewPost(id: string) {
  const { data } = await api.get<ReviewPost>(`/review/posts/${id}`);
  return data;
}
