import { api } from "../../lib/api";

/** A brand kit as the Brand page edits it (GET /brand-kits). */
export interface Font {
  name: string;
  usage: string; // "headings", "body", or empty
}
export interface Logo {
  id: string;
  label: string;
  filename: string;
  content_type: string;
  size_bytes: number;
}
export interface FontFile {
  id: string;
  family: string;
  usage: string;
  filename: string;
  size_bytes: number;
}
export interface Correction {
  id: string;
  text: string;
  created_by: string;
  created_at: string;
}
export interface Kit {
  id: string;
  name: string;
  tone: string;
  cta_style: string;
  glossary: string[];
  banned_words: string[];
  hashtags: string[];
  palette: string[];
  fonts: Font[];
  logos: Logo[];
  font_files: FontFile[];
  corrections: Correction[];
  updated_at: string;
}
/** The fields saved with "save changes"; files and corrections are saved the moment they're added. */
export type KitFields = Pick<Kit, "name" | "tone" | "cta_style" | "glossary" | "banned_words" | "hashtags" | "palette" | "fonts">;

export const KITS_KEY = ["brand-kits"] as const; // the same list the new-campaign form reads

export const listKits = async () => (await api.get<Kit[]>("/brand-kits")).data;
export const createKit = async (name: string) => (await api.post<Kit>("/brand-kits", { name })).data;
export const updateKit = async (id: string, fields: Partial<KitFields>) => (await api.patch<Kit>(`/brand-kits/${id}`, fields)).data;
export const deleteKit = async (id: string) => {
  await api.delete(`/brand-kits/${id}`);
};

// The client sends JSON by default, which would flatten a form; this keeps uploads real file uploads.
const MULTIPART = { headers: { "Content-Type": "multipart/form-data" } };

export const logoUrl = (kitId: string, logoId: string) => `/brand-kits/${kitId}/logos/${logoId}`;
export async function uploadLogo(kitId: string, file: File, label: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("label", label);
  return (await api.post<Logo>(`/brand-kits/${kitId}/logos`, form, MULTIPART)).data;
}
export const deleteLogo = async (kitId: string, logoId: string) => {
  await api.delete(logoUrl(kitId, logoId));
};

export const fontUrl = (kitId: string, fontId: string) => `/brand-kits/${kitId}/fonts/${fontId}`;
export async function uploadFont(kitId: string, file: File, family: string, usage: string) {
  const form = new FormData();
  form.append("file", file);
  form.append("family", family);
  form.append("usage", usage);
  return (await api.post<FontFile>(`/brand-kits/${kitId}/fonts`, form, MULTIPART)).data;
}
export const deleteFont = async (kitId: string, fontId: string) => {
  await api.delete(fontUrl(kitId, fontId));
};

export const addCorrection = async (kitId: string, text: string) =>
  (await api.post<Kit>(`/brand-kits/${kitId}/corrections`, { text })).data;
export const deleteCorrection = async (kitId: string, id: string) =>
  (await api.delete<Kit>(`/brand-kits/${kitId}/corrections/${id}`)).data;
