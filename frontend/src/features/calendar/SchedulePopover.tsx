import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { schedulePiece } from "../../lib/api";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";

function toLocalInput(iso?: string | null) {
  if (!iso) return "";
  const d = new Date(iso);
  const pad = (n: number) => String(n).padStart(2, "0");
  return `${d.getFullYear()}-${pad(d.getMonth() + 1)}-${pad(d.getDate())}T${pad(d.getHours())}:${pad(d.getMinutes())}`;
}

export function SchedulePopover({
  pieceId,
  initial,
  onDone,
}: {
  pieceId: string;
  initial?: string | null;
  onDone: () => void;
}) {
  const qc = useQueryClient();
  const [when, setWhen] = useState(toLocalInput(initial));
  const [error, setError] = useState("");
  const m = useMutation({
    mutationFn: () => schedulePiece(pieceId, new Date(when).toISOString()),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["scheduled"] });
      qc.invalidateQueries({ queryKey: ["review-list"] });
      onDone();
    },
    onError: (e: unknown) => setError(e instanceof Error ? e.message : "Scheduling failed"),
  });
  return (
    <div className="rounded-lg border border-line bg-white p-4 shadow-lg">
      <p className="text-sm font-semibold">Schedule slot</p>
      <div className="mt-2 flex gap-2">
        <Input type="datetime-local" value={when} onChange={(e) => setWhen(e.target.value)} />
        <Button disabled={!when || m.isPending} onClick={() => m.mutate()}>
          {m.isPending ? "Saving…" : "Save"}
        </Button>
      </div>
      {error && <p className="mt-2 text-sm text-red-700">{error}</p>}
      <p className="mt-2 text-xs text-muted">Only approved pieces can be scheduled — the server enforces this.</p>
    </div>
  );
}
