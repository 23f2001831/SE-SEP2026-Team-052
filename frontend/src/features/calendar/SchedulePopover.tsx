import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarCheck, CalendarX2, RotateCw } from "lucide-react";
import { cancelSchedule, errMsg, schedulePiece } from "../../lib/api";
import { parseDate } from "../../lib/motion";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { Input } from "../../components/ui/input";

function toLocalInput(d: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function SchedulePopover({ pieceId, channel, status = "approved", initial, onDone }: { pieceId: string; channel: string; status?: string; initial?: string; onDone: () => void }) {
  const qc = useQueryClient();
  const [when, setWhen] = useState(toLocalInput(initial ? parseDate(initial) : new Date(Date.now() + 2 * 60_000)));
  const [error, setError] = useState("");
  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["scheduled"] });
    qc.invalidateQueries({ queryKey: ["unscheduled-approved"] });
    qc.invalidateQueries({ queryKey: ["review-list"] });
  };
  const cancel = useMutation({
    mutationFn: () => cancelSchedule(pieceId),
    onSuccess: () => { refresh(); onDone(); },
    onError: (e: unknown) => setError(errMsg(e)),
  });
  const m = useMutation({
    mutationFn: () => schedulePiece(pieceId, new Date(when).toISOString()),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["scheduled"] });
      qc.invalidateQueries({ queryKey: ["unscheduled-approved"] });
      qc.invalidateQueries({ queryKey: ["review-list"] });
      onDone();
    },
    onError: (e: unknown) => setError(errMsg(e)),
  });
  if (status === "published") {
    return (
      <div className="space-y-3">
        <div className="flex gap-2"><Badge tone={channel} /><Badge tone="published" /></div>
        <p className="text-sm text-muted">Already out in the world 🚀 — published posts can't be moved.</p>
      </div>
    );
  }
  return (
    <div className="space-y-3">
      <div className="flex gap-2"><Badge tone={channel} /><Badge tone={status} /></div>
      <Input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
      <ErrorNote message={error} />
      <Button className="w-full" disabled={!when} loading={m.isPending} onClick={() => m.mutate()}>
        {status === "failed" ? <RotateCw className="h-4 w-4" /> : <CalendarCheck className="h-4 w-4" />}
        {status === "scheduled" ? "Move to this time" : status === "failed" ? "Retry at this time" : "Lock it in"}
      </Button>
      {status === "scheduled" && (
        <Button variant="outline" className="w-full" loading={cancel.isPending} onClick={() => cancel.mutate()}>
          <CalendarX2 className="h-4 w-4" /> Unschedule (back to approved)
        </Button>
      )}
      <p className="text-xs text-muted">Only approved pieces can be scheduled — the server enforces this.</p>
    </div>
  );
}
