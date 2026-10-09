import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CalendarCheck } from "lucide-react";
import { errMsg, schedulePiece } from "../../lib/api";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { Input } from "../../components/ui/input";

function toLocalInput(d: Date) {
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function SchedulePopover({ pieceId, channel, initial, onDone }: { pieceId: string; channel: string; initial?: string; onDone: () => void }) {
  const qc = useQueryClient();
  const [when, setWhen] = useState(toLocalInput(initial ? new Date(initial) : new Date(Date.now() + 2 * 60_000)));
  const [error, setError] = useState("");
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
  return (
    <div className="space-y-3">
      <Badge tone={channel} />
      <Input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
      <ErrorNote message={error} />
      <Button className="w-full" disabled={!when} loading={m.isPending} onClick={() => m.mutate()}>
        <CalendarCheck className="h-4 w-4" /> Lock it in
      </Button>
      <p className="text-xs text-muted">Only approved pieces can be scheduled — the server enforces this.</p>
    </div>
  );
}
