import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { BarChart3 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Skeleton } from "../components/ui/skeleton";
import { ErrorNote } from "../components/ui/error";
import { errMsg } from "../lib/api";
import { spring } from "../lib/motion";
import { getInsights, type InsightsRange } from "../features/insights/api";
import { KpiTiles } from "../features/insights/KpiTiles";
import { BarList } from "../features/insights/BarList";
import { Sparkline } from "../features/insights/Sparkline";
import { RecentlyPublished } from "../features/insights/RecentlyPublished";

const RANGES: { value: InsightsRange; label: string }[] = [
  { value: "7d", label: "7 days" },
  { value: "30d", label: "30 days" },
];

export function Insights() {
  const [range, setRange] = useState<InsightsRange>("7d");
  const q = useQuery({
    queryKey: ["insights", range],
    queryFn: () => getInsights(range),
    placeholderData: keepPreviousData,
  });
  const d = q.data;

  return (
    <Layout>
      <PageHeader title="Performance" icon={BarChart3}>
        <div role="group" aria-label="Date range" className="glass relative flex rounded-full p-1">
          {RANGES.map((r) => (
            <button
              key={r.value}
              type="button"
              aria-pressed={range === r.value}
              aria-label={`Show last ${r.label}`}
              onClick={() => setRange(r.value)}
              className="relative rounded-full px-4 py-1.5 text-sm font-bold"
            >
              {range === r.value && (
                <motion.span layoutId="range-pill" transition={spring} className="absolute inset-0 rounded-full bg-lime" />
              )}
              <span className="relative">{r.value}</span>
            </button>
          ))}
        </div>
      </PageHeader>

      <p className="mb-4 text-xs font-semibold text-muted">
        {d?.scope === "own" ? "Your posts only. " : "Whole workspace. "}Reach and clicks need a connected social account, so they aren't tracked yet.
      </p>

      {q.isLoading && <Skeleton className="h-40 w-full" />}
      {q.error && <ErrorNote message={errMsg(q.error)} />}
      {d && (
        <div className={`space-y-4 transition-opacity ${q.isFetching ? "opacity-70" : ""}`}>
          <KpiTiles kpis={d.kpis} />
          <div className="grid gap-4 md:grid-cols-2">
            <BarList title="posts by status" rows={d.by_status} />
            <BarList title="posts by channel" rows={d.by_channel} />
          </div>
          <Sparkline title="published" values={d.published_daily} rangeKey={d.range} />
          <RecentlyPublished posts={d.recently_published} />
        </div>
      )}
    </Layout>
  );
}
