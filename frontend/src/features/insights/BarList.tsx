import { AnimatePresence, motion } from "motion/react";
import { Badge } from "../../components/ui/badge";
import { spring } from "../../lib/motion";
import type { CountRow } from "./api";

const fill: Record<string, string> = {
  draft: "bg-line", in_review: "bg-sky", approved: "bg-lime", scheduled: "bg-grape",
  published: "bg-ink", rejected: "bg-bubble", blog: "bg-tang", linkedin: "bg-sky",
  instagram: "bg-bubble", email: "bg-lime", x: "bg-ink", facebook: "bg-grape", bluesky: "bg-sky",
};

/** Horizontal bars from plain divs; widths spring to their share of the max. */
export function BarList({ title, rows }: { title: string; rows: CountRow[] }) {
  const max = Math.max(1, ...rows.map((r) => r.count));
  return (
    <div className="glass rounded-3xl p-5">
      <h2 className="font-display text-lg font-bold">{title}</h2>
      <ul className="mt-4 space-y-3">
        <AnimatePresence initial={false}>
          {rows.map((r, i) => (
            <motion.li
              key={r.key}
              layout
              initial={{ opacity: 0, x: -10 }}
              animate={{ opacity: 1, x: 0 }}
              exit={{ opacity: 0, x: 10 }}
              transition={spring}
              className="grid grid-cols-[6.5rem_1fr_2.5rem] items-center gap-3"
            >
              <Badge tone={r.key} />
              <div className="h-3 overflow-hidden rounded-full bg-haze" role="presentation">
                <motion.div
                  className={`h-full rounded-full ${fill[r.key] || "bg-grape"}`}
                  initial={{ width: 0 }}
                  animate={{ width: `${(r.count / max) * 100}%` }}
                  transition={{ ...spring, delay: i * 0.05 }}
                />
              </div>
              <span className="text-right text-sm font-bold tabular-nums" aria-label={`${r.key}: ${r.count}`}>
                {r.count}
              </span>
            </motion.li>
          ))}
        </AnimatePresence>
      </ul>
    </div>
  );
}
