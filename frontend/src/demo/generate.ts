/**
 * Stand-in for the AI generation service in demo mode. Deterministic text
 * built from the brief, so the two-stage flow (core message, then one post
 * per channel) can be shown without calling a model. options() gives a few
 * wordings, so a template, a first AI post and a regenerated one differ.
 */
import type { BrandKit, BriefField, BriefSuggestion, Campaign, Channel, CoreMessage } from "./db";

const LIMITS: Record<Channel, { chars: number; hashtags: number }> = {
  blog: { chars: 6000, hashtags: 0 },
  linkedin: { chars: 3000, hashtags: 5 },
  facebook: { chars: 2000, hashtags: 3 },
  instagram: { chars: 2200, hashtags: 3 },
  bluesky: { chars: 300, hashtags: 2 },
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
    case "bluesky": // short, like a post on X
      return [
        `${fresh[0]}${cm.headline}. ${sentence(p1)} ${cta} ${tags}`.trim(),
        `${fresh[1]}${sentence(p1)} ${cta} ${tags}`.trim(),
        `${fresh[2]}${cm.headline}? ${sentence(p2)} ${tags}`.trim(),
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

// What generation needs from a brief, in the order the copilot asks for it (as in the real API).
const NEEDED: { field: BriefField; label: string }[] = [
  { field: "brief", label: "the goal" },
  { field: "audience", label: "the audience" },
  { field: "offer", label: "the offer" },
  { field: "cta", label: "the call to action" },
];

/** The offline copilot: asks for one missing brief field, and offers the creator's answer as that field. */
export function copilotReply(c: Campaign, message: string): { content: string; suggestions: BriefSuggestion[] } {
  const missing = NEEDED.filter((n) => !c[n.field]);
  // If the last reply asked for a field, treat this message as the answer to it.
  const lastReply = [...c.chat].reverse().find((m) => m.role === "assistant");
  const asked = missing.find((n) => lastReply?.content.includes(n.label));
  const suggestions = asked ? [{ field: asked.field, value: message.slice(0, asked.field === "cta" ? 200 : 1000) }] : [];
  const next = missing.find((n) => n !== asked);
  const thanks = asked ? `Thanks, that works as ${asked.label}.\n\n` : "";
  const ask = next
    ? `Before drafting, the brief still needs **${next.label}**. What should it say?`
    : asked
      ? "Once it's added, the brief is ready: press **generate drafts** to write the posts."
      : "The brief has everything drafts need: press **generate drafts** to write the posts.";
  return { content: thanks + ask, suggestions };
}

/**
 * The writer-critic loop in demo mode: two scripted rounds. Round 1 buries the call to action and the critic
 * says so; round 2 opens with the headline, ends with the call to action and passes. No model is called.
 */
export function aiRounds(c: Campaign, ch: Channel, kit: BrandKit | undefined, feedback: string, run: number) {
  const cm = c.core_message ?? coreMessage(c);
  const drafts = options(c, ch, kit, run);
  const first = drafts[2].replace(sentence(cm.cta), "").trim();
  const second = (feedback ? `${sentence(feedback.replace(/^lead with /i, ""))}

` : "") + drafts[0];
  const critic = (scores: Record<string, number>, fix: string[], body: string) => {
    const flags = brandCheck(body, ch, kit);
    // Like the API: a draft the code checks already failed isn't sent to the critic, so it has no scores.
    if (flags.length)
      return { provider: "fake", model: "offline", scores: null, score: null, passed: false, fix: flags.map((f) => f.message), flags,
        notes: "The code checks found problems, so the draft can't pass and wasn't sent to the critic." };
    const passed = !flags.length && Object.values(scores).every((v) => v >= 4);
    const score = Math.round((100 * Object.values(scores).reduce((a, b) => a + b, 0)) / (5 * Object.keys(scores).length));
    return { provider: "demo", model: "demo-critic", scores, score, passed, fix: [...fix, ...flags.map((f) => f.message)], flags, notes: "" };
  };
  return [
    {
      round: 1,
      writer: { provider: "demo", model: "demo-writer", text: first },
      critic: critic({ on_brand_tone: 4, clarity: 4, channel_fit: 3, facts_only_from_brief: 5, cta: 2, ...(feedback ? { follows_instruction: 2 } : {}) },
        [...(feedback ? [`Do what was asked: “${feedback}”`] : []), "Open with the headline so the first line stops the scroll", `End with the call to action: “${cm.cta}”`], first),
    },
    {
      round: 2,
      writer: { provider: "demo", model: "demo-writer", text: second },
      critic: critic({ on_brand_tone: 5, clarity: 4, channel_fit: 5, facts_only_from_brief: 5, cta: 5, ...(feedback ? { follows_instruction: 5 } : {}) }, [], second),
    },
  ];
}
