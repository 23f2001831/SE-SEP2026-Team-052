import { useEffect, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Bot, Pin, RefreshCw, Send, SendHorizonal, Sparkles, Wand2, X } from "lucide-react";
import { Layout } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { Textarea } from "../components/ui/textarea";
import { ChannelPreview } from "../features/studio/ChannelPreview";
import { CoreMessageCard } from "../features/studio/CoreMessageCard";
import { GenerationProgress } from "../features/studio/GenerationProgress";
import { useGenerationJob } from "../features/studio/useGenerationJob";
import type { CoreMessage } from "../lib/api";
import { PieceTools } from "../features/studio/PieceTools";
import { OptionPicker, readGrounding, SELECTABLE } from "../features/studio/OptionPicker";
import {
  campaignMessages,
  chatCampaign,
  errMsg,
  getCampaign,
  getContent,
  listContent,
  regenerateContent,
  submitReview,
} from "../lib/api";
import { stagger } from "../lib/motion";

export function Studio() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const { data: campaign } = useQuery({ queryKey: ["campaign", id], queryFn: () => getCampaign(id) });
  const { data: messages } = useQuery({ queryKey: ["messages", id], queryFn: () => campaignMessages(id) });
  const { data: pieces, isLoading: piecesLoading } = useQuery({ queryKey: ["pieces", id], queryFn: () => listContent({ campaign_id: id }) });

  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState("");
  const [source, setSource] = useState("");
  const [showSource, setShowSource] = useState(false);
  const [chatError, setChatError] = useState("");
  const scroller = useRef<HTMLDivElement>(null);

  const chat = useMutation({
    mutationFn: (msg: string) => chatCampaign(id, msg, source || undefined),
    onMutate: (msg) => {
      setPending(msg);
      setDraft("");
    },
    onSuccess: () => {
      setSource("");
      setShowSource(false);
      qc.invalidateQueries({ queryKey: ["messages", id] });
    },
    onError: (e: unknown, msg) => {
      setChatError(errMsg(e));
      setDraft(msg);
    },
    onSettled: () => setPending(""),
  });
  const gen = useGenerationJob(id);
  const firstPiece = pieces?.[0]?.id;
  const { data: firstDetail } = useQuery({ queryKey: ["piece", firstPiece, "core"], queryFn: () => getContent(firstPiece as string), enabled: !!firstPiece });
  const core = (firstDetail?.versions[firstDetail.versions.length - 1]?.core_message || null) as CoreMessage | null;

  useEffect(() => {
    scroller.current?.scrollTo({ top: scroller.current.scrollHeight, behavior: "smooth" });
  }, [messages, pending]);

  function send() {
    const msg = draft.trim();
    if (!msg || chat.isPending) return;
    setChatError("");
    chat.mutate(msg);
  }

  return (
    <Layout>
      <Link to="/" className="mb-4 inline-flex items-center gap-1 text-sm font-semibold text-muted hover:text-grape">
        <ArrowLeft className="h-4 w-4" /> All campaigns
      </Link>
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="eyebrow flex items-center gap-1"><Wand2 className="h-3.5 w-3.5" /> Studio</p>
          <h1 className="font-display text-3xl font-bold tracking-tight">{campaign?.title || "Loading…"}</h1>
          {campaign?.brief && <p className="mt-1 max-w-2xl text-sm text-muted">{campaign.brief}</p>}
          <div className="mt-2 flex flex-wrap gap-1.5">
            {campaign?.channels.map((c) => <Badge key={c} tone={c} />)}
          </div>
        </div>
        <Button
          size="lg"
          loading={gen.running}
          onClick={() => void gen.start()}
          title={pieces?.length ? "Creates a fresh set of drafts for every channel" : undefined}
        >
          <Sparkles className="h-4 w-4" />
          {gen.running ? "Cooking…" : pieces?.length ? "Generate new drafts" : "Generate"}
        </Button>
      </div>
      <div className="mb-3"><ErrorNote message={gen.error} /></div>
      <GenerationProgress job={gen.job} show={gen.running} />

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-[380px_1fr]">
        <Card initial="hidden" animate="show" className="flex h-[72vh] flex-col overflow-hidden p-0 lg:sticky lg:top-24">
          <div className="flex items-center gap-3 border-b-2 border-line px-4 py-3">
            <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-grape text-white">
              <Bot className="h-5 w-5" />
            </span>
            <div>
              <p className="text-sm font-bold">Campaign copilot</p>
              <p className="text-xs text-muted">Riff on angles. Pin facts for grounding.</p>
            </div>
          </div>
          <div ref={scroller} className="scroll-slim flex-1 space-y-3 overflow-y-auto px-4 py-4">
            {(messages || []).length === 0 && !pending && (
              <div className="pt-6 text-center text-sm text-muted">
                <p className="text-3xl">💬</p>
                <p className="mt-2">Say hi — ask for an angle, audience or hook.</p>
              </div>
            )}
            <AnimatePresence initial={false}>
              {(messages || []).map((m) => <Bubble key={m.id} role={m.role} content={m.content} />)}
              {pending && <Bubble key="pending" role="user" content={pending} />}
              {pending && (
                <motion.div key="typing" initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} className="flex w-fit gap-1 rounded-2xl rounded-bl-md bg-haze px-4 py-3">
                  {[0, 1, 2].map((i) => (
                    <motion.span key={i} className="h-2 w-2 rounded-full bg-grape" animate={{ y: [0, -5, 0] }} transition={{ duration: 0.6, repeat: Infinity, delay: i * 0.12 }} />
                  ))}
                </motion.div>
              )}
            </AnimatePresence>
          </div>
          <div className="border-t-2 border-line p-3">
            <AnimatePresence>
              {showSource && (
                <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
                  <Textarea rows={3} value={source} onChange={(e) => setSource(e.target.value)} placeholder="Paste facts, quotes, links — one per line. Sent with your next message and pinned to context." className="mb-2 text-xs" />
                </motion.div>
              )}
            </AnimatePresence>
            <ErrorNote message={chatError} />
            <div className="mt-1 flex items-end gap-2">
              <motion.button
                whileTap={{ scale: 0.9 }}
                onClick={() => setShowSource((s) => !s)}
                className={`rounded-full p-2.5 ${showSource || source ? "bg-lime text-ink" : "text-muted hover:bg-grape/10"}`}
                title="Add source material"
                aria-label="Toggle source material"
              >
                {showSource ? <X className="h-4 w-4" /> : <Pin className="h-4 w-4" />}
              </motion.button>
              <Textarea
                rows={1}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === "Enter" && !e.shiftKey) {
                    e.preventDefault();
                    send();
                  }
                }}
                placeholder="Message the copilot…"
                className="!rounded-full !py-2"
              />
              <Button disabled={!draft.trim()} loading={chat.isPending} onClick={send} className="!p-2.5" aria-label="Send">
                {!chat.isPending && <SendHorizonal className="h-4 w-4" />}
              </Button>
            </div>
          </div>
        </Card>

        <div>
          <p className="eyebrow mb-3">Live previews · {pieces?.length || 0} pieces</p>
          <CoreMessageCard core={core} />
          {piecesLoading && <Skeleton className="h-64" />}
          <motion.div variants={stagger} initial="hidden" animate="show" className="space-y-6">
            <AnimatePresence>
              {gen.running && (
                <motion.div key="gen" initial={{ opacity: 0, height: 0 }} animate={{ opacity: 1, height: "auto" }} exit={{ opacity: 0, height: 0 }}>
                  <Skeleton className="h-40" />
                </motion.div>
              )}
              {(pieces || []).map((p) => (
                <PiecePreview key={p.id} campaignId={id} pieceId={p.id} channel={p.channel} status={p.status} title={campaign?.title} />
              ))}
            </AnimatePresence>
          </motion.div>
          {!piecesLoading && (pieces || []).length === 0 && !gen.running && (
            <Empty icon={Sparkles} title="blank canvas">
              Hit <b className="text-fg">Generate</b> to draft every channel from the brief and chat context.
            </Empty>
          )}
        </div>
      </div>
    </Layout>
  );
}

function Bubble({ role, content }: { role: string; content: string }) {
  const mine = role === "user";
  return (
    <motion.div
      layout
      initial={{ opacity: 0, y: 10, scale: 0.96 }}
      animate={{ opacity: 1, y: 0, scale: 1 }}
      transition={{ type: "spring", stiffness: 420, damping: 30 }}
      className={`flex ${mine ? "justify-end" : "justify-start"}`}
    >
      <p
        className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-3.5 py-2.5 text-sm leading-relaxed ${
          mine ? "rounded-br-md bg-grape text-white" : "rounded-bl-md bg-haze text-fg"
        }`}
      >
        {content}
      </p>
    </motion.div>
  );
}

const REGEN_OK = ["changes_requested", "rejected"];

function PiecePreview({ campaignId, pieceId, channel, status, title }: { campaignId: string; pieceId: string; channel: string; status: string; title?: string }) {
  const qc = useQueryClient();
  const { data } = useQuery({ queryKey: ["piece", pieceId, status], queryFn: () => getContent(pieceId) });
  const [regenOpen, setRegenOpen] = useState(false);
  const [feedback, setFeedback] = useState("");
  const [error, setError] = useState("");
  const current = data?.versions[data.versions.length - 1];

  const refresh = () => {
    qc.invalidateQueries({ queryKey: ["pieces", campaignId] });
    qc.invalidateQueries({ queryKey: ["piece", pieceId] });
    qc.invalidateQueries({ queryKey: ["review-list"] });
  };
  const regen = useMutation({
    mutationFn: () => regenerateContent(pieceId, feedback || undefined),
    onSuccess: () => {
      setRegenOpen(false);
      setFeedback("");
      setError("");
      refresh();
    },
    onError: (e: unknown) => setError(errMsg(e)),
  });
  const submit = useMutation({
    mutationFn: () => submitReview(pieceId),
    onSuccess: () => { setError(""); refresh(); },
    onError: (e: unknown) => setError(errMsg(e)),
  });
  const lastChangeNote = data?.audit.filter((a) => a.to_status === "changes_requested").slice(-1)[0]?.comment;

  return (
    <motion.div layout variants={{ hidden: { opacity: 0, y: 20 }, show: { opacity: 1, y: 0 } }} exit={{ opacity: 0, scale: 0.95 }}>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <Badge tone={channel} />
          <motion.span key={status} initial={{ scale: 0.6, opacity: 0 }} animate={{ scale: 1, opacity: 1 }}>
            <Badge tone={status} />
          </motion.span>
          {data && <span className="text-xs font-semibold text-muted">v{current?.version_number}</span>}
        </div>
        <div className="flex items-center gap-2">
          {status === "draft" && (
            <Button size="sm" variant="lime" loading={submit.isPending} onClick={() => submit.mutate()}>
              <Send className="h-3.5 w-3.5" /> Submit for review
            </Button>
          )}
          {REGEN_OK.includes(status) && !regenOpen && (
            <Button size="sm" variant="outline" onClick={() => setRegenOpen(true)}>
              <RefreshCw className="h-3.5 w-3.5" /> Rewrite
            </Button>
          )}
        </div>
      </div>
      {lastChangeNote && REGEN_OK.includes(status) && (
        <p className="mb-2 rounded-2xl bg-tang-50 px-3 py-2 text-sm text-tang"><b>Reviewer:</b> {lastChangeNote}</p>
      )}
      <AnimatePresence>
        {regenOpen && (
          <motion.div initial={{ height: 0, opacity: 0 }} animate={{ height: "auto", opacity: 1 }} exit={{ height: 0, opacity: 0 }} className="overflow-hidden">
            <div className="mb-2 flex gap-2">
              <input value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="What should change?" className="field !py-1.5" autoFocus />
              <Button size="sm" loading={regen.isPending} onClick={() => regen.mutate()}>
                <Wand2 className="h-3.5 w-3.5" /> Run
              </Button>
              <Button size="sm" variant="ghost" onClick={() => setRegenOpen(false)}>Cancel</Button>
            </div>
          </motion.div>
        )}
      </AnimatePresence>
      <div className="mb-2"><ErrorNote message={error} /></div>
      {data && SELECTABLE.includes(status) && <OptionPicker detail={data} queryKey={["piece", pieceId, status]} />}
      {data && <PieceTools detail={data} queryKey={["piece", pieceId, status]} editable={SELECTABLE.includes(status)} />}
      {current ? <ChannelPreview channel={channel} title={title} body={current.body} visual={readGrounding(data).visual} /> : <Skeleton className="h-40" />}
    </motion.div>
  );
}
