import { useState, type FormEvent } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { CalendarDays, CalendarPlus, CalendarX, Check, Clock, Plus, Send, X } from "lucide-react";
import { Dialog } from "../../components/ui/dialog";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { useAuth } from "../../lib/auth-context";
import { spring } from "../../lib/motion";
import { toast } from "../../components/Toaster";
import {
  addEvent,
  dayKey,
  editEvent,
  eventStyle,
  getUnscheduled,
  postClock,
  postDayKey,
  postTime,
  publishNow,
  removeEvent,
  schedulePost,
  unschedulePost,
  type CalendarEvent,
  type CalendarPost,
  type EventKind,
  type MonthData,
} from "./api";

const KINDS = Object.keys(eventStyle) as EventKind[];
const shortDay = (key: string) => {
  const [y, m, d] = key.split("-").map(Number);
  return new Date(y, m - 1, d).toLocaleDateString(undefined, { month: "short", day: "numeric" }).toLowerCase();
};

export function DayDialog({ day, data, onClose }: { day: Date | null; data?: MonthData; onClose: () => void }) {
  const qc = useQueryClient();
  const { user } = useAuth();
  const canSchedule = user?.role === "manager";
  const [time, setTime] = useState("10:00");
  const [allSocials, setAllSocials] = useState(false);

  const key = day ? dayKey(day) : "";
  const past = key < dayKey(new Date());
  const posts = (data?.posts || []).filter((p) => postDayKey(p) === key);
  const events = (data?.events || []).filter((e) => e.date === key);
  const unscheduled = useQuery({ queryKey: ["calendar", "unscheduled"], queryFn: getUnscheduled, enabled: !!day && canSchedule });
  const ready = (unscheduled.data || []).filter((p) => p.can_schedule);
  const title = day ? day.toLocaleDateString(undefined, { weekday: "long", month: "short", day: "numeric" }).toLowerCase() : "";
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["calendar"] });
    qc.invalidateQueries({ queryKey: ["content"] });
    qc.invalidateQueries({ queryKey: ["review", "posts"] });
  };
  const schedule = useMutation({
    mutationFn: (id: string) => schedulePost(id, key, time, { all_socials: allSocials }),
    onSuccess: () => {
      refresh();
      toast(`Scheduled for ${title}`);
    },
  });

  return (
    <Dialog open={!!day} onClose={onClose} title={title} icon={<CalendarDays className="h-5 w-5 text-grape" />}>
      <div className="max-h-[65vh] space-y-5 overflow-y-auto pr-1">
        {(events.length > 0 || user?.role === "manager") && (
          <Dates key={key} day={key} events={events} canEdit={user?.role === "manager"} onChange={refresh} />
        )}

        <section>
          <p className="eyebrow mb-2">on the calendar</p>
          {posts.length === 0 && <p className="text-sm text-muted">Nothing scheduled on this day.</p>}
          <ul className="space-y-2">
            <AnimatePresence initial={false}>
              {posts.map((p) => (
                <PostRow key={p.id} post={p} canMove={canSchedule && p.can_schedule} onChange={refresh} />
              ))}
            </AnimatePresence>
          </ul>
        </section>

        {canSchedule && !past ? (
          <section>
            <div className="mb-2 flex flex-wrap items-center justify-between gap-3">
              <p className="eyebrow">approved &amp; ready to slot in</p>
              {ready.length > 0 && (
                <div className="flex items-center gap-3">
                  <label className="flex items-center gap-1.5 text-xs font-semibold text-muted">
                    <Clock className="h-3.5 w-3.5" /> at
                    <Input type="time" required value={time} onChange={(e) => setTime(e.target.value)} className="!w-28 !py-1" aria-label="Time to publish" />
                  </label>
                  <label className="flex items-center gap-1 text-xs font-semibold">
                    <input type="checkbox" checked={allSocials} onChange={(e) => setAllSocials(e.target.checked)} />
                    all socials
                  </label>
                </div>
              )}
            </div>
            {schedule.error && <ErrorNote message={errMsg(schedule.error)} />}
            {unscheduled.data && ready.length === 0 && <p className="text-sm text-muted">Nothing approved is waiting for a time.</p>}
            <ul className="space-y-2">
              <AnimatePresence initial={false}>
                {ready.map((p) => (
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
                      disabled={!time}
                      loading={schedule.isPending && schedule.variables === p.id}
                      onClick={() => schedule.mutate(p.id)}
                      aria-label={`Schedule "${p.title}" on ${title} at ${time}`}
                    >
                      <CalendarPlus className="h-3.5 w-3.5" /> schedule
                    </Button>
                  </motion.li>
                ))}
              </AnimatePresence>
            </ul>
          </section>
        ) : !canSchedule ? (
          <p className="text-xs text-muted">Only a Manager can schedule or publish approved posts.</p>
        ) : null}
        {canSchedule && past && <p className="text-sm text-muted">This day has passed, so nothing new can be scheduled on it.</p>}
      </div>
    </Dialog>
  );
}

/** A post on the day: its time and status, and for those who may, moving it or taking it off the calendar. */
function PostRow({ post: p, canMove, onChange }: { post: CalendarPost; canMove: boolean; onChange: () => void }) {
  const [editing, setEditing] = useState(false);
  const [date, setDate] = useState(postDayKey(p));
  const [time, setTime] = useState(postClock(p));
  const move = useMutation({
    mutationFn: () => schedulePost(p.id, date, time),
    onSuccess: () => {
      setEditing(false);
      onChange();
      toast(p.status === "failed" ? `Trying again on ${shortDay(date)}` : `Moved to ${shortDay(date)}, ${time}`);
    },
  });
  const unschedule = useMutation({
    mutationFn: () => unschedulePost(p.id),
    onSuccess: () => {
      onChange();
      toast("Back in approved, ready to schedule");
    },
  });
  const pubNow = useMutation({
    mutationFn: () => publishNow(p.id),
    onSuccess: (res) => {
      onChange();
      toast(res.message || "Published");
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    move.mutate();
  };

  return (
    <motion.li
      layout
      initial={{ opacity: 0, y: 10, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      exit={{ opacity: 0, scale: 0.9 }}
      transition={spring}
      className={`glass-strong rounded-2xl p-3 text-sm ${p.assigned === false ? "opacity-55 grayscale" : ""}`}
    >
      <div className="flex items-center justify-between gap-3">
        <div className="min-w-0">
          <p className="truncate font-semibold">{p.title}</p>
          {p.assigned === false && <p className="text-[11px] text-muted">{p.campaign_title} · you aren't on this campaign</p>}
          <p className="text-xs text-muted">
            {postTime(p)}
            {p.publish_targets?.length ? ` · ${p.publish_targets.join(", ")}` : ""}
          </p>
        </div>
        <div className="flex shrink-0 items-center gap-1.5">
          <Badge tone={p.channel} />
          <Badge tone={p.status} />
        </div>
      </div>
      {canMove && !editing && (
        <div className="mt-2 flex justify-end gap-1.5">
          <Button
            size="sm"
            variant="outline"
            onClick={() => {
              setDate(postDayKey(p));
              setTime(postClock(p));
              setEditing(true);
            }}
            aria-label={`Move "${p.title}"`}
          >
            <Clock className="h-3.5 w-3.5" /> {p.status === "failed" ? "try again" : "move"}
          </Button>
          {p.status === "scheduled" && (
            <>
              <Button
                size="sm"
                variant="lime"
                loading={pubNow.isPending}
                onClick={() => pubNow.mutate()}
                aria-label={`Publish "${p.title}" now`}
              >
                <Send className="h-3.5 w-3.5" /> now
              </Button>
              <Button size="sm" variant="ghost" loading={unschedule.isPending} onClick={() => unschedule.mutate()} aria-label={`Take "${p.title}" off the calendar`}>
                <CalendarX className="h-3.5 w-3.5" /> unschedule
              </Button>
            </>
          )}
        </div>
      )}
      <AnimatePresence initial={false}>
        {editing && (
          <motion.form
            onSubmit={submit}
            initial={{ opacity: 0, height: 0 }}
            animate={{ opacity: 1, height: "auto" }}
            exit={{ opacity: 0, height: 0 }}
            className="mt-2 flex flex-wrap items-center justify-end gap-1.5 overflow-hidden"
          >
            <Input type="date" required min={dayKey(new Date())} value={date} onChange={(e) => setDate(e.target.value)} className="!w-40 !py-1" aria-label="New day" />
            <Input type="time" required value={time} onChange={(e) => setTime(e.target.value)} className="!w-28 !py-1" aria-label="New time" />
            <Button type="submit" size="sm" variant="lime" loading={move.isPending} aria-label="Save the new time">
              <Check className="h-3.5 w-3.5" /> save
            </Button>
            <Button type="button" size="sm" variant="ghost" onClick={() => setEditing(false)} aria-label="Keep the current time">
              <X className="h-3.5 w-3.5" />
            </Button>
          </motion.form>
        )}
      </AnimatePresence>
      <ErrorNote message={move.error ? errMsg(move.error) : pubNow.error ? errMsg(pubNow.error) : unschedule.error ? errMsg(unschedule.error) : undefined} />
    </motion.li>
  );
}

/** The workspace's dates on this day. Managers add, rename, re-kind, move and remove them. */
function Dates({ day, events, canEdit, onChange }: { day: string; events: CalendarEvent[]; canEdit: boolean; onChange: () => void }) {
  const [editing, setEditing] = useState<CalendarEvent | null>(null);
  const [name, setName] = useState("");
  const [kind, setKind] = useState<EventKind>("internal");
  const [date, setDate] = useState(day);
  const reset = (e: CalendarEvent | null = null) => {
    setEditing(e);
    setName(e?.title ?? "");
    setKind(e?.kind ?? "internal");
    setDate(e?.date ?? day);
  };
  const save = useMutation({
    mutationFn: () => (editing ? editEvent(editing.id, { title: name, kind, date }) : addEvent({ title: name, kind, date: day })),
    onSuccess: (e) => {
      toast(editing ? `${e.title} saved` : `${e.title} added`);
      reset();
      onChange();
    },
  });
  const remove = useMutation({
    mutationFn: (e: CalendarEvent) => removeEvent(e.id),
    onSuccess: (_, e) => {
      toast(`${e.title} removed`);
      if (editing?.id === e.id) reset();
      onChange();
    },
  });
  const submit = (e: FormEvent) => {
    e.preventDefault();
    save.mutate();
  };

  return (
    <section>
      <p className="eyebrow mb-2">dates</p>
      {events.length === 0 && <p className="mb-2 text-sm text-muted">No dates on this day.</p>}
      <ul className="flex flex-wrap gap-2">
        <AnimatePresence initial={false}>
          {events.map((e) => {
            const s = eventStyle[e.kind] || eventStyle.internal;
            const Icon = s.icon;
            const chip = (
              <>
                <Icon className="h-3.5 w-3.5" /> {e.title}
                <span className="opacity-60">· {s.label}</span>
              </>
            );
            return (
              <motion.li
                layout
                key={e.id}
                initial={{ opacity: 0, scale: 0.9 }}
                animate={{ opacity: 1, scale: 1 }}
                exit={{ opacity: 0, scale: 0.8 }}
                transition={spring}
                className={`flex items-center gap-1.5 rounded-full border px-3 py-1 text-xs font-bold ${s.cls} ${editing?.id === e.id ? "ring-2 ring-fg" : ""}`}
              >
                {canEdit ? (
                  <button type="button" onClick={() => reset(e)} className="flex items-center gap-1.5" aria-label={`Edit ${e.title}`}>
                    {chip}
                  </button>
                ) : (
                  chip
                )}
                {canEdit && (
                  <button
                    type="button"
                    onClick={() => remove.mutate(e)}
                    disabled={remove.isPending && remove.variables?.id === e.id}
                    className="-mr-1 rounded-full p-0.5 hover:bg-fg/10 disabled:opacity-40"
                    aria-label={`Remove ${e.title}`}
                  >
                    <X className="h-3 w-3" />
                  </button>
                )}
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>

      {canEdit && (
        <form onSubmit={submit} className="mt-3 space-y-2 rounded-2xl border-2 border-dashed border-grape/25 p-3 dark:border-line">
          <div className="flex flex-wrap items-center gap-2">
            <Input
              required
              maxLength={120}
              value={name}
              onChange={(e) => setName(e.target.value)}
              placeholder={editing ? "name" : "add a date, e.g. summer sale"}
              aria-label={editing ? `New name for ${editing.title}` : "Name of the new date"}
              className="!py-1.5 min-w-0 flex-1"
            />
            {editing && (
              <Input type="date" required value={date} onChange={(e) => setDate(e.target.value)} className="!w-40 !py-1.5" aria-label="Day" />
            )}
          </div>
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div role="radiogroup" aria-label="Kind of date" className="flex flex-wrap gap-1.5">
              {KINDS.map((k) => {
                const s = eventStyle[k];
                const Icon = s.icon;
                return (
                  <button
                    key={k}
                    type="button"
                    role="radio"
                    aria-checked={kind === k}
                    onClick={() => setKind(k)}
                    className={`flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-bold transition ${
                      kind === k ? `${s.cls} ring-2 ring-fg` : "border-line text-muted hover:text-fg"
                    }`}
                  >
                    <Icon className="h-3 w-3" /> {s.label}
                  </button>
                );
              })}
            </div>
            <div className="flex gap-1.5">
              {editing && (
                <Button type="button" size="sm" variant="ghost" onClick={() => reset()}>
                  cancel
                </Button>
              )}
              <Button type="submit" size="sm" variant="lime" loading={save.isPending} disabled={!name.trim()}>
                {editing ? <Check className="h-3.5 w-3.5" /> : <Plus className="h-3.5 w-3.5" />} {editing ? "save" : "add"}
              </Button>
            </div>
          </div>
          <ErrorNote message={save.error ? errMsg(save.error) : remove.error ? errMsg(remove.error) : undefined} />
        </form>
      )}
    </section>
  );
}
