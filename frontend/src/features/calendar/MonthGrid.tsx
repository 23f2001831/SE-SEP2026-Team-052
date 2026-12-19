import { AnimatePresence, motion } from "motion/react";
import { spring } from "../../lib/motion";
import { channelDot, dayKey, eventStyle, monthGrid, postDayKey, type MonthData } from "./api";

const WEEKDAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"];

export function MonthGrid({
  cursor,
  direction,
  data,
  onPick,
}: {
  cursor: Date;
  direction: number;
  data?: MonthData;
  onPick: (day: Date) => void;
}) {
  const days = monthGrid(cursor.getFullYear(), cursor.getMonth());
  const today = dayKey(new Date());
  const posts = data?.posts || [];
  const events = data?.events || [];

  return (
    <div className="glass overflow-hidden rounded-3xl p-3 sm:p-4">
      <div className="mb-2 grid grid-cols-7 text-center text-[11px] font-bold uppercase tracking-wider text-muted">
        {WEEKDAYS.map((w) => (
          <span key={w}>{w}</span>
        ))}
      </div>
      <AnimatePresence mode="popLayout" initial={false} custom={direction}>
        <motion.div
          key={cursor.toISOString()}
          custom={direction}
          variants={{
            enter: (d: number) => ({ opacity: 0, x: d * 60 }),
            center: { opacity: 1, x: 0 },
            exit: (d: number) => ({ opacity: 0, x: d * -60 }),
          }}
          initial="enter"
          animate="center"
          exit="exit"
          transition={spring}
          className="grid grid-cols-7 gap-1.5"
        >
          {days.map((day) => {
            const key = dayKey(day);
            const inMonth = day.getMonth() === cursor.getMonth();
            const dayPosts = posts.filter((p) => postDayKey(p) === key);
            const dayEvents = events.filter((e) => e.date === key);
            const isToday = key === today;
            const label = `${day.toLocaleDateString(undefined, { weekday: "long", month: "long", day: "numeric" })}: ${dayPosts.length} posts, ${dayEvents.length} events`;
            return (
              <motion.button
                key={key}
                type="button"
                onClick={() => onPick(day)}
                aria-label={label}
                whileHover={{ y: -3, scale: 1.02 }}
                whileTap={{ scale: 0.97 }}
                transition={spring}
                className={`flex min-h-[84px] flex-col gap-1 rounded-2xl border p-1.5 text-left transition-colors focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-grape/30 sm:min-h-[104px] ${
                  inMonth ? "glass-strong border-line" : "border-transparent opacity-60"
                } ${isToday ? "!border-grape ring-2 ring-grape/30" : ""}`}
              >
                <span
                  className={`flex h-6 w-6 items-center justify-center rounded-full text-xs font-bold ${
                    isToday ? "bg-grape text-white" : ""
                  }`}
                >
                  {day.getDate()}
                </span>
                {dayEvents.map((e) => {
                  const s = eventStyle[e.kind] || eventStyle.internal;
                  const Icon = s.icon;
                  return (
                    <span key={e.id} className={`flex items-center gap-1 truncate rounded-full border px-1.5 text-[10px] font-bold ${s.cls}`}>
                      <Icon className="h-2.5 w-2.5 shrink-0" />
                      <span className="hidden truncate sm:inline">{e.title.toLowerCase()}</span>
                    </span>
                  );
                })}
                <div className="flex flex-wrap gap-1">
                  {dayPosts.slice(0, 3).map((p) => (
                    <motion.span
                      layout
                      key={p.id}
                      initial={{ scale: 0 }}
                      animate={{ scale: 1 }}
                      title={p.assigned === false ? `${p.campaign_title ?? "A campaign"} · not yours` : p.campaign_title}
                      className={`flex max-w-full items-center gap-1 truncate rounded-full bg-card/80 px-1.5 py-0.5 text-[10px] font-semibold ${p.assigned === false ? "opacity-45 grayscale" : ""}`}
                    >
                      <span className={`h-2 w-2 shrink-0 rounded-full ${channelDot[p.channel] || "bg-muted"}`} />
                      <span className="hidden truncate md:inline">{p.channel}</span>
                    </motion.span>
                  ))}
                  {dayPosts.length > 3 && <span className="text-[10px] font-bold text-muted">+{dayPosts.length - 3}</span>}
                </div>
              </motion.button>
            );
          })}
        </motion.div>
      </AnimatePresence>
    </div>
  );
}
