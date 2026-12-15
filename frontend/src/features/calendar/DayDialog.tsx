import { useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { CalendarDays, CalendarPlus, Send, Trash2 } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { spring } from "../../lib/motion";
import {
  dayKey,
  eventStyle,
  getUnscheduled,
  postDayKey,
  postTime,
  publishNow,
  schedulePost,
  unschedulePost,
  type MonthData,
} from "./api";

export function DayDialog({ day, data, onClose }: { day: Date | null; data?: MonthData; onClose: () => void }) {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canSchedule = user?.role === "manager";
  const [time, setTime] = useState("10:00");
  const [allSocials, setAllSocials] = useState(false);

  const key = day ? dayKey(day) : "";
  const posts = (data?.posts || []).filter((p) => postDayKey(p) === key);
  const events = (data?.events || []).filter((e) => e.date === key);
  const unscheduled = useQuery({ queryKey: ["calendar", "unscheduled"], queryFn: getUnscheduled, enabled: !!day && canSchedule });

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["calendar"] });
    qc.invalidateQueries({ queryKey: ["content"] });
    qc.invalidateQueries({ queryKey: ["review", "posts"] });
  };

  const schedule = useMutation({
    mutationFn: (id: string) => {
      const [hh, mm] = time.split(":").map(Number);
      return schedulePost(id, key, hh || 0, mm || 0, { all_socials: allSocials });
    },
    onSuccess: refresh,
  });

  const pubNow = useMutation({
    mutationFn: (id: string) => publishNow(id),
    onSuccess: refresh,
  });

  const unsched = useMutation({
    mutationFn: (id: string) => unschedulePost(id),
    onSuccess: refresh,
  });

  const title = day ? day.toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" }).toLowerCase() : "";
  const error = [schedule, pubNow, unsched].find((m) => m.error)?.error;

  return (
    <Dialog open={!!day} onClose={onClose} title={title} icon={<CalendarDays className="h-5 w-5 text-grape" />}>
      <div className="max-h-[65vh] space-y-5 overflow-y-auto pr-1">
        {events.length > 0 && (
          <section>
            <p className="eyebrow mb-2">events</p>
            <ul className="flex flex-wrap gap-2">
              {events.map((e) => {
                const s = eventStyle[e.kind] || eventStyle.internal;
                const Icon = s.icon;
                return (
                  <li key={e.id} className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${s.cls}`}>
                    <Icon className="h-3.5 w-3.5" /> {e.title}
                    <span className="opacity-60">· {s.label}</span>
                  </li>
                );
              })}
            </ul>
          </section>
        )}

        <section>
          <p className="eyebrow mb-2">on the calendar</p>
          {posts.length === 0 && <p className="text-sm text-muted">Nothing scheduled on this day.</p>}
          <ul className="space-y-2">
            <AnimatePresence initial={false}>
              {posts.map((p) => (
                <motion.li
                  layout
                  key={p.id}
                  initial={{ opacity: 0, y: 10, scale: 0.96 }}
                  animate={{ opacity: 1, y: 0, scale: 1 }}
                  exit={{ opacity: 0, scale: 0.9 }}
                  transition={spring}
                  className="glass-strong flex flex-wrap items-center justify-between gap-3 rounded-2xl p-3 text-sm"
                >
                  <div className="min-w-0">
                    <p className="truncate font-semibold">{p.title}</p>
                    <p className="text-xs text-muted">
                      {postTime(p)}
                      {p.publish_targets?.length ? ` · ${p.publish_targets.join(", ")}` : ""}
                    </p>
                  </div>
                  <div className="flex shrink-0 flex-wrap items-center gap-1.5">
                    <Badge tone={p.channel} />
                    <Badge tone={p.status} />
                    {canSchedule && p.status === "scheduled" && (
                      <>
                        <Button
                          size="sm"
                          variant="lime"
                          loading={pubNow.isPending && pubNow.variables === p.id}
                          onClick={() => pubNow.mutate(p.id)}
                          aria-label={`Publish "${p.title}" now`}
                        >
                          <Send className="h-3.5 w-3.5" /> now
                        </Button>
                        <Button
                          size="sm"
                          variant="ghost"
                          loading={unsched.isPending && unsched.variables === p.id}
                          onClick={() => unsched.mutate(p.id)}
                          aria-label={`Unschedule "${p.title}"`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </Button>
                      </>
                    )}
                  </div>
                </motion.li>
              ))}
            </AnimatePresence>
          </ul>
        </section>

        <ErrorNote message={error ? errMsg(error) : undefined} />

        {canSchedule ? (
          <section>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
              <p className="eyebrow">approved &amp; ready to slot in</p>
              <div className="flex items-center gap-2 text-xs">
                <input
                  type="time"
                  value={time}
                  onChange={(e) => setTime(e.target.value)}
                  aria-label="Schedule time"
                  className="field py-1 text-xs"
                />
                <label className="flex items-center gap-1 font-semibold">
                  <input type="checkbox" checked={allSocials} onChange={(e) => setAllSocials(e.target.checked)} />
                  all socials
                </label>
              </div>
            </div>
            {unscheduled.data?.length === 0 && <p className="text-sm text-muted">Every approved post is already scheduled.</p>}
            <ul className="space-y-2">
              <AnimatePresence initial={false}>
                {unscheduled.data?.map((p) => (
                  <motion.li
                    layout
                    key={p.id}
                    exit={{ opacity: 0, x: 40 }}
                    transition={spring}
                    className="flex items-center justify-between gap-3 rounded-2xl border-2 border-dashed border-grape/25 p-3 dark:border-line text-sm"
                  >
                    <div className="min-w-0">
                      <p className="truncate font-semibold">{p.title}</p>
                      <Badge tone={p.channel} />
                    </div>
                    <Button
                      size="sm"
                      variant="lime"
                      loading={schedule.isPending && schedule.variables === p.id}
                      onClick={() => schedule.mutate(p.id)}
                      aria-label={`Schedule "${p.title}" on ${title}`}
                    >
                      <CalendarPlus className="h-3.5 w-3.5" /> schedule
                    </Button>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          </section>
        ) : (
          <p className="text-xs text-muted">Only a Manager can schedule or publish approved posts.</p>
        )}
      </div>
    </Dialog>
  );
}
