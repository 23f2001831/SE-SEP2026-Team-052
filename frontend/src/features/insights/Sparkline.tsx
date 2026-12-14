import { motion } from "motion/react";

const W = 320;
const H = 90;

/** A daily count for the selected range as a line; the path draws itself on mount and on range change. */
export function Sparkline({ title, values, rangeKey }: { title: string; values: number[]; rangeKey: string }) {
  const max = Math.max(...values);
  const min = Math.min(...values);
  const span = Math.max(1, max - min);
  const pts = values.map((v, i) => [(i / (values.length - 1)) * W, H - 8 - ((v - min) / span) * (H - 16)]);
  const line = pts.map(([x, y], i) => `${i ? "L" : "M"}${x.toFixed(1)},${y.toFixed(1)}`).join(" ");
  const area = `${line} L${W},${H} L0,${H} Z`;
  const total = values.reduce((a, b) => a + b, 0);

  return (
    <div className="glass rounded-3xl p-5">
      <div className="flex items-baseline justify-between">
        <h2 className="font-display text-lg font-bold">{title}, last {values.length} days</h2>
        <span className="text-sm font-bold tabular-nums text-muted">{total.toLocaleString()}</span>
      </div>
      <svg viewBox={`0 0 ${W} ${H}`} className="mt-4 h-28 w-full" role="img" aria-label={`${title} per day, ${min} to ${max}`}>
        <defs>
          <linearGradient id="spark-fill" x1="0" x2="0" y1="0" y2="1">
            <stop offset="0%" stopColor="currentColor" stopOpacity="0.25" />
            <stop offset="100%" stopColor="currentColor" stopOpacity="0" />
          </linearGradient>
        </defs>
        <g key={rangeKey} className="text-grape">
          <motion.path d={area} fill="url(#spark-fill)" initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.6 }} />
          <motion.path
            d={line}
            fill="none"
            stroke="currentColor"
            strokeWidth={3}
            strokeLinecap="round"
            strokeLinejoin="round"
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 1.2, ease: "easeInOut" }}
          />
          <motion.circle
            cx={pts[pts.length - 1][0]}
            cy={pts[pts.length - 1][1]}
            r={4.5}
            className="fill-lime stroke-fg"
            strokeWidth={2}
            initial={{ scale: 0 }}
            animate={{ scale: 1 }}
            transition={{ delay: 1.2, type: "spring", stiffness: 400, damping: 12 }}
          />
        </g>
      </svg>
    </div>
  );
}
