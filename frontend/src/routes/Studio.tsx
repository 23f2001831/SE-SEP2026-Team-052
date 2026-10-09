import { useState } from "react";
import { useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Layout } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Textarea } from "../components/ui/textarea";
import { ChannelPreview } from "../features/studio/ChannelPreview";
import {
  campaignMessages,
  chatCampaign,
  errMsg,
  generateCampaign,
  getCampaign,
  getContent,
  listContent,
  regenerateContent,
} from "../lib/api";

export function Studio() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const { data: campaign } = useQuery({ queryKey: ["campaign", id], queryFn: () => getCampaign(id) });
  const { data: messages } = useQuery({ queryKey: ["messages", id], queryFn: () => campaignMessages(id) });
  const { data: pieces } = useQuery({ queryKey: ["pieces", id], queryFn: () => listContent({ campaign_id: id }) });

  const [draft, setDraft] = useState("");
  const [source, setSource] = useState("");
  const [chatError, setChatError] = useState("");
  const [genError, setGenError] = useState("");
  const [regenFor, setRegenFor] = useState<string | null>(null);
  const [feedback, setFeedback] = useState("");

  const chat = useMutation({
    mutationFn: () => chatCampaign(id, draft, source || undefined),
    onSuccess: () => {
      setDraft("");
      qc.invalidateQueries({ queryKey: ["messages", id] });
    },
    onError: (e: unknown) => setChatError(errMsg(e)),
  });
  const generate = useMutation({
    mutationFn: () => generateCampaign(id),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["pieces", id] }),
    onError: (e: unknown) => setGenError(errMsg(e)),
  });
  const regen = useMutation({
    mutationFn: (pieceId: string) => regenerateContent(pieceId, feedback || undefined),
    onSuccess: () => {
      setRegenFor(null);
      setFeedback("");
      qc.invalidateQueries({ queryKey: ["pieces", id] });
    },
    onError: (e: unknown) => setGenError(errMsg(e)),
  });

  return (
    <Layout>
      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">Studio</p>
          <h1 className="font-display text-3xl">{campaign?.title || "Loading…"}</h1>
          <div className="mt-1 flex flex-wrap gap-1.5">
            {campaign?.channels.map((c) => (
              <Badge key={c} tone={c}>{c}</Badge>
            ))}
          </div>
        </div>
        <Button
          disabled={generate.isPending}
          onClick={() => {
            setGenError("");
            generate.mutate();
          }}
        >
          {generate.isPending ? "Generating…" : pieces?.length ? "Regenerate all channels" : "Generate"}
        </Button>
      </div>
      {genError && <p className="mb-3 text-sm text-red-700">{genError}</p>}

      <div className="grid grid-cols-1 gap-4 lg:grid-cols-[380px_1fr]">
        <Card className="flex max-h-[78vh] flex-col p-0">
          <div className="border-b border-line px-4 py-3">
            <p className="text-sm font-semibold">Campaign chat</p>
            <p className="text-xs text-muted">Ground the assistant with source material, then iterate.</p>
          </div>
          <div className="border-b border-line px-4 py-3">
            <label className="text-xs font-semibold uppercase tracking-wide text-muted">Source material (grounding)</label>
            <Textarea rows={3} value={source} onChange={(e) => setSource(e.target.value)} placeholder="Paste facts, quotes, links — one per line. These get pinned into context." />
          </div>
          <div className="flex-1 space-y-2 overflow-y-auto px-4 py-3">
            {(messages || []).map((m) => (
              <div key={m.id} className={`rounded-md border border-line p-2.5 text-sm ${m.role === "user" ? "bg-paper" : "bg-white"}`}>
                <p className="text-[11px] font-semibold uppercase tracking-wide text-muted">{m.role}</p>
                <p className="mt-0.5 whitespace-pre-wrap">{m.content}</p>
              </div>
            ))}
            {(messages || []).length === 0 && <p className="text-sm text-muted">No messages yet. Start the conversation below.</p>}
          </div>
          <div className="border-t border-line p-3">
            {chatError && <p className="mb-2 text-sm text-red-700">{chatError}</p>}
            <div className="flex gap-2">
              <Textarea rows={2} value={draft} onChange={(e) => setDraft(e.target.value)} placeholder="Ask for an angle, audience, key points…" />
              <Button
                disabled={!draft.trim() || chat.isPending}
                onClick={() => {
                  setChatError("");
                  chat.mutate();
                }}
              >
                Send
              </Button>
            </div>
          </div>
        </Card>

        <div className="space-y-4">
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">
            Live previews · {pieces?.length || 0} pieces
          </p>
          {(pieces || []).map((p) => (
            <PiecePreview
              key={p.id}
              pieceId={p.id}
              channel={p.channel}
              status={p.status}
              title={campaign?.title}
              regenOpen={regenFor === p.id}
              onRegenOpen={() => setRegenFor(p.id)}
              onRegenClose={() => setRegenFor(null)}
              feedback={feedback}
              setFeedback={setFeedback}
              onRegen={() => regen.mutate(p.id)}
              regenPending={regen.isPending}
            />
          ))}
          {(pieces || []).length === 0 && (
            <Card className="p-8 text-center text-sm text-muted">
              Nothing generated yet. Hit <span className="font-semibold text-ink">Generate</span> to draft every channel from the campaign brief and chat context.
            </Card>
          )}
        </div>
      </div>
    </Layout>
  );
}

function PiecePreview({
  pieceId,
  channel,
  status,
  title,
  regenOpen,
  onRegenOpen,
  onRegenClose,
  feedback,
  setFeedback,
  onRegen,
  regenPending,
}: {
  pieceId: string;
  channel: string;
  status: string;
  title?: string;
  regenOpen: boolean;
  onRegenOpen: () => void;
  onRegenClose: () => void;
  feedback: string;
  setFeedback: (s: string) => void;
  onRegen: () => void;
  regenPending: boolean;
}) {
  const { data } = useQuery({ queryKey: ["piece", pieceId], queryFn: () => getContent(pieceId) });
  const current = data?.versions[data.versions.length - 1];
  return (
    <div>
      <div className="mb-2 flex items-center justify-between">
        <div className="flex items-center gap-2">
          <Badge tone={channel}>{channel}</Badge>
          <Badge tone={status}>{status.replace("_", " ")}</Badge>
        </div>
        {!regenOpen ? (
          <Button size="sm" variant="outline" onClick={onRegenOpen}>
            Regenerate
          </Button>
        ) : (
          <div className="flex items-center gap-2">
            <input
              value={feedback}
              onChange={(e) => setFeedback(e.target.value)}
              placeholder="Feedback for rewrite…"
              className="w-56 rounded-md border border-line px-2 py-1 text-xs"
            />
            <Button size="sm" disabled={regenPending} onClick={onRegen}>
              {regenPending ? "…" : "Run"}
            </Button>
            <Button size="sm" variant="ghost" onClick={onRegenClose}>
              Cancel
            </Button>
          </div>
        )}
      </div>
      <ChannelPreview channel={channel} title={title} body={current?.body || "(generating…)"} />
    </div>
  );
}
