import { api, type User } from "../../lib/api";

export interface Member extends User {
  campaigns: number;
  pieces: number;
  reviews: number;
}
export interface TeamOverview {
  members: number;
  roles: Record<string, number>;
  pending_invites: number;
  posts: { in_review: number; awaiting_signoff?: number; approved: number; scheduled: number };
}
export interface Activity {
  id: string;
  actor: string;
  verb: string;
  target: string;
  piece_id: string | null;
  campaign_id: string | null;
  channel: string | null;
  at: string;
}
export interface Invite {
  id: string;
  email: string;
  role: string;
  invited_by: string;
  status: string;
  created_at: string;
  token?: string; // only in the response that creates the invite
}

export const listMembers = async () => (await api.get<Member[]>("/team/members")).data;
export const getOverview = async () => (await api.get<TeamOverview>("/team/overview")).data;
/** Recent activity comes this many rows at a time, with "older activity" for the rest. */
export const ACTIVITY_PAGE = 5;
export const listInvites = async () => (await api.get<Invite[]>("/team/invites")).data;
export const createInvite = async (body: { email: string; role: string }) =>
  (await api.post<Invite>("/team/invites", body)).data;
