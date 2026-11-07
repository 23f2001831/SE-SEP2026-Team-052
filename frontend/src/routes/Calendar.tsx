import { useState } from "react";
import { keepPreviousData, useQuery } from "@tanstack/react-query";
import { motion } from "motion/react";
import { CalendarDays, ChevronLeft, ChevronRight } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Magnetic } from "../components/motion/Magnetic";
import { Button } from "../components/ui/button";
import { ErrorNote } from "../components/ui/error";
import { errMsg } from "../lib/api";
import { fadeUp, stagger } from "../lib/motion";
import { channelDot, eventStyle, getMonth, monthKey } from "../features/calendar/api";
import { MonthGrid } from "../features/calendar/MonthGrid";
import { DayDialog } from "../features/calendar/DayDialog";
import { UpcomingList } from "../features/calendar/UpcomingList";

export function Calendar() {
  const now = new Date();
  const [cursor, setCursor] = useState(new Date(now.getFullYear(), now.getMonth(), 1));
  const [direction, setDirection] = useState(0);
  const [picked, setPicked] = useState<Date | null>(null);
  const key = monthKey(cursor);
  const month = useQuery({ queryKey: ["calendar", "month", key], queryFn: () => getMonth(key), placeholderData: keepPreviousData });

  const shift = (n: number) => {
    setDirection(n);
    setCursor((c) => new Date(c.getFullYear(), c.getMonth() + n, 1));
  };
  const isCurrent = key === monthKey(now);

  return (
    <Layout>
      <PageHeader eyebrow="Calendar" title="Content calendar" icon={CalendarDays}>
        <div className="flex items-center gap-2">
          <Magnetic>
            <Button variant="outline" size="sm" onClick={() => shift(-1)} aria-label="Previous month">
              <ChevronLeft className="h-4 w-4" />
            </Button>
          </Magnetic>
          <motion.span key={key} initial={{ opacity: 0, y: -6 }} animate={{ opacity: 1, y: 0 }} className="min-w-[9rem] text-center font-display text-lg font-bold lowercase" aria-live="polite">
            {cursor.toLocaleDateString(undefined, { month: "long", year: "numeric" })}
          </motion.span>
          <Magnetic>
            <Button variant="outline" size="sm" onClick={() => shift(1)} aria-label="Next month">
              <ChevronRight className="h-4 w-4" />
            </Button>
          </Magnetic>
          {!isCurrent && (
            <Button variant="ghost" size="sm" onClick={() => { setDirection(cursor < now ? 1 : -1); setCursor(new Date(now.getFullYear(), now.getMonth(), 1)); }}>
              back to today
            </Button>
          )}
        </div>
      </PageHeader>

      {month.error && <ErrorNote message={errMsg(month.error)} />}

      <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-1 gap-4 lg:grid-cols-[minmax(0,1fr)_300px]">
        <motion.div variants={fadeUp}>
          <MonthGrid cursor={cursor} direction={direction} data={month.data} onPick={setPicked} />
          <div className="mt-3 flex flex-wrap gap-3 text-[11px] font-semibold text-muted" aria-label="Legend">
            {Object.entries(channelDot).map(([ch, cls]) => (
              <span key={ch} className="flex items-center gap-1"><span className={`h-2 w-2 rounded-full ${cls}`} />{ch}</span>
            ))}
            {Object.entries(eventStyle).map(([k, s]) => {
              const Icon = s.icon;
              return <span key={k} className="flex items-center gap-1"><Icon className="h-3 w-3" />{s.label}</span>;
            })}
          </div>
        </motion.div>
        <motion.div variants={fadeUp}>
          <UpcomingList />
        </motion.div>
      </motion.div>

      <DayDialog day={picked} data={month.data} onClose={() => setPicked(null)} />
    </Layout>
  );
}
