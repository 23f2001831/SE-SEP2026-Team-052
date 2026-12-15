import { Link } from "react-router-dom";
import { ArrowUpRight, ClipboardCheck, UserRound } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { Badge } from "../../components/ui/badge";
import { handle } from "../../lib/handle";
import { parseDate } from "../../lib/motion";
import { ChannelPreview } from "../studio/ChannelPreview";
import { VersionHistory } from "../studio/VersionHistory";
import type { Channel } from "../studio/api";
import { PublishScheduler } from "../calendar/PublishScheduler";
import type { CalendarPost, PublishNowResponse } from "../calendar/api";
import { DecisionBar, type DecisionKind } from "./DecisionBar";
import { ReviewSignals, ReviewThread } from "./ReviewExtras";
import { Scorecard } from "./Scorecard";
import { Suggestions } from "./Suggestions";
import type { ReviewPost } from "./api";

export function ReviewDetailDialog({
  post,
  role,
  canReview,
  onClose,
  onDecide,
  onPublished,
  onScheduled,
}: {
  post: ReviewPost | null;
  role: string;
  canReview: boolean;
  onClose: () => void;
  onDecide: (kind: DecisionKind) => void;
  onPublished?: (res: PublishNowResponse) => void;
  onScheduled?: (post: CalendarPost) => void;
}) {
  if (!post) return null;

  return (
    <Dialog
      open={!!post}
      onClose={onClose}
      size="xl"
      title={post.campaign_title}
      icon={<ClipboardCheck className="h-5 w-5 text-grape" />}
    >
      <div className="space-y-5">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-line pb-3">
          <div className="flex flex-wrap items-center gap-2">
            <Badge tone={post.channel} />
            <Badge tone={post.status} />
            <span className="flex items-center gap-1 text-xs text-muted">
              <UserRound className="h-3.5 w-3.5" /> {handle(post.author)} · submitted{" "}
              {parseDate(post.submitted_at).toLocaleString()}
              {post.current_version ? ` · v${post.current_version}` : ""}
            </span>
          </div>
          <Link
            to={`/campaigns/${post.campaign_id}?post=${post.id}`}
            className="inline-flex items-center gap-1 rounded-full border border-line px-3 py-1 text-xs font-semibold hover:border-fg"
          >
            Open in Studio <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        <div className="grid gap-6 lg:grid-cols-[minmax(0,1.15fr)_minmax(0,0.85fr)]">
          {/* Left column: full copy, flags, scorecard, versions, comments, decisions */}
          <div className="min-w-0 space-y-4">
            <div className="rounded-2xl border border-line bg-card/80 p-4">
              <p className="eyebrow mb-1.5">Post copy</p>
              <p className="whitespace-pre-wrap text-sm leading-relaxed">{post.body}</p>
            </div>

            <ReviewSignals post={post} />

            {post.scorecard && (
              <Scorecard card={post.scorecard} title={`AI critic on v${post.current_version ?? ""}`} showFix />
            )}

            {post.comments && post.comments.some((c) => c.suggestion) && (
              <Suggestions postId={post.id} body={post.body} comments={post.comments} canApply={false} />
            )}

            {post.versions && post.versions.length > 0 && (
              <VersionHistory
                key={post.current_version ?? post.versions.length}
                versions={post.versions}
                reviewed={post.history.map((h) => h.version ?? 0).filter(Boolean)}
              />
            )}

            <div>
              <p className="eyebrow mb-2">Decisions</p>
              <ol className="space-y-2">
                {post.history.length === 0 && <li className="text-xs text-muted">No decisions yet.</li>}
                {[...post.history].reverse().map((h, i) => (
                  <li key={h.at + i} className="glass-strong rounded-2xl p-3 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <Badge tone={h.status} />
                      <span className="text-muted">{parseDate(h.at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1.5">“{h.reason}”</p>
                    <p className="mt-1 text-muted">by {handle(h.by)}{h.version ? ` on v${h.version}` : ""}</p>
                  </li>
                ))}
              </ol>
            </div>

            <ReviewThread post={post} />
          </div>

          {/* Right column: live channel preview + actions + scheduling */}
          <div className="min-w-0 space-y-4">
            <div>
              <p className="eyebrow mb-1.5">Channel preview</p>
              <ChannelPreview
                channel={post.channel as Channel}
                body={post.body}
                brand={post.campaign_title}
                imageUrl={post.image_url}
              />
            </div>

            {canReview && (
              <div className="rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm">
                <p className="eyebrow mb-2">
                  {post.status === "awaiting_signoff" ? "Manager sign-off" : "Your review"}
                </p>
                <DecisionBar
                  role={role}
                  label={`${post.campaign_title} ${post.channel} post`}
                  onDecide={onDecide}
                />
              </div>
            )}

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
          </div>
        </div>
      </div>
    </Dialog>
  );
}
