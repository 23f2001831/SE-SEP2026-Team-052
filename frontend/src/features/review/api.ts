import { api } from "../../lib/api";

export type ReviewStatus = "in_review" | "changes_requested" | "approved" | "rejected";
export type ReviewAction = "approve" | "request_changes" | "reject";

export interface ReviewEvent {
  action: ReviewAction;
  status: ReviewStatus;
  reason: string;
  by: string;
  at: string;
}
export interface ReviewPost {
  id: string;
  campaign_id: string;
  campaign_title: string;
  channel: string;
  status: ReviewStatus;
  author: string;
  body: string;
  submitted_at: string;
  history: ReviewEvent[];
}

export const REVIEW_STATUSES: ReviewStatus[] = ["in_review", "changes_requested", "approved", "rejected"];

export async function listReviewPosts(status?: ReviewStatus) {
  const { data } = await api.get<ReviewPost[]>("/review/posts", { params: status ? { status } : undefined });
  return data;
}
export async function decideReviewPost(id: string, action: ReviewAction, reason: string) {
  const { data } = await api.post<ReviewPost>(`/review/posts/${id}/decision`, { action, reason });
  return data;
}
