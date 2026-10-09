import { motion } from "motion/react";
import { Sparkles } from "lucide-react";

export function Logo({ light = false }: { light?: boolean }) {
  return (
    <span className="flex items-center gap-2">
      <motion.span
        whileHover={{ rotate: -12, scale: 1.08 }}
        className="flex h-9 w-9 items-center justify-center rounded-xl border-2 border-ink bg-lime shadow-pop-sm"
      >
        <Sparkles className="h-5 w-5 text-ink" strokeWidth={2.5} />
      </motion.span>
      <span className={`font-display text-xl font-bold tracking-tight ${light ? "text-white" : "text-ink"}`}>
        vibe<span className="text-grape">.</span>studio
      </span>
    </span>
  );
}
