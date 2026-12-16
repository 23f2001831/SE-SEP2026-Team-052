import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Check, GitPullRequestArrow } from "lucide-react";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { handle } from "../../lib/handle";
import { DiffView } from "../studio/DiffView";
import { applySuggestion } from "./api";
import { toast } from "../../components/Toaster";

interface SuggestionComment {
  id: string;
  author: string | null;
  body: string;
  suggestion?: string | null;
  applied_in?: number | null;
}


/**
 * Suggested edits on a post, like suggestions in a code review: each shows what it changes
 * against the current text, and the author applies it in one click (it becomes a new version).
 */
export function Suggestions({ postId, body, comments, canApply }: { postId: string; body: string; comments: SuggestionComment[]; canApply: boolean }) {
  const qc = useQueryClient();
  const apply = useMutation({
    mutationFn: (commentId: string) => applySuggestion(postId, commentId),
    onSuccess: () => {
      for (const key of ["campaign", "review", "content", "notifications"]) qc.invalidateQueries({ queryKey: [key] });
      toast("Suggestion applied · saved as a new version");
    },
  });
  const suggested = comments.filter((c) => c.suggestion);
  if (suggested.length === 0) return null;

  return (
    <div className="space-y-2">
      {suggested.map((c) => (
        <div key={c.id} className="rounded-2xl border-2 border-dashed border-grape/40 p-3">
          <p className="flex flex-wrap items-center gap-1.5 text-xs font-semibold text-grape-700 dark:text-grape-100">
            <GitPullRequestArrow className="h-3.5 w-3.5" /> {handle(c.author)} suggested an edit
            {c.applied_in ? <span className="font-normal text-muted">· applied in v{c.applied_in}</span> : null}
          </p>
          <p className="mt-1 text-xs text-muted">“{c.body}”</p>
          <div className="mt-2">
            {c.applied_in ? <p className="whitespace-pre-wrap text-sm">{c.suggestion}</p> : <DiffView before={body} after={c.suggestion!} />}
          </div>
          {canApply && !c.applied_in && (
            <div className="mt-2 flex justify-end">
              <Button size="sm" variant="lime" loading={apply.isPending && apply.variables === c.id} disabled={apply.isPending} onClick={() => apply.mutate(c.id)}>
                <Check className="h-3.5 w-3.5" /> apply suggestion
              </Button>
            </div>
          )}
        </div>
      ))}
      <ErrorNote message={apply.error ? errMsg(apply.error) : undefined} />
    </div>
  );
}
