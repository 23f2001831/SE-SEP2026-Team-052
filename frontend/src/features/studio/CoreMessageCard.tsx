import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, Megaphone, Target } from "lucide-react";
import type { CoreMessage } from "../../lib/api";

/** The shared core message every channel variant derives from. */
export function CoreMessageCard({ core }: { core?: CoreMessage | null }) {
  const [open, setOpen] = useState(true);
  if (!core || (!core.key_points?.length && !core.text)) return null;
  return (
    <div className="mb-5 rounded-3xl border-2 border-fg bg-card p-4 shadow-pop-sm">
      <button onClick={() => setOpen((o) => !o)} className="flex w-full items-center justify-between text-left" aria-expanded={open}>
        <span>
          <span className="eyebrow">Core message · shared by every channel</span>
          {core.headline && <span className="block font-display text-lg font-bold">{core.headline}</span>}
        </span>
        <motion.span animate={{ rotate: open ? 180 : 0 }}><ChevronDown className="h-5 w-5 text-muted" /></motion.span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            {core.key_points?.length ? (
              <ul className="mt-3 space-y-1.5 text-sm">
                {core.key_points.map((k, i) => (
                  <li key={i} className="flex gap-2"><span className="mt-1.5 h-2 w-2 shrink-0 rounded-full bg-grape" />{k}</li>
                ))}
              </ul>
            ) : (
              <p className="mt-3 whitespace-pre-wrap text-sm text-muted">{core.text}</p>
            )}
            <div className="mt-3 flex flex-wrap gap-2 text-xs">
              {core.audience && <span className="flex items-center gap-1 rounded-full bg-sky-50 px-2.5 py-1 font-semibold"><Target className="h-3.5 w-3.5" /> {core.audience}</span>}
              {core.cta && <span className="flex items-center gap-1 rounded-full bg-lime-50 px-2.5 py-1 font-semibold"><Megaphone className="h-3.5 w-3.5" /> {core.cta}</span>}
              {core.facts?.map((f, i) => <span key={i} className="rounded-full bg-haze px-2.5 py-1 text-muted">📌 {f}</span>)}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
