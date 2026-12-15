import { useEffect, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, LayoutGroup, motion } from "motion/react";
import { CheckCircle2, ClipboardCheck, ExternalLink, Inbox, X } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Empty } from "../components/ui/empty";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { parseDate, spring } from "../lib/motion";
import { boardStatuses, listReviewPosts, type ReviewPost, type ReviewStatus } from "../features/review/api";
import { canDecide, type DecisionKind } from "../features/review/DecisionBar";
import { PostCard } from "../features/review/PostCard";
import { DecisionDialog } from "../features/review/DecisionDialog";
import { ReviewDetailDialog } from "../features/review/ReviewDetailDialog";
import type { PublishNowResponse } from "../features/calendar/api";

type Filter = ReviewStatus | "all";

export function Review() {
  const { user } = useAuth();
  const [params] = useSearchParams();
  const focus = params.get("post"); // a notification opens the board on one post
  // Managers start on what waits for their sign-off; everyone else on what waits for review.
  const [filter, setFilter] = useState<Filter>(focus ? "all" : user?.role === "manager" ? "awaiting_signoff" : "in_review");
  const [pending, setPending] = useState<{ post: ReviewPost; kind: DecisionKind } | null>(null);
  const [inspectId, setInspectId] = useState<string | null>(focus);
  const [notice, setNotice] = useState<{ text: string; urls: string[]; ok: boolean } | null>(null);

  const posts = useQuery({ queryKey: ["review", "posts"], queryFn: () => listReviewPosts() });
  useEffect(() => {
    if (focus) {
      setFilter("all");
      setInspectId(focus);
    }
  }, [focus]);
  useEffect(() => {
    if (focus && posts.data) document.getElementById(`post-${focus}`)?.scrollIntoView({ behavior: "smooth", block: "center" });
  }, [focus, posts.data]);

  const statuses = boardStatuses(user?.role ?? "");
  const counts = Object.fromEntries(statuses.map((s) => [s, posts.data?.filter((p) => p.status === s).length ?? 0]));
  const shown = posts.data?.filter((p) => filter === "all" || p.status === filter) ?? [];
  const tabs: Filter[] = ["all", ...statuses];
  const inspected = inspectId ? posts.data?.find((p) => String(p.id) === String(inspectId)) ?? null : null;

  const handlePublished = (res: PublishNowResponse) => {
    setNotice({ text: res.message, urls: res.published_urls, ok: res.success });
    setInspectId(null);
  };

  return (
    <Layout>
      <PageHeader title="Review board" icon={ClipboardCheck} />

      {notice && (
        <div
          className={`mb-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 p-3 text-sm font-medium ${
            notice.ok
              ? "border-lime/60 bg-lime-50 text-lime-800 dark:text-lime"
              : "border-bubble/50 bg-bubble-50 text-bubble"
          }`}
        >
          <div className="flex flex-wrap items-center gap-2">
            <CheckCircle2 className="h-4 w-4 shrink-0" />
            <span>{notice.text}</span>
            {notice.urls.map((u) => (
              <a
                key={u}
                href={u}
                target="_blank"
                rel="noreferrer"
                className="inline-flex items-center gap-1 font-bold underline"
              >
                View live post <ExternalLink className="h-3.5 w-3.5" />
              </a>
            ))}
          </div>
          <button type="button" onClick={() => setNotice(null)} aria-label="Dismiss notification">
            <X className="h-4 w-4" />
          </button>
        </div>
      )}

      <LayoutGroup>
        <div role="tablist" aria-label="filter by status" className="glass mb-6 inline-flex flex-wrap gap-1 rounded-full p-1">
          {tabs.map((t) => {
            const active = filter === t;
            return (
              <button
                key={t}
                role="tab"
                aria-selected={active}
                onClick={() => setFilter(t)}
                className="relative rounded-full px-3 py-1.5 text-xs font-semibold"
              >
                {active && <motion.span layoutId="review-tab" transition={spring} className="absolute inset-0 rounded-full bg-card shadow-soft" />}
                <span className="relative flex items-center gap-1.5">
                  {t === "all" ? "everything" : <Badge tone={t} />}
                  <span className="text-muted">{t === "all" ? posts.data?.length ?? 0 : counts[t]}</span>
                </span>
              </button>
            );
          })}
        </div>
      </LayoutGroup>

      {posts.isLoading && (
        <div className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {[0, 1, 2].map((i) => <Skeleton key={i} className="h-48 w-full" />)}
        </div>
      )}
      {posts.error && <ErrorNote message={errMsg(posts.error)} />}
      {posts.data && shown.length === 0 && (
        <Empty icon={Inbox} title="Nothing here">No posts have this status right now.</Empty>
      )}

      <motion.div layout className="grid gap-4 md:grid-cols-2 xl:grid-cols-3">
        <AnimatePresence mode="popLayout">
          {shown.map((p, i) => (
            <motion.div
              key={p.id}
              id={`post-${p.id}`}
              layout
              initial={{ opacity: 0, y: 14, scale: 0.97 }}
              animate={{ opacity: 1, y: 0, scale: 1, transition: { ...spring, delay: i * 0.05 } }}
              exit={{ opacity: 0, scale: 0.9, transition: { duration: 0.18 } }}
            >
              <PostCard
                post={p}
                role={user?.role ?? ""}
                canReview={canDecide(p, user)}
                highlight={String(p.id) === focus}
                onOpen={() => setInspectId(String(p.id))}
                onDecide={(kind) => setPending({ post: p, kind })}
                onPublished={handlePublished}
                onScheduled={(sched) => {
                  setNotice({
                    text: `Scheduled for ${sched.scheduled_at ? parseDate(sched.scheduled_at).toLocaleString() : "publishing"}`,
                    urls: [],
                    ok: true,
                  });
                  setInspectId(null);
                }}
              />
            </motion.div>
          ))}
        </AnimatePresence>
      </motion.div>

      <ReviewDetailDialog
        post={inspected}
        role={user?.role ?? ""}
        canReview={inspected ? canDecide(inspected, user) : false}
        onClose={() => setInspectId(null)}
        onDecide={(kind) => inspected && setPending({ post: inspected, kind })}
        onPublished={handlePublished}
        onScheduled={(sched) => {
          setNotice({
            text: `Scheduled for ${sched.scheduled_at ? parseDate(sched.scheduled_at).toLocaleString() : "publishing"}`,
            urls: [],
            ok: true,
          });
          setInspectId(null);
        }}
      />

      <DecisionDialog post={pending?.post ?? null} kind={pending?.kind ?? null} onClose={() => setPending(null)} />
    </Layout>
  );
}
