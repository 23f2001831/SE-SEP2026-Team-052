import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { CheckCircle2 } from "lucide-react";
import { spring } from "../lib/motion";

/** One confirmation at a time, like Settings' "Settings saved": a new one replaces the last. */
type Listener = (message: string | null) => void;
const listeners = new Set<Listener>();
let timer: ReturnType<typeof setTimeout> | undefined;

/** Confirms a finished action at the bottom of the screen. Errors stay next to what failed. */
export function toast(message: string) {
  clearTimeout(timer);
  listeners.forEach((l) => l(message));
  timer = setTimeout(() => listeners.forEach((l) => l(null)), 2600);
}

export function Toaster() {
  const [message, setMessage] = useState<string | null>(null);
  useEffect(() => {
    listeners.add(setMessage);
    return () => {
      listeners.delete(setMessage);
    };
  }, []);
  return (
    <div className="pointer-events-none fixed inset-x-0 bottom-6 z-[60] flex justify-center px-4" role="status" aria-live="polite">
      <AnimatePresence mode="popLayout">
        {message && (
          <motion.div
            key={message}
            initial={{ opacity: 0, y: 30, scale: 0.9 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 30, scale: 0.9 }}
            transition={spring}
            className="flex items-center gap-2 rounded-full border-2 border-fg bg-lime px-4 py-2 text-sm font-bold text-ink shadow-pop"
          >
            <CheckCircle2 className="h-4 w-4 shrink-0" /> {message}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
