import { useEffect, useRef, useState, useSyncExternalStore } from "react";
import { AnimatePresence, motion } from "motion/react";
import { Check, ChevronDown, FlaskConical, LogOut, PartyPopper } from "lucide-react";
import { leavePractice, onPracticeChange, PRACTICE, PRACTICE_STEPS, practiceDone } from "../../demo/practice";

/**
 * The striped bar across the top in practice mode: says nothing here is real, holds the checklist
 * (which ticks itself as you do each step) and the way back to your real account.
 */
export function PracticeBar() {
  const done = useSyncExternalStore(onPracticeChange, practiceDone);
  const [open, setOpen] = useState(false);
  const [justDone, setJustDone] = useState<string | null>(null);
  const seen = useRef(done.length);
  const ref = useRef<HTMLDivElement>(null);

  // A step just ticked: name it beside the counter for a few seconds.
  useEffect(() => {
    if (done.length > seen.current) {
      setJustDone(PRACTICE_STEPS.find((s) => s.id === done[done.length - 1])?.label ?? null);
      const t = setTimeout(() => setJustDone(null), 3500);
      seen.current = done.length;
      return () => clearTimeout(t);
    }
  }, [done]);

  // Clicking elsewhere closes the checklist.
  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    window.addEventListener("mousedown", close);
    return () => window.removeEventListener("mousedown", close);
  }, [open]);

  if (!PRACTICE) return null;
  const all = done.length === PRACTICE_STEPS.length;

  return (
    <div
      className="relative z-50 border-b-2 border-fg text-ink"
      style={{ background: "repeating-linear-gradient(135deg, #C8F23A 0 14px, #E3FA92 14px 28px)" }} // brand lime, striped
      role="region"
      aria-label="Practice mode"
    >
      <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-2 px-4 py-1.5 text-sm">
        <p className="flex items-center gap-2 font-semibold">
          <FlaskConical className="h-4 w-4" />
          Practice mode
          <span className="hidden font-normal sm:inline">· nothing here is real. Switch role at the top right; reloading starts afresh.</span>
        </p>
        <div ref={ref} className="relative flex items-center gap-2">
          <AnimatePresence>
            {justDone && (
              <motion.span
                initial={{ opacity: 0, x: 8 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0 }}
                className="hidden items-center gap-1 rounded-full bg-ink px-2.5 py-0.5 text-xs font-semibold text-lime md:flex"
                role="status"
              >
                <Check className="h-3.5 w-3.5" /> {justDone}
              </motion.span>
            )}
          </AnimatePresence>
          <button
            type="button"
            onClick={() => setOpen((o) => !o)}
            aria-expanded={open}
            className="flex items-center gap-1.5 rounded-full border-2 border-ink bg-white px-3 py-0.5 text-xs font-bold"
          >
            checklist {done.length}/{PRACTICE_STEPS.length}
            <ChevronDown className={`h-3.5 w-3.5 transition-transform ${open ? "rotate-180" : ""}`} />
          </button>
          <button
            type="button"
            onClick={leavePractice}
            className="flex items-center gap-1.5 rounded-full bg-ink px-3 py-1 text-xs font-bold text-white hover:bg-black"
          >
            <LogOut className="h-3.5 w-3.5" /> leave practice
          </button>

          <AnimatePresence>
            {open && (
              <motion.div
                initial={{ opacity: 0, y: -6 }}
                animate={{ opacity: 1, y: 0 }}
                exit={{ opacity: 0, y: -6 }}
                className="absolute right-0 top-full mt-2 w-80 rounded-3xl border-2 border-fg bg-card p-4 text-fg shadow-pop"
              >
                <p className="eyebrow">Try the whole flow</p>
                {all ? (
                  <p className="mt-1 flex items-center gap-2 font-display font-bold">
                    <PartyPopper className="h-5 w-5 text-grape" /> All done. You know the whole flow!
                  </p>
                ) : (
                  <p className="mt-1 text-xs text-muted">Each step ticks itself when you do it.</p>
                )}
                <ol className="mt-3 space-y-2.5">
                  {PRACTICE_STEPS.map((s) => {
                    const ok = done.includes(s.id);
                    return (
                      <li key={s.id} className="flex gap-2.5">
                        <span
                          className={`mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full border-2 border-fg ${ok ? "bg-lime text-ink" : "bg-card"}`}
                        >
                          {ok && <Check className="h-3 w-3" />}
                        </span>
                        <div>
                          <p className={`text-sm font-semibold leading-tight ${ok ? "text-muted line-through" : ""}`}>{s.label}</p>
                          <p className="text-xs text-muted">{s.hint}</p>
                        </div>
                      </li>
                    );
                  })}
                </ol>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </div>
  );
}
