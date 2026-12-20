import type { Channel } from "./api";

/**
 * What each channel allows, so the editor can count against it.
 * limit: the most characters the channel takes (null: no practical limit).
 * fold: how many characters show before the channel cuts the post with "…see more" / "…more" (null: no fold).
 */
export const CHANNEL_RULES: Record<Channel, { label: string; limit: number | null; fold: number | null; foldLabel: string }> = {
  linkedin: { label: "LinkedIn", limit: 3000, fold: 210, foldLabel: "…see more" },
  instagram: { label: "Instagram", limit: 2200, fold: 125, foldLabel: "…more" },
  facebook: { label: "Facebook", limit: null, fold: 480, foldLabel: "…see more" },
  blog: { label: "Blog", limit: null, fold: null, foldLabel: "" },
  bluesky: { label: "Bluesky", limit: 300, fold: null, foldLabel: "" }, // a short post, shown whole
};

/** The emoji the editor offers; enough for social posts, without a full picker. */
export const QUICK_EMOJI = ["✨", "🚀", "🎉", "🔥", "💡", "👉", "✅", "📣", "🎓", "💜"];

export const wordCount = (text: string) => (text.trim() ? text.trim().split(/\s+/).length : 0);
