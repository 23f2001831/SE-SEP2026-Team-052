import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarClock, CheckCircle2, Clock, ExternalLink, Send, Timer, Trash2, XCircle } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { Input } from "../../components/ui/input";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { parseDate } from "../../lib/motion";
import { INTEGRATION_PLATFORMS, INTEGRATIONS_KEY, listIntegrations } from "../integrations/api";
import { campaignKey } from "../studio/api";
import {
  getPublishAttempts,
  publishNow,
  schedulePostWithOptions,
  unschedulePost,
  type CalendarPost,
  type PublishNowResponse,
} from "./api";

function defaultDateTime(): { date: string; time: string } {
  const d = new Date(Date.now() + 60 * 60_000);
  const pad = (n: number) => String(n).padStart(2, "0");
  return {
    date: `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}`,
    time: `${pad(d.getHours())}:${pad(d.getMinutes())}`,
  };
}

export function PublishScheduler({
  pieceId,
  campaignId,
  channel,
  status,
  scheduledAt,
  publishTargets,
  onPublished,
  onScheduled,
}: {
  pieceId: string;
  campaignId: string;
  channel: string;
  status: string;
  scheduledAt: string | null;
  publishTargets?: string[] | null;
  onPublished?: (res: PublishNowResponse) => void;
  onScheduled?: (post: CalendarPost) => void;
}) {
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const qc = useQueryClient();
  const [selectedPlatforms, setSelectedPlatforms] = useState<string[]>([channel]);
  const [customMinutes, setCustomMinutes] = useState("5");
  const initial = defaultDateTime();
  const [date, setDate] = useState(initial.date);
  const [time, setTime] = useState(initial.time);
  const [lastResult, setLastResult] = useState<PublishNowResponse | null>(null);

  const integrations = useQuery({
    queryKey: INTEGRATIONS_KEY,
    queryFn: listIntegrations,
    enabled: isManager,
  });

  const attempts = useQuery({
    queryKey: ["publish-attempts", String(pieceId)],
    queryFn: () => getPublishAttempts(pieceId),
    enabled: status === "published" || status === "failed" || Boolean(lastResult),
  });

  const refreshAll = () => {
    qc.invalidateQueries({ queryKey: campaignKey(campaignId) });
    qc.invalidateQueries({ queryKey: ["review", "posts"] });
    qc.invalidateQueries({ queryKey: ["calendar"] });
    qc.invalidateQueries({ queryKey: ["content"] });
    qc.invalidateQueries({ queryKey: ["publish-attempts", String(pieceId)] });
  };

  const targetsToSend = selectedPlatforms.length > 0 ? selectedPlatforms : [channel];

  const sched = useMutation({
    mutationFn: (opts: { delay_minutes?: number; scheduled_at?: string }) =>
      schedulePostWithOptions(pieceId, { ...opts, platforms: targetsToSend }),
    onSuccess: (post) => {
      setLastResult(null);
      refreshAll();
      onScheduled?.(post);
    },
  });

  const pubNow = useMutation({
    mutationFn: () => publishNow(pieceId, { platforms: targetsToSend }),
    onSuccess: (res) => {
      setLastResult(res);
      refreshAll();
      onPublished?.(res);
    },
  });

  const unsched = useMutation({
    mutationFn: () => unschedulePost(pieceId),
    onSuccess: refreshAll,
  });

  const connectedSet = new Set((integrations.data ?? []).filter((i) => i.connected).map((i) => i.platform));
  const connectedList = INTEGRATION_PLATFORMS.filter((c) => connectedSet.has(c));
  const canAct = status === "approved" || status === "failed" || status === "scheduled";
  if (!canAct && status !== "published") return null;

  const busy = sched.isPending || pubNow.isPending || unsched.isPending;
  const error = [sched, pubNow, unsched].find((m) => m.error)?.error;

  const togglePlatform = (p: string) => {
    setSelectedPlatforms((prev) =>
      prev.includes(p) ? (prev.length > 1 ? prev.filter((x) => x !== p) : prev) : [...prev, p]
    );
  };

  const scheduleExact = () => {
    const [y, m, d] = date.split("-").map(Number);
    const [hh, mm] = time.split(":").map(Number);
    const dt = new Date(y, m - 1, d, hh || 0, mm || 0);
    sched.mutate({ scheduled_at: dt.toISOString() });
  };

  const scheduleCustom = () => {
    const mins = Math.max(1, Math.min(43200, Math.round(Number(customMinutes) || 1)));
    sched.mutate({ delay_minutes: mins });
  };

  return (
    <div className="mt-4 rounded-2xl border-2 border-grape/35 bg-grape-50/70 p-4 text-xs" onClick={(e) => e.stopPropagation()}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <p className="flex items-center gap-1.5 font-display text-sm font-bold">
          <CalendarClock className="h-4 w-4 text-grape" /> Schedule &amp; Publish
        </p>
        <div className="flex flex-wrap items-center gap-1.5">
          {publishTargets && publishTargets.length > 0 && (
            <span className="text-[11px] text-muted">
              targets: {publishTargets.join(", ")}
            </span>
          )}
          <Badge tone={status} />
        </div>
      </div>

      {!isManager && (
        <p className="mt-2 text-xs text-muted">
          Only a Manager can schedule or publish posts.
          {scheduledAt ? ` Scheduled for ${parseDate(scheduledAt).toLocaleString()}.` : ""}
        </p>
      )}

      {isManager && (status === "approved" || status === "failed") && (
        <div className="mt-3 space-y-3">
          <div className="space-y-1.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <span className="font-semibold">Publish to platforms:</span>
              <div className="flex items-center gap-2 text-[11px]">
                <button
                  type="button"
                  onClick={() => setSelectedPlatforms([channel])}
                  className="font-semibold text-grape-700 hover:underline dark:text-grape-100"
                >
                  only {channel}
                </button>
                <span className="text-muted">·</span>
                <button
                  type="button"
                  onClick={() => setSelectedPlatforms(connectedList.length ? connectedList : [...INTEGRATION_PLATFORMS])}
                  className="font-semibold text-grape-700 hover:underline dark:text-grape-100"
                >
                  all connected ({connectedList.length})
                </button>
              </div>
            </div>
            <div className="flex flex-wrap gap-1.5">
              {INTEGRATION_PLATFORMS.map((p) => {
                const picked = selectedPlatforms.includes(p);
                const isConnected = connectedSet.has(p);
                return (
                  <button
                    key={p}
                    type="button"
                    onClick={() => togglePlatform(p)}
                    className={`inline-flex items-center gap-1.5 rounded-full border-2 px-3 py-1 font-semibold transition ${
                      picked ? "border-fg bg-lime text-ink shadow-pop-sm" : "border-line bg-card text-muted hover:text-fg"
                    }`}
                  >
                    <span className={`h-2 w-2 rounded-full ${isConnected ? "bg-emerald-500" : "bg-neutral-400"}`} />
                    {p}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Button type="button" size="sm" variant="lime" loading={pubNow.isPending} disabled={busy} onClick={() => pubNow.mutate()}>
              <Send className="h-3.5 w-3.5" /> post now ({targetsToSend.join(", ")})
            </Button>
            <Button type="button" size="sm" variant="outline" loading={sched.isPending} disabled={busy} onClick={() => sched.mutate({ delay_minutes: 1 })}>
              <Timer className="h-3.5 w-3.5" /> in 1 min
            </Button>
            <Button type="button" size="sm" variant="outline" loading={sched.isPending} disabled={busy} onClick={() => sched.mutate({ delay_minutes: 15 })}>
              <Clock className="h-3.5 w-3.5" /> in 15 min
            </Button>
          </div>

          <div className="grid gap-2 sm:grid-cols-2">
            <div className="flex items-center gap-1.5 rounded-xl border border-line bg-card p-2">
              <span className="shrink-0 font-semibold">Timer (min):</span>
              <Input
                type="number"
                min={1}
                max={43200}
                value={customMinutes}
                onChange={(e) => setCustomMinutes(e.target.value)}
                aria-label="Custom timer in minutes"
                className="h-8 w-20"
              />
              <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={scheduleCustom}>
                set timer
              </Button>
            </div>

            <div className="flex flex-wrap items-center gap-1.5 rounded-xl border border-line bg-card p-2">
              <input
                type="date"
                value={date}
                onChange={(e) => setDate(e.target.value)}
                aria-label="Schedule date"
                className="field h-8 py-1 text-xs"
              />
              <input
                type="time"
                value={time}
                onChange={(e) => setTime(e.target.value)}
                aria-label="Schedule time"
                className="field h-8 py-1 text-xs"
              />
              <Button type="button" size="sm" variant="ghost" disabled={busy} onClick={scheduleExact}>
                schedule date
              </Button>
            </div>
          </div>
        </div>
      )}

      {isManager && status === "scheduled" && (
        <div className="mt-3 flex flex-wrap items-center justify-between gap-2 rounded-xl border border-line bg-card p-3">
          <div>
            <p className="font-semibold">
              Scheduled for {scheduledAt ? parseDate(scheduledAt).toLocaleString() : "soon"}
            </p>
            <p className="text-[11px] text-muted">
              Auto-publisher will dispatch to {(publishTargets ?? [channel]).join(", ")}.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant="lime" loading={pubNow.isPending} disabled={busy} onClick={() => pubNow.mutate()}>
              <Send className="h-3.5 w-3.5" /> post now
            </Button>
            <Button type="button" size="sm" variant="outline" loading={unsched.isPending} disabled={busy} onClick={() => unsched.mutate()}>
              <Trash2 className="h-3.5 w-3.5" /> unschedule
            </Button>
          </div>
        </div>
      )}

      <ErrorNote message={error ? errMsg(error) : undefined} />

      {lastResult && (
        <div
          className={`mt-3 rounded-xl border p-2.5 ${
            lastResult.success
              ? "border-lime/50 bg-lime-50 text-lime-800 dark:text-lime"
              : "border-bubble/50 bg-bubble-50 text-bubble"
          }`}
        >
          <p className="flex items-center gap-1.5 font-semibold">
            {lastResult.success ? <CheckCircle2 className="h-4 w-4 shrink-0" /> : <XCircle className="h-4 w-4 shrink-0" />}
            {lastResult.message}
          </p>
          {lastResult.published_urls.map((u) => (
            <a
              key={u}
              href={u}
              target="_blank"
              rel="noreferrer"
              className="mt-1 inline-flex items-center gap-1 font-semibold underline"
            >
              View live post <ExternalLink className="h-3 w-3" />
            </a>
          ))}
        </div>
      )}

      {attempts.data && attempts.data.length > 0 && (
        <ul className="mt-3 space-y-1">
          {attempts.data.slice(0, 4).map((a) => (
            <li key={a.id} className="flex items-center justify-between gap-2 rounded-lg bg-card/80 px-2.5 py-1.5 text-[11px]">
              <span className="truncate">
                <strong className={a.success ? "text-lime-800 dark:text-lime" : "text-bubble"}>
                  {a.success ? "✓" : "✕"} {a.platform}
                </strong>{" "}
                {a.response}
              </span>
              <span className="shrink-0 text-muted">{parseDate(a.attempted_at).toLocaleTimeString()}</span>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
