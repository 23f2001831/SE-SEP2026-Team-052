import { AnimatePresence, motion } from "motion/react";
import { gradientAt } from "../../lib/gradients";
import type { Visual } from "../../lib/api";

/** Gradient image with overlay text — the "image" for every channel. */
export function VisualCard({ visual, aspect = "aspect-square", size = "text-2xl" }: { visual?: Partial<Visual> | null; aspect?: string; size?: string }) {
  const g = gradientAt(visual?.gradient);
  return (
    <div className={`relative flex ${aspect} items-center justify-center overflow-hidden px-8 text-center`}>
      <AnimatePresence initial={false}>
        <motion.div
          key={g.name}
          className="absolute inset-0"
          style={{ background: g.css }}
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          transition={{ duration: 0.45 }}
        />
      </AnimatePresence>
      <motion.div
        className="absolute h-2/3 w-2/3 rounded-full bg-white/20 blur-3xl"
        animate={{ scale: [1, 1.2, 1], x: [0, 20, 0] }}
        transition={{ duration: 7, repeat: Infinity, ease: "easeInOut" }}
      />
      <AnimatePresence mode="wait">
        <motion.p
          key={visual?.text || ""}
          initial={{ opacity: 0, y: 12, scale: 0.97 }}
          animate={{ opacity: 1, y: 0, scale: 1 }}
          exit={{ opacity: 0, y: -8 }}
          transition={{ duration: 0.3 }}
          style={{ color: g.text }}
          className={`relative line-clamp-5 whitespace-pre-wrap font-display font-bold leading-tight drop-shadow-sm ${size}`}
        >
          {visual?.text || " "}
        </motion.p>
      </AnimatePresence>
    </div>
  );
}
