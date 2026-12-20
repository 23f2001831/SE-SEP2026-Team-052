import { useState } from "react";
import { Link, Navigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, LayoutGroup, motion } from "motion/react";
import { AlertTriangle, ClipboardCheck, Inbox } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { statusLabel } from "../components/ui/badge";
import { Empty } from "../components/ui/empty";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg, listCampaigns, type Campaign } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { spring } from "../lib/motion";
import { boardStatuses, listReviewPosts, type ReviewStatus } from "../features/review/api";
import { PostCard } from "../features/review/PostCard";

/** "mine" is the "for you" tab: what waits on you (the API's to_do), whatever its status. */
type Filter = ReviewStatus | "all" | "mine";

const hasApprover = (c: Campaign) => Boolean(c.approver_id) || (c.helpers ?? []).some((h) => h.role === "approver");

export function Review() {
  const { user } = useAuth();
  const role = user?.role ?? "";
  const [params] = useSearchParams();
  // Until you pick a tab, the board opens on what waits for you, or on everything when nothing does.
  const [picked, setPicked] = useState<Filter | null>(null);
  const posts = useQuery({ queryKey: ["review", "posts"], queryFn: () => listReviewPosts() });
  const campaigns = useQuery({ queryKey: ["campaigns"], queryFn: listCampaigns });

  // Older notifications link to /review?post=<id>: every post now has its own page.
  const focus = params.get("post");
  if (focus) return <Navigate to={`/posts/${focus}`} replace />;

  const statuses = boardStatuses(role);
  const matches = (t: Filter) => (p: { status: string; to_do?: boolean }) => t === "all" || (t === "mine" ? p.to_do : p.status === t);
  const count = (t: Filter) => posts.data?.filter(matches(t)).length ?? 0;
  const filter: Filter = picked ?? (count("mine") > 0 ? "mine" : "all");
  const shown = posts.data?.filter(matches(filter)) ?? [];
  const mine = (campaigns.data ?? []).filter((c) => c.assigned !== false);
  const noApprover = role === "manager" ? mine.filter((c) => !hasApprover(c)) : [];

  return (
    <Layout>
      <PageHeader title="Review board" icon={ClipboardCheck} />

      <LayoutGroup>
        <div role="tablist" aria-label="filter by status" data-tour="review-filters" className="mb-5 flex flex-wrap gap-1 border-b border-line">
          {(["mine", "all", ...statuses] as Filter[]).map((t) => {
            const active = filter === t;
            return (
              <button
                key={t}
                role="tab"
                aria-selected={active}
                onClick={() => setPicked(t)}
                className={`relative px-2.5 pb-2 pt-1 text-xs font-semibold capitalize ${active ? "text-fg" : "text-muted hover:text-fg"}`}
              >
                {t === "mine" ? "for you" : t === "all" ? "all" : statusLabel(t)}
                <span className="ml-1 text-muted">{count(t)}</span>
                {active && <motion.span layoutId="review-tab" transition={spring} className="absolute inset-x-1 -bottom-px h-0.5 rounded-full bg-fg" />}
              </button>
            );
          })}
        </div>
      </LayoutGroup>

      {posts.isLoading && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-40 w-full" />)}
        </div>
      )}
      {posts.error && <ErrorNote message={errMsg(posts.error)} />}
      {noApprover.length > 0 && (
        <div className="mb-5 flex flex-wrap items-center gap-x-2 gap-y-1 rounded-2xl border border-tang/40 bg-tang/10 px-4 py-3 text-sm">
          <AlertTriangle className="h-4 w-4 shrink-0 text-tang" />
          <span>
            {noApprover.length === 1 ? "1 campaign has" : `${noApprover.length} campaigns have`} no approver, so their posts come to you.
            Add one from <b>edit brief</b>:
          </span>
          {noApprover.map((c) => (
            <Link key={c.id} to={`/campaigns/${c.id}`} className="font-semibold text-grape hover:underline">
              {c.title}
            </Link>
          ))}
        </div>
      )}

      {posts.data && shown.length === 0 && <EmptyBoard filter={filter} role={role} assigned={campaigns.data ? mine.length : null} />}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <AnimatePresence mode="popLayout">
          {shown.map((p, i) => (
            <motion.div
              key={p.id}
              data-tour={i === 0 ? "review-first" : undefined}
              layout
              initial={{ opacity: 0, y: 10 }}
              animate={{ opacity: 1, y: 0, transition: { ...spring, delay: i * 0.03 } }}
              exit={{ opacity: 0, transition: { duration: 0.15 } }}
            >
              <PostCard post={p} />
            </motion.div>
          ))}
        </AnimatePresence>
      </div>
    </Layout>
  );
}

/** An empty tab says why it's empty, so a 0 never looks like a fault. */
function EmptyBoard({ filter, role, assigned }: { filter: Filter; role: string; assigned: number | null }) {
  if (role === "approver" && assigned === 0) {
    return (
      <Empty icon={Inbox} title="You're not reviewing any campaign yet">
        A Manager can add you as the approver from a campaign's edit brief.
      </Empty>
    );
  }
  if (filter === "mine") {
    const text = role === "creator" ? "Nothing has been sent back to you." : "Nothing is waiting for your review.";
    return <Empty icon={Inbox} title="All caught up">{text}</Empty>;
  }
  if (filter === "all") return <Empty icon={Inbox} title="Nothing on the board">No posts have been sent for review yet.</Empty>;
  return <Empty icon={Inbox} title="Nothing here">No posts are {statusLabel(filter).toLowerCase()} right now.</Empty>;
}
