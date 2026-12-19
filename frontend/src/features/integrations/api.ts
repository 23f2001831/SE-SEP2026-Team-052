import { api } from "../../lib/api";
import type { Channel } from "../studio/api";

// Bluesky and Mastodon aren't channels: a post can also go out there when it's published.
export type IntegrationPlatform = Channel | "instavibe" | "bluesky" | "mastodon";
export const INTEGRATION_PLATFORMS: IntegrationPlatform[] = [
  "instavibe",
  "instagram",
  "linkedin",
  "facebook",
  "blog",
  "bluesky",
  "mastodon",
];

/** live: posts to the real network; app: posts to the endpoint URL; simulator: recorded, not sent. */
export type IntegrationMode = "live" | "app" | "simulator";

export interface SocialIntegration {
  id: number;
  platform: IntegrationPlatform;
  name: string;
  handle: string;
  endpoint_url: string;
  account_id: string;
  has_api_key: boolean;
  api_key_hint: string;
  connected: boolean;
  mode: IntegrationMode;
  setup_needed: string; // what to fill in before it can post for real, or ""
  last_tested_at: string | null;
  last_error: string;
}

export interface IntegrationUpdate {
  name?: string;
  handle?: string;
  endpoint_url?: string;
  account_id?: string;
  api_key?: string;
  clear_api_key?: boolean;
  connected?: boolean;
}

export interface IntegrationTestResult {
  ok: boolean;
  platform: IntegrationPlatform;
  status_code: number | null;
  message: string;
  integration: SocialIntegration;
}

export interface TestPostResult {
  ok: boolean;
  platform: IntegrationPlatform;
  message: string;
  url?: string | null;
  post_id?: string | null;
}

export const INTEGRATIONS_KEY = ["integrations"] as const;

export async function listIntegrations() {
  const { data } = await api.get<SocialIntegration[]>("/integrations");
  return data;
}

export async function updateIntegration(platform: IntegrationPlatform, body: IntegrationUpdate) {
  const { data } = await api.put<SocialIntegration>(`/integrations/${platform}`, body);
  return data;
}

export async function testIntegration(platform: IntegrationPlatform) {
  const { data } = await api.post<IntegrationTestResult>(`/integrations/${platform}/test`);
  return data;
}

export async function sendTestPost(platform: IntegrationPlatform, caption = "") {
  const { data } = await api.post<TestPostResult>(`/integrations/${platform}/test-post`, { caption });
  return data;
}
