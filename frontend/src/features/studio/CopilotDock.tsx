import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Bot, X } from "lucide-react";
import { CopilotPanel } from "./CopilotPanel";
import type { CampaignDetail } from "./api";

/** The copilot as a corner button: it opens over the page, so the editor keeps the full width. */
export function CopilotDock({ campaign }: { campaign: CampaignDetail }) {
  const [open, setOpen] = useState(false);
  return (
    <>
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: 16, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: 16, scale: 0.97 }}
            className="scroll-slim fixed bottom-24 right-4 z-40 max-h-[70vh] w-[min(380px,calc(100vw-2rem))] overflow-y-auto rounded-3xl bg-card shadow-pop-sm"
          >
            <CopilotPanel campaign={campaign} />
          </motion.div>
        )}
      </AnimatePresence>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        aria-label={open ? "Close copilot" : "Open copilot"}
        className="fixed bottom-6 right-4 z-40 flex items-center gap-2 rounded-full border-2 border-fg bg-ink px-4 py-2.5 text-sm font-semibold text-lime shadow-pop-sm transition hover:-translate-y-0.5"
      >
        {open ? <X className="h-4 w-4" /> : <Bot className="h-4 w-4" />} Copilot
      </button>
    </>
  );
}
