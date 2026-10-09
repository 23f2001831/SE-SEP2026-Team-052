import { useQuery } from "@tanstack/react-query";
import { Activity } from "lucide-react";
import { llmHealth } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";

export function HealthBadge() {
  const { user } = useAuth();
  const isAdmin = user?.role === "admin";
  const { data, isError, isLoading } = useQuery({ queryKey: ["llm-health"], queryFn: llmHealth, retry: false, enabled: isAdmin });
  const pill = "inline-flex items-center gap-2 rounded-full border-2 border-white/25 bg-white/10 px-3 py-1.5 text-xs font-semibold text-white backdrop-blur";
  if (!isAdmin) return null;
  if (isLoading) return <span className={pill}>Checking providers…</span>;
  if (isError || !data) return <span className={pill}><span className="h-2 w-2 rounded-full bg-white/50" /> Provider status unavailable</span>;
  const allOk = data.tiers.every((t) => t.healthy && !t.cooling);
  return (
    <span className={pill} title={data.tiers.map((t) => `${t.provider}/${t.model}: ${t.healthy ? (t.cooling ? "cooling" : "healthy") : "down"}`).join(" · ")}>
      <span className="relative flex h-2.5 w-2.5">
        <span className={`absolute inline-flex h-full w-full animate-ping rounded-full opacity-75 ${allOk ? "bg-lime" : "bg-tang"}`} />
        <span className={`relative inline-flex h-2.5 w-2.5 rounded-full ${allOk ? "bg-lime" : "bg-tang"}`} />
      </span>
      <Activity className="h-3.5 w-3.5" />
      LLM {data.mode} · {data.tiers.length} tier{data.tiers.length === 1 ? "" : "s"} · {allOk ? "healthy" : "degraded"}
    </span>
  );
}
