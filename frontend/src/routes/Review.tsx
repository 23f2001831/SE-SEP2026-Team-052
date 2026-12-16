import { useState } from "react";
import { Navigate, useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, LayoutGroup, motion } from "motion/react";
import { ClipboardCheck, Inbox } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { statusLabel } from "../components/ui/badge";
import { Empty } from "../components/ui/empty";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { spring } from "../lib/motion";
import { boardStatuses, listReviewPosts, type ReviewStatus } from "../features/review/api";
import { PostCard } from "../features/review/PostCard";

type Filter = ReviewStatus | "all";

export function Review() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  // Managers start on what waits for their sign-off; everyone else on what waits for review.
  const [filter, setFilter] = useState<Filter>(user?.role === "manager" ? "awaiting_signoff" : "in_review");
  const posts = useQuery({ queryKey: ["review", "posts"], queryFn: () => listReviewPosts() });

  // Older notifications link to /review?post=<id>: every post now has its own page.
  const focus = params.get("post");
  if (focus) return <Navigate to={`/posts/${focus}`} replace />;

  const statuses = boardStatuses(user?.role ?? "");
  const count = (t: Filter) => posts.data?.filter((p) => t === "all" || p.status === t).length ?? 0;
  const shown = posts.data?.filter((p) => filter === "all" || p.status === filter) ?? [];

  return (
    <Layout>
      <PageHeader title="Review board" icon={ClipboardCheck} />

      <LayoutGroup>
        <div role="tablist" aria-label="filter by status" className="mb-5 flex flex-wrap gap-1 border-b border-line">
          {(["all", ...statuses] as Filter[]).map((t) => {
            const active = filter === t;
            return (
              <button
                key={t}
                role="tab"
                aria-selected={active}
                onClick={() => setFilter(t)}
                className={`relative px-2.5 pb-2 pt-1 text-xs font-semibold capitalize ${active ? "text-fg" : "text-muted hover:text-fg"}`}
              >
                {t === "all" ? "everything" : statusLabel(t)}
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
      {posts.data && shown.length === 0 && (
        <Empty icon={Inbox} title="Nothing here">No posts have this status right now.</Empty>
      )}

      <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <AnimatePresence mode="popLayout">
          {shown.map((p, i) => (
            <motion.div
              key={p.id}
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
