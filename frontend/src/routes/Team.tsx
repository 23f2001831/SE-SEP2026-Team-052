import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Activity as ActivityIcon, MailPlus, UserPlus, Users } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Magnetic } from "../components/motion/Magnetic";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { LoadMore } from "../components/ui/load-more";
import { Skeleton } from "../components/ui/skeleton";
import { errMsg } from "../lib/api";
import { usePaged } from "../lib/paging";
import { useAuth } from "../lib/auth-context";
import { fadeUp, spring, stagger } from "../lib/motion";
import { MANAGEABLE, roleLabel } from "../lib/roles";
import { ACTIVITY_PAGE, getOverview, listInvites, listMembers, type Activity } from "../features/team/api";
import { MemberCard } from "../features/team/MemberCard";
import { InviteDialog } from "../features/team/InviteDialog";
import { ActivityFeed } from "../features/team/ActivityFeed";

export function Team() {
  const { user } = useAuth();
  const [open, setOpen] = useState(false);
  const members = useQuery({ queryKey: ["team", "members"], queryFn: listMembers });
  const overview = useQuery({ queryKey: ["team", "overview"], queryFn: getOverview });
  const invites = useQuery({ queryKey: ["team", "invites"], queryFn: listInvites });
  const activity = usePaged<Activity>(["team", "activity"], "/team/activity", ACTIVITY_PAGE);
  const canInvite = MANAGEABLE[user?.role || ""] || [];
  const ov = overview.data;

  return (
    <Layout>
      <PageHeader title="Your team" icon={Users}>
        {canInvite.length > 0 && (
          <Magnetic>
            <Button variant="lime" onClick={() => setOpen(true)} aria-label="Invite a teammate" data-tour="team-invite">
              <UserPlus className="h-4 w-4" /> invite
            </Button>
          </Magnetic>
        )}
      </PageHeader>

      {overview.error && <ErrorNote message={errMsg(overview.error)} />}
      {ov ? (
        <motion.section variants={stagger} initial="hidden" animate="show" aria-label="Team overview" className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
          <motion.div variants={fadeUp} className="glass rounded-3xl p-4">
            <p className="eyebrow">members</p>
            <p className="grad-text font-display text-4xl font-bold">{ov.members}</p>
          </motion.div>
          <motion.div variants={fadeUp} className="glass rounded-3xl p-4 lg:col-span-2">
            <p className="eyebrow">roles</p>
            <div className="mt-2 flex flex-wrap gap-2 text-sm">
              {Object.entries(ov.roles).map(([r, n]) => (
                <span key={r} className="glass-strong rounded-full px-3 py-1 font-semibold">
                  {n} × {roleLabel(r)}
                </span>
              ))}
            </div>
          </motion.div>
          <motion.div variants={fadeUp} className="glass rounded-3xl p-4">
            <p className="eyebrow">posts rn</p>
            <div className="mt-2 flex flex-wrap gap-1.5">
              {(Object.entries(ov.posts) as [string, number][]).map(([s, n]) => (
                <Badge key={s} tone={s}>
                  {n} {s.replace(/_/g, " ")}
                </Badge>
              ))}
            </div>
          </motion.div>
        </motion.section>
      ) : (
        overview.isLoading && <Skeleton className="mb-6 h-24 w-full" />
      )}

      <h2 className="mb-3 font-display text-xl font-bold">Members</h2>
      {members.isLoading && <Skeleton className="h-40 w-full" />}
      {members.error && <ErrorNote message={errMsg(members.error)} />}
      <motion.div variants={stagger} initial="hidden" animate="show" className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
        {members.data?.map((m) => (
          <motion.div key={m.id} variants={fadeUp}>
            <MemberCard m={m} isYou={m.id === user?.id} />
          </motion.div>
        ))}
      </motion.div>

      <div className="mt-8 grid gap-6 lg:grid-cols-2">
        <section aria-label="Pending invites">
          <h2 className="mb-3 flex items-center gap-2 font-display text-xl font-bold">
            <MailPlus className="h-5 w-5" /> pending invites
          </h2>
          {invites.data?.length === 0 && <Empty icon={MailPlus} title="No pending invites">Invite a teammate to add them to this workspace.</Empty>}
          <ul className="space-y-2">
            <AnimatePresence initial={false}>
              {invites.data?.map((i) => (
                <motion.li
                  key={i.id}
                  layout
                  initial={{ opacity: 0, scale: 0.9, y: -8 }}
                  animate={{ opacity: 1, scale: 1, y: 0 }}
                  exit={{ opacity: 0, scale: 0.9 }}
                  transition={spring}
                  className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-3 text-sm"
                >
                  <span className="truncate font-semibold">{i.email}</span>
                  <span className="flex shrink-0 items-center gap-2">
                    <span className="text-xs text-muted">{roleLabel(i.role)}</span>
                    <Badge tone="in_review">pending</Badge>
                  </span>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        </section>
        <section aria-label="Recent activity">
          <h2 className="mb-3 flex items-center gap-2 font-display text-xl font-bold">
            <ActivityIcon className="h-5 w-5" /> Recent activity
          </h2>
          {activity.isError && !activity.data && <ErrorNote message={errMsg(activity.error)} />}
          {activity.data && <ActivityFeed items={activity.items} />}
          {activity.data && activity.items.length === 0 && <p className="text-sm text-muted">Nothing has happened here yet.</p>}
          <LoadMore query={activity} label="older activity" />
        </section>
      </div>

      {canInvite.length > 0 && <InviteDialog open={open} onClose={() => setOpen(false)} roles={canInvite} />}
    </Layout>
  );
}
