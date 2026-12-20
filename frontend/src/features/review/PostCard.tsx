import { Link } from "react-router-dom";
import { AlertTriangle, ArrowRight, GitCompare, Hourglass, MessageSquare, UserRound } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { handle } from "../../lib/handle";
import { ago } from "../../lib/time";
import { useImageSrc } from "../studio/useImageSrc";
import { useImageUrl } from "../studio/useImageUrl";
import type { ReviewPost } from "./api";

/** Who a post in review waits on, when it isn't you: its Approvers, or the Managers when it has none. */
function waitingOn(post: ReviewPost): string | null {
  if (post.status !== "in_review" || post.to_do || post.approvers === undefined) return null;
  return post.approvers.length ? post.approvers.map(handle).join(", ") : "a Manager";
}

/** A post on the review board: enough to pick it, never the whole thing. Opens the post's own page. */
export function PostCard({ post, highlight }: { post: ReviewPost; highlight?: boolean }) {
  const imageUrl = useImageUrl(post.image);
  const legacyImageUrl = useImageSrc(post.image_url);
  const previewImage = imageUrl ?? legacyImageUrl;
  const last = post.history[post.history.length - 1];
  const changed = post.status === "in_review" && last?.version !== undefined && last.version !== post.current_version;
  const flags = post.flags?.length ?? 0;
  const comments = post.comments?.length ?? 0;
  return (
    <Link
      to={`/posts/${post.id}`}
      className={`glass group flex h-full flex-col rounded-3xl p-4 transition hover:-translate-y-0.5 hover:shadow-soft ${highlight ? "ring-4 ring-grape/40" : ""}`}
    >
      <div className="flex items-center gap-1.5">
        <Badge tone={post.channel} />
        <Badge tone={post.status} />
        {post.scorecard && <ScoreChip score={post.scorecard.score} passed={post.scorecard.passed} />}
        {post.to_do && <span className="ml-auto rounded-full bg-lime px-2 py-0.5 text-[10px] font-bold text-ink">your turn</span>}
      </div>
      <h2 className="mt-2.5 truncate font-display text-base font-bold">{post.campaign_title}</h2>
      <div className="mt-1.5 flex gap-3">
        <p className="line-clamp-3 min-w-0 flex-1 whitespace-pre-line text-sm text-fg/80">{post.body}</p>
        {previewImage && <img src={previewImage} alt="" className="h-16 w-16 shrink-0 rounded-xl border border-line object-cover" />}
      </div>
      <div className="mt-auto flex flex-wrap items-center gap-x-3 gap-y-1 pt-3 text-[11px] text-muted">
        <span className="flex items-center gap-1">
          <UserRound className="h-3 w-3" /> {handle(post.author)} · {ago(post.submitted_at)}
        </span>
        {changed && (
          <span className="flex items-center gap-1 font-semibold text-sky-700 dark:text-sky">
            <GitCompare className="h-3 w-3" /> changed since v{last.version}
          </span>
        )}
        {flags > 0 && (
          <span className="flex items-center gap-1 font-semibold text-tang">
            <AlertTriangle className="h-3 w-3" /> {flags} brand flag{flags === 1 ? "" : "s"}
          </span>
        )}
        {waitingOn(post) && (
          <span className="flex items-center gap-1">
            <Hourglass className="h-3 w-3" /> waiting on {waitingOn(post)}
          </span>
        )}
        {comments > 0 && (
          <span className="flex items-center gap-1">
            <MessageSquare className="h-3 w-3" /> {comments}
          </span>
        )}
        <span className="ml-auto flex items-center gap-1 font-semibold text-fg opacity-60 transition group-hover:opacity-100">
          open <ArrowRight className="h-3 w-3" />
        </span>
      </div>
    </Link>
  );
}

/** The AI critic's score in a few characters. */
export function ScoreChip({ score, passed }: { score: number | null; passed: boolean }) {
  if (score === null) return null;
  return (
    <span
      title="AI critic score"
      className={`ml-auto rounded-full px-2 py-0.5 text-[11px] font-bold ${passed ? "bg-lime-50 text-lime-800 dark:text-lime" : "bg-tang-50 text-tang"}`}
    >
      AI {score}
    </span>
  );
}
