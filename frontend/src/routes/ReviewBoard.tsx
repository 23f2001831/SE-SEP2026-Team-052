import { useMemo, useState } from "react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Layout } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Textarea } from "../components/ui/textarea";
import { CommentThread, DiffView, ReviewCard } from "../features/review/ReviewCard";
import { useAuth } from "../lib/auth-context";
import {
  approveReview,
  errMsg,
  getContent,
  listContent,
  rejectReview,
  requestChanges,
  submitReview,
} from "../lib/api";

const COLUMNS = ["draft", "in_review", "approved", "scheduled", "published", "rejected", "changes_requested"];

export function ReviewBoard() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const { data: pieces, isLoading } = useQuery({ queryKey: ["review-list"], queryFn: () => listContent() });
  const [selected, setSelected] = useState<string | null>(null);
  const [changeNote, setChangeNote] = useState("");
  const [actionError, setActionError] = useState("");

  const { data: detail } = useQuery({
    queryKey: ["piece", selected],
    queryFn: () => getContent(selected as string),
    enabled: !!selected,
  });

  const bodies = useQuery({
    queryKey: ["review-bodies", pieces?.map((p) => `${p.id}:${p.current_version_id}`).join(",")],
    queryFn: async () => {
      const out: Record<string, string> = {};
      await Promise.all(
        (pieces || []).map(async (p) => {
          try {
            const d = await getContent(p.id);
            const cur = d.versions[d.versions.length - 1];
            out[p.id] = cur?.body || "";
          } catch {
            out[p.id] = "";
          }
        })
      );
      return out;
    },
    enabled: !!pieces && pieces.length > 0,
  });

  const byStatus = useMemo(() => {
    const m: Record<string, typeof pieces> = {};
    for (const c of COLUMNS) m[c] = [];
    for (const p of pieces || []) (m[p.status] || (m[p.status] = [])).push(p);
    return m;
  }, [pieces]);

  function invalidate() {
    qc.invalidateQueries({ queryKey: ["review-list"] });
    if (selected) qc.invalidateQueries({ queryKey: ["piece", selected] });
  }

  const act = useMutation({
    mutationFn: async (kind: "submit" | "approve" | "reject" | "changes") => {
      if (!selected) return;
      if (kind === "submit") return submitReview(selected);
      if (kind === "approve") return approveReview(selected);
      if (kind === "reject") return rejectReview(selected);
      return requestChanges(selected, changeNote);
    },
    onSuccess: () => {
      setChangeNote("");
      setActionError("");
      invalidate();
    },
    onError: (e: unknown) => setActionError(errMsg(e)),
  });

  const isCreator = user?.role === "creator";
  const first = detail?.versions[0]?.body || "";
  const last = detail?.versions[detail.versions.length - 1]?.body || "";

  return (
    <Layout>
      <div className="mb-4 flex items-baseline justify-between">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">Review board</p>
          <h1 className="font-display text-3xl">Proofs on the spike</h1>
        </div>
        {isCreator && <Badge tone="draft">creator view — approve disabled</Badge>}
      </div>
      {isLoading && <p className="text-sm text-muted">Loading pieces…</p>}
      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[1fr_420px]">
        <div className="grid grid-cols-2 gap-3 md:grid-cols-3 xl:grid-cols-4">
          {COLUMNS.map((col) => (
            <div key={col} className="rounded-lg border border-line bg-paper p-2">
              <p className="px-1 py-1 text-[11px] font-bold uppercase tracking-widest text-muted">
                {col.replace("_", " ")} · {(byStatus[col] || []).length}
              </p>
              <div className="space-y-2">
                {(byStatus[col] || []).map((p) => (
                  <ReviewCard
                    key={p.id}
                    piece={p}
                    body={bodies.data?.[p.id] || ""}
                    selected={selected === p.id}
                    onSelect={() => setSelected(p.id)}
                  />
                ))}
              </div>
            </div>
          ))}
        </div>

        <div className="lg:sticky lg:top-4 lg:max-h-[85vh] lg:overflow-y-auto">
          {!selected && <p className="rounded-lg border border-dashed border-line bg-white p-6 text-sm text-muted">Select a card to read the diff, comment, and rule on it.</p>}
          {selected && detail && (
            <div className="space-y-3">
              <div className="flex items-center gap-2">
                <Badge tone={detail.channel}>{detail.channel}</Badge>
                <Badge tone={detail.status}>{detail.status.replace("_", " ")}</Badge>
              </div>
              <DiffView oldText={first} newText={last} />
              <div>
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Audit trail</p>
                <div className="space-y-1">
                  {detail.audit.map((a) => (
                    <p key={a.id} className="text-xs text-muted">
                      {new Date(a.created_at).toLocaleString()} — {a.from_status || "∅"} → {a.to_status}
                      {a.comment ? ` · ${a.comment}` : ""}
                    </p>
                  ))}
                  {detail.audit.length === 0 && <p className="text-xs text-muted">No transitions recorded.</p>}
                </div>
              </div>
              <CommentThread pieceId={detail.id} comments={detail.comments} />
              {actionError && <p className="text-sm text-red-700">{actionError}</p>}
              <div className="flex flex-wrap gap-2">
                <Button size="sm" variant="outline" disabled={act.isPending} onClick={() => act.mutate("submit")}>
                  Submit for review
                </Button>
                <Button size="sm" disabled={isCreator || act.isPending} title={isCreator ? "Creators cannot approve (server also enforces)" : "Approve"} onClick={() => act.mutate("approve")}>
                  Approve
                </Button>
                <Button size="sm" variant="danger" disabled={isCreator || act.isPending} onClick={() => act.mutate("reject")}>
                  Reject
                </Button>
              </div>
              <div className="rounded-lg border border-line bg-white p-3">
                <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Request changes</p>
                <Textarea rows={2} value={changeNote} onChange={(e) => setChangeNote(e.target.value)} placeholder="What must change?" />
                <Button size="sm" variant="outline" className="mt-2" disabled={isCreator || !changeNote.trim() || act.isPending} onClick={() => act.mutate("changes")}>
                  Send change request
                </Button>
              </div>
            </div>
          )}
        </div>
      </div>
    </Layout>
  );
}
