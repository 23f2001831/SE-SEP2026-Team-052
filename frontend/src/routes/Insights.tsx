import { motion } from "motion/react";
import { useQuery } from "@tanstack/react-query";
import { BarChart3, CheckCircle2, Clock, Cpu, Eye, MousePointerClick } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Card } from "../components/ui/card";
import { Skeleton } from "../components/ui/skeleton";
import { analyticsSummary } from "../lib/api";
import { stagger } from "../lib/motion";

const STATUS_ORDER = ["draft", "in_review", "changes_requested", "approved", "scheduled", "published", "rejected", "failed"];
const BAR: Record<string, string> = {
  draft: "bg-muted/40", in_review: "bg-sky", changes_requested: "bg-tang", approved: "bg-lime",
  scheduled: "bg-grape", published: "bg-fg", rejected: "bg-bubble", failed: "bg-bubble",
};

function Stat({ icon: Icon, label, value, hint }: { icon: typeof Eye; label: string; value: string; hint?: string }) {
  return (
    <Card className="p-5">
      <p className="eyebrow flex items-center gap-1"><Icon className="h-3.5 w-3.5" /> {label}</p>
      <p className="mt-2 font-display text-3xl font-bold tabular-nums">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  );
}

export function Insights() {
  const { data, isLoading } = useQuery({ queryKey: ["analytics"], queryFn: analyticsSummary, refetchInterval: 30_000 });
  const max = Math.max(1, ...Object.values(data?.by_status || {}));
  const fmt = (n: number) => n.toLocaleString();

  return (
    <Layout>
      <PageHeader eyebrow="Insights" title={<>the <span className="grad-text">numbers</span></>} icon={BarChart3} />
      {isLoading && <div className="grid gap-4 sm:grid-cols-4">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-28" />)}</div>}
      {data && (
        <motion.div variants={stagger} initial="hidden" animate="show" className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <Stat icon={CheckCircle2} label="Approval rate" value={data.approval_rate == null ? "—" : `${Math.round(data.approval_rate * 100)}%`} hint={`${Object.values(data.decisions).reduce((a, b) => a + b, 0)} review decisions`} />
            <Stat icon={Clock} label="Time to approval" value={data.avg_hours_to_approval == null ? "—" : `${data.avg_hours_to_approval}h`} hint="first submit → approved" />
            <Stat icon={Eye} label="Impressions" value={fmt(data.engagement.total_impressions)} hint="published posts" />
            <Stat icon={MousePointerClick} label="Clicks" value={fmt(data.engagement.total_clicks)} />
          </div>

          <div className="grid gap-5 lg:grid-cols-2">
            <Card className="p-5">
              <h2 className="font-display text-lg font-bold">Pipeline</h2>
              <p className="text-xs text-muted">{data.pieces} live pieces by status</p>
              <div className="mt-4 space-y-2.5">
                {STATUS_ORDER.filter((s) => data.by_status[s]).map((s) => (
                  <div key={s} className="flex items-center gap-3 text-sm">
                    <span className="w-32 shrink-0"><Badge tone={s} /></span>
                    <div className="h-3 flex-1 overflow-hidden rounded-full bg-haze">
                      <motion.div className={`h-full rounded-full ${BAR[s]}`} initial={{ width: 0 }} animate={{ width: `${(data.by_status[s] / max) * 100}%` }} transition={{ type: "spring", stiffness: 120, damping: 20 }} />
                    </div>
                    <span className="w-8 text-right font-bold tabular-nums">{data.by_status[s]}</span>
                  </div>
                ))}
                {data.pieces === 0 && <p className="text-sm text-muted">No content yet.</p>}
              </div>
            </Card>

            <Card className="p-5">
              <h2 className="font-display text-lg font-bold">Engagement by channel</h2>
              <p className="text-xs text-muted">{data.engagement.note}</p>
              <table className="mt-4 w-full text-sm">
                <thead><tr className="text-left text-xs text-muted"><th className="py-1">Channel</th><th>Posts</th><th>Impr.</th><th>Likes</th><th>Clicks</th></tr></thead>
                <tbody>
                  {Object.entries(data.engagement.by_channel).map(([ch, e]) => (
                    <tr key={ch} className="border-t border-line tabular-nums">
                      <td className="py-2"><Badge tone={ch} /></td><td>{e.posts}</td><td>{fmt(e.impressions)}</td><td>{fmt(e.likes)}</td><td>{fmt(e.clicks)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
              {Object.keys(data.engagement.by_channel).length === 0 && <p className="mt-3 text-sm text-muted">Publish something to see numbers here.</p>}
            </Card>
          </div>

          {data.llm && (
            <Card className="p-5">
              <h2 className="flex items-center gap-2 font-display text-lg font-bold"><Cpu className="h-5 w-5 text-grape" /> LLM usage</h2>
              <div className="mt-3 grid grid-cols-2 gap-3 text-sm sm:grid-cols-4">
                <p><span className="block text-xs text-muted">Calls</span><b className="text-xl tabular-nums">{fmt(data.llm.calls)}</b></p>
                <p><span className="block text-xs text-muted">Avg latency</span><b className="text-xl tabular-nums">{(data.llm.avg_latency_ms / 1000).toFixed(1)}s</b></p>
                <p><span className="block text-xs text-muted">Fallback rate</span><b className="text-xl tabular-nums">{Math.round(data.llm.fallback_rate * 100)}%</b></p>
                <p><span className="block text-xs text-muted">≈ Tokens</span><b className="text-xl tabular-nums">{fmt(data.llm.tokens)}</b></p>
              </div>
            </Card>
          )}
        </motion.div>
      )}
    </Layout>
  );
}
