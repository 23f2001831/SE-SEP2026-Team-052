import { Link, Navigate } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ClipboardCheck, FilePlus2, Gauge, History, Inbox, LayoutGrid, Megaphone, RotateCcw } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Badge } from "../components/ui/badge";
import { Empty } from "../components/ui/empty";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg, listCampaigns, listContent } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { CAN_CREATE } from "../lib/roles";
import { ago, waited } from "../lib/time";
import { listReviewPosts, type ReviewPost } from "../features/review/api";
import { getWorkspace } from "../features/home/api";
import { Section } from "../features/home/Section";
import { CampaignGrid } from "../features/home/CampaignGrid";
import { QueueList } from "../features/home/QueueList";
import { PostCard } from "../features/review/PostCard";
import { Pipeline, QuotaBar } from "../features/home/Pipeline";


export function Dashboard() {
  const { user } = useAuth();
  if (user?.is_platform_admin) return <Navigate to="/platform/reports" replace />;
  return <WorkspaceHome />;
}

function WorkspaceHome() {
  const { user } = useAuth();
  const role = user?.role ?? "creator";
  const me = user?.email ?? "";
  const campaigns = useQuery({ queryKey: ["campaigns"], queryFn: listCampaigns });
  const pieces = useQuery({ queryKey: ["content"], queryFn: () => listContent() });
  const posts = useQuery({ queryKey: ["review", "posts"], queryFn: () => listReviewPosts() });
  const ws = useQuery({ queryKey: ["workspace"], queryFn: getWorkspace, enabled: role === "manager" });

  const canCreate = CAN_CREATE.includes(role);
  // Everyone sees every campaign: the ones they're on first, the rest hazed and closed to them.
  const all = [...(campaigns.data ?? [])].sort((a, b) => Number(b.assigned !== false) - Number(a.assigned !== false));
  const mine = all.filter((c) => c.assigned !== false);
  // The same rule as the review board's "for you" tab: what the API says waits on you (to_do).
  const waiting = (posts.data ?? [])
    .filter((p) => p.to_do && ["in_review", "awaiting_signoff"].includes(p.status))
    .sort((a, b) => a.submitted_at.localeCompare(b.submitted_at));
  const attention = (posts.data ?? []).filter((p) => p.status === "changes_requested" && (p.to_do || p.author === me));
  const decided = (posts.data ?? [])
    .flatMap((p) => p.history.filter((h) => h.by === me).map((h) => ({ p, h })))
    .sort((a, b) => b.h.at.localeCompare(a.h.at))
    .slice(0, 5);
  const myDrafts = (pieces.data ?? []).filter((p) => p.status === "draft" && mine.some((c) => c.id === p.campaign_id)).length;

  const title = role === "approver" ? "Your review queue" : role === "manager" ? "Workspace overview" : "Your work";
  const newButton = canCreate && (
    <Link to="/campaigns/new" tabIndex={-1}>
      <Button variant="lime" data-tour="new-campaign">
        <FilePlus2 className="h-4 w-4" /> new campaign
      </Button>
    </Link>
  );
  // What's waiting is the main thing on a reviewer's home: real cards, oldest first, each opening the post.
  const queue = (
    <Section
      title={waiting.length ? `${waiting.length} waiting for you` : "Waiting for review"}
      icon={Inbox}
      action={<Link to="/review" className="text-xs font-semibold text-muted hover:text-fg">open review board →</Link>}
    >
      {waiting.length ? (
        <>
          <div className="grid gap-4 md:grid-cols-2">
            {waiting.slice(0, 6).map((p, i) => (
              <div key={p.id} className="relative">
                {i === 0 && waiting.length > 1 && (
                  <span className="absolute -top-2 right-4 z-10 rounded-full bg-tang px-2 py-0.5 text-[10px] font-bold text-white">
                    oldest · waiting {waited(p.submitted_at)}
                  </span>
                )}
                <PostCard post={p} />
              </div>
            ))}
          </div>
          {waiting.length > 6 && <p className="mt-2 text-xs text-muted">and {waiting.length - 6} more on the review board</p>}
        </>
      ) : (
        <p className="glass rounded-2xl p-4 text-sm text-muted">Nothing waiting. Every post has a decision.</p>
      )}
    </Section>
  );

  return (
    <Layout>
      <PageHeader title={title} icon={LayoutGrid}>
        {newButton}
      </PageHeader>
      {(campaigns.isLoading || posts.isLoading) && <Skeleton className="h-32 w-full" />}
      <ErrorNote message={campaigns.error ? errMsg(campaigns.error) : posts.error ? errMsg(posts.error) : undefined} />

      <div className="space-y-8">
        {role === "creator" && (
          <>
            <Section title="Needs your attention" icon={RotateCcw}>
              {attention.length ? (
                <QueueList
                  posts={attention}
                  to={(p) => `/campaigns/${p.campaign_id}`}
                  note={(p: ReviewPost) => {
                    const last = p.history[p.history.length - 1];
                    return (
                      <span className="flex max-w-[16rem] flex-col items-end gap-1">
                        <Badge tone={p.status} />
                        {last && <span className="line-clamp-2 italic">“{last.reason}”</span>}
                      </span>
                    );
                  }}
                />
              ) : (
                <p className="glass rounded-2xl p-4 text-sm text-muted">No changes requested. You're all caught up.</p>
              )}
            </Section>
            <p className="text-sm text-muted">
              {myDrafts} draft{myDrafts === 1 ? "" : "s"} not yet sent for review ·{" "}
              {(posts.data ?? []).filter((p) => p.author === me && p.status === "in_review").length} waiting on an Approver
            </p>
          </>
        )}

        {role === "approver" && (
          <>
            {queue}
            {/* Done work: kept small and quiet under the queue */}
            <section aria-label="Your recent decisions">
              <h2 className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold text-muted">
                <History className="h-3.5 w-3.5" /> Your recent decisions
              </h2>
              {decided.length ? (
                <ul className="divide-y divide-line text-xs">
                  {decided.map(({ p, h }) => (
                    <li key={p.id + h.at}>
                      <Link to={`/posts/${p.id}`} className="flex items-center gap-2 py-1.5 text-muted hover:text-fg">
                        <Badge tone={h.status} />
                        <span className="shrink-0 font-semibold text-fg/80">{p.campaign_title}</span>
                        <span className="capitalize">{p.channel}</span>
                        <span className="min-w-0 flex-1 truncate italic">“{h.reason}”</span>
                        <span className="shrink-0">{ago(h.at)}</span>
                      </Link>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="text-xs text-muted">No decisions yet.</p>
              )}
            </section>
          </>
        )}

        {role === "manager" && (
          <>
            <Section title="Pipeline" icon={Gauge}>
              <Pipeline pieces={pieces.data ?? []} />
              {ws.data && (
                <div className="mt-3">
                  <QuotaBar used={ws.data.generations_used} quota={ws.data.generation_quota} />
                </div>
              )}
            </Section>
            {queue}
          </>
        )}

        <Section title="Campaigns" icon={role === "approver" ? ClipboardCheck : Megaphone}>
          {campaigns.data && all.length === 0 ? (
            <Empty icon={Megaphone} title="No campaigns yet">
              {canCreate ? "Start one with “new campaign”." : "Campaigns appear here once a Manager starts one."}
            </Empty>
          ) : (
            <>
              {campaigns.data && mine.length < all.length && (
                <p className="mb-3 text-xs text-muted">
                  {mine.length ? `You're on ${mine.length} of ${all.length}.` : "You're not on any campaign yet."} The greyed-out ones belong to
                  teammates; a Manager can add you to one.
                </p>
              )}
              <div data-tour="campaigns">
                <CampaignGrid campaigns={all} pieces={pieces.data ?? []} />
              </div>
            </>
          )}
        </Section>
      </div>
    </Layout>
  );
}
