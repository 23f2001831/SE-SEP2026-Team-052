import { useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { LayoutGrid, Megaphone, ShieldCheck } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { TiltCard } from "../components/motion/TiltCard";
import { Badge } from "../components/ui/badge";
import { Empty } from "../components/ui/empty";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg, listCampaigns, listContent } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { fadeUp, stagger } from "../lib/motion";

export function Dashboard() {
  const { user } = useAuth();
  const member = !user?.is_platform_admin;
  const campaigns = useQuery({ queryKey: ["campaigns"], queryFn: listCampaigns, enabled: member });
  const pieces = useQuery({ queryKey: ["content"], queryFn: () => listContent(), enabled: member });

  if (!member) {
    return (
      <Layout>
        <PageHeader eyebrow="Home" title="Platform" icon={ShieldCheck} />
        <Empty icon={ShieldCheck} title="Platform admins don't see workspace content">
          Users, workspaces, reports and system health live in the platform console, coming in a later milestone.
        </Empty>
      </Layout>
    );
  }

  return (
    <Layout>
      <PageHeader eyebrow="Home" title="Your campaigns" icon={LayoutGrid} />
      {campaigns.isLoading && <Skeleton className="h-32 w-full" />}
      {campaigns.error && <ErrorNote message={errMsg(campaigns.error)} />}
      {campaigns.data?.length === 0 && (
        <Empty icon={Megaphone} title="No campaigns yet">Campaign creation lands in a later milestone.</Empty>
      )}
      <motion.div variants={stagger} initial="hidden" animate="show" className="grid gap-4 md:grid-cols-2">
        {campaigns.data?.map((c) => {
          const own = pieces.data?.filter((p) => p.campaign_id === c.id) || [];
          return (
            <motion.div key={c.id} variants={fadeUp}>
              <TiltCard className="glass h-full rounded-3xl p-5">
                <h2 className="font-display text-xl font-bold">{c.title}</h2>
                {c.brief && <p className="mt-1 text-sm text-muted">{c.brief}</p>}
                <div className="mt-3 flex flex-wrap gap-1.5">
                  {c.channels.map((ch) => (
                    <Badge key={ch} tone={ch} />
                  ))}
                </div>
                {own.length > 0 && (
                  <ul className="mt-4 space-y-2">
                    {own.map((p, i) => (
                      <motion.li
                        key={p.id}
                        initial={{ opacity: 0, x: -12 }}
                        animate={{ opacity: 1, x: 0 }}
                        transition={{ delay: 0.3 + i * 0.07 }}
                        className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-2 text-sm"
                      >
                        <span className="truncate">{p.body_preview}</span>
                        <Badge tone={p.status} />
                      </motion.li>
                    ))}
                  </ul>
                )}
              </TiltCard>
            </motion.div>
          );
        })}
      </motion.div>
    </Layout>
  );
}
