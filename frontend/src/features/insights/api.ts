import { api } from "../../lib/api";

export type InsightsRange = "7d" | "30d";

export interface InsightsKpis {
  posts: number;
  approval_rate: number;
  avg_hours_to_approval: number;
  impressions: number;
  clicks: number;
}
export interface CountRow {
  key: string;
  count: number;
}
export interface TopPost {
  piece_id: string;
  campaign_id: string;
  channel: string;
  status: string;
  title: string;
  impressions: number;
  clicks: number;
}
export interface InsightsOverview {
  range: InsightsRange;
  sample: boolean;
  scope: "own" | "workspace";
  kpis: InsightsKpis;
  by_status: CountRow[];
  by_channel: CountRow[];
  impressions_daily: number[];
  top_posts: TopPost[];
}

export async function getInsights(range: InsightsRange) {
  const { data } = await api.get<InsightsOverview>("/insights/overview", { params: { range } });
  return data;
}
