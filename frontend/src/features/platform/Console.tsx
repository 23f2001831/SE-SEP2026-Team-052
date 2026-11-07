import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { LayoutGroup, motion } from "motion/react";
import { Activity, Building2, Cpu, Download, FileClock, Gauge, ShieldCheck, Users, type LucideIcon } from "lucide-react";
import { Layout, PageHeader } from "../../components/Layout";
import { TiltCard } from "../../components/motion/TiltCard";
import { Button } from "../../components/ui/button";
import { Skeleton } from "../../components/ui/skeleton";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { fadeUp, spring, stagger } from "../../lib/motion";
import { ago } from "../../lib/time";
import { BarList } from "../insights/BarList";
import { downloadCsv, getHealth, getOverview, type PlatformOverview } from "./api";
import { AuditTable, UsersTable, WorkspacesTable } from "./Tables";

type Tab = "overview" | "users" | "workspaces" | "audit" | "health";
const TABS: { id: Tab; label: string; icon: LucideIcon }[] = [
  { id: "overview", label: "Reports", icon: Gauge },
  { id: "users", label: "Users", icon: Users },
  { id: "workspaces", label: "Workspaces", icon: Building2 },
  { id: "audit", label: "Audit log", icon: FileClock },
  { id: "health", label: "System health", icon: Activity },
];
const pct = (n: number) => `${Math.round(n * 100)}%`;

function reportRows(o: PlatformOverview): (string | number)[][] {
  return [
    ["metric", "value"],
    ["active workspaces", o.workspaces.active],
    ["suspended workspaces", o.workspaces.suspended],
    ["users", o.users.total],
    ["suspended users", o.users.suspended],
    ["first-pass approval rate", pct(o.first_pass_approval_rate)],
    ["regeneration rate", pct(o.regeneration_rate)],
    ["brand flag rate", pct(o.brand_flag_rate)],
    ["publish success rate", pct(o.publish_success_rate)],
    ["LLM calls (30 days)", o.llm.calls_30d],
    ["LLM tokens (30 days)", o.llm.tokens_30d],
    ["LLM average latency (ms)", o.llm.avg_latency_ms],
    ["LLM fallback rate", pct(o.llm.fallback_rate)],
    ...o.content_by_channel.map((c) => [`posts on ${c.key}`, c.count]),
  ];
}

function Overview() {
  const o = useQuery({ queryKey: ["platform", "overview"], queryFn: getOverview });
  if (o.isLoading) return <Skeleton className="h-48 w-full" />;
  if (o.error || !o.data) return <ErrorNote message={errMsg(o.error)} />;
  const d = o.data;
  const tiles = [
    { label: "active workspaces", value: d.workspaces.active, sub: `${d.workspaces.suspended} suspended` },
    { label: "users", value: d.users.total, sub: `${d.users.suspended} suspended` },
    { label: "first-pass approval", value: pct(d.first_pass_approval_rate), sub: "approved on first review" },
    { label: "regeneration rate", value: pct(d.regeneration_rate), sub: "posts regenerated at least once" },
    { label: "brand flag rate", value: pct(d.brand_flag_rate), sub: "posts with a brand-kit warning" },
    { label: "publish success", value: pct(d.publish_success_rate), sub: "of publish attempts" },
    { label: "LLM calls, 30 days", value: d.llm.calls_30d.toLocaleString(), sub: `${d.llm.tokens_30d.toLocaleString()} tokens` },
    { label: "LLM latency", value: `${(d.llm.avg_latency_ms / 1000).toFixed(1)}s`, sub: `${pct(d.llm.fallback_rate)} fell back` },
  ];
  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <p className="text-xs text-muted">{d.sample ? "Sample figures in demo mode. " : ""}Counts only; no campaign content.</p>
        <Button size="sm" variant="outline" onClick={() => downloadCsv("platform-report.csv", reportRows(d))}>
          <Download className="h-3.5 w-3.5" /> export CSV
        </Button>
      </div>
      <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-2 gap-3 md:grid-cols-4">
        {tiles.map((t) => (
          <motion.div key={t.label} variants={fadeUp}>
            <TiltCard className="glass h-full rounded-3xl p-4">
              <p className="font-display text-2xl font-bold tabular-nums">{t.value}</p>
              <p className="text-xs font-semibold">{t.label}</p>
              <p className="mt-1 text-[11px] text-muted">{t.sub}</p>
            </TiltCard>
          </motion.div>
        ))}
      </motion.div>
      <div className="max-w-xl">
        <BarList title="Posts by channel, all workspaces" rows={d.content_by_channel} />
      </div>
    </div>
  );
}

const dot = (s: string) => (s === "healthy" || s === "running" ? "bg-lime" : s === "cooling down" ? "bg-tang" : "bg-bubble");

function HealthPanel() {
  const h = useQuery({ queryKey: ["platform", "health"], queryFn: getHealth });
  if (h.isLoading) return <Skeleton className="h-48 w-full" />;
  if (h.error || !h.data) return <ErrorNote message={errMsg(h.error)} />;
  const { providers, scheduler, publisher } = h.data;
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <div className="glass rounded-3xl p-5 lg:col-span-2">
        <h3 className="flex items-center gap-2 font-display text-lg font-bold">
          <Cpu className="h-5 w-5" /> LLM providers
        </h3>
        <ul className="mt-3 space-y-2">
          {providers.map((p) => (
            <li key={p.name} className="glass-strong flex flex-wrap items-center justify-between gap-2 rounded-2xl p-3 text-sm">
              <span className="flex items-center gap-2">
                <span className={`h-2.5 w-2.5 rounded-full ${dot(p.status)}`} aria-hidden />
                <span className="font-semibold">{p.name}</span>
                <span className="text-muted">{p.model}</span>
              </span>
              <span className="text-xs text-muted">
                {p.status} · {p.latency_ms ? `${p.latency_ms} ms` : "no recent calls"} · {p.calls_24h} calls, {p.failures_24h} failed (24h)
              </span>
            </li>
          ))}
        </ul>
      </div>
      <div className="space-y-4">
        <div className="glass rounded-3xl p-5 text-sm">
          <h3 className="flex items-center gap-2 font-display text-lg font-bold">
            <span className={`h-2.5 w-2.5 rounded-full ${dot(scheduler.status)}`} aria-hidden /> Scheduler
          </h3>
          <p className="mt-2 text-muted">
            {scheduler.status} · last run {ago(scheduler.last_run)} · {scheduler.due_now} due now
          </p>
          {scheduler.next_post && <p className="mt-1 text-muted">next post {new Date(scheduler.next_post).toLocaleString()}</p>}
        </div>
        <div className="glass rounded-3xl p-5 text-sm">
          <h3 className="flex items-center gap-2 font-display text-lg font-bold">
            <span className={`h-2.5 w-2.5 rounded-full ${dot(publisher.status)}`} aria-hidden /> Publisher
          </h3>
          <p className="mt-2 text-muted">
            {publisher.name} · {publisher.attempts_30d} attempts in 30 days · {pct(publisher.success_rate)} succeeded
          </p>
        </div>
      </div>
    </div>
  );
}

export function PlatformConsole() {
  const [tab, setTab] = useState<Tab>("overview");
  return (
    <Layout>
      <PageHeader eyebrow="Platform" title="Console" icon={ShieldCheck} />
      <LayoutGroup>
        <div role="tablist" aria-label="console section" className="glass mb-6 inline-flex flex-wrap gap-1 rounded-full p-1">
          {TABS.map((t) => {
            const on = tab === t.id;
            return (
              <button key={t.id} role="tab" aria-selected={on} onClick={() => setTab(t.id)} className="relative rounded-full px-3 py-1.5 text-xs font-semibold">
                {on && <motion.span layoutId="console-tab" transition={spring} className="absolute inset-0 rounded-full bg-card shadow-soft" />}
                <span className={`relative flex items-center gap-1.5 ${on ? "text-fg" : "text-muted"}`}>
                  <t.icon className="h-3.5 w-3.5" /> {t.label}
                </span>
              </button>
            );
          })}
        </div>
      </LayoutGroup>
      {tab === "overview" && <Overview />}
      {tab === "users" && <UsersTable />}
      {tab === "workspaces" && <WorkspacesTable />}
      {tab === "audit" && <AuditTable />}
      {tab === "health" && <HealthPanel />}
    </Layout>
  );
}
