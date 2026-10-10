import { useMemo, useState } from "react";
import { AnimatePresence, motion } from "motion/react";
import { useQuery } from "@tanstack/react-query";
import {
  Calendar as CalendarIcon,
  CalendarClock,
  CalendarDays,
  ChevronLeft,
  ChevronRight,
  GripVertical,
  PartyPopper,
  Plus,
} from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge, channelIcon } from "../components/ui/badge";
import { Dialog } from "../components/ui/dialog";
import { Empty } from "../components/ui/empty";
import { SchedulePopover } from "../features/calendar/SchedulePopover";
import { listContent, listScheduled, type Piece } from "../lib/api";
import { parseDate } from "../lib/motion";

function startOfWeek(d: Date) {
  const x = new Date(d);
  x.setDate(x.getDate() - ((x.getDay() + 6) % 7));
  x.setHours(0, 0, 0, 0);
  return x;
}

const dayKey = (d: Date) => `${d.getFullYear()}-${d.getMonth()}-${d.getDate()}`;

const statusDot: Record<string, string> = {
  scheduled: "bg-grape",
  published: "bg-lime",
  failed: "bg-bubble",
};

const WEEKDAY_NAMES = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"];

export function CalendarView() {
  const [viewMode, setViewMode] = useState<"week" | "month">("month");
  const [weekOffset, setWeekOffset] = useState(0);
  const [monthOffset, setMonthOffset] = useState(0);
  const [hoverDay, setHoverDay] = useState<string | null>(null);
  const [popoverFor, setPopoverFor] = useState<{ piece: Piece; at?: string } | null>(null);

  const { data: scheduled } = useQuery({
    queryKey: ["scheduled"],
    queryFn: listScheduled,
    refetchInterval: 15_000,
  });
  const { data: approved } = useQuery({
    queryKey: ["unscheduled-approved"],
    queryFn: () => listContent({ status: "approved" }),
  });

  // Week view calculation
  const weekStart = useMemo(() => {
    const s = startOfWeek(new Date());
    s.setDate(s.getDate() + weekOffset * 7);
    return s;
  }, [weekOffset]);

  const weekDays = useMemo(
    () =>
      Array.from({ length: 7 }, (_, i) => {
        const d = new Date(weekStart);
        d.setDate(d.getDate() + i);
        return d;
      }),
    [weekStart]
  );

  // Month view calculation
  const currentMonthDate = useMemo(() => {
    const d = new Date();
    d.setDate(1);
    d.setMonth(d.getMonth() + monthOffset);
    return d;
  }, [monthOffset]);

  const monthGridDays = useMemo(() => {
    const year = currentMonthDate.getFullYear();
    const month = currentMonthDate.getMonth();
    const firstDay = new Date(year, month, 1);
    const startOffset = (firstDay.getDay() + 6) % 7; // Monday = 0

    const gridStart = new Date(firstDay);
    gridStart.setDate(gridStart.getDate() - startOffset);
    gridStart.setHours(0, 0, 0, 0);

    const lastDay = new Date(year, month + 1, 0);
    const totalDaysNeeded = startOffset + lastDay.getDate();
    const totalGridDays = totalDaysNeeded <= 35 ? 35 : 42;

    return Array.from({ length: totalGridDays }, (_, i) => {
      const d = new Date(gridStart);
      d.setDate(d.getDate() + i);
      return d;
    });
  }, [currentMonthDate]);

  const byDay = useMemo(() => {
    const m: Record<string, Piece[]> = {};
    for (const p of scheduled || []) {
      if (p.scheduled_at) {
        (m[dayKey(parseDate(p.scheduled_at))] ||= []).push(p);
      }
    }
    return m;
  }, [scheduled]);

  const today = dayKey(new Date());
  const ready = approved || [];

  const weekRangeLabel = `${weekDays[0].toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  })} – ${weekDays[6].toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
  })}`;

  const monthLabel = currentMonthDate.toLocaleDateString(undefined, {
    month: "long",
    year: "numeric",
  });

  function handleDropOnDate(d: Date, e: React.DragEvent) {
    e.preventDefault();
    setHoverDay(null);
    const id = e.dataTransfer.getData("text/piece-id");
    const found = ready.find((p) => p.id === id);
    if (found) {
      const at = new Date(d);
      at.setHours(9, 0, 0, 0);
      setPopoverFor({ piece: found, at: at.toISOString() });
    }
  }

  return (
    <Layout>
      <PageHeader
        eyebrow="Calendar"
        title={
          <>
            drop it like it's <span className="grad-text">hot</span>
          </>
        }
        icon={CalendarDays}
      >
        <div className="flex flex-wrap items-center gap-2">
          {/* View Mode Switcher: Month / Week */}
          <div className="flex items-center rounded-full border-2 border-line bg-card p-1">
            <button
              onClick={() => setViewMode("month")}
              className={`rounded-full px-3 py-1.5 text-xs font-bold transition-colors ${
                viewMode === "month"
                  ? "bg-ink text-white"
                  : "text-muted hover:text-fg"
              }`}
            >
              Month view
            </button>
            <button
              onClick={() => setViewMode("week")}
              className={`rounded-full px-3 py-1.5 text-xs font-bold transition-colors ${
                viewMode === "week"
                  ? "bg-ink text-white"
                  : "text-muted hover:text-fg"
              }`}
            >
              Week view
            </button>
          </div>

          {/* Navigation Controls */}
          <div className="flex items-center gap-1 rounded-full border-2 border-line bg-card p-1">
            <button
              className="rounded-full p-2 hover:bg-haze"
              onClick={() =>
                viewMode === "week"
                  ? setWeekOffset((o) => o - 1)
                  : setMonthOffset((o) => o - 1)
              }
              aria-label="Previous"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
            <button
              className="rounded-full px-3 py-1.5 text-xs font-bold hover:bg-haze"
              onClick={() =>
                viewMode === "week" ? setWeekOffset(0) : setMonthOffset(0)
              }
              title="Click to jump to today"
            >
              {viewMode === "week" ? weekRangeLabel : monthLabel}
            </button>
            <button
              className="rounded-full p-2 hover:bg-haze"
              onClick={() =>
                viewMode === "week"
                  ? setWeekOffset((o) => o + 1)
                  : setMonthOffset((o) => o + 1)
              }
              aria-label="Next"
            >
              <ChevronRight className="h-4 w-4" />
            </button>
          </div>
        </div>
      </PageHeader>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_280px]">
        {/* Month View Mode */}
        {viewMode === "month" && (
          <motion.div
            key={`month-${monthOffset}`}
            initial={{ opacity: 0, scale: 0.98 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ duration: 0.2 }}
            className="space-y-2"
          >
            {/* Weekday columns header */}
            <div className="grid grid-cols-7 gap-2 px-1 text-center text-xs font-bold uppercase text-muted">
              {WEEKDAY_NAMES.map((name) => (
                <div key={name} className="py-1">
                  {name}
                </div>
              ))}
            </div>

            {/* 35 or 42 Month grid cells */}
            <div className="scroll-slim grid grid-cols-7 gap-2 overflow-x-auto">
              {monthGridDays.map((d) => {
                const k = dayKey(d);
                const isToday = k === today;
                const isCurrentMonth = d.getMonth() === currentMonthDate.getMonth();
                const past = d < new Date(new Date().setHours(0, 0, 0, 0));
                const dayPieces = byDay[k] || [];

                return (
                  <div
                    key={k}
                    className={`min-h-[115px] rounded-2xl border-2 p-2 transition-all flex flex-col justify-between ${
                      hoverDay === k
                        ? "border-grape bg-grape-50 shadow-pop-sm"
                        : isToday
                        ? "border-fg bg-card shadow-pop-sm"
                        : isCurrentMonth
                        ? "border-line bg-card hover:border-grape/40"
                        : "border-line/40 bg-card/40 opacity-50"
                    } ${past && !isToday ? "opacity-60" : ""}`}
                    onDragOver={(e) => {
                      e.preventDefault();
                      setHoverDay(k);
                    }}
                    onDragLeave={() => setHoverDay(null)}
                    onDrop={(e) => handleDropOnDate(d, e)}
                  >
                    <div>
                      {/* Cell Header: Day number + count */}
                      <div className="flex items-center justify-between">
                        <span
                          className={`flex h-6 w-6 items-center justify-center rounded-full font-display text-xs font-bold ${
                            isToday ? "bg-lime text-ink" : isCurrentMonth ? "text-ink" : "text-muted"
                          }`}
                        >
                          {d.getDate()}
                        </span>
                        {dayPieces.length > 0 && (
                          <span className="rounded-full bg-grape-50 px-1.5 py-0.5 text-[9px] font-bold text-grape">
                            {dayPieces.length}
                          </span>
                        )}
                      </div>

                      {/* Scheduled Pieces chips */}
                      <div className="mt-1.5 space-y-1">
                        <AnimatePresence>
                          {dayPieces.slice(0, 3).map((p) => {
                            const Icon = channelIcon(p.channel);
                            return (
                              <motion.div
                                key={p.id}
                                layout
                                initial={{ opacity: 0, scale: 0.8 }}
                                animate={{ opacity: 1, scale: 1 }}
                                onClick={() => setPopoverFor({ piece: p })}
                                className="group flex cursor-pointer items-center justify-between gap-1 rounded-xl bg-haze p-1 text-[10px] font-semibold hover:bg-grape-50 hover:text-grape transition-colors"
                                title={`${p.channel} · ${p.status} · Click to edit slot`}
                              >
                                <span className="flex items-center gap-1 truncate capitalize">
                                  <span
                                    className={`h-1.5 w-1.5 shrink-0 rounded-full ${
                                      statusDot[p.status] || "bg-muted"
                                    }`}
                                  />
                                  <Icon className="h-2.5 w-2.5 shrink-0" />
                                  <span className="truncate">{p.channel}</span>
                                </span>
                                <span className="text-[9px] text-muted group-hover:text-grape shrink-0">
                                  {p.scheduled_at &&
                                    parseDate(p.scheduled_at).toLocaleTimeString([], {
                                      hour: "2-digit",
                                      minute: "2-digit",
                                    })}
                                </span>
                              </motion.div>
                            );
                          })}
                        </AnimatePresence>
                        {dayPieces.length > 3 && (
                          <p className="text-[10px] font-bold text-muted text-center">
                            +{dayPieces.length - 3} more
                          </p>
                        )}
                      </div>
                    </div>

                    {/* Hint if empty */}
                    {dayPieces.length === 0 && hoverDay === k && (
                      <p className="text-[10px] text-grape font-bold text-center">Drop here</p>
                    )}
                  </div>
                );
              })}
            </div>
          </motion.div>
        )}

        {/* Week View Mode */}
        {viewMode === "week" && (
          <motion.div
            key={`week-${weekOffset}`}
            initial={{ opacity: 0, x: 20 }}
            animate={{ opacity: 1, x: 0 }}
            className="scroll-slim grid grid-cols-7 gap-2 overflow-x-auto"
          >
            {weekDays.map((d) => {
              const k = dayKey(d);
              const isToday = k === today;
              const past = d < new Date(new Date().setHours(0, 0, 0, 0));
              return (
                <div
                  key={k}
                  className={`min-h-[340px] min-w-[96px] rounded-3xl border-2 p-2 transition-colors ${
                    hoverDay === k
                      ? "border-grape bg-grape-50 shadow-pop-sm"
                      : isToday
                      ? "border-fg bg-card shadow-pop-sm"
                      : "border-line bg-card"
                  } ${past ? "opacity-60" : ""}`}
                  onDragOver={(e) => {
                    e.preventDefault();
                    setHoverDay(k);
                  }}
                  onDragLeave={() => setHoverDay(null)}
                  onDrop={(e) => handleDropOnDate(d, e)}
                >
                  <p className="text-center text-[11px] font-bold uppercase text-muted">
                    {d.toLocaleDateString(undefined, { weekday: "short" })}
                  </p>
                  <p
                    className={`mx-auto mt-0.5 flex h-8 w-8 items-center justify-center rounded-full font-display text-lg font-bold ${
                      isToday ? "bg-lime" : ""
                    }`}
                  >
                    {d.getDate()}
                  </p>
                  <div className="mt-2 space-y-1.5">
                    <AnimatePresence>
                      {(byDay[k] || []).map((p) => {
                        const Icon = channelIcon(p.channel);
                        return (
                          <motion.div
                            key={p.id}
                            layout
                            initial={{ opacity: 0, scale: 0.6 }}
                            animate={{ opacity: 1, scale: 1 }}
                            transition={{ type: "spring", stiffness: 400, damping: 20 }}
                            onClick={() => setPopoverFor({ piece: p })}
                            className="cursor-pointer rounded-2xl bg-haze p-1.5 text-[11px] hover:bg-grape-50 transition-colors"
                            title={`${p.channel} · ${p.status} · Click to edit slot`}
                          >
                            <span className="flex items-center gap-1 font-bold capitalize">
                              <span
                                className={`h-1.5 w-1.5 rounded-full ${
                                  statusDot[p.status] || "bg-muted"
                                }`}
                              />
                              <Icon className="h-3 w-3" /> {p.channel}
                            </span>
                            <span className="mt-0.5 block text-muted">
                              {p.scheduled_at &&
                                parseDate(p.scheduled_at).toLocaleTimeString([], {
                                  hour: "2-digit",
                                  minute: "2-digit",
                                })}{" "}
                              · {p.status}
                            </span>
                          </motion.div>
                        );
                      })}
                    </AnimatePresence>
                  </div>
                </div>
              );
            })}
          </motion.div>
        )}

        {/* Ready to Schedule Drawer */}
        <div>
          <p className="eyebrow mb-3 flex items-center gap-1">
            <CalendarClock className="h-3.5 w-3.5" /> Ready to schedule · {ready.length}
          </p>
          <div className="space-y-2">
            <AnimatePresence>
              {ready.map((p) => (
                <motion.div
                  key={p.id}
                  layout
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0, x: -40, scale: 0.8 }}
                  whileHover={{ y: -2 }}
                  className="cursor-grab rounded-2xl border-2 border-line bg-card p-3 active:cursor-grabbing"
                >
                  <div
                    draggable
                    onDragStart={(e) => e.dataTransfer.setData("text/piece-id", p.id)}
                    className="flex items-center gap-2"
                  >
                    <GripVertical className="h-4 w-4 text-muted" />
                    <Badge tone={p.channel} />
                  </div>
                  <button
                    className="mt-2 text-xs font-bold text-grape hover:underline"
                    onClick={() => setPopoverFor({ piece: p })}
                  >
                    Drag onto a day — or pick a slot →
                  </button>
                </motion.div>
              ))}
            </AnimatePresence>
            {ready.length === 0 && (
              <Empty icon={PartyPopper} title="all caught up">
                Approved pieces show up here, ready to drag onto a day.
              </Empty>
            )}
          </div>
          <p className="mt-4 text-xs text-muted">
            Tip: schedule a piece 1–2 minutes ahead — the publisher flips it to <b>published</b> automatically.
          </p>
        </div>
      </div>

      <Dialog
        open={!!popoverFor}
        onClose={() => setPopoverFor(null)}
        title={popoverFor?.piece.status === "scheduled" ? "Move or cancel" : popoverFor?.piece.status === "published" ? "Published" : "Pick a slot"}
        icon={<CalendarClock className="h-5 w-5 text-grape" />}
      >
        {popoverFor && (
          <SchedulePopover
            pieceId={popoverFor.piece.id}
            channel={popoverFor.piece.channel}
            status={popoverFor.piece.status}
            initial={popoverFor.at || (popoverFor.piece.status === "scheduled" ? popoverFor.piece.scheduled_at || undefined : undefined)}
            onDone={() => setPopoverFor(null)}
          />
        )}
      </Dialog>
    </Layout>
  );
}
