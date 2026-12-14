import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AlertTriangle, GitCompare, MessageSquare, SendHorizontal } from "lucide-react";
import { Input } from "../../components/ui/input";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { ago } from "../../lib/time";
import { DiffView } from "../studio/DiffView";
import { VersionHistory } from "../studio/VersionHistory";
import { commentOnPost, type ReviewPost } from "./api";
import { handle } from "../../lib/handle";
import { toast } from "../../components/Toaster";


/** Always visible on a card: brand-kit warnings and what changed since the last decision. */
export function ReviewSignals({ post }: { post: ReviewPost }) {
  const versions = post.versions ?? [];
  const last = post.history[post.history.length - 1];
  const reviewedBody = last?.version ? versions.find((v) => v.number === last.version)?.body : undefined;
  const changedSince = post.status === "in_review" && reviewedBody !== undefined && reviewedBody !== post.body;
  if (!post.flags?.length && !changedSince) return null;
  return (
    <div className="mt-3 space-y-3">
      {post.flags && post.flags.length > 0 && (
        <ul className="space-y-1">
          {post.flags.map((f) => (
            <li key={f.message} className="flex items-center gap-1.5 text-xs font-medium text-tang-700">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" /> {f.message}
            </li>
          ))}
        </ul>
      )}
      {changedSince && (
        <div className="rounded-2xl border border-sky/40 bg-sky-50 p-3">
          <p className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-sky-700">
            <GitCompare className="h-3.5 w-3.5" /> changed since v{last.version}, which got “{last.reason}”
          </p>
          <DiffView before={reviewedBody!} after={post.body} />
        </div>
      )}
    </div>
  );
}

/** Inside a card's details: every version and the comment thread. */
export function ReviewThread({ post }: { post: ReviewPost }) {
  const qc = useQueryClient();
  const [text, setText] = useState("");
  const add = useMutation({
    mutationFn: () => commentOnPost(post.id, text.trim()),
    onSuccess: () => {
      setText("");
      qc.invalidateQueries({ queryKey: ["review"] });
      toast("Comment added");
    },
  });
  const versions = post.versions ?? [];
  const comments = post.comments ?? [];
  return (
    <div className="space-y-3">
      {versions.length > 0 && <VersionHistory versions={versions} reviewed={post.history.map((h) => h.version ?? 0)} />}
      <div>
        <p className="flex items-center gap-1.5 text-xs font-semibold text-muted">
          <MessageSquare className="h-3.5 w-3.5" /> comments ({comments.length})
        </p>
        {comments.length > 0 && (
          <ul className="mt-1.5 space-y-1.5">
            {comments.map((c) => (
              <li key={c.id} className="glass-strong rounded-2xl p-2.5 text-xs">
                <span className="font-semibold">{handle(c.author)}</span>{" "}
                <span className="text-muted">
                  on v{c.version} · {ago(c.at)}
                </span>
                <p className="mt-0.5">{c.body}</p>
              </li>
            ))}
          </ul>
        )}
        <form
          className="mt-2 flex gap-2"
          onSubmit={(e) => {
            e.preventDefault();
            if (text.trim().length >= 2) add.mutate();
          }}
        >
          <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Add a comment" aria-label={`Comment on ${post.campaign_title} ${post.channel} post`} className="!py-1.5" />
          <Button type="submit" size="sm" variant="outline" loading={add.isPending} aria-label="Post comment" className="shrink-0">
            <SendHorizontal className="h-3.5 w-3.5" />
          </Button>
        </form>
        <ErrorNote message={add.error ? errMsg(add.error) : undefined} />
      </div>
    </div>
  );
}
