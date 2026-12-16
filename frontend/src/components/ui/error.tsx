import { AnimatePresence, motion } from "motion/react";
import { AlertTriangle } from "lucide-react";

export function ErrorNote({ message }: { message?: string }) {
  return (
    <AnimatePresence>
      {message && (
        <motion.p
          initial={{ opacity: 0, height: 0 }}
          animate={{ opacity: 1, height: "auto" }}
          exit={{ opacity: 0, height: 0 }}
          className="flex items-start gap-2 overflow-hidden rounded-2xl bg-bubble-50 px-3 py-2 text-sm font-medium text-bubble-700"
        >
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
          {message}
        </motion.p>
      )}
    </AnimatePresence>
  );
}
