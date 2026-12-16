import { api } from "../../lib/api";
import type { Channel } from "../studio/api";

export type IntegrationPlatform = Channel | "instavibe";
export const INTEGRATION_PLATFORMS: IntegrationPlatform[] = [
  "instavibe",
  "instagram",
  "linkedin",
  "facebook",
  "blog",
];

export interface SocialIntegration {
  id: number;
  platform: IntegrationPlatform;
  name: string;
  handle: string;
  endpoint_url: string;
  has_api_key: boolean;
  api_key_hint: string;
  connected: boolean;
  last_tested_at: string | null;
  last_error: string;
}

export interface IntegrationUpdate {
  name?: string;
  handle?: string;
  endpoint_url?: string;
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
