import { api } from "../../lib/api";

export type InsightsRange = "7d" | "30d";

export interface InsightsKpis {
  posts: number;
  approval_rate: number;
  first_pass_rate: number;
  avg_hours_to_approval: number;
  regeneration_rate: number;
  published: number;
}
export interface CountRow {
  key: string;
  count: number;
}
export interface PublishedPost {
  piece_id: string;
  campaign_id: string;
  channel: string;
  title: string;
  published_at: string;
}
export interface InsightsOverview {
  range: InsightsRange;
  scope: "own" | "workspace";
  kpis: InsightsKpis;
  by_status: CountRow[];
  by_channel: CountRow[];
  published_daily: number[];
  recently_published: PublishedPost[];
}

export async function getInsights(range: InsightsRange) {
  const { data } = await api.get<InsightsOverview>("/insights/overview", { params: { range } });
  return data;
}
