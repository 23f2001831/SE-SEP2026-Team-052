import { useMemo, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Layout } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Card } from "../components/ui/card";
import { SchedulePopover } from "../features/calendar/SchedulePopover";
import { listContent, listScheduled, type Piece } from "../lib/api";

function startOfWeek(d: Date) {
  const x = new Date(d);
  const day = (x.getDay() + 6) % 7;
  x.setDate(x.getDate() - day);
  x.setHours(0, 0, 0, 0);
  return x;
}

export function CalendarView() {
  const [weekOffset, setWeekOffset] = useState(0);
  const [dragId, setDragId] = useState<string | null>(null);
  const [popoverFor, setPopoverFor] = useState<Piece | null>(null);

  const { data: scheduled } = useQuery({ queryKey: ["scheduled"], queryFn: listScheduled });
  const { data: unscheduled } = useQuery({
    queryKey: ["unscheduled-approved"],
    queryFn: () => listContent({ status: "approved" }),
  });

  const weekStart = useMemo(() => {
    const s = startOfWeek(new Date());
    s.setDate(s.getDate() + weekOffset * 7);
    return s;
  }, [weekOffset]);

  const days = useMemo(() => Array.from({ length: 7 }, (_, i) => {
    const d = new Date(weekStart);
    d.setDate(d.getDate() + i);
    return d;
  }), [weekStart]);

  const key = (d: Date) => d.toISOString().slice(0, 10);
  const byDay = useMemo(() => {
    const m: Record<string, Piece[]> = {};
    for (const p of scheduled || []) {
      if (!p.scheduled_at) continue;
      const k = new Date(p.scheduled_at).toISOString().slice(0, 10);
      (m[k] ||= []).push(p);
    }
    return m;
  }, [scheduled]);

  return (
    <Layout>
      <div className="mb-4 flex items-center justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">Calendar</p>
          <h1 className="font-display text-3xl">The week ahead</h1>
        </div>
        <div className="flex gap-2">
          <button className="rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink" onClick={() => setWeekOffset((o) => o - 1)}>← Prev</button>
          <button className="rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink" onClick={() => setWeekOffset(0)}>This week</button>
          <button className="rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink" onClick={() => setWeekOffset((o) => o + 1)}>Next →</button>
        </div>
      </div>

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_280px]">
        <div className="grid grid-cols-7 gap-2">
          {days.map((d) => (
            <div
              key={d.toISOString()}
              className="min-h-[320px] rounded-lg border border-line bg-white p-2"
              onDragOver={(e) => e.preventDefault()}
              onDrop={(e) => {
                e.preventDefault();
                const id = e.dataTransfer.getData("text/piece-id") || dragId;
                const found = (unscheduled || []).find((p) => p.id === id) || (scheduled || []).find((p) => p.id === id);
                if (found) {
                  const at = new Date(d);
                  at.setHours(9, 0, 0, 0);
                  setPopoverFor({ ...found, scheduled_at: at.toISOString() });
                }
                setDragId(null);
              }}
            >
              <p className="text-[11px] font-bold uppercase tracking-widest text-muted">
                {d.toLocaleDateString(undefined, { weekday: "short" })}
              </p>
              <p className="font-display text-xl">{d.getDate()}</p>
              <div className="mt-2 space-y-1.5">
                {(byDay[key(d)] || []).map((p) => (
                  <button
                    key={p.id}
                    draggable
                    onDragStart={(e) => {
                      e.dataTransfer.setData("text/piece-id", p.id);
                      setDragId(p.id);
                    }}
                    onClick={() => setPopoverFor(p)}
                    className="w-full rounded border border-line bg-paper p-1.5 text-left text-[11px]"
                  >
                    <Badge tone={p.channel}>{p.channel}</Badge>
                    <span className="mt-1 block text-muted">
                      {p.scheduled_at ? new Date(p.scheduled_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ))}
        </div>

        <div>
          <p className="mb-2 text-xs font-semibold uppercase tracking-wide text-muted">Ready to schedule (approved, unscheduled)</p>
          <div className="space-y-2">
            {(unscheduled || []).filter((p) => !p.scheduled_at).map((p) => (
              <Card
                key={p.id}
                className="cursor-grab p-2.5 text-sm"
              >
                <div draggable onDragStart={(e) => { e.dataTransfer.setData("text/piece-id", p.id); setDragId(p.id); }}>
                  <Badge tone={p.channel}>{p.channel}</Badge>
                  <p className="mt-1 text-xs text-muted">Drag onto a day, or:</p>
                </div>
                <button className="mt-1 text-xs font-medium text-accent hover:underline" onClick={() => setPopoverFor(p)}>
                  Pick a slot →
                </button>
              </Card>
            ))}
            {(unscheduled || []).filter((p) => !p.scheduled_at).length === 0 && (
              <p className="text-sm text-muted">Nothing awaiting a slot.</p>
            )}
          </div>
          {popoverFor && (
            <div className="mt-3">
              <SchedulePopover pieceId={popoverFor.id} initial={popoverFor.scheduled_at} onDone={() => setPopoverFor(null)} />
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}
