import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { ClipboardCheck, FilePlus2, Gauge, History, Inbox, LayoutGrid, Megaphone, RotateCcw, Users } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Badge } from "../components/ui/badge";
import { Empty } from "../components/ui/empty";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg, listCampaigns, listContent } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { CAN_CREATE } from "../lib/roles";
import { ago } from "../lib/time";
import { listReviewPosts, type ReviewPost } from "../features/review/api";
import { listActivity } from "../features/team/api";
import { ActivityFeed } from "../features/team/ActivityFeed";
import { getWorkspace } from "../features/home/api";
import { Section } from "../features/home/Section";
import { CampaignGrid } from "../features/home/CampaignGrid";
import { QueueList, WaitingNote } from "../features/home/QueueList";
import { Pipeline, QuotaBar } from "../features/home/Pipeline";
import { PlatformConsole } from "../features/platform/Console";

const handle = (email: string) => "@" + email.split("@")[0];

export function Dashboard() {
  const { user } = useAuth();
  if (user?.is_platform_admin) return <PlatformConsole />;
  return <WorkspaceHome />;
}

function WorkspaceHome() {
  const { user } = useAuth();
  const role = user?.role ?? "creator";
  const me = user?.email ?? "";
  const campaigns = useQuery({ queryKey: ["campaigns"], queryFn: listCampaigns });
  const pieces = useQuery({ queryKey: ["content"], queryFn: () => listContent() });
  const posts = useQuery({ queryKey: ["review", "posts"], queryFn: () => listReviewPosts() });
  const activity = useQuery({ queryKey: ["team", "activity"], queryFn: listActivity, enabled: role === "manager" });
  const ws = useQuery({ queryKey: ["workspace"], queryFn: getWorkspace, enabled: role === "manager" });

  const canCreate = CAN_CREATE.includes(role);
  const mine = campaigns.data?.filter((c) => role !== "creator" || c.owner_id === user?.id) ?? [];
  const waiting = (posts.data ?? [])
    .filter((p) => p.status === "in_review" && p.author !== me)
    .sort((a, b) => a.submitted_at.localeCompare(b.submitted_at));
  const attention = (posts.data ?? []).filter((p) => p.author === me && ["changes_requested", "rejected"].includes(p.status));
  const decided = (posts.data ?? [])
    .flatMap((p) => p.history.filter((h) => h.by === me).map((h) => ({ p, h })))
    .sort((a, b) => b.h.at.localeCompare(a.h.at))
    .slice(0, 5);
  const myDrafts = (pieces.data ?? []).filter((p) => p.status === "draft" && mine.some((c) => c.id === p.campaign_id)).length;

  const title = role === "approver" ? "Your review queue" : role === "manager" ? "Workspace overview" : "Your work";
  const newButton = canCreate && (
    <Link to="/campaigns/new" tabIndex={-1}>
      <Button variant="lime">
        <FilePlus2 className="h-4 w-4" /> new campaign
      </Button>
    </Link>
  );
  const queue = (
    <Section title="Waiting for review" icon={Inbox} action={<Link to="/review" className="text-xs font-semibold text-muted hover:text-fg">open review board →</Link>}>
      {waiting.length ? (
        <QueueList posts={waiting.slice(0, 5)} to={() => "/review"} note={(p) => <WaitingNote post={p} />} />
      ) : (
        <p className="glass rounded-2xl p-4 text-sm text-muted">Nothing waiting. Every post has a decision.</p>
      )}
    </Section>
  );

  return (
    <Layout>
      <PageHeader eyebrow="Home" title={title} icon={LayoutGrid}>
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
            <Section title="Your recent decisions" icon={History}>
              {decided.length ? (
                <ul className="space-y-2">
                  {decided.map(({ p, h }) => (
                    <li key={p.id + h.at} className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-3 text-sm">
                      <span className="min-w-0">
                        <span className="flex items-center gap-1.5">
                          <Badge tone={h.status} />
                          <span className="truncate font-semibold">{p.campaign_title}</span>
                          <Badge tone={p.channel} />
                        </span>
                        <span className="mt-1 block truncate italic text-muted">“{h.reason}”</span>
                      </span>
                      <span className="shrink-0 text-xs text-muted">
                        {handle(p.author)} · {ago(h.at)}
                      </span>
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="glass rounded-2xl p-4 text-sm text-muted">No decisions yet.</p>
              )}
            </Section>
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
            <div className="grid grid-cols-1 gap-8 lg:grid-cols-2">
              {queue}
              <Section title="Team activity" icon={Users} action={<Link to="/team" className="text-xs font-semibold text-muted hover:text-fg">team →</Link>}>
                {activity.data && <ActivityFeed items={activity.data.slice(0, 5)} />}
              </Section>
            </div>
          </>
        )}

        <Section title={role === "creator" ? "My campaigns" : "Campaigns"} icon={role === "approver" ? ClipboardCheck : Megaphone}>
          {campaigns.data && mine.length === 0 ? (
            <Empty icon={Megaphone} title="No campaigns yet">
              {canCreate ? "Start one with “new campaign”." : "Campaigns appear here once a Creator or Manager starts one."}
            </Empty>
          ) : (
            <CampaignGrid campaigns={mine} pieces={pieces.data ?? []} />
          )}
        </Section>
      </div>
    </Layout>
  );
}
