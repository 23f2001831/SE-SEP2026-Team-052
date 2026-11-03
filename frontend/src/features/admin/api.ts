import { api } from "../../lib/api";

export type ApprovalMode = "single" | "vote";

export interface WorkspaceSettings {
  name: string;
  approval_mode: ApprovalMode;
  region: string;
  plan: string;
}
export interface BrandKit {
  name: string;
  tone: string;
  hashtags: string[];
  banned_words: string[];
  palette: string[];
}
export interface Social {
  id: string;
  handle: string;
  connected: boolean;
}
export interface Settings {
  workspace: WorkspaceSettings;
  brand: BrandKit;
  socials: Social[];
}
export interface SettingsPatch {
  workspace?: Partial<Omit<WorkspaceSettings, "plan">>;
  brand?: Partial<BrandKit>;
  socials?: { id: string; connected: boolean }[];
}

export const SETTINGS_KEY = ["admin", "settings"] as const;

export async function getSettings() {
  const { data } = await api.get<Settings>("/admin/settings");
  return data;
}
export async function patchSettings(body: SettingsPatch) {
  const { data } = await api.patch<Settings>("/admin/settings", body);
  return data;
}
