/**
 * Stand-in for the AI generation service in demo mode. Deterministic text
 * built from the brief, so the two-stage flow (core message, then three
 * options per channel) can be shown without calling a model.
 */
import type { BrandKit, Campaign, Channel, CoreMessage } from "./db";

const LIMITS: Record<Channel, { chars: number; hashtags: number }> = {
  blog: { chars: 6000, hashtags: 0 },
  linkedin: { chars: 3000, hashtags: 5 },
  facebook: { chars: 2000, hashtags: 3 },
  instagram: { chars: 2200, hashtags: 3 },
};

function sentence(s: string) {
  const t = s.trim().replace(/\s+/g, " ");
  if (!t) return "";
  return /[.!?]$/.test(t) ? t : `${t}.`;
}

export function coreMessage(c: Campaign): CoreMessage {
  const points = [c.brief, c.objectives, ...c.pinned]
    .flatMap((s) => s.split(/[.;\n]/))
    .map((s) => s.trim())
    .filter(Boolean)
    .slice(0, 3);
  return {
    headline: c.title,
    key_points: points.length ? points : ["What's new", "Why it matters now", "What to do next"],
    audience: c.audience || "Our community",
    cta: c.cta || "Learn more",
  };
}

export function options(c: Campaign, ch: Channel, kit: BrandKit | undefined, round = 0): string[] {
  const cm = c.core_message ?? coreMessage(c);
  const tags = (kit?.hashtags ?? []).slice(0, LIMITS[ch].hashtags).join(" ");
  const [p1, p2 = p1, p3 = p2] = cm.key_points;
  const cta = sentence(cm.cta);
  const fresh = round > 0 ? ["Take two: ", "Fresh angle: ", "Rewritten: "] : ["", "", ""];
  switch (ch) {
    case "blog":
      return [
        `# ${cm.headline}\n\n${fresh[0]}${sentence(p1)} ${sentence(p2)}\n\n## Why it matters\n${sentence(p3)}\n\n${cta}`,
        `# ${cm.headline}: what's new\n\n${fresh[1]}Three things to know. First, ${p1.toLowerCase()}. Second, ${p2.toLowerCase()}. Third, ${p3.toLowerCase()}.\n\n${cta}`,
        `# Behind ${cm.headline.toLowerCase()}\n\n${fresh[2]}We asked the team what changed. The short answer: ${p1.toLowerCase()}.\n\n${cta}`,
      ];
    case "linkedin":
      return [
        `${fresh[0]}${cm.headline}.\n\n${sentence(p1)} ${sentence(p2)}\n\n${cta} ${tags}`.trim(),
        `${fresh[1]}3 things about ${cm.headline.toLowerCase()}:\n\n1. ${p1}\n2. ${p2}\n3. ${p3}\n\n${cta} ${tags}`.trim(),
        `${fresh[2]}For ${cm.audience.toLowerCase()}: ${sentence(p1)} Here's why that matters. ${sentence(p3)}\n\n${cta} ${tags}`.trim(),
      ];
    case "instagram":
      return [
        `${fresh[0]}${cm.headline} ✨ ${sentence(p1)} ${cta} Link in bio. ${tags}`.trim(),
        `${fresh[1]}POV: ${p1.toLowerCase()} 👀 ${sentence(p2)} ${tags}`.trim(),
        `${fresh[2]}Swipe → ${cm.headline.toLowerCase()}. ${sentence(p3)} ${cta} ${tags}`.trim(),
      ];
    case "facebook":
      return [
        `${fresh[0]}${cm.headline}! ${sentence(p1)} ${sentence(p2)} ${cta} ${tags}`.trim(),
        `${fresh[1]}Big news for ${cm.audience.toLowerCase()}: ${sentence(p1)} ${cta} ${tags}`.trim(),
        `${fresh[2]}Quick question: have you seen ${cm.headline.toLowerCase()}? ${sentence(p2)} ${cta} ${tags}`.trim(),
      ];
  }
}

export type Refinement = "shorter" | "punchier" | "formal" | "stat";
export const REFINEMENTS: { kind: Refinement; label: string }[] = [
  { kind: "shorter", label: "shorter" },
  { kind: "punchier", label: "punchier" },
  { kind: "formal", label: "more formal" },
  { kind: "stat", label: "add a stat" },
];

export function refine(body: string, kind: Refinement): string {
  switch (kind) {
    case "shorter": {
      // Keep the hashtags, trim long lists to two items and long paragraphs to half their sentences.
      const tags = body.match(/(\s#\w+)+\s*$/)?.[0].trim() ?? "";
      const text = tags ? body.slice(0, body.lastIndexOf(tags)).trim() : body;
      const short = text
        .split(/\n{2,}/)
        .map((para) => {
          const lines = para.split("\n");
          if (lines.length > 2 && lines.every((l) => /^\d+\.\s/.test(l))) return lines.slice(0, 2).join("\n");
          const parts = para.split(/(?<=[^\d\s][.!?])\s+/);
          return parts.slice(0, Math.max(1, Math.ceil(parts.length / 2))).join(" ");
        })
        .join("\n\n");
      return tags ? `${short} ${tags}` : short;
    }
    case "punchier":
      return body.replace(/\bWe're thrilled to\b/gi, "We just").replace(/\.\s/g, "! ").replace(/\.$/, "!");
    case "formal":
      return body.replace(/[✨👀🌸🔥]/gu, "").replace(/!/g, ".").replace(/\bgonna\b/gi, "going to").replace(/\s{2,}/g, " ").trim();
    case "stat":
      return `${body}\n\n92% of early customers re-ordered within 30 days.`;
  }
}

export interface BrandFlag {
  kind: "banned_word" | "length" | "hashtags";
  message: string;
}

export function brandCheck(body: string, ch: Channel, kit: BrandKit | undefined): BrandFlag[] {
  const flags: BrandFlag[] = [];
  for (const w of kit?.banned_words ?? []) {
    if (new RegExp(`\\b${w}\\b`, "i").test(body)) flags.push({ kind: "banned_word", message: `Uses the banned word “${w}”` });
  }
  const lim = LIMITS[ch];
  if (body.length > lim.chars) flags.push({ kind: "length", message: `${body.length} characters; ${ch} allows ${lim.chars}` });
  const tags = body.match(/#\w+/g)?.length ?? 0;
  if (tags > lim.hashtags) flags.push({ kind: "hashtags", message: `${tags} hashtags; the limit for ${ch} is ${lim.hashtags}` });
  return flags;
}

export function copilotReply(c: Campaign, message: string): string {
  const m = message.toLowerCase();
  if (m.includes("audience")) return `Right now the brief targets ${c.audience || "everyone"}. Narrowing it makes the hooks sharper; pin a line if you want every draft to follow it.`;
  if (m.includes("hashtag")) return "Your brand kit caps hashtags per channel, so I'll keep to the kit's tags and stay under the limit.";
  if (m.includes("cta") || m.includes("call to action")) return `Every variant will close on “${c.cta || "Learn more"}”. Want a softer version for LinkedIn?`;
  return "Noted. Pin it if you want me to keep it in every future draft.";
}
