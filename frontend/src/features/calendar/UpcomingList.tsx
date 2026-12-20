import { useQuery } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Clock } from "lucide-react";
import { TiltCard } from "../../components/motion/TiltCard";
import { Badge } from "../../components/ui/badge";
import { Skeleton } from "../../components/ui/skeleton";
import { parseDate, spring } from "../../lib/motion";
import { getUpcoming } from "./api";

export function UpcomingList() {
  const q = useQuery({ queryKey: ["calendar", "upcoming"], queryFn: () => getUpcoming(6) });
  return (
    <TiltCard className="glass rounded-3xl p-5">
      <h2 className="flex items-center gap-2 font-display text-lg font-bold">
        <Clock className="h-5 w-5 text-grape" /> up next
      </h2>
      <p className="mb-3 text-xs text-muted">The next scheduled posts</p>
      {q.isLoading && <Skeleton className="h-40 w-full" />}
      {q.data?.length === 0 && <p className="text-sm text-muted">Nothing scheduled yet.</p>}
      <ul className="space-y-2">
        <AnimatePresence initial={false}>
          {q.data?.map((p, i) => {
            const d = parseDate(p.scheduled_at!);
            return (
              <motion.li
                layout
                key={p.id}
                initial={{ opacity: 0, x: -12 }}
                animate={{ opacity: 1, x: 0, transition: { ...spring, delay: i * 0.06 } }}
                exit={{ opacity: 0, x: 12 }}
                className={`glass-strong flex items-center gap-3 rounded-2xl p-2.5 ${p.assigned === false ? "opacity-50 grayscale" : ""}`}
                title={p.assigned === false ? "A teammate's campaign: you aren't on it" : undefined}
              >
                <div className="flex h-11 w-11 shrink-0 flex-col items-center justify-center rounded-xl bg-grape text-white">
                  <span className="text-[9px] font-bold uppercase leading-none">{d.toLocaleDateString(undefined, { month: "short" })}</span>
                  <span className="font-display text-lg font-bold leading-none">{d.getDate()}</span>
                </div>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-sm font-semibold">{p.title}</p>
                  <div className="mt-0.5 flex items-center gap-1.5 text-[11px] text-muted">
                    <Badge tone={p.channel} />
                    {d.toLocaleTimeString([], { hour: "numeric", minute: "2-digit" })}
                  </div>
                </div>
              </motion.li>
            );
          })}
        </AnimatePresence>
      </ul>
    </TiltCard>
  );
}
