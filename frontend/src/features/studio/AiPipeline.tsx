import { useEffect, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { CheckCircle2, Gauge, PenLine, RotateCcw, ShieldCheck, type LucideIcon } from "lucide-react";
import type { AiRun } from "./api";

export interface Stage {
  label: string;
  icon: LucideIcon;
  tint: string;
}
/** The four stops of the writer-critic loop, left to right. */
const STAGES: Stage[] = [
  { label: "Writer", icon: PenLine, tint: "bg-grape-50 text-grape-700 dark:text-grape-100" },
  { label: "Brand check", icon: ShieldCheck, tint: "bg-sky-50 text-sky-700 dark:text-sky" },
  { label: "Critic", icon: Gauge, tint: "bg-tang-50 text-tang" },
  { label: "Ready", icon: CheckCircle2, tint: "bg-lime-50 text-lime-800 dark:text-lime" },
];
const STEP_MS = 750; // how long each step of a replay stays on screen

type Tone = "ok" | "warn" | "plain";
/** One moment of the replay: which stop is lit, what it says, and whether the critic sent the draft back. */
export interface Frame {
  stage: number;
  round: number;
  caption: string;
  tone: Tone;
  loopBack?: string; // the critic's first fix, shown on the arrow back to the writer
}

const words = (text: string) => (text.trim() ? text.trim().split(/\s+/).length : 0);
const who = (provider: string, model: string) => (provider === "fake" ? "offline writer" : provider === "demo" ? model : `${provider} · ${model}`);

/** Turns a finished run into the steps it really took, so the replay shows what happened, not a guess. */
function framesOf(run: AiRun): Frame[] {
  const frames: Frame[] = [];
  run.rounds.forEach((r, i) => {
    const last = i === run.rounds.length - 1;
    const flags = r.critic.flags.length;
    frames.push({ stage: 0, round: r.round, caption: `${words(r.writer.text)} words · ${who(r.writer.provider, r.writer.model)}`, tone: "plain" });
    frames.push({ stage: 1, round: r.round, caption: flags ? `${flags} ${flags === 1 ? "flag" : "flags"}` : "no flags", tone: flags ? "warn" : "ok" });
    frames.push({
      stage: 2,
      round: r.round,
      caption: r.critic.score !== null ? `${r.critic.score}/100 · ${r.critic.passed ? "passed" : "needs work"}` : "no AI score",
      tone: r.critic.passed ? "ok" : "warn",
    });
    if (!last) frames.push({ stage: 2, round: r.round, caption: "sent back to the writer", tone: "warn", loopBack: r.critic.fix[0] ?? "revise it" });
  });
  frames.push({
    stage: 3,
    round: run.rounds.length,
    caption: run.passed ? `passed in round ${run.kept_round} · saved as v${run.version}` : `kept round ${run.kept_round} (best score) · v${run.version}`,
    tone: run.passed ? "ok" : "warn",
  });
  return frames;
}

/**
 * The writer-critic loop as a moving pipeline: Writer → Brand check → Critic → Ready.
 * While the AI works it cycles through the stops (the API answers once, at the end, so it can't show live rounds).
 * When the run comes back it replays every real round, including each time the critic sent the draft back.
 */
export function AiPipeline({ run, pending, replay, instruction = "" }: { run: AiRun | null; pending: boolean; replay: boolean; instruction?: string }) {
  return (
    <Pipeline
      title="Writer + critic"
      stages={STAGES}
      frames={run ? framesOf(run) : []}
      runKey={run?.run ?? null}
      rounds={run?.rounds.length ?? 0}
      pending={pending}
      replay={replay}
      pendingText="writing and reviewing… free models can take up to a minute"
      loopLabel={(round) => `Critic → Writer, round ${round + 1}: `}
      intro={
        // What the writer was told, so it's plain the instruction reached it (the critic scores it too).
        instruction ? (
          <>
            <span className="font-semibold">Your instruction: </span>“{instruction}”
            <span className="text-muted"> · the writer follows it and the critic scores whether it did</span>
          </>
        ) : (
          <span className="text-muted">No instruction: a fresh draft from the brief and core message.</span>
        )
      }
    />
  );
}

/**
 * Any maker-critic loop as a moving pipeline (the text loop above, the image critic in ImageBox).
 * While working it cycles through the stops before the last; with ``frames`` it replays what really happened.
 */
export function Pipeline({ title, stages, frames, runKey, rounds, pending, replay, pendingText, loopLabel, intro }: {
  title: string;
  stages: Stage[];
  frames: Frame[];
  runKey: string | number | null; // a new key restarts the replay
  rounds: number;
  pending: boolean;
  replay: boolean;
  pendingText: string;
  loopLabel: (round: number) => string;
  intro?: React.ReactNode;
}) {
  const [at, setAt] = useState(replay ? 0 : Math.max(frames.length - 1, 0));
  const [tick, setTick] = useState(0);

  // A new run starts its replay from the first step (or shows the end straight away for an older run).
  useEffect(() => setAt(replay ? 0 : Math.max(frames.length - 1, 0)), [runKey, replay]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (pending || runKey === null || at >= frames.length - 1) return;
    const t = setTimeout(() => setAt((a) => a + 1), STEP_MS);
    return () => clearTimeout(t);
  }, [pending, runKey, at, frames.length]);
  useEffect(() => {
    if (!pending) return;
    const t = setInterval(() => setTick((n) => n + 1), 900);
    return () => clearInterval(t);
  }, [pending]);

  const frame: Frame | undefined = pending ? undefined : frames[at];
  const stage = pending ? tick % (stages.length - 1) : frame?.stage ?? 0;
  // What each stop last said in this replay, so earlier stops keep their result as the light moves on.
  const captions: (Frame | undefined)[] = stages.map((_, s) => (pending ? undefined : [...frames.slice(0, at + 1)].reverse().find((f) => f.stage === s && !f.loopBack)));
  const done = !pending && runKey !== null && at >= frames.length - 1;

  return (
    <div className="rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm" aria-label={`${title} pipeline`}>
      <div className="mb-3 flex items-center justify-between gap-2 text-[11px] font-semibold">
        <span className="eyebrow">{title}</span>
        <span className="text-muted" aria-live="polite">
          {pending ? pendingText : frame ? `round ${frame.round} of ${rounds}${done ? " · done" : ""}` : ""}
        </span>
      </div>

      {intro && <p className="mb-3 rounded-xl bg-haze/70 px-2.5 py-1.5 text-[11px]">{intro}</p>}

      <div className="flex items-stretch">
        {stages.map((s, i) => {
          const lit = i === stage;
          const past = !pending && (i < stage || done);
          const cap = captions[i];
          const Icon = s.icon;
          return (
            <div key={s.label} className="flex min-w-0 flex-1 items-center">
              <motion.div
                animate={{ scale: lit ? 1.04 : 1, opacity: lit || past ? 1 : 0.45 }}
                transition={{ type: "spring", stiffness: 300, damping: 22 }}
                className={`flex min-w-0 flex-1 flex-col items-center rounded-2xl border-2 px-1.5 py-2 text-center ${lit ? "border-fg bg-card shadow-pop-sm" : "border-line bg-card/60"}`}
              >
                <span className={`relative flex h-8 w-8 items-center justify-center rounded-full ${s.tint}`}>
                  <Icon className="h-4 w-4" />
                  {lit && pending && <motion.span className="absolute inset-0 rounded-full border-2 border-current" animate={{ scale: [1, 1.5], opacity: [0.7, 0] }} transition={{ duration: 0.9, repeat: Infinity }} />}
                </span>
                <span className="mt-1 text-[11px] font-bold">{s.label}</span>
                <span
                  className={`mt-0.5 line-clamp-2 min-h-[1.75rem] text-[10px] leading-tight ${
                    cap?.tone === "ok" ? "text-lime-800 dark:text-lime" : cap?.tone === "warn" ? "text-tang" : "text-muted"
                  }`}
                >
                  {cap?.caption ?? (lit && pending ? "working…" : "")}
                </span>
              </motion.div>
              {i < stages.length - 1 && (
                <div className="relative mx-1 h-0.5 w-3 shrink-0 overflow-hidden rounded-full bg-line sm:w-6">
                  {/* While working, the dot runs ahead of the lit stop; in a replay it crosses the link just taken. */}
                  {(pending ? i === stage : i === stage - 1) && (
                    <motion.span
                      key={`${at}-${tick}-${i}`}
                      className="absolute inset-y-0 left-0 w-2 rounded-full bg-fg"
                      initial={{ x: "-100%" }}
                      animate={{ x: "300%" }}
                      transition={{ duration: 0.6, ease: "easeInOut", repeat: pending ? Infinity : 0 }}
                    />
                  )}
                  {past && !pending && <span className="absolute inset-0 bg-fg/60" />}
                </div>
              )}
            </div>
          );
        })}
      </div>

      {/* The critic sending the draft back for another round. */}
      <AnimatePresence>
        {frame?.loopBack && (
          <motion.div
            key={`loop-${frame.round}`}
            initial={{ opacity: 0, x: 40 }}
            animate={{ opacity: 1, x: 0 }}
            exit={{ opacity: 0, x: -40 }}
            className="mt-2 flex items-start gap-1.5 rounded-xl border border-tang/40 bg-tang-50 px-2.5 py-1.5 text-[11px]"
          >
            <RotateCcw className="mt-0.5 h-3.5 w-3.5 shrink-0 text-tang" />
            <span>
              <span className="font-semibold text-tang">{loopLabel(frame.round)}</span>
              {frame.loopBack}
            </span>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
