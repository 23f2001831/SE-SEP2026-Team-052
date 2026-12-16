import { motion } from "motion/react";
import { Badge } from "../../components/ui/badge";
import { fadeUp, stagger } from "../../lib/motion";
import { ago } from "../../lib/time";
import type { Activity } from "./api";

export function ActivityFeed({ items }: { items: Activity[] }) {
  return (
    <motion.ol variants={stagger} initial="hidden" animate="show" className="space-y-2">
      {items.map((a) => (
        <motion.li key={a.id} variants={fadeUp} className="glass-strong flex items-start justify-between gap-3 rounded-2xl p-3 text-sm">
          <p className="min-w-0">
            <span className="font-semibold">{a.actor ? a.actor.split("@")[0] : "former member"}</span> <span className="text-muted">{a.verb}</span>{" "}
            <span className="italic">“{a.target}”</span>
          </p>
          <div className="flex shrink-0 items-center gap-2">
            {a.channel && <Badge tone={a.channel} />}
            <time dateTime={a.at} className="text-xs text-muted">{ago(a.at)}</time>
          </div>
        </motion.li>
      ))}
    </motion.ol>
  );
}
