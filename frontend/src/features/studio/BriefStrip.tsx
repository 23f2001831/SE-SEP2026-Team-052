import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, NotebookPen } from "lucide-react";
import type { CampaignDetail } from "./api";

/** The core message and the brief in one quiet line, the Manager's note under it; "details" opens the rest. */
export function BriefStrip({ campaign: c }: { campaign: CampaignDetail }) {
  const [open, setOpen] = useState(false);
  const details: [string, string | undefined | null][] = [
    ["Goal", c.objectives],
    ["Audience", c.audience],
    ["Offer", c.offer],
    ["Call to action", c.cta],
    ["Brand kit", c.brand_kit?.name],
    ["Drafted by", c.owner_email],
  ];
  return (
    <section className="mb-6 border-b border-line pb-3" aria-label="Brief">
      <div className="flex items-baseline gap-2 text-sm">
        <p className="min-w-0 flex-1 truncate" title={c.brief}>
          {c.core_message && <span className="font-display font-bold">{c.core_message.headline}</span>}
          {c.core_message && <span className="text-muted"> · </span>}
          <span className="text-muted">{c.brief}</span>
        </p>
        <button
          type="button"
          onClick={() => setOpen((o) => !o)}
          aria-expanded={open}
          className="flex shrink-0 items-center gap-1 text-xs font-semibold text-muted hover:text-fg"
        >
          brief <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} />
        </button>
      </div>
      {c.notes && (
        <p className="mt-1 flex items-start gap-1.5 text-xs text-grape-700 dark:text-grape-100">
          <NotebookPen className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          <span>
            <span className="font-semibold">Manager: </span>
            {c.notes}
          </span>
        </p>
      )}
      {c.can_edit && c.brief_check && !c.brief_check.ready && (
        <p className="mt-1 text-xs font-medium text-tang-700">
          Before generating: {c.brief_check.messages.filter((m) => m.startsWith("Add ")).join(" ")}
        </p>
      )}

      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="grid gap-x-8 gap-y-3 pt-3 text-sm md:grid-cols-2">
              <div className="space-y-1">
                <p>{c.brief}</p>
                <dl className="grid grid-cols-[110px_1fr] gap-x-2 gap-y-0.5 pt-1 text-xs">
                  {details.map(([label, value]) => (
                    <div key={label} className="contents">
                      <dt className="text-muted">{label}</dt>
                      <dd>{value || <span className="text-muted">not set</span>}</dd>
                    </div>
                  ))}
                </dl>
              </div>
              {c.core_message && (
                <div className="text-xs">
                  <p className="eyebrow mb-1">Core message</p>
                  <p className="font-display text-sm font-bold">{c.core_message.headline}</p>
                  <ul className="mt-1 list-disc space-y-0.5 pl-4">
                    {c.core_message.key_points.map((k) => (
                      <li key={k}>{k}</li>
                    ))}
                  </ul>
                  <p className="mt-1 text-muted">Closes on “{c.core_message.cta}”</p>
                </div>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </section>
  );
}
