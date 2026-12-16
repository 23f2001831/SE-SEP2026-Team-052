import { AlertTriangle, CheckCircle2, Gauge } from "lucide-react";
import type { Scorecard as Card } from "../studio/api";

// The critic's rubric, in the order the API scores it
const LABELS: Record<string, string> = {
  on_brand_tone: "brand tone",
  clarity: "clarity",
  channel_fit: "channel fit",
  facts_only_from_brief: "facts from the brief",
  cta: "call to action",
  follows_instruction: "your instruction", // only when the Creator gave one
  // The image critic's points
  matches_post: "matches the post",
  brand_colours: "brand colours",
  no_text: "no text or watermark",
  clean: "clean, room for a headline",
  follows_change: "your change", // only for a change
};

/** The AI critic's verdict on a draft: a score out of 100, the five 1-5 scores, and what to fix. */
export function Scorecard({ card, title = "AI critic", showFix = true }: { card: Card; title?: string; showFix?: boolean }) {
  const scored = card.scores !== null;
  return (
    <div className="rounded-2xl border border-line bg-card/70 p-3 text-xs" aria-label={`${title} scorecard`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 font-semibold">
          <Gauge className="h-3.5 w-3.5" /> {title}
          {scored ? <span className="font-display text-sm">{card.score}/100</span> : <span className="text-muted">code checks only</span>}
        </p>
        {card.passed ? (
          <span className="flex items-center gap-1 font-semibold text-lime-800 dark:text-lime">
            <CheckCircle2 className="h-3.5 w-3.5" /> passed
          </span>
        ) : !scored && card.flags.length === 0 ? (
          <span className="font-semibold text-muted">not reviewed by an AI</span>
        ) : (
          <span className="flex items-center gap-1 font-semibold text-tang">
            <AlertTriangle className="h-3.5 w-3.5" /> needs work
          </span>
        )}
      </div>
      {scored && (
        <ul className="mt-2 grid gap-1 sm:grid-cols-2">
          {Object.entries(LABELS).filter(([key]) => card.scores?.[key] !== undefined).map(([key, label]) => {
            const value = card.scores?.[key] ?? 0;
            return (
              <li key={key} className="flex items-center justify-between gap-2">
                <span className="text-muted">{label}</span>
                <span className="flex gap-0.5" aria-label={`${label}: ${value} of 5`}>
                  {[1, 2, 3, 4, 5].map((n) => (
                    <span key={n} className={`h-1.5 w-3 rounded-full ${n <= value ? (value >= 4 ? "bg-lime" : "bg-tang") : "bg-line"}`} />
                  ))}
                </span>
              </li>
            );
          })}
        </ul>
      )}
      {showFix && card.fix.length > 0 && (
        <ul className="mt-2 list-disc space-y-0.5 pl-4 text-muted">
          {card.fix.map((f) => (
            <li key={f}>{f}</li>
          ))}
        </ul>
      )}
      {card.notes && <p className="mt-2 text-muted">{card.notes}</p>}
      <p className="mt-1.5 text-[10px] text-muted">judged by {card.provider === "fake" ? "the code checks" : `${card.provider} · ${card.model}`}</p>
    </div>
  );
}
