import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, Expand, History, UserRound } from "lucide-react";
import { TiltCard } from "../../components/motion/TiltCard";
import { Badge } from "../../components/ui/badge";
import { parseDate, spring } from "../../lib/motion";
import { DecisionBar, type DecisionKind } from "./DecisionBar";
import { ReviewSignals, ReviewThread } from "./ReviewExtras";
import { Suggestions } from "./Suggestions";
import { Scorecard } from "./Scorecard";
import type { ReviewPost } from "./api";
import { handle } from "../../lib/handle";
import { useImageSrc } from "../studio/useImageSrc";
import { PublishScheduler } from "../calendar/PublishScheduler";
import type { CalendarPost, PublishNowResponse } from "../calendar/api";

export function PostCard({
  post,
  role,
  canReview,
  highlight,
  onOpen,
  onDecide,
  onPublished,
  onScheduled,
}: {
  post: ReviewPost;
  role: string;
  canReview: boolean;
  highlight?: boolean;
  onOpen?: () => void;
  onDecide: (kind: DecisionKind) => void;
  onPublished?: (res: PublishNowResponse) => void;
  onScheduled?: (post: CalendarPost) => void;
}) {
  const [open, setOpen] = useState(!!highlight);
  const imgSrc = useImageSrc(post.image_url);
  const historyId = `history-${post.id}`;

  return (
    <TiltCard
      className={`glass h-full rounded-3xl p-5 transition ${
        onOpen ? "cursor-pointer hover:ring-2 hover:ring-fg/30" : ""
      } ${highlight ? "ring-4 ring-grape/40" : ""}`}
      onClick={onOpen}
    >
      <div className="flex flex-wrap items-center justify-between gap-1.5">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={post.channel} />
          <Badge tone={post.status} />
        </div>
        {onOpen && (
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onOpen();
            }}
            className="inline-flex items-center gap-1 rounded-full border border-line px-2 py-0.5 text-[11px] font-semibold text-muted hover:border-fg hover:text-fg"
            aria-label={`Open full details for ${post.campaign_title}`}
          >
            <Expand className="h-3 w-3" /> inspect
          </button>
        )}
      </div>

      <h2 className="mt-3 font-display text-lg font-bold">{post.campaign_title}</h2>
      {imgSrc && (
        <div className="mt-2 overflow-hidden rounded-2xl border border-line bg-black/5">
          <img src={imgSrc} alt={`${post.channel} visual`} className="max-h-48 w-full object-cover" />
        </div>
      )}
      <p className="mt-1 line-clamp-4 whitespace-pre-line text-sm">{post.body}</p>
      <p className="mt-3 flex items-center gap-1.5 text-xs text-muted">
        <UserRound className="h-3.5 w-3.5" /> {handle(post.author)} · submitted {parseDate(post.submitted_at).toLocaleDateString()}
        {post.current_version ? ` · v${post.current_version}` : ""}
      </p>

      {post.status === "awaiting_signoff" && (
        <p className="mt-3 text-xs font-medium text-grape-700 dark:text-grape-100">
          Approved by an Approver; waiting for a Manager's sign-off.
        </p>
      )}

      {canReview && (
        <div className="mt-4" onClick={(e) => e.stopPropagation()}>
          <DecisionBar role={role} label={`${post.campaign_title} ${post.channel} post`} onDecide={onDecide} />
        </div>
      )}

      {post.comments && post.comments.some((c) => c.suggestion) && (
        <div className="mt-3" onClick={(e) => e.stopPropagation()}>
          <Suggestions postId={post.id} body={post.body} comments={post.comments} canApply={false} />
        </div>
      )}

      <ReviewSignals post={post} />

      {post.status === "approved" && (
        <PublishScheduler
          pieceId={post.id}
          campaignId={post.campaign_id}
          channel={post.channel}
          status={post.status}
          scheduledAt={post.scheduled_at ?? null}
          publishTargets={post.publish_targets}
          onPublished={onPublished}
          onScheduled={onScheduled}
        />
      )}

      {post.scorecard && (
        <div className="mt-3">
          <Scorecard card={post.scorecard} title={`AI critic on v${post.current_version ?? ""}`} showFix={false} />
        </div>
      )}

      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          setOpen((o) => !o);
        }}
        aria-expanded={open}
        aria-controls={historyId}
        className="mt-3 flex items-center gap-1.5 text-xs font-semibold text-muted hover:text-fg"
      >
        <History className="h-3.5 w-3.5" /> details · {post.history.length} decision{post.history.length === 1 ? "" : "s"}, {post.comments?.length ?? 0} comment{post.comments?.length === 1 ? "" : "s"}
        <motion.span animate={{ rotate: open ? 180 : 0 }} transition={spring}>
          <ChevronDown className="h-3.5 w-3.5" />
        </motion.span>
      </button>
      <AnimatePresence initial={false}>
        {open && (
          <motion.div
            id={historyId}
            onClick={(e) => e.stopPropagation()}
            initial={{ height: 0, opacity: 0 }}
            animate={{ height: "auto", opacity: 1 }}
            exit={{ height: 0, opacity: 0 }}
            transition={spring}
            className="overflow-hidden"
          >
            <p className="eyebrow mb-1.5 mt-3">Decisions</p>
            <ol className="mb-3 space-y-2">
              {post.history.length === 0 && <li className="text-xs text-muted">No decisions yet.</li>}
              {[...post.history].reverse().map((h, i) => (
                <li key={h.at + i} className="glass-strong rounded-2xl p-2.5 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <Badge tone={h.status} />
                    <span className="text-muted">{parseDate(h.at).toLocaleString()}</span>
                  </div>
                  <p className="mt-1.5">“{h.reason}”</p>
                  <p className="mt-1 text-muted">by {handle(h.by)}</p>
                </li>
              ))}
            </ol>
            <ReviewThread post={post} />
          </motion.div>
        )}
      </AnimatePresence>
    </TiltCard>
  );
}
