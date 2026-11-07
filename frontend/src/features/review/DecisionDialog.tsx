import { useEffect, useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CheckCircle2, RotateCcw, XCircle } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { Button } from "../../components/ui/button";
import { Textarea } from "../../components/ui/textarea";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { decideReviewPost, type ReviewAction, type ReviewPost } from "./api";

export const ACTION_META: Record<ReviewAction, { label: string; verb: string; icon: typeof CheckCircle2; variant: "lime" | "outline" | "danger"; hint: string }> = {
  approve: { label: "approve", verb: "approve", icon: CheckCircle2, variant: "lime", hint: "What works well about this post?" },
  request_changes: { label: "request changes", verb: "send back", icon: RotateCcw, variant: "outline", hint: "What should change before it can be approved?" },
  reject: { label: "reject", verb: "reject", icon: XCircle, variant: "danger", hint: "Why is this post rejected?" },
};

export function DecisionDialog({ post, action, onClose }: { post: ReviewPost | null; action: ReviewAction | null; onClose: () => void }) {
  const [reason, setReason] = useState("");
  const qc = useQueryClient();
  useEffect(() => setReason(""), [post?.id, action]);

  const m = useMutation({
    mutationFn: () => decideReviewPost(post!.id, action!, reason.trim()),
    onSuccess: () => {
      for (const key of ["review", "content", "campaign", "notifications"]) qc.invalidateQueries({ queryKey: [key] });
      onClose();
    },
  });

  const meta = action ? ACTION_META[action] : null;
  const valid = reason.trim().length >= 3;
  const Icon = meta?.icon;

  return (
    <Dialog open={!!post && !!action} onClose={onClose} title={meta ? `${meta.label}?` : ""} icon={Icon && <Icon className="h-5 w-5" />}>
      {post && meta && (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (valid) m.mutate();
          }}
          className="space-y-3"
        >
          <p className="text-sm text-muted">
            {post.campaign_title} · <span className="capitalize">{post.channel}</span>
          </p>
          <label htmlFor="review-reason" className="eyebrow block">
            reason (required)
          </label>
          <Textarea
            id="review-reason"
            rows={4}
            required
            minLength={3}
            autoFocus
            placeholder={meta.hint}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
          />
          {m.error && <ErrorNote message={errMsg(m.error)} />}
          <div className="flex justify-end gap-2">
            <Button type="button" variant="ghost" onClick={onClose}>
              nvm
            </Button>
            <Button type="submit" variant={meta.variant} disabled={!valid} loading={m.isPending}>
              {meta.verb}
            </Button>
          </div>
        </form>
      )}
    </Dialog>
  );
}
