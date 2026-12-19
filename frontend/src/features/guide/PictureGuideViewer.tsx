import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ArrowLeft, ArrowRight, Check, Images } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";
import { boxOf, shotUrl, type Box, type PictureGuide } from "./pictureGuides";

/**
 * One picture guide, a step at a time: the screenshot, with the thing to use lit up, a numbered label
 * and an arrow pointing at it, and the instruction underneath. Arrow keys move between steps.
 * The arrows and labels are drawn by the page on top of the picture, so they stay sharp at any size.
 */
export function PictureGuideViewer({ guide, onClose }: { guide: PictureGuide | null; onClose: () => void }) {
  const [index, setIndex] = useState(0);
  useEffect(() => setIndex(0), [guide]);

  const steps = guide?.steps ?? [];
  const step = steps[index];
  const last = index === steps.length - 1;

  useEffect(() => {
    if (!guide) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "ArrowRight") setIndex((i) => Math.min(i + 1, steps.length - 1));
      if (e.key === "ArrowLeft") setIndex((i) => Math.max(i - 1, 0));
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [guide, steps.length]);

  // Load the guide's other pictures in the background, so moving through it never waits.
  useEffect(() => {
    steps.forEach((s) => (new Image().src = shotUrl(s.shot)));
  }, [steps]);

  return (
    <Dialog open={!!guide} onClose={onClose} title={guide?.title ?? ""} icon={<Images className="h-5 w-5 text-grape" />} size="xl">
      {step && (
        <>
          <div className="relative overflow-hidden rounded-2xl border-2 border-fg" style={{ aspectRatio: "1280 / 800" }}>
            <img src={shotUrl(step.shot)} alt={`Screenshot: ${step.label}`} className="absolute inset-0 h-full w-full" />
            <AnimatePresence mode="wait">
              <Overlay key={index} box={boxOf(step)} number={index + 1} label={step.label} />
            </AnimatePresence>
          </div>

          <div className="mt-4 flex items-start gap-3">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border-2 border-fg bg-lime font-display text-sm font-bold text-ink">
              {index + 1}
            </span>
            <div className="min-h-[3.5rem]">
              <p className="font-display text-lg font-bold leading-tight">{step.label}</p>
              <p className="mt-0.5 text-sm text-muted">{step.text}</p>
            </div>
          </div>

          <div className="mt-4 flex items-center justify-between gap-3">
            <div className="flex items-center gap-1" role="tablist" aria-label="Steps">
              {steps.map((s, i) => (
                <button
                  key={i}
                  type="button"
                  role="tab"
                  aria-selected={i === index}
                  aria-label={`Step ${i + 1}: ${s.label}`}
                  onClick={() => setIndex(i)}
                  className={`h-2 rounded-full transition-all ${i === index ? "w-6 bg-grape" : i < index ? "w-2 bg-grape/50" : "w-2 bg-line hover:bg-muted"}`}
                />
              ))}
            </div>
            <div className="flex items-center gap-2">
              <Button variant="ghost" size="sm" disabled={index === 0} onClick={() => setIndex(index - 1)} aria-label="Previous step">
                <ArrowLeft className="h-4 w-4" />
              </Button>
              {last ? (
                <Button variant="lime" size="sm" onClick={onClose}>
                  <Check className="h-4 w-4" /> done
                </Button>
              ) : (
                <Button size="sm" onClick={() => setIndex(index + 1)}>
                  next <ArrowRight className="h-4 w-4" />
                </Button>
              )}
            </div>
          </div>
        </>
      )}
    </Dialog>
  );
}

/* ---------- the drawing on top of the picture ---------- */

const W = 1280; // the screenshots' size; the overlay draws in these units and scales with the picture
const H = 800;
const LABEL_W = 22; // the label's rough size, in % of the picture
const LABEL_H = 8;
const GAP = 11; // space between the label and the thing, in %

type Side = "below" | "above" | "right" | "left" | "inside";

/** Where the label goes: below the thing if there's room, else above, else beside it, else inside it. */
function sideFor([x, y, w, h]: Box): Side {
  if (y + h + GAP + LABEL_H < 98) return "below";
  if (y - GAP - LABEL_H > 2) return "above";
  if (x + w + GAP + LABEL_W < 98) return "right";
  if (x - GAP - LABEL_W > 2) return "left";
  return "inside";
}

const clamp = (v: number, lo: number, hi: number) => Math.min(Math.max(v, lo), hi);

function Overlay({ box, number, label }: { box: Box | null; number: number; label: string }) {
  if (!box) return null;
  // Keep the light inside the picture: a mark can run past the bottom of the screen.
  const [x, y] = [clamp(box[0], 0, 100), clamp(box[1], 0, 100)];
  const w = clamp(box[0] + box[2], 0, 100) - x;
  const h = clamp(box[1] + box[3], 0, 100) - y;
  const b: Box = [x, y, w, h];
  const side = sideFor(b);
  const cx = x + w / 2;
  const cy = y + h / 2;

  // The label's centre, and the two ends of the arrow (in %).
  let lx = clamp(cx, LABEL_W / 2 + 1, 99 - LABEL_W / 2);
  let ly = cy;
  let from: [number, number] = [lx, ly];
  let to: [number, number] = [cx, cy];
  if (side === "below") {
    ly = y + h + GAP + LABEL_H / 2;
    from = [lx, ly - LABEL_H / 2];
    to = [cx, y + h + 1];
  } else if (side === "above") {
    ly = y - GAP - LABEL_H / 2;
    from = [lx, ly + LABEL_H / 2];
    to = [cx, y - 1];
  } else if (side === "right") {
    lx = x + w + GAP + LABEL_W / 2;
    ly = clamp(cy, LABEL_H, 100 - LABEL_H);
    from = [lx - LABEL_W / 2, ly];
    to = [x + w + 0.6, ly];
  } else if (side === "left") {
    lx = x - GAP - LABEL_W / 2;
    ly = clamp(cy, LABEL_H, 100 - LABEL_H);
    from = [lx + LABEL_W / 2, ly];
    to = [x - 0.6, ly];
  } else {
    ly = clamp(y + h - LABEL_H, LABEL_H, 100 - LABEL_H);
  }

  // A gentle curve: the bend sits off to one side of the straight line between the two ends.
  const px = (v: number) => (v / 100) * W;
  const py = (v: number) => (v / 100) * H;
  const [x1, y1, x2, y2] = [px(from[0]), py(from[1]), px(to[0]), py(to[1])];
  const bend = side === "below" || side === "above" ? [(x1 + x2) / 2 + 60, (y1 + y2) / 2] : [(x1 + x2) / 2, (y1 + y2) / 2 - 50];

  return (
    <motion.div className="pointer-events-none absolute inset-0" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.2 }}>
      {/* The light: everything outside the box is dimmed. */}
      <motion.div
        className="absolute rounded-xl ring-[3px] ring-lime"
        style={{ left: `${x}%`, top: `${y}%`, width: `${w}%`, height: `${h}%`, boxShadow: "0 0 0 9999px rgba(18, 12, 36, 0.45)" }}
        initial={{ scale: 1.06 }}
        animate={{ scale: 1 }}
        transition={{ type: "spring", stiffness: 300, damping: 20 }}
      />
      {side !== "inside" && (
        <svg viewBox={`0 0 ${W} ${H}`} className="absolute inset-0 h-full w-full" aria-hidden>
          <defs>
            <marker id={`head-${number}`} viewBox="0 0 10 10" refX="8" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse">
              <path d="M0 0 L10 5 L0 10 z" fill="#C8F23A" stroke="#16122B" strokeWidth="1" />
            </marker>
          </defs>
          <motion.path
            d={`M ${x1} ${y1} Q ${bend[0]} ${bend[1]} ${x2} ${y2}`}
            fill="none"
            stroke="#C8F23A"
            strokeWidth="6"
            strokeLinecap="round"
            markerEnd={`url(#head-${number})`}
            style={{ filter: "drop-shadow(0 1px 0 #16122B) drop-shadow(0 -1px 0 #16122B)" }}
            initial={{ pathLength: 0 }}
            animate={{ pathLength: 1 }}
            transition={{ duration: 0.45, delay: 0.1 }}
          />
        </svg>
      )}
      {/* The label: the step's number and a few words. */}
      <motion.div
        className="absolute flex items-center gap-2 whitespace-nowrap rounded-full border-2 border-ink bg-lime py-1 pl-1 pr-3 text-xs font-bold text-ink shadow-pop-sm sm:text-sm"
        style={{ left: `${lx}%`, top: `${ly}%`, x: "-50%", y: "-50%" }} // centred on its spot
        initial={{ opacity: 0, scale: 0.8 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ type: "spring", stiffness: 400, damping: 22, delay: 0.25 }}
      >
        <span className="flex h-5 w-5 items-center justify-center rounded-full bg-ink text-[11px] text-lime sm:h-6 sm:w-6">{number}</span>
        {label}
      </motion.div>
    </motion.div>
  );
}
