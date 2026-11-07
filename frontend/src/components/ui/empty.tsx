import type { ReactNode } from "react";
import { motion } from "motion/react";
import type { LucideIcon } from "lucide-react";

export function Empty({ icon: Icon, title, children }: { icon: LucideIcon; title: string; children?: ReactNode }) {
  return (
    <motion.div
      initial={{ opacity: 0, scale: 0.97 }}
      animate={{ opacity: 1, scale: 1 }}
      className="flex flex-col items-center rounded-3xl border-2 border-dashed border-grape/25 bg-card/60 dark:border-line px-6 py-10 text-center"
    >
      <motion.div
        animate={{ y: [0, -6, 0], rotate: [0, -6, 0] }}
        transition={{ duration: 3, repeat: Infinity, ease: "easeInOut" }}
        className="mb-3 flex h-14 w-14 items-center justify-center rounded-2xl bg-lime text-ink shadow-pop-sm"
      >
        <Icon className="h-7 w-7" />
      </motion.div>
      <p className="font-display text-lg font-bold">{title}</p>
      {children && <div className="mt-1 max-w-sm text-sm text-muted">{children}</div>}
    </motion.div>
  );
}
