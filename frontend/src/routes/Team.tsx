import { useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import {
  ArrowUpRight,
  CheckCircle2,
  Clock,
  Eye,
  FileEdit,
  History,
  Mail,
  PenTool,
  Plus,
  ShieldAlert,
  Sparkles,
  UserCheck,
  UserPlus,
  Users,
} from "lucide-react";
import { useAuth } from "../lib/auth-context";
import { Layout, PageHeader } from "../components/Layout";
import { Badge, channelIcon } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Dialog } from "../components/ui/dialog";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Input } from "../components/ui/input";
import { Skeleton } from "../components/ui/skeleton";
import {
  addTeammate,
  updateTeammateRole,
  errMsg,
  getTeamOverview,
  listPostsToReview,
  listTeamActivity,
  listTeammates,
  type Teammate,
} from "../lib/api";
import { parseDate, stagger } from "../lib/motion";

const roleConfig: Record<
  string,
  { label: string; bg: string; text: string; icon: typeof Users }
> = {
  admin: { label: "Admin", bg: "bg-grape-50", text: "text-grape", icon: ShieldAlert },
  reviewer: { label: "Reviewer", bg: "bg-sky-50", text: "text-sky", icon: Eye },
  creator: { label: "Creator", bg: "bg-tang-50", text: "text-tang", icon: PenTool },
};

export function Team() {
  const qc = useQueryClient();
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const [roleError, setRoleError] = useState("");
  const roleMut = useMutation({
    mutationFn: ({ id, role }: { id: string; role: string }) => updateTeammateRole(id, role),
    onSuccess: () => {
      setRoleError("");
      qc.invalidateQueries({ queryKey: ["team-members"] });
      qc.invalidateQueries({ queryKey: ["team-overview"] });
    },
    onError: (err) => setRoleError(errMsg(err)),
  });
  const [activeTab, setActiveTab] = useState<"teammates" | "reviews" | "activity">(
    "teammates"
  );
  const [roleFilter, setRoleFilter] = useState<string>("all");
  const [inviteOpen, setInviteOpen] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [newRole, setNewRole] = useState("creator");
  const [newPassword, setNewPassword] = useState("123456");
  const [inviteError, setInviteError] = useState("");

  const { data: overview } = useQuery({
    queryKey: ["team-overview"],
    queryFn: getTeamOverview,
    refetchInterval: 10_000,
  });

  const { data: members, isLoading: loadingMembers } = useQuery({
    queryKey: ["team-members"],
    queryFn: listTeammates,
  });

  const { data: postsToReview, isLoading: loadingPosts } = useQuery({
    queryKey: ["team-posts-to-review"],
    queryFn: listPostsToReview,
    refetchInterval: 10_000,
  });

  const { data: activity, isLoading: loadingActivity } = useQuery({
    queryKey: ["team-activity"],
    queryFn: () => listTeamActivity(40),
  });

  const inviteMut = useMutation({
    mutationFn: addTeammate,
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["team-members"] });
      qc.invalidateQueries({ queryKey: ["team-overview"] });
      setInviteOpen(false);
      setNewEmail("");
      setNewRole("creator");
      setNewPassword("123456");
      setInviteError("");
    },
    onError: (err) => setInviteError(errMsg(err)),
  });

  const filteredMembers = (members || []).filter(
    (m) => roleFilter === "all" || m.role === roleFilter
  );

  return (
    <Layout>
      <PageHeader
        eyebrow="Organisation"
        title={
          <>
            our crew & <span className="grad-text">pulse</span>
          </>
        }
        icon={Users}
      >
        <div className="flex items-center gap-2">
          {isAdmin && (
            <Button
              size="sm"
              variant="lime"
              onClick={() => setInviteOpen(true)}
              className="shadow-pop-sm"
            >
              <UserPlus className="h-4 w-4" /> Add teammate
            </Button>
          )}
          <Link to="/review">
            <Button size="sm" variant="outline">
              <Eye className="h-4 w-4" /> Go to review board
            </Button>
          </Link>
        </div>
      </PageHeader>
      <div className="mb-3"><ErrorNote message={roleError} /></div>

      {/* Organisation Overview Banner */}
      <section className="mb-8 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Card className="p-4">
          <p className="eyebrow flex items-center gap-1.5 text-muted">
            <Users className="h-3.5 w-3.5 text-grape" /> Teammates
          </p>
          <p className="font-display text-3xl font-bold mt-1">
            {overview?.total_members ?? (loadingMembers ? "…" : members?.length ?? 0)}
          </p>
          <div className="mt-2 flex flex-wrap gap-1 text-[11px] font-semibold text-muted">
            <span>{overview?.roles?.admin ?? 0} admin</span> ·{" "}
            <span>{overview?.roles?.reviewer ?? 0} reviewer</span> ·{" "}
            <span>{overview?.roles?.creator ?? 0} creator</span>
          </div>
        </Card>

        <Card className="p-4">
          <p className="eyebrow flex items-center gap-1.5 text-muted">
            <Eye className="h-3.5 w-3.5 text-sky" /> Posts to Review
          </p>
          <p className="font-display text-3xl font-bold mt-1 text-sky">
            {overview?.posts_in_review ?? 0}
          </p>
          <p className="mt-2 text-xs font-semibold text-muted">
            {overview?.posts_changes_requested ?? 0} revisions requested
          </p>
        </Card>

        <Card className="p-4">
          <p className="eyebrow flex items-center gap-1.5 text-muted">
            <Sparkles className="h-3.5 w-3.5 text-tang" /> Active Campaigns
          </p>
          <p className="font-display text-3xl font-bold mt-1">
            {overview?.active_campaigns ?? 0}
          </p>
          <p className="mt-2 text-xs font-semibold text-muted">multi-channel initiatives</p>
        </Card>

        <Card className="p-4">
          <p className="eyebrow flex items-center gap-1.5 text-muted">
            <CheckCircle2 className="h-3.5 w-3.5 text-lime" /> Approved & Queue
          </p>
          <p className="font-display text-3xl font-bold mt-1">
            {(overview?.posts_approved ?? 0) + (overview?.posts_scheduled ?? 0)}
          </p>
          <p className="mt-2 text-xs font-semibold text-muted">
            {overview?.posts_scheduled ?? 0} on calendar · {overview?.posts_approved ?? 0} ready
          </p>
        </Card>
      </section>

      {/* Tabs navigation */}
      <div className="mb-6 flex flex-wrap items-center justify-between gap-3 border-b-2 border-line pb-3">
        <div className="flex gap-1 rounded-full border-2 border-line bg-card p-1">
          <button
            onClick={() => setActiveTab("teammates")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition-colors ${
              activeTab === "teammates"
                ? "bg-ink text-white"
                : "text-muted hover:text-fg"
            }`}
          >
            Teammates ({members?.length || 0})
          </button>
          <button
            onClick={() => setActiveTab("reviews")}
            className={`flex items-center gap-1.5 rounded-full px-4 py-1.5 text-xs font-bold transition-colors ${
              activeTab === "reviews"
                ? "bg-ink text-white"
                : "text-muted hover:text-fg"
            }`}
          >
            <span>Posts to Review</span>
            {(postsToReview?.length ?? 0) > 0 && (
              <span className="flex h-5 w-5 items-center justify-center rounded-full bg-sky text-[10px] text-white">
                {postsToReview?.length}
              </span>
            )}
          </button>
          <button
            onClick={() => setActiveTab("activity")}
            className={`rounded-full px-4 py-1.5 text-xs font-bold transition-colors ${
              activeTab === "activity"
                ? "bg-ink text-white"
                : "text-muted hover:text-fg"
            }`}
          >
            Activity Stream
          </button>
        </div>

        {activeTab === "teammates" && (
          <div className="flex items-center gap-1.5">
            <span className="text-xs font-bold text-muted">Role:</span>
            {["all", "creator", "reviewer", "admin"].map((r) => (
              <button
                key={r}
                onClick={() => setRoleFilter(r)}
                className={`rounded-full px-2.5 py-1 text-xs font-bold capitalize transition-colors ${
                  roleFilter === r
                    ? "border-2 border-fg bg-card text-fg"
                    : "text-muted hover:text-fg"
                }`}
              >
                {r}
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Tab: Teammates Directory */}
      {activeTab === "teammates" && (
        <section>
          {loadingMembers && (
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {[0, 1, 2, 3, 4, 5].map((i) => (
                <Skeleton key={i} className="h-44" />
              ))}
            </div>
          )}

          <motion.div
            variants={stagger}
            initial="hidden"
            animate="show"
            className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3"
          >
            <AnimatePresence>
              {filteredMembers.map((m: Teammate) => {
                const conf = roleConfig[m.role] || {
                  label: m.role,
                  bg: "bg-haze",
                  text: "text-muted",
                  icon: Users,
                };
                const RoleIcon = conf.icon;
                const initial = m.email[0]?.toUpperCase() || "U";
                const handle = m.email.split("@")[0];

                return (
                  <Card
                    key={m.id}
                    hover
                    layout
                    className="flex flex-col justify-between p-5"
                  >
                    <div>
                      <div className="flex items-start justify-between gap-3">
                        <div className="flex items-center gap-3">
                          <span className="flex h-11 w-11 items-center justify-center rounded-2xl border-2 border-fg bg-lime font-display text-lg font-bold text-ink shadow-pop-sm">
                            {initial}
                          </span>
                          <div>
                            <p className="font-display font-bold leading-tight hover:text-grape">
                              {handle}
                            </p>
                            <p className="text-xs text-muted truncate max-w-[170px]" title={m.email}>
                              {m.email}
                            </p>
                          </div>
                        </div>
                        {isAdmin && m.id !== user?.id ? (
                          <label className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-bold ${conf.bg} ${conf.text}`}>
                            <RoleIcon className="h-3 w-3" />
                            <select
                              aria-label={`Role for ${m.email}`}
                              value={m.role}
                              disabled={roleMut.isPending}
                              onChange={(e) => roleMut.mutate({ id: m.id, role: e.target.value })}
                              className="cursor-pointer bg-transparent font-bold capitalize outline-none"
                            >
                              <option value="creator">Creator</option>
                              <option value="reviewer">Reviewer</option>
                              <option value="admin">Admin</option>
                            </select>
                          </label>
                        ) : (
                          <span
                            className={`inline-flex items-center gap-1 rounded-full px-2.5 py-0.5 text-xs font-bold capitalize ${conf.bg} ${conf.text}`}
                          >
                            <RoleIcon className="h-3 w-3" /> {conf.label}
                          </span>
                        )}
                      </div>

                      <div className="mt-4 grid grid-cols-3 gap-2 rounded-2xl bg-haze p-2.5 text-center">
                        <div>
                          <p className="font-display text-base font-bold">
                            {m.campaigns_count}
                          </p>
                          <p className="text-[10px] font-semibold text-muted">Campaigns</p>
                        </div>
                        <div>
                          <p className="font-display text-base font-bold">
                            {m.pieces_count}
                          </p>
                          <p className="text-[10px] font-semibold text-muted">Drafts</p>
                        </div>
                        <div>
                          <p className="font-display text-base font-bold">
                            {m.reviews_count}
                          </p>
                          <p className="text-[10px] font-semibold text-muted">Reviews</p>
                        </div>
                      </div>
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-line pt-3 text-[11px] text-muted">
                      <span className="flex items-center gap-1">
                        <Clock className="h-3 w-3" /> Joined{" "}
                        {parseDate(m.created_at).toLocaleDateString()}
                      </span>
                      <span className="font-semibold text-fg">Active member</span>
                    </div>
                  </Card>
                );
              })}
            </AnimatePresence>
          </motion.div>

          {!loadingMembers && filteredMembers.length === 0 && (
            <Empty icon={Users} title="No teammates found">
              No team members match the selected filter.
            </Empty>
          )}
        </section>
      )}

      {/* Tab: Posts to Review */}
      {activeTab === "reviews" && (
        <section>
          {loadingPosts && (
            <div className="space-y-3">
              {[0, 1, 2].map((i) => (
                <Skeleton key={i} className="h-28" />
              ))}
            </div>
          )}

          <div className="space-y-3">
            <AnimatePresence>
              {(postsToReview || []).map((p) => {
                const Icon = channelIcon(p.channel);
                return (
                  <Card
                    key={p.id}
                    hover
                    className="flex flex-col gap-3 p-5 sm:flex-row sm:items-center sm:justify-between"
                  >
                    <div className="min-w-0 space-y-1.5">
                      <div className="flex flex-wrap items-center gap-2">
                        <Badge tone={p.channel} />
                        <Badge tone={p.status} />
                        <span className="text-xs font-bold text-muted">
                          in <span className="text-fg font-semibold">{p.campaign_title}</span>
                        </span>
                        <span className="text-xs text-muted">· v{p.version_number}</span>
                      </div>
                      {p.body_snippet && (
                        <p className="line-clamp-2 text-sm text-fg/85 italic bg-haze/60 rounded-xl p-2.5">
                          "{p.body_snippet}…"
                        </p>
                      )}
                      <p className="text-xs text-muted">
                        Submitted by <span className="font-semibold text-fg">{p.created_by_email}</span>
                      </p>
                    </div>

                    <div className="flex shrink-0 items-center gap-2">
                      <Link to="/review">
                        <Button size="sm" variant="lime" className="shadow-pop-sm">
                          <Eye className="h-4 w-4" /> Review piece →
                        </Button>
                      </Link>
                      <Link to={`/campaigns/${p.campaign_id}/studio`}>
                        <Button size="sm" variant="ghost" title="Open Studio">
                          <ArrowUpRight className="h-4 w-4" />
                        </Button>
                      </Link>
                    </div>
                  </Card>
                );
              })}
            </AnimatePresence>
          </div>

          {!loadingPosts && (postsToReview || []).length === 0 && (
            <Empty icon={UserCheck} title="All caught up!">
              No drafts are currently pending review or change requests.
            </Empty>
          )}
        </section>
      )}

      {/* Tab: Team Activity Stream */}
      {activeTab === "activity" && (
        <section>
          {loadingActivity && (
            <div className="space-y-3">
              {[0, 1, 2, 3].map((i) => (
                <Skeleton key={i} className="h-16" />
              ))}
            </div>
          )}

          <Card className="p-5">
            <h3 className="eyebrow mb-4 flex items-center gap-1.5">
              <History className="h-4 w-4 text-grape" /> Recent team workflow events
            </h3>
            <ol className="relative space-y-4 border-l-2 border-line pl-5">
              {(activity || []).map((ev) => (
                <li key={ev.id} className="relative text-sm">
                  <span className="absolute -left-[27px] top-1.5 h-3 w-3 rounded-full border-2 border-card bg-grape" />
                  <div className="flex flex-wrap items-baseline justify-between gap-2">
                    <p className="font-medium text-fg">
                      <span className="font-bold">{ev.actor_email.split("@")[0]}</span>{" "}
                      <span className="rounded-full bg-haze px-2 py-0.5 text-[11px] font-bold text-muted capitalize">
                        {ev.actor_role}
                      </span>{" "}
                      transitioned {ev.channel ? <b>{ev.channel}</b> : "piece"}{" "}
                      <span className="rounded-full bg-tang-50 px-2 py-0.5 text-xs font-bold text-tang">
                        {ev.action_type}
                      </span>
                      {ev.campaign_title && (
                        <span className="text-muted"> in {ev.campaign_title}</span>
                      )}
                    </p>
                    <span className="text-xs text-muted">
                      {parseDate(ev.created_at).toLocaleString()}
                    </span>
                  </div>
                  {ev.comment && (
                    <p className="mt-1 text-xs text-muted italic">
                      "{ev.comment}"
                    </p>
                  )}
                </li>
              ))}
            </ol>
            {!loadingActivity && (activity || []).length === 0 && (
              <p className="text-sm text-muted">No recent activity events recorded.</p>
            )}
          </Card>
        </section>
      )}

      {/* Invite/Add Teammate Modal */}
      <Dialog
        open={inviteOpen}
        onClose={() => setInviteOpen(false)}
        title="Add Teammate to Organisation"
        icon={<UserPlus className="h-5 w-5 text-grape" />}
      >
        <div className="space-y-4">
          <div>
            <label className="eyebrow mb-1 block">Email or Handle</label>
            <Input
              placeholder="e.g. teammate@demo.dev or rishav+member"
              value={newEmail}
              onChange={(e) => setNewEmail(e.target.value)}
              autoFocus
            />
          </div>

          <div>
            <label className="eyebrow mb-1 block">Role</label>
            <div className="grid grid-cols-3 gap-2">
              {(["creator", "reviewer", "admin"] as const).map((r) => {
                const conf = roleConfig[r];
                const on = newRole === r;
                return (
                  <button
                    key={r}
                    type="button"
                    onClick={() => setNewRole(r)}
                    className={`flex flex-col items-center gap-1 rounded-2xl border-2 p-3 text-xs font-bold capitalize transition-all ${
                      on
                        ? "border-fg bg-ink text-white shadow-pop-sm"
                        : "border-line bg-card hover:border-grape/40 text-fg"
                    }`}
                  >
                    <conf.icon className={`h-4 w-4 ${on ? "text-lime" : conf.text}`} />
                    {conf.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div>
            <label className="eyebrow mb-1 block">Password (for testing)</label>
            <Input
              type="text"
              placeholder="123456"
              value={newPassword}
              onChange={(e) => setNewPassword(e.target.value)}
            />
          </div>

          <ErrorNote message={inviteError} />

          <Button
            className="w-full"
            variant="lime"
            loading={inviteMut.isPending}
            onClick={() => {
              if (!newEmail.trim()) {
                setInviteError("Please enter an email or handle");
                return;
              }
              inviteMut.mutate({
                email: newEmail.trim(),
                role: newRole,
                password: newPassword.trim() || "123456",
              });
            }}
          >
            <Plus className="h-4 w-4" /> Add to organisation
          </Button>
        </div>
      </Dialog>
    </Layout>
  );
}
