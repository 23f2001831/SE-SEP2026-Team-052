import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { AlertTriangle, CheckCircle2, Lock, UserRound, XCircle } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { ErrorNote } from "../../components/ui/error";
import { Skeleton } from "../../components/ui/skeleton";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { handle } from "../../lib/handle";
import { parseDate } from "../../lib/motion";
import { ago } from "../../lib/time";
import { campaignKey, getCampaign, type Channel } from "../studio/api";
import { ChannelPreview, fitWidth } from "../studio/ChannelPreview";
import { useImageUrl, useLogoUrl } from "../studio/useImageUrl";
import { canDecide, DecisionBar, type DecisionKind } from "./DecisionBar";
import { DecisionDialog } from "./DecisionDialog";
import { CommentBox } from "./ReviewExtras";
import { VersionTree } from "./VersionTree";
import { Scorecard } from "./Scorecard";
import { getReviewPost, type ReviewPost } from "./api";

export const postKey = (id: string) => ["review", "post", id];

/**
 * One post, read-only, the same wherever it is opened from (review board, queue, notification, studio).
 * The post as the network will show it takes the middle; the AI critic, versions, decisions and comments sit
 * beside it; one bar at the bottom holds what this person can do with it.
 */
export function PostView({ postId }: { postId: string }) {
  const post = useQuery({ queryKey: postKey(postId), queryFn: () => getReviewPost(postId) });
  if (post.isLoading) return <Skeleton className="h-96 w-full" />;
  if (post.error) return <ErrorNote message={errMsg(post.error)} />;
  return post.data ? <PostBody post={post.data} /> : null;
}

function PostBody({ post }: { post: ReviewPost }) {
  const { user } = useAuth();
  const [deciding, setDeciding] = useState<DecisionKind | null>(null);
  const look = useBrandLook(post.campaign_id);
  const imageUrl = useImageUrl(post.image);
  const decides = canDecide(post, user);
  const isManager = user?.role === "manager";

  const wrote = post.author === user?.email || (post.versions ?? []).some((v) => v.created_by === user?.email);
  // A dropped post is frozen. Managers and the campaign's Creators can still read it; Approvers see why it went.
  if (post.status === "rejected" && user?.role === "approver") return <LockedDrop post={post} />;

  return (
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} aria-label={`${post.channel} post`}>
      <div className="flex flex-wrap items-center gap-x-3 gap-y-1.5">
        <Badge tone={post.channel} />
        <Badge tone={post.status} />
        <span className="text-[11px] font-bold text-muted">v{post.current_version}</span>
        <span className="flex items-center gap-1 text-xs text-muted">
          <UserRound className="h-3.5 w-3.5" /> {handle(post.author)}
          {post.submitted_at && ` · sent ${ago(post.submitted_at)}`}
        </span>
      </div>

      <div className="mt-5 grid gap-8 lg:grid-cols-[minmax(0,1fr)_360px]">
        {/* The post itself, as a reader will see it: sized so all of it fits on screen, and it stays in view */}
        <div className="min-w-0">
          <div className="mx-auto max-w-full lg:sticky lg:top-24" style={{ width: fitWidth(post.channel as Channel, "100vh - 300px") }}>
            <ChannelPreview channel={post.channel as Channel} body={post.body} brand={look.brand} image={imageUrl} logo={look.logo} color={look.color} />
          </div>
        </div>

        <aside className="min-w-0 space-y-4">
          {/* What this person can do with the post: at the top of the panel, so nothing covers the post */}
          <div className="rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm">
            {decides ? (
              <>
                <p className="eyebrow mb-2">{post.status === "awaiting_signoff" ? "Your sign-off" : "Your review"}</p>
                {decideNote(post, isManager, wrote) && <p className="mb-2 text-xs text-muted">{decideNote(post, isManager, wrote)}</p>}
                <DecisionBar role={user?.role ?? ""} label={`${post.campaign_title} ${post.channel} post`} onDecide={setDeciding} />
              </>
            ) : (
              <p className="flex items-center gap-1.5 text-xs text-muted">
                <Lock className="h-3.5 w-3.5 shrink-0" /> {lockedNote(post)}
              </p>
            )}
          </div>
          {post.scorecard ? (
            <Scorecard card={post.scorecard} title={`AI critic on v${post.current_version}`} showFix={false} />
          ) : (
            <p className="text-xs text-muted">
              {/* The version's own label says who wrote it: the critic scores AI versions, but it can be skipped or fail */}
              {(post.versions ?? []).find((v) => v.number === post.current_version)?.note.includes("by AI")
                ? `No AI critic score: the critic didn't score v${post.current_version}.`
                : `No AI critic score: v${post.current_version} was written by hand.`}
            </p>
          )}
          <Flags flags={post.flags ?? []} />
          <div className="glass rounded-3xl p-3">
            <p className="eyebrow mb-2 px-1">History</p>
            <VersionTree post={post} />
            <div className="mt-3 border-t border-line pt-3">
              <CommentBox post={post} />
            </div>
          </div>
        </aside>
      </div>

      <DecisionDialog post={deciding ? post : null} kind={deciding} onClose={() => setDeciding(null)} />
    </motion.section>
  );
}

/** The brand name, colour and logo the preview draws the account with. */
function useBrandLook(campaignId: string) {
  const campaign = useQuery({ queryKey: campaignKey(campaignId), queryFn: () => getCampaign(campaignId) });
  const c = campaign.data;
  const logo = useLogoUrl(c?.brand_kit && c.logo_id ? `/brand-kits/${c.brand_kit.id}/logos/${c.logo_id}` : null);
  return { brand: c?.brand_kit?.name ?? "", color: c?.brand_kit?.palette?.[0], logo };
}

function Flags({ flags }: { flags: { kind: string; message: string }[] }) {
  if (!flags.length)
    return (
      <p className="flex items-center gap-1.5 text-xs font-medium text-lime-800 dark:text-lime">
        <CheckCircle2 className="h-3.5 w-3.5" /> Matches the brand kit
      </p>
    );
  return (
    <ul className="space-y-1">
      {flags.map((f) => (
        <li key={f.message} className="flex items-center gap-1.5 text-xs font-medium text-tang">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0" /> {f.message}
        </li>
      ))}
    </ul>
  );
}

function LockedDrop({ post }: { post: ReviewPost }) {
  const drop = [...post.history].reverse().find((h) => h.action === "reject");
  return (
    <section className="mx-auto mt-4 max-w-xl rounded-3xl border-2 border-bubble/50 bg-bubble-50 p-6 text-center" aria-label="Dropped post">
      <XCircle className="mx-auto h-8 w-8 text-bubble" />
      <p className="mt-2 font-display text-xl font-bold text-bubble">This post was dropped</p>
      {drop && (
        <p className="mt-1 text-sm">
          {handle(drop.by)} dropped it on v{drop.version}: “{drop.reason}”
        </p>
      )}
      <p className="mt-2 flex items-center justify-center gap-1.5 text-xs text-muted">
        <Lock className="h-3.5 w-3.5" /> It's final. Only Managers and its Creators can open it now.
      </p>
    </section>
  );
}

/** Why a Manager is allowed to act here, when it isn't the usual case. */
function decideNote(post: ReviewPost, isManager: boolean, wrote: boolean): string | null {
  if (wrote) return "You wrote this, but you're the team's only Manager and no one else can sign it off.";
  if (isManager && post.status === "in_review" && post.approvers?.length) {
    return `Waiting on ${post.approvers.map(handle).join(", ")}. You can step in and decide it now.`;
  }
  return null;
}

/** Why this person can't act on the post right now. */
export function lockedNote(post: { status: string; submitted_at: string; approvers?: string[] }): string {
  switch (post.status) {
    case "draft":
      return "A draft; the Creator hasn't sent it for review yet.";
    case "changes_requested":
      return "Sent back; waiting for the Creator to change it.";
    case "in_review": {
      const who = post.approvers === undefined ? "an Approver" : post.approvers.length ? post.approvers.map(handle).join(", ") : "a Manager (no Approver on this campaign)";
      return `Waiting for ${who} since ${parseDate(post.submitted_at).toLocaleString()}.`;
    }
    case "awaiting_signoff":
      return "Approved by an Approver; waiting for a Manager's sign-off.";
    case "approved":
      return "Signed off. It's ready to schedule.";
    case "scheduled":
      return "Scheduled to publish.";
    case "published":
      return "Published.";
    case "rejected":
      return "Dropped by a Manager. Nothing more can happen to it.";
    default:
      return "You can read this post but not change it.";
  }
}
