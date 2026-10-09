import { useState } from "react";
import { motion } from "motion/react";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { MessageCircle, SendHorizonal } from "lucide-react";
import { addComment, type Piece } from "../../lib/api";
import { parseDate } from "../../lib/motion";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";

export function ReviewCard({ piece, body, selected, onSelect }: { piece: Piece; body: string; selected: boolean; onSelect: () => void }) {
  return (
    <motion.button
      layout
      variants={{ hidden: { opacity: 0, y: 14 }, show: { opacity: 1, y: 0 } }}
      whileHover={{ y: -3 }}
      whileTap={{ scale: 0.98 }}
      onClick={onSelect}
      className={`w-full rounded-3xl border-2 bg-white p-4 text-left transition-[border-color,box-shadow] ${
        selected ? "border-ink shadow-pop-sm" : "border-line hover:border-grape/40"
      }`}
    >
      <div className="flex items-center justify-between gap-2">
        <Badge tone={piece.channel} />
        <span className="text-[11px] font-semibold text-muted">{parseDate(piece.updated_at).toLocaleDateString()}</span>
      </div>
      <p className="mt-3 line-clamp-3 text-[13px] leading-snug text-ink">{body.replace(/^#+ /gm, "") || "(empty draft)"}</p>
    </motion.button>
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
    },
  });
  return (
    <div>
      <p className="eyebrow mb-2 flex items-center gap-1"><MessageCircle className="h-3.5 w-3.5" /> Comments · {comments.length}</p>
      <div className="space-y-2">
        {comments.map((c) => (
          <motion.div key={c.id} initial={{ opacity: 0, x: -8 }} animate={{ opacity: 1, x: 0 }} className="rounded-2xl bg-haze px-3 py-2 text-sm">
            <p className="text-[11px] font-semibold text-muted">{c.author_id.slice(0, 6)} · {parseDate(c.created_at).toLocaleString()}</p>
            <p className="mt-0.5">{c.body}</p>
          </motion.div>
        ))}
      </div>
      <form
        className="mt-2 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (draft.trim()) m.mutate(draft.trim());
        }}
      >
        <input value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Leave a comment…" className="field !rounded-full !py-2" />
        <Button type="submit" size="sm" disabled={!draft.trim()} loading={m.isPending} className="!p-2.5" aria-label="Post comment">
          {!m.isPending && <SendHorizonal className="h-4 w-4" />}
        </Button>
      </form>
    </div>
  );
}

/** Simple line-based diff: lines only in the current version are highlighted. */
export function DiffView({ oldText, newText, versions }: { oldText: string; newText: string; versions: number }) {
  const oldLines = new Set(oldText.split("\n").map((l) => l.trim()));
  const rows = newText.split("\n");
  if (versions <= 1) {
    return (
      <div className="rounded-2xl bg-haze p-4">
        <p className="eyebrow mb-2">v1 · current</p>
        <p className="whitespace-pre-wrap text-[13px] leading-relaxed">{newText || "(empty)"}</p>
      </div>
    );
  }
  return (
    <div className="grid grid-cols-1 gap-2">
      <div className="rounded-2xl bg-haze p-4 opacity-70">
        <p className="eyebrow mb-2">v1 · original</p>
        <p className="line-clamp-6 whitespace-pre-wrap text-[13px] leading-relaxed">{oldText || "(empty)"}</p>
      </div>
      <div className="rounded-2xl border-2 border-lime bg-lime-50 p-4">
        <p className="eyebrow mb-2">v{versions} · current</p>
        <div className="text-[13px] leading-relaxed">
          {rows.map((l, i) => (
            <p key={i} className={oldLines.has(l.trim()) || !l.trim() ? "" : "rounded bg-lime px-1 font-medium"}>
              {l || " "}
            </p>
          ))}
        </div>
      </div>
    </div>
  );
}
