import { useMemo, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { CalendarPlus, Check, ClipboardCheck, History, Inbox, MessageSquareWarning, MousePointerClick, Send, Wand2, X } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { Textarea } from "../components/ui/textarea";
import { CommentThread, DiffView, ReviewCard } from "../features/review/ReviewCard";
import { readGrounding } from "../features/studio/OptionPicker";
import { VisualCard } from "../features/studio/VisualCard";
import { useAuth } from "../lib/auth-context";
import { approveReview, errMsg, getContent, listContent, rejectReview, requestChanges, submitReview } from "../lib/api";
import { parseDate, stagger } from "../lib/motion";

const COLUMNS = ["in_review", "draft", "changes_requested", "approved", "scheduled", "published", "rejected"];

export function ReviewBoard() {
  const { user } = useAuth();
  const qc = useQueryClient();
  const { data: pieces, isLoading } = useQuery({ queryKey: ["review-list"], queryFn: () => listContent() });
  const [tab, setTab] = useState("in_review");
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
            out[p.id] = d.versions[d.versions.length - 1]?.body || "";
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
    const m: Record<string, NonNullable<typeof pieces>> = {};
    for (const c of COLUMNS) m[c] = [];
    for (const p of pieces || []) (m[p.status] ||= []).push(p);
    return m;
  }, [pieces]);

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
      qc.invalidateQueries({ queryKey: ["review-list"] });
      qc.invalidateQueries({ queryKey: ["piece"] });
      qc.invalidateQueries({ queryKey: ["unscheduled-approved"] });
    },
    onError: (e: unknown) => setActionError(errMsg(e)),
  });

  const canRule = user?.role === "reviewer" || user?.role === "admin";
  const first = detail?.versions[0]?.body || "";
  const last = detail?.versions[detail.versions.length - 1]?.body || "";
  const list = byStatus[tab] || [];

  return (
    <Layout>
      <PageHeader eyebrow="Review board" title={<>vibe <span className="grad-text">check</span></>} icon={ClipboardCheck}>
        {!canRule && <span className="rounded-full bg-tang-50 px-3 py-1.5 text-xs font-bold text-tang">creator view · approve is reviewer-only</span>}
      </PageHeader>

      <div className="scroll-slim mb-5 flex gap-1 overflow-x-auto rounded-full border-2 border-line bg-card p-1">
        {COLUMNS.map((col) => (
          <button key={col} onClick={() => setTab(col)} className="relative shrink-0 rounded-full px-3 py-1.5 text-xs font-bold capitalize">
            {tab === col && <motion.span layoutId="review-tab" className="absolute inset-0 rounded-full bg-grape" transition={{ type: "spring", stiffness: 500, damping: 35 }} />}
            <span className={`relative flex items-center gap-1.5 ${tab === col ? "text-white" : "text-muted hover:text-fg"}`}>
              {col.replace(/_/g, " ")}
              <span className={`rounded-full px-1.5 text-[10px] ${tab === col ? "bg-white/20" : "bg-haze"}`}>{(byStatus[col] || []).length}</span>
            </span>
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[1fr_440px]">
        <div>
          {isLoading && <div className="grid gap-3 sm:grid-cols-2">{[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-32" />)}</div>}
          <motion.div key={tab} variants={stagger} initial="hidden" animate="show" className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            {list.map((p) => (
              <ReviewCard key={p.id} piece={p} body={bodies.data?.[p.id] || ""} selected={selected === p.id} onSelect={() => setSelected(p.id)} />
            ))}
          </motion.div>
          {!isLoading && list.length === 0 && (
            <Empty icon={Inbox} title={`no ${tab.replace(/_/g, " ")} pieces`}>
              {tab === "in_review" ? "Creators submit drafts from the Studio — they'll land here." : "Nothing in this lane right now."}
            </Empty>
          )}
        </div>

        <div className="lg:sticky lg:top-24 lg:max-h-[78vh] lg:self-start lg:overflow-y-auto scroll-slim">
          <AnimatePresence mode="wait">
            {!selected || !detail ? (
              <motion.div key="none" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }}>
                <Empty icon={MousePointerClick} title="pick a card">Read the diff, drop comments, and make the call.</Empty>
              </motion.div>
            ) : (
              <motion.div
                key={detail.id}
                initial={{ opacity: 0, x: 24 }}
                animate={{ opacity: 1, x: 0 }}
                exit={{ opacity: 0, x: -24 }}
                transition={{ type: "spring", stiffness: 360, damping: 32 }}
                className="space-y-4 rounded-3xl border-2 border-fg bg-card p-5 shadow-pop"
              >
                <div className="flex items-center justify-between">
                  <div className="flex items-center gap-2">
                    <Badge tone={detail.channel} />
                    <Badge tone={detail.status} />
                  </div>
                  <button onClick={() => setSelected(null)} className="rounded-full p-1 text-muted hover:bg-haze" aria-label="Close detail"><X className="h-4 w-4" /></button>
                </div>

                <DiffView oldText={first} newText={last} versions={detail.versions.length} />
                {readGrounding(detail).visual && (
                  <div className="overflow-hidden rounded-2xl">
                    <VisualCard visual={readGrounding(detail).visual} aspect="aspect-[1.91/1]" size="text-lg" />
                  </div>
                )}

                <ErrorNote message={actionError} />

                {detail.status === "draft" && (
                  <Button variant="lime" className="w-full" loading={act.isPending} onClick={() => act.mutate("submit")}>
                    <Send className="h-4 w-4" /> Submit for review
                  </Button>
                )}
                {detail.status === "in_review" && (
                  <div className="space-y-3">
                    <div className="grid grid-cols-2 gap-2">
                      <Button disabled={!canRule} loading={act.isPending} onClick={() => act.mutate("approve")} title={canRule ? "Approve" : "Reviewers/admins only"}>
                        <Check className="h-4 w-4" /> Approve
                      </Button>
                      <Button variant="danger" disabled={!canRule || act.isPending} onClick={() => act.mutate("reject")}>
                        <X className="h-4 w-4" /> Reject
                      </Button>
                    </div>
                    <div className="rounded-2xl bg-tang-50 p-3">
                      <p className="eyebrow mb-2 flex items-center gap-1 !text-tang"><MessageSquareWarning className="h-3.5 w-3.5" /> Request changes</p>
                      <Textarea rows={2} value={changeNote} onChange={(e) => setChangeNote(e.target.value)} placeholder="What must change?" disabled={!canRule} />
                      <Button size="sm" variant="outline" className="mt-2" disabled={!canRule || !changeNote.trim() || act.isPending} onClick={() => act.mutate("changes")}>
                        Send change request
                      </Button>
                    </div>
                  </div>
                )}
                {(detail.status === "changes_requested" || detail.status === "rejected") && (
                  <Link to={`/campaigns/${detail.campaign_id}/studio`} className="flex items-center justify-center gap-2 rounded-full bg-haze px-4 py-2.5 text-sm font-bold text-grape hover:bg-grape-50">
                    <Wand2 className="h-4 w-4" /> Rewrite it in the Studio
                  </Link>
                )}
                {detail.status === "approved" && (
                  <Link to="/calendar" className="flex items-center justify-center gap-2 rounded-full bg-lime px-4 py-2.5 text-sm font-bold text-ink hover:brightness-95">
                    <CalendarPlus className="h-4 w-4" /> Schedule it on the calendar
                  </Link>
                )}

                <CommentThread pieceId={detail.id} comments={detail.comments} />

                <div>
                  <p className="eyebrow mb-2 flex items-center gap-1"><History className="h-3.5 w-3.5" /> Audit trail</p>
                  <ol className="relative space-y-2 border-l-2 border-line pl-4">
                    {detail.audit.map((a) => (
                      <li key={a.id} className="relative text-xs">
                        <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full border-2 border-card bg-grape" />
                        <span className="font-bold">{a.from_status?.replace(/_/g, " ") || "new"} → {a.to_status.replace(/_/g, " ")}</span>
                        {a.comment && <span className="text-muted"> · {a.comment}</span>}
                        <span className="block text-muted">{parseDate(a.created_at).toLocaleString()}</span>
                      </li>
                    ))}
                  </ol>
                </div>
              </motion.div>
            )}
          </AnimatePresence>
        </div>
      </div>
    </Layout>
  );
}
