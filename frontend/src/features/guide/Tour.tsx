import { createContext, useCallback, useContext, useEffect, useLayoutEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, Check, X } from "lucide-react";
import { listCampaigns } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { Button } from "../../components/ui/button";
import { tourFor, type TourStop } from "./tours";

/**
 * The guided tour. It dims the screen, lights up one thing at a time and explains it in a small card
 * with an arrow pointing at it. Back / Next move between stops (or the arrow keys), Escape ends it.
 * The lit thing can't be clicked during the tour, so following along never changes anything.
 */

interface GuideState {
  running: boolean;
  start: () => void;
}

const Ctx = createContext<GuideState | null>(null);

export function useGuide(): GuideState {
  const ctx = useContext(Ctx);
  if (!ctx) throw new Error("useGuide must be used inside GuideProvider");
  return ctx;
}

export function GuideProvider({ children }: { children: ReactNode }) {
  const [running, setRunning] = useState(false);
  const value = useMemo(() => ({ running, start: () => setRunning(true) }), [running]);
  return (
    <Ctx.Provider value={value}>
      {children}
      {running && <TourOverlay onEnd={() => setRunning(false)} />}
    </Ctx.Provider>
  );
}

const PAD = 8; // space between the lit thing and the edge of the light
const CARD_W = 340;
const WAIT_MS = 2500; // how long a stop waits for its page to show the thing before skipping it

type Box = { top: number; left: number; width: number; height: number };

/** The thing a stop points at, if it's on screen now (the first visible one when several match). */
function findTarget(name: string): HTMLElement | null {
  const all = document.querySelectorAll<HTMLElement>(`[data-tour="${name}"]`);
  for (const el of all) {
    const r = el.getBoundingClientRect();
    if (r.width > 0 && r.height > 0) return el;
  }
  return null;
}

function TourOverlay({ onEnd }: { onEnd: () => void }) {
  const { user } = useAuth();
  const stops = useMemo(() => tourFor(user?.role), [user?.role]);
  const nav = useNavigate();
  const location = useLocation();
  const [index, setIndex] = useState(0);
  const [box, setBox] = useState<Box | null>(null);
  const direction = useRef(1); // which way to skip a stop whose thing isn't there
  const campaignPath = useRef<string | null | undefined>(undefined); // undefined = not looked up yet

  const stop: TourStop | undefined = stops[index];

  // A stop whose thing isn't on screen is passed over, in the direction you were going
  // (going back past the first stop goes forward instead).
  const skip = useCallback(() => {
    if (index + direction.current < 0) direction.current = 1;
    setBox(null);
    setIndex(index + direction.current);
  }, [index]);

  const go = useCallback(
    (next: number) => {
      direction.current = next >= index ? 1 : -1;
      if (next < 0) return;
      if (next >= stops.length) return onEnd();
      setBox(null);
      setIndex(next);
    },
    [index, stops.length, onEnd]
  );

  // 1. Open the stop's page. ":campaign" means the first campaign you're on; with none, those stops are skipped.
  useEffect(() => {
    if (!stop) return;
    let cancelled = false;
    (async () => {
      let path = stop.path;
      if (path === ":campaign") {
        if (campaignPath.current === undefined) {
          const campaigns = await listCampaigns().catch(() => []);
          const mine = campaigns.find((c) => c.assigned !== false);
          campaignPath.current = mine ? `/campaigns/${mine.id}` : null;
        }
        if (cancelled) return;
        if (!campaignPath.current) return skip();
        path = campaignPath.current;
      }
      if (location.pathname !== path) nav(path);
    })();
    return () => {
      cancelled = true;
    };
    // Only when the stop changes: following the tour's own navigation must not re-run it.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [stop]);

  // Past the last stop (every remaining one skipped): finish.
  useEffect(() => {
    if (index >= stops.length) onEnd();
  }, [index, stops.length, onEnd]);

  // 2. Wait for the thing to appear, bring it into view, then keep the light on it as the page moves.
  useLayoutEffect(() => {
    if (!stop) return;
    const started = Date.now();
    let scrolled = false;
    const measure = () => {
      const el = findTarget(stop.target);
      if (!el) {
        if (Date.now() - started > WAIT_MS) skip();
        return;
      }
      if (!scrolled) {
        el.scrollIntoView({ block: "center", behavior: "smooth" });
        scrolled = true;
      }
      const r = el.getBoundingClientRect();
      setBox((b) =>
        b && b.top === r.top && b.left === r.left && b.width === r.width && b.height === r.height
          ? b
          : { top: r.top, left: r.left, width: r.width, height: r.height }
      );
    };
    measure();
    const timer = setInterval(measure, 120);
    window.addEventListener("resize", measure);
    return () => {
      clearInterval(timer);
      window.removeEventListener("resize", measure);
    };
  }, [stop, skip]);

  // Keyboard: arrows move, Escape ends.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onEnd();
      else if (e.key === "ArrowRight") go(index + 1);
      else if (e.key === "ArrowLeft") go(index - 1);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [go, index, onEnd]);

  if (!stop) return null;
  const last = index === stops.length - 1;

  return (
    <div className="fixed inset-0 z-[70]" aria-live="polite">
      {/* Catches every click, so the page underneath stays as it is during the tour. */}
      <div className="absolute inset-0" onClick={(e) => e.stopPropagation()} />
      {box ? (
        <motion.div
          className="pointer-events-none absolute rounded-2xl ring-4 ring-lime"
          style={{ boxShadow: "0 0 0 9999px rgba(18, 12, 36, 0.62)" }}
          initial={false}
          animate={{ top: box.top - PAD, left: box.left - PAD, width: box.width + PAD * 2, height: box.height + PAD * 2 }}
          transition={{ type: "spring", stiffness: 260, damping: 30 }}
        />
      ) : (
        <div className="absolute inset-0 bg-[rgba(18,12,36,0.62)]" />
      )}
      <AnimatePresence mode="wait">
        {box && <Card key={index} stop={stop} box={box} index={index} total={stops.length} last={last} onBack={() => go(index - 1)} onNext={() => go(index + 1)} onEnd={onEnd} />}
      </AnimatePresence>
    </div>
  );
}

/** Where the card goes: under the lit thing if there's room, else above it, else at the bottom of the screen. */
function placeCard(box: Box, cardH: number) {
  const vw = window.innerWidth;
  const vh = window.innerHeight;
  const gap = PAD + 16;
  const width = Math.min(CARD_W, vw - 24);
  const centre = box.left + box.width / 2;
  const left = Math.min(Math.max(centre - width / 2, 12), vw - width - 12);
  const arrowX = Math.min(Math.max(centre - left, 24), width - 24);
  if (box.top + box.height + gap + cardH < vh) return { top: box.top + box.height + gap, left, width, arrow: "up" as const, arrowX };
  if (box.top - gap - cardH > 0) return { top: box.top - gap - cardH, left, width, arrow: "down" as const, arrowX };
  return { top: vh - cardH - 24, left: (vw - width) / 2, width, arrow: null, arrowX };
}

function Card({
  stop,
  box,
  index,
  total,
  last,
  onBack,
  onNext,
  onEnd,
}: {
  stop: TourStop;
  box: Box;
  index: number;
  total: number;
  last: boolean;
  onBack: () => void;
  onNext: () => void;
  onEnd: () => void;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const next = useRef<HTMLButtonElement>(null);
  const [height, setHeight] = useState(190);
  useLayoutEffect(() => {
    if (ref.current) setHeight(ref.current.offsetHeight);
  }, [stop]);
  useEffect(() => next.current?.focus(), []);
  const at = placeCard(box, height);

  return (
    <motion.div
      ref={ref}
      role="dialog"
      aria-label={`Tour, step ${index + 1} of ${total}: ${stop.title}`}
      className="absolute rounded-3xl border-2 border-fg bg-card p-4 shadow-pop"
      style={{ top: at.top, left: at.left, width: at.width }}
      initial={{ opacity: 0, y: at.arrow === "down" ? -8 : 8, scale: 0.97 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, scale: 0.97, transition: { duration: 0.12 } }}
      transition={{ type: "spring", stiffness: 380, damping: 30 }}
    >
      {/* The arrow: a small square turned 45°, poking out of the card's edge towards the lit thing. */}
      {at.arrow && (
        <span
          aria-hidden
          className={`absolute h-4 w-4 rotate-45 border-fg bg-card ${at.arrow === "up" ? "-top-[9px] border-l-2 border-t-2" : "-bottom-[9px] border-b-2 border-r-2"}`}
          style={{ left: at.arrowX - 8 }}
        />
      )}
      <div className="flex items-start justify-between gap-3">
        <p className="eyebrow">
          Step {index + 1} of {total}
        </p>
        <button type="button" onClick={onEnd} className="-mr-1 -mt-1 rounded-full p-1 text-muted hover:text-fg" aria-label="End the tour">
          <X className="h-4 w-4" />
        </button>
      </div>
      <h2 className="mt-1 font-display text-lg font-bold leading-tight">{stop.title}</h2>
      <p className="mt-1.5 text-sm text-muted">{stop.body}</p>
      <div className="mt-4 flex items-center justify-between gap-2">
        {/* Progress dots: one per stop, the current one long. */}
        <div className="flex items-center gap-1" aria-hidden>
          {Array.from({ length: total }, (_, i) => (
            <span key={i} className={`h-1.5 rounded-full transition-all ${i === index ? "w-4 bg-grape" : i < index ? "w-1.5 bg-grape/50" : "w-1.5 bg-line"}`} />
          ))}
        </div>
        <div className="flex items-center gap-1.5">
          {index > 0 && (
            <Button variant="ghost" size="sm" onClick={onBack} aria-label="Previous step">
              <ArrowLeft className="h-4 w-4" />
            </Button>
          )}
          <Button ref={next} variant={last ? "lime" : "primary"} size="sm" onClick={onNext}>
            {last ? (
              <>
                <Check className="h-4 w-4" /> done
              </>
            ) : (
              <>
                next <ArrowRight className="h-4 w-4" />
              </>
            )}
          </Button>
        </div>
      </div>
    </motion.div>
  );
}
