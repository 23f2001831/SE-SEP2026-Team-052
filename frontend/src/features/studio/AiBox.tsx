import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, ChevronDown, History, Sparkles, Wand2 } from "lucide-react";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { Scorecard } from "../review/Scorecard";
import { AiPipeline } from "./AiPipeline";
import { aiDraft, aiSteps, campaignKey, refinePiece, type AiRun, type CampaignDetail, type PieceDetail } from "./api";
import { usePieceAction } from "./usePieceAction";

const REFINEMENTS = [
  { kind: "shorter", label: "shorter" },
  { kind: "punchier", label: "punchier" },
  { kind: "formal", label: "more formal" },
  { kind: "stat", label: "add a stat" },
];

const stepsKey = (pieceId: string) => ["ai-steps", String(pieceId)];

/** Runs the writer-critic loop for one post and puts the new version and the run into the caches. */
export function useAiDraft(pieceId: string, campaignId: string) {
  const qc = useQueryClient();
  return useMutation({
    mutationFn: (feedback: string) => aiDraft(pieceId, feedback),
    onSuccess: (res) => {
      qc.setQueryData<CampaignDetail>(campaignKey(campaignId), (c) =>
        c ? { ...c, pieces: c.pieces.map((p) => (p.id === res.post.id ? { ...res.post, ai_notice: res.notice } : p)) } : c
      );
      qc.setQueryData<AiRun[]>(stepsKey(pieceId), (old) => [res.run, ...(old ?? [])]);
      qc.invalidateQueries({ queryKey: ["content"] });
    },
  });
}
export type AiDraftMutation = ReturnType<typeof useAiDraft>;

/**
 * "Tell the AI what to change": a writer drafts, the brand checker and a second AI critique it, and the writer
 * revises, up to three rounds, shown as a moving pipeline. The Creator steers it and keeps the final say.
 */
export function AiBox({ piece, campaignId, ai, disabled, disabledReason }: {
  piece: PieceDetail;
  campaignId: string;
  ai: AiDraftMutation;
  disabled: boolean;
  disabledReason?: string;
}) {
  const [feedback, setFeedback] = useState("");
  const steps = useQuery({ queryKey: stepsKey(piece.id), queryFn: () => aiSteps(piece.id) });
  const refine = usePieceAction(campaignId, (kind: string) => refinePiece(piece.id, kind));
  const busy = disabled || ai.isPending || refine.isPending;
  const error = [ai, refine].find((m) => m.error)?.error;
  // The run just made replays step by step; an older one shows its end result.
  const fresh = ai.data?.post.id === piece.id ? ai.data.run : null;
  const latest = fresh ?? steps.data?.[0] ?? null;
  // The pipeline belongs to the version it wrote. Once the post has moved on (an edit, a quick fix, a suggestion
  // applied), showing it would claim the critic passed text it never saw.
  const current = latest !== null && latest.version === piece.current_version;
  const notice = piece.ai_notice;

  return (
    <div className="mt-4 rounded-2xl border border-grape/30 bg-grape-50 p-3">
      <p className="flex items-center gap-1.5 text-xs font-semibold text-grape-700 dark:text-grape-100">
        <Sparkles className="h-3.5 w-3.5" /> Tell the AI what to change
      </p>
      <form
        className="mt-2 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          ai.mutate(feedback.trim(), { onSuccess: () => setFeedback("") });
        }}
      >
        <Input
          value={feedback}
          onChange={(e) => setFeedback(e.target.value)}
          maxLength={300}
          placeholder="e.g. lead with the price, mention the free shipping (or leave empty for a fresh draft)"
          aria-label="What the AI should change"
        />
        <Button type="submit" size="sm" variant="lime" loading={ai.isPending} disabled={busy} className="shrink-0" title={disabled ? disabledReason : undefined}>
          <Wand2 className="h-3.5 w-3.5" /> {ai.isPending ? "working…" : "write with AI"}
        </Button>
      </form>
      {disabled && disabledReason && <p className="mt-1 text-[11px] text-muted">{disabledReason}</p>}

      <div className="mt-2 flex flex-wrap items-center gap-1.5">
        <span className="text-[11px] text-muted">quick:</span>
        {REFINEMENTS.map((r) => (
          <Button key={r.kind} size="sm" variant="ghost" disabled={busy} onClick={() => refine.mutate(r.kind)}>
            {r.label}
          </Button>
        ))}
      </div>

      {notice && (
        <p className="mt-3 flex items-start gap-1.5 rounded-xl border border-tang/40 bg-tang-50 px-2.5 py-1.5 text-[11px] text-tang">
          <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {notice}
        </p>
      )}
      <ErrorNote message={error ? errMsg(error) : undefined} />

      {(ai.isPending || (latest && current)) && (
        <div className="mt-3">
          <AiPipeline
            run={ai.isPending ? null : latest}
            pending={ai.isPending}
            replay={!!fresh}
            instruction={ai.isPending ? ai.variables ?? "" : latest?.feedback ?? ""}
          />
        </div>
      )}
      {!ai.isPending && latest && !current && (
        <p className="mt-3 flex items-start gap-1.5 text-[11px] text-muted">
          <History className="mt-0.5 h-3.5 w-3.5 shrink-0" />
          The last AI run saved v{latest.version}; the post has changed since (now v{piece.current_version}). Press write with AI to have this
          version written and checked.
        </p>
      )}
      {!ai.isPending && piece.scorecard && (
        <div className="mt-3">
          <Scorecard card={piece.scorecard} title={`AI critic on v${piece.current_version}`} />
        </div>
      )}
      {!ai.isPending && latest && <Rounds run={latest} />}
    </div>
  );
}

/** Every round of a run: what the writer wrote and how the critic scored it. */
function Rounds({ run }: { run: AiRun }) {
  const [open, setOpen] = useState<number | null>(null);
  return (
    <details className="mt-3 text-xs">
      <summary className="cursor-pointer font-semibold text-muted hover:text-fg">
        see every round of run {run.run}
        {run.feedback && <span className="font-normal"> · steered: “{run.feedback}”</span>}
      </summary>
      <div className="mt-2 space-y-1.5">
        {run.rounds.map((r) => {
          const isOpen = open === r.round;
          const kept = r.round === run.kept_round;
          return (
            <div key={r.round} className={`rounded-xl border bg-card p-2 ${kept ? "border-fg" : "border-line"}`}>
              <button type="button" onClick={() => setOpen(isOpen ? null : r.round)} className="flex w-full items-center justify-between gap-2 text-left" aria-expanded={isOpen}>
                <span>
                  <span className="font-bold">Round {r.round}</span>{" "}
                  <span className="text-muted">
                    {r.critic.score !== null ? `${r.critic.score}/100` : "no AI score"} · {r.critic.passed ? "passed" : r.critic.fix[0] ?? "code checks found nothing"}
                  </span>
                  {kept && <span className="ml-1 font-semibold">· kept</span>}
                </span>
                <ChevronDown className={`h-3.5 w-3.5 shrink-0 transition ${isOpen ? "rotate-180" : ""}`} />
              </button>
              {isOpen && (
                <div className="mt-2 space-y-2">
                  <p className="text-[10px] text-muted">written by {r.writer.provider === "fake" ? "the offline writer" : `${r.writer.provider} · ${r.writer.model}`}</p>
                  <p className="max-h-48 overflow-auto whitespace-pre-line rounded-lg bg-haze/60 p-2">{r.writer.text}</p>
                  <Scorecard card={r.critic} title={`Round ${r.round} review`} />
                </div>
              )}
            </div>
          );
        })}
      </div>
    </details>
  );
}
