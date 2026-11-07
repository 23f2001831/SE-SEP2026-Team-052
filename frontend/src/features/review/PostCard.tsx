import { useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { ChevronDown, History, UserRound } from "lucide-react";
import { TiltCard } from "../../components/motion/TiltCard";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { parseDate, spring } from "../../lib/motion";
import { ACTION_META } from "./DecisionDialog";
import { ReviewSignals, ReviewThread } from "./ReviewExtras";
import type { ReviewAction, ReviewPost } from "./api";

const ACTIONS: ReviewAction[] = ["approve", "request_changes", "reject"];

function handle(email: string) {
  return "@" + email.split("@")[0];
}

export function PostCard({ post, canReview, onDecide }: { post: ReviewPost; canReview: boolean; onDecide: (a: ReviewAction) => void }) {
  const [open, setOpen] = useState(false);
  const historyId = `history-${post.id}`;
  return (
    <TiltCard className="glass h-full rounded-3xl p-5">
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone={post.channel} />
        <Badge tone={post.status} />
      </div>
      <h2 className="mt-3 font-display text-lg font-bold">{post.campaign_title}</h2>
      <p className="mt-1 line-clamp-4 whitespace-pre-line text-sm">{post.body}</p>
      <p className="mt-3 flex items-center gap-1.5 text-xs text-muted">
        <UserRound className="h-3.5 w-3.5" /> {handle(post.author)} · submitted {parseDate(post.submitted_at).toLocaleDateString()}
        {post.current_version ? ` · v${post.current_version}` : ""}
      </p>

      {canReview && post.status === "in_review" && (
        <div className="mt-4 flex flex-wrap gap-2">
          {ACTIONS.map((a) => {
            const m = ACTION_META[a];
            const Icon = m.icon;
            return (
              <Button key={a} size="sm" variant={m.variant} onClick={() => onDecide(a)} aria-label={`${m.label}: ${post.campaign_title} ${post.channel} post`}>
                <Icon className="h-3.5 w-3.5" /> {m.label}
              </Button>
            );
          })}
        </div>
      )}

      <ReviewSignals post={post} />

      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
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
