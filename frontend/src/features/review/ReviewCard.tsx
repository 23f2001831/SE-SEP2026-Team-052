import { useState } from "react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { addComment, type Piece } from "../../lib/api";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Textarea } from "../../components/ui/textarea";

export function ReviewCard({
  piece,
  body,
  selected,
  onSelect,
}: {
  piece: Piece;
  body: string;
  selected: boolean;
  onSelect: () => void;
}) {
  return (
    <button
      onClick={onSelect}
      className={`w-full rounded-lg border bg-white p-3 text-left shadow-sm transition-colors ${
        selected ? "border-ink" : "border-line hover:border-ink/50"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <Badge tone={piece.channel}>{piece.channel}</Badge>
        <Badge tone={piece.status}>{piece.status.replace("_", " ")}</Badge>
      </div>
      <p className="mt-2 line-clamp-3 text-[13px] leading-snug text-ink">{body || "(empty draft)"}</p>
      <p className="mt-2 text-[11px] text-muted">{piece.id.slice(0, 8)}…</p>
    </button>
  );
}

export function CommentThread({ pieceId, comments }: { pieceId: string; comments: { id: string; body: string; author_id: string; created_at: string }[] }) {
  const qc = useQueryClient();
  const [draft, setDraft] = useState("");
  const m = useMutation({
    mutationFn: (body: string) => addComment(pieceId, body),
    onSuccess: () => {
      setDraft("");
      qc.invalidateQueries({ queryKey: ["piece", pieceId] });
      qc.invalidateQueries({ queryKey: ["review-list"] });
    },
  });
  return (
    <div>
      <div className="space-y-2">
        {comments.map((c) => (
          <div key={c.id} className="rounded-md border border-line bg-white p-2.5 text-sm">
            <p className="text-[11px] text-muted">{c.author_id.slice(0, 8)}… · {new Date(c.created_at).toLocaleString()}</p>
            <p className="mt-1">{c.body}</p>
          </div>
        ))}
        {comments.length === 0 && <p className="text-sm text-muted">No comments yet.</p>}
      </div>
      <div className="mt-2 flex gap-2">
        <Textarea rows={2} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Write a comment…" />
        <Button size="sm" disabled={!draft.trim() || m.isPending} onClick={() => m.mutate(draft.trim())}>
          Post
        </Button>
      </div>
    </div>
  );
}

/** Simple line-based diff: lines only in `next` shown as additions. */
export function DiffView({ oldText, newText }: { oldText: string; newText: string }) {
  const oldLines = new Set(oldText.split("\n").map((l) => l.trim()));
  const rows = newText.split("\n");
  return (
    <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
      <div className="rounded-md border border-line bg-white p-3">
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-widest text-muted">v1 · original</p>
        <p className="whitespace-pre-wrap text-[13px] leading-relaxed">{oldText || "(empty)"}</p>
      </div>
      <div className="rounded-md border border-line bg-white p-3">
        <p className="mb-2 text-[11px] font-semibold uppercase tracking-widest text-muted">current</p>
        <div className="text-[13px] leading-relaxed">
          {rows.map((l, i) => (
            <p key={i} className={oldLines.has(l.trim()) || !l.trim() ? "" : "rounded bg-emerald-50 px-1 text-emerald-900"}>
              {l || " "}
            </p>
          ))}
        </div>
      </div>
    </div>
  );
}
