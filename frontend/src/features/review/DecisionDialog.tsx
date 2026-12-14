import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Dialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";
import { Textarea } from "../../components/ui/textarea";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { DiffView } from "../studio/DiffView";
import { decisionMeta, type DecisionKind } from "./DecisionBar";
import { decideReviewPost } from "./api";
import { toast } from "../../components/Toaster";

/** The few fields the dialog needs, so it works for a review-board card and a studio post alike. */
export interface DecisionTarget {
  id: string;
  campaign_title: string;
  channel: string;
  body: string;
}

const HINT: Record<DecisionKind, string> = {
  approve: "What works well about this post?",
  request_changes: "What should change? The Creator sees this note next to the post.",
  suggest: "Why this change? The author sees it with your suggestion.",
  reject: "Why drop this post? It's final: nobody can edit or resubmit it.",
};

/** What the toast says once a decision is saved. */
function done(kind: DecisionKind, role?: string) {
  if (kind === "approve") return role === "manager" ? "Signed off · ready to schedule" : "Approved · a Manager signs it off next";
  if (kind === "request_changes") return "Sent back to the Creator";
  if (kind === "suggest") return "Suggestion sent";
  return "Post dropped";
}

/** Asks for the reason every decision needs; "suggest an edit" also takes the new text, like a code review. */
export function DecisionDialog({ post, kind, onClose }: { post: DecisionTarget | null; kind: DecisionKind | null; onClose: () => void }) {
  const { user } = useAuth();
  const qc = useQueryClient();
  const [reason, setReason] = useState("");
  const [suggestion, setSuggestion] = useState("");
  useEffect(() => {
    setReason("");
    setSuggestion(post?.body ?? "");
  }, [post?.id, post?.body, kind]);

  const m = useMutation({
    mutationFn: () =>
      kind === "suggest"
        ? decideReviewPost(post!.id, "request_changes", reason.trim(), suggestion.trim())
        : decideReviewPost(post!.id, kind!, reason.trim()),
    onSuccess: () => {
      for (const key of ["review", "content", "campaign", "notifications", "campaigns"]) qc.invalidateQueries({ queryKey: [key] });
      toast(done(kind!, user?.role));
      onClose();
    },
  });

  const meta = kind ? decisionMeta(kind, user?.role ?? "") : null;
  const changed = kind !== "suggest" || (suggestion.trim() !== "" && suggestion.trim() !== post?.body.trim());
  const valid = reason.trim().length >= 3 && changed;
  const Icon = meta?.icon;

  return (
    <Dialog open={!!post && !!kind} onClose={onClose} title={meta ? `${meta.label}?` : ""} icon={Icon && <Icon className="h-5 w-5" />}>
      {post && meta && kind && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (valid) m.mutate();
          }}
          className="max-h-[75vh] space-y-3 overflow-y-auto pr-1"
        >
          <p className="text-sm text-muted">
            {post.campaign_title} · <span className="capitalize">{post.channel}</span>
            {kind === "approve" && user?.role === "approver" && " · a Manager signs it off next"}
          </p>

          {kind === "suggest" && (
            <>
              <label htmlFor="review-suggestion" className="eyebrow block">
                your suggested text
              </label>
              <Textarea id="review-suggestion" rows={6} value={suggestion} onChange={(e) => setSuggestion(e.target.value)} />
              {changed && (
                <div className="rounded-2xl border border-line p-3">
                  <p className="eyebrow mb-1">what changes</p>
                  <DiffView before={post.body} after={suggestion} />
                </div>
              )}
            </>
          )}

          <label htmlFor="review-reason" className="eyebrow block">
            reason (required)
          </label>
          <Textarea
            id="review-reason"
            rows={3}
            required
            minLength={3}
            autoFocus={kind !== "suggest"}
            placeholder={HINT[kind]}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          {m.error && <ErrorNote message={errMsg(m.error)} />}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              cancel
            </Button>
            <Button type="submit" variant={meta.variant} disabled={!valid} loading={m.isPending}>
              {kind === "suggest" ? "send suggestion" : meta.label}
            </Button>
          </div>
        </form>
      )}
    </Dialog>
  );
}
