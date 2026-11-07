import { motion } from "motion/react";
import { Badge } from "../../components/ui/badge";
import { fadeUp, stagger } from "../../lib/motion";
import type { Piece } from "../../lib/api";

const ORDER = ["draft", "in_review", "changes_requested", "rejected", "approved", "scheduled", "published"];

/** Where every post in the workspace sits in the workflow. */
export function Pipeline({ pieces }: { pieces: Piece[] }) {
  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-2 gap-2 sm:grid-cols-4 lg:grid-cols-7">
      {ORDER.map((s) => (
        <motion.div key={s} variants={fadeUp} className="glass rounded-2xl p-3">
          <p className="font-display text-2xl font-bold tabular-nums">{pieces.filter((p) => p.status === s).length}</p>
          <Badge tone={s} />
        </motion.div>
      ))}
    </motion.div>
  );
}

export function QuotaBar({ used, quota }: { used: number; quota: number }) {
  const pct = quota ? Math.min(100, Math.round((used / quota) * 100)) : 100;
  return (
    <div className="glass rounded-2xl p-4">
      <div className="flex items-baseline justify-between text-sm">
        <span className="font-semibold">AI generations this month</span>
        <span className="tabular-nums text-muted">
          {used} / {quota}
        </span>
      </div>
      <div className="mt-2 h-2.5 overflow-hidden rounded-full bg-haze" role="progressbar" aria-valuenow={used} aria-valuemin={0} aria-valuemax={quota}>
        <motion.div
          className={`h-full rounded-full ${pct > 85 ? "bg-bubble" : "bg-lime"}`}
          initial={{ width: 0 }}
          animate={{ width: `${pct}%` }}
          transition={{ duration: 0.8, ease: [0.22, 1, 0.36, 1] }}
        />
      </div>
    </div>
  );
}
