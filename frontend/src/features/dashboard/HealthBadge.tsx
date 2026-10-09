import { useQuery } from "@tanstack/react-query";
import { llmHealth } from "../../lib/api";

export function HealthBadge() {
  const { data, isError, isLoading } = useQuery({ queryKey: ["llm-health-public"], queryFn: llmHealth, retry: false });
  if (isLoading) return <span className="text-xs text-muted">Checking providers…</span>;
  if (isError || !data)
    return (
      <span className="inline-flex items-center gap-2 rounded-full border border-line px-3 py-1 text-xs">
        <span className="h-2 w-2 rounded-full bg-stone-400" /> Provider status unavailable
      </span>
    );
  const allOk = data.tiers.every((t) => t.healthy && !t.cooling);
  return (
    <span
      className="inline-flex items-center gap-2 rounded-full border border-line bg-white px-3 py-1 text-xs"
      title={data.tiers.map((t) => `${t.provider}/${t.model}: ${t.healthy ? (t.cooling ? "cooling" : "healthy") : "down"}`).join(" · ")}
    >
      <span className={`h-2 w-2 rounded-full ${allOk ? "bg-emerald-600" : "bg-amber-500"}`} />
      {data.mode} · {data.tiers.length} tier{data.tiers.length === 1 ? "" : "s"}
      {allOk ? " · healthy" : " · degraded"}
    </span>
  );
}
