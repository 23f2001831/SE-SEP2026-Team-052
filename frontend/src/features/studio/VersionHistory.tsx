import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, GitCompare } from "lucide-react";
import { parseDate, spring } from "../../lib/motion";
import { DiffView } from "./DiffView";
import type { Version } from "./api";

const handle = (email: string) => "@" + email.split("@")[0];

/** Every version is kept; pick one to see what it changed from the version before it. */
export function VersionHistory({ versions, reviewed }: { versions: Version[]; reviewed?: number[] }) {
  const [open, setOpen] = useState(false);
  const [pick, setPick] = useState(versions.length - 1);
  const v = versions[Math.min(pick, versions.length - 1)];
  const prev = versions[Math.min(pick, versions.length - 1) - 1];
  return (
    <div>
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-expanded={open}
        className="flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-fg"
      >
        <GitCompare className="h-3.5 w-3.5" /> version history ({versions.length})
        <motion.span animate={{ rotate: open ? 180 : 0 }} transition={spring}>
          <ChevronDown className="h-3.5 w-3.5" />
        </motion.span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={spring}
            className="overflow-hidden"
          >
            <div className="mt-2 flex flex-wrap gap-1">
              {versions.map((x, i) => (
                <button
                  key={x.number}
                  type="button"
                  onClick={() => setPick(i)}
                  title={`${x.note} · ${handle(x.created_by)}`}
                  className={`rounded-full border px-2.5 py-0.5 text-[11px] font-bold ${
                    i === pick ? "border-fg bg-fg text-card" : "border-line bg-card text-muted hover:text-fg"
                  }`}
                >
                  v{x.number}
                  {reviewed?.includes(x.number) && " ✓"}
                </button>
              ))}
            </div>
            <div className="glass-strong mt-2 rounded-2xl p-3">
              <p className="mb-2 text-[11px] text-muted">
                v{v.number} · {v.note} · {handle(v.created_by)} · {parseDate(v.created_at).toLocaleString()}
                {prev ? ` · changes from v${prev.number}` : " · first version"}
              </p>
              {prev ? <DiffView before={prev.body} after={v.body} /> : <p className="whitespace-pre-wrap text-sm">{v.body}</p>}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
