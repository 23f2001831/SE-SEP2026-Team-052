import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, Gift, NotebookPen, Palette, Target, UserRound, UserRoundCheck } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import type { CampaignDetail } from "./api";

/** The brief and the core message on one line each; "details" opens the rest. Keeps the post editor in focus. */
export function BriefStrip({ campaign: c }: { campaign: CampaignDetail }) {
  const [open, setOpen] = useState(false);
  return (
    <section className="glass mb-6 rounded-3xl px-5 py-3" aria-label="Brief">
      <div className="flex items-center gap-3">
        <p className="eyebrow shrink-0">Brief</p>
        <p className="min-w-0 flex-1 truncate text-sm" title={c.brief}>{c.brief}</p>
        <span className="hidden shrink-0 gap-1 sm:flex">
          {c.channels.map((ch) => (
            <Badge key={ch} tone={ch} />
          ))}
        </span>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="flex shrink-0 items-center gap-1 text-xs font-semibold text-muted hover:text-fg"
        >
          details <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} />
        </button>
      </div>
      {c.core_message && (
        <div className="mt-1.5 flex items-center gap-3 border-t border-line pt-1.5">
          <p className="eyebrow shrink-0">Core message</p>
          <p className="min-w-0 flex-1 truncate font-display text-sm font-bold" title={c.core_message.headline}>
            {c.core_message.headline}
          </p>
        </div>
      )}
      {c.notes && (
        <p className="mt-2 flex items-start gap-1.5 rounded-2xl border border-grape/30 bg-grape-50 px-3 py-1.5 text-xs">
          <NotebookPen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-grape-700 dark:text-grape-100" />
          <span>
            <span className="font-semibold text-grape-700 dark:text-grape-100">From the Manager: </span>
            {c.notes}
          </span>
        </p>
      )}
      {c.can_edit && c.brief_check && !c.brief_check.ready && (
        <p className="mt-2 rounded-2xl bg-tang-50 px-3 py-1.5 text-xs font-medium text-tang-700">
          Before generating: {c.brief_check.messages.filter((m) => m.startsWith("Add ")).join(" ")}
        </p>
      )}

      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="mt-3 space-y-2 border-t border-line pt-3 text-sm">
              <p>{c.brief}</p>
              {c.objectives && <p className="text-muted">Goal: {c.objectives}</p>}
              <div className="flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted">
                <span className="flex items-center gap-1"><UserRound className="h-3.5 w-3.5" /> {c.audience || "no audience set"}</span>
                <span className="flex items-center gap-1"><Gift className="h-3.5 w-3.5" /> {c.offer || "no offer set"}</span>
                <span className="flex items-center gap-1"><Target className="h-3.5 w-3.5" /> {c.cta || "no CTA set"}</span>
                <span className="flex items-center gap-1"><Palette className="h-3.5 w-3.5" /> {c.brand_kit?.name ?? "no brand kit"}</span>
                <span className="flex items-center gap-1"><UserRoundCheck className="h-3.5 w-3.5" /> drafted by {c.owner_email || "nobody yet"}</span>
              </div>
              {c.core_message && (
                <div className="rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm">
                  <p className="font-display font-bold">{c.core_message.headline}</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-5 text-xs">
                    {c.core_message.key_points.map((k) => (
                      <li key={k}>{k}</li>
                    ))}
                  </ul>
                  <p className="mt-1 text-xs text-muted">For {c.core_message.audience} · closes on “{c.core_message.cta}”</p>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
