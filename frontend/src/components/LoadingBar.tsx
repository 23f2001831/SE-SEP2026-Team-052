import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useIsFetching } from "@tanstack/react-query";

/**
 * A thin brand-gradient bar at the top while a page's data or code loads for the first time. Background
 * refreshes (the notification poll, refetches after an action) don't show it, and loads under 150 ms never do.
 */
export function LoadingBar({ loading = false }: { loading?: boolean }) {
  const firstLoads = useIsFetching({ predicate: (q) => q.state.data === undefined });
  const busy = loading || firstLoads > 0;
  const [shown, setShown] = useState(false);
  useEffect(() => {
    if (!busy) return setShown(false);
    const t = setTimeout(() => setShown(true), 150);
    return () => clearTimeout(t);
  }, [busy]);
  return (
    <AnimatePresence>
      {shown && (
        <motion.div
          aria-hidden
          className="fixed inset-x-0 top-0 z-[70] h-1 origin-left bg-gradient-to-r from-grape via-bubble to-tang"
          initial={{ scaleX: 0, opacity: 1 }}
          animate={{ scaleX: 0.85, transition: { duration: 2.4, ease: [0.1, 0.6, 0.3, 1] } }}
          exit={{ scaleX: 1, opacity: 0, transition: { duration: 0.35 } }}
        />
      )}
    </AnimatePresence>
  );
}
