import { AnimatePresence, motion } from "motion/react";
import { Check, Loader2, X } from "lucide-react";
import type { Job } from "../../lib/api";
import { channelIcon } from "../../components/ui/badge";

const LABEL: Record<string, string> = { core: "Core message" };

export function GenerationProgress({ job, show }: { job?: Job; show: boolean }) {
  const steps = Object.entries(job?.steps || {});
  return (
    <AnimatePresence>
      {show && steps.length > 0 && (
        <motion.div
          initial={{ opacity: 0, y: -8, height: 0 }}
          animate={{ opacity: 1, y: 0, height: "auto" }}
          exit={{ opacity: 0, height: 0 }}
          className="mb-4 overflow-hidden rounded-3xl border-2 border-grape/30 bg-grape-50 p-4"
          role="status"
          aria-live="polite"
        >
          <p className="eyebrow mb-2 !text-grape">Cooking your drafts — real models can take a minute</p>
          <div className="flex flex-wrap gap-2">
            {steps.map(([k, state]) => {
              const Icon = k === "core" ? null : channelIcon(k);
              return (
                <motion.span
                  key={k}
                  layout
                  className={`flex items-center gap-1.5 rounded-full border-2 px-3 py-1 text-xs font-bold capitalize ${
                    state === "done" ? "border-lime bg-lime text-ink" : state === "failed" ? "border-bubble bg-bubble-50 text-bubble" : "border-line bg-card text-muted"
                  }`}
                >
                  {state === "done" ? <Check className="h-3.5 w-3.5" /> : state === "failed" ? <X className="h-3.5 w-3.5" /> : <Loader2 className={`h-3.5 w-3.5 ${state === "running" ? "animate-spin" : ""}`} />}
                  {Icon && <Icon className="h-3.5 w-3.5" />}
                  {LABEL[k] || k}
                </motion.span>
              );
            })}
          </div>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
