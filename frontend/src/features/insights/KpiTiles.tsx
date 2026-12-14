import { motion } from "motion/react";
import { CheckCircle2, FileText, Send, Sparkles, Timer, type LucideIcon } from "lucide-react";
import { TiltCard } from "../../components/motion/TiltCard";
import { fadeUp, stagger } from "../../lib/motion";
import { CountUp } from "./CountUp";
import type { InsightsKpis } from "./api";

const int = (n: number) => Math.round(n).toLocaleString();
const pct = (n: number) => `${Math.round(n * 100)}%`;
const hrs = (n: number) => `${n.toFixed(1)}h`;

const tiles: { key: keyof InsightsKpis; label: string; icon: LucideIcon; fmt: (n: number) => string; tint: string }[] = [
  { key: "posts", label: "posts made", icon: FileText, fmt: int, tint: "bg-grape-50" },
  { key: "approval_rate", label: "approval rate", icon: CheckCircle2, fmt: pct, tint: "bg-lime-50" },
  { key: "first_pass_rate", label: "approved first time", icon: Sparkles, fmt: pct, tint: "bg-bubble-50" },
  { key: "avg_hours_to_approval", label: "avg time to approval", icon: Timer, fmt: hrs, tint: "bg-sky-50" },
  { key: "published", label: "published", icon: Send, fmt: int, tint: "bg-tang-50" },
];

export function KpiTiles({ kpis }: { kpis: InsightsKpis }) {
  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-2 gap-3 md:grid-cols-5">
      {tiles.map((t) => (
        <motion.div key={t.key} variants={fadeUp}>
          <TiltCard className="glass h-full rounded-3xl p-4">
            <span className={`flex h-9 w-9 items-center justify-center rounded-xl border-2 border-fg ${t.tint}`}>
              <t.icon className="h-4 w-4" aria-hidden />
            </span>
            <p className="mt-3 font-display text-2xl font-bold tabular-nums">
              <CountUp value={kpis[t.key]} format={t.fmt} />
            </p>
            <p className="text-xs font-semibold text-muted">{t.label}</p>
          </TiltCard>
        </motion.div>
      ))}
    </motion.div>
  );
}
