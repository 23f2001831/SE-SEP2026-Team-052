import { useState } from "react";
import { motion } from "motion/react";
import { AlertTriangle, CheckCircle2, Eye, MessageSquare, RefreshCw, Save, Send, Wand2 } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { Input } from "../../components/ui/input";
import { Textarea } from "../../components/ui/textarea";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { parseDate } from "../../lib/motion";
import { ChannelPreview } from "./ChannelPreview";
import { VersionHistory } from "./VersionHistory";
import { addComment, EDITABLE, editPiece, refinePiece, regeneratePiece, selectOption, submitPiece, type CampaignDetail, type PieceDetail } from "./api";
import { PostVisual } from "./PostVisual";
import { useImageSrc } from "./useImageSrc";
import { usePieceAction } from "./usePieceAction";
import { useAuth } from "../../lib/auth-context";
import { canDecide, DecisionBar, type DecisionKind } from "../review/DecisionBar";
import { DecisionDialog } from "../review/DecisionDialog";
import { Suggestions } from "../review/Suggestions";
import { handle } from "../../lib/handle";

const REFINEMENTS = [
  { kind: "shorter", label: "shorter" },
  { kind: "punchier", label: "punchier" },
  { kind: "formal", label: "more formal" },
  { kind: "stat", label: "add a stat" },
];

export function PieceEditor({ piece, campaign }: { piece: PieceDetail; campaign: CampaignDetail }) {
  const campaignId = campaign.id;
  const canEdit = campaign.can_edit;
  const brand = campaign.brand_kit?.name ?? "";
  const { user } = useAuth();
  const imageSrc = useImageSrc(piece.image_url);
  const editable = canEdit && EDITABLE.includes(piece.status);
  const decides = canDecide(piece, user);
  const [deciding, setDeciding] = useState<DecisionKind | null>(null);
  const [draft, setDraft] = useState(piece.body);
  const [seen, setSeen] = useState(piece.current_version);
  const [feedback, setFeedback] = useState("");
  const [preview, setPreview] = useState(false);
  if (seen !== piece.current_version) {
    // A new version arrived (refine, option pick, regenerate): show it in the editor.
    setSeen(piece.current_version);
    setDraft(piece.body);
  }

  const select = usePieceAction(campaignId, (i: number) => selectOption(piece.id, i));
  const save = usePieceAction(campaignId, (body: string) => editPiece(piece.id, body));
  const refine = usePieceAction(campaignId, (kind: string) => refinePiece(piece.id, kind));
  const regen = usePieceAction(campaignId, (fb: string) => regeneratePiece(piece.id, fb));
  const submit = usePieceAction(campaignId, () => submitPiece(piece.id));
  const busy = select.isPending || save.isPending || refine.isPending || regen.isPending || submit.isPending;
  const error = [select, save, refine, regen, submit].find((m) => m.error)?.error;
  const dirty = draft.trim() !== piece.body.trim();
  const lastDecision = piece.history[piece.history.length - 1];
  const reviewed = piece.history.map((h) => h.version);

  return (
    <motion.section className="glass rounded-3xl p-5" aria-label={`${piece.channel} post`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={piece.channel} />
          <Badge tone={piece.status} />
          <span className="text-[11px] font-bold text-muted">v{piece.current_version}</span>
        </div>
        <button
          type="button"
          onClick={() => setPreview((p) => !p)}
          className="flex items-center gap-1 text-xs font-semibold text-muted hover:text-fg"
          aria-pressed={preview}
        >
          <Eye className="h-3.5 w-3.5" /> {preview ? "edit" : "preview"}
        </button>
      </div>

      {lastDecision && ["changes_requested", "rejected"].includes(piece.status) && (
        <div className="mt-3 rounded-2xl border border-tang/40 bg-tang-50 p-3 text-sm">
          <p className="font-semibold text-tang">
            {piece.status === "rejected" ? "Rejected" : "Changes requested"} by {handle(lastDecision.by)} on v{lastDecision.version}
          </p>
          <p className="mt-0.5">“{lastDecision.reason}”</p>
        </div>
      )}
      {piece.status === "in_review" && (
        <p className="mt-3 text-xs text-muted">Waiting for an Approver since {parseDate(piece.submitted_at).toLocaleString()}. Editing is locked while it's in review.</p>
      )}
      {piece.status === "awaiting_signoff" && (
        <p className="mt-3 text-xs font-medium text-grape-700 dark:text-grape-100">Approved by an Approver; waiting for a Manager's sign-off before it can be scheduled.</p>
      )}

      <CommentThread piece={piece} campaignId={campaignId} />

      {decides && (
        <div className="mt-4 rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm">
          <p className="eyebrow mb-2">{piece.status === "awaiting_signoff" ? "Your sign-off" : "Your review"}</p>
          <DecisionBar role={user?.role ?? ""} label={`${piece.campaign_title} ${piece.channel} post`} onDecide={setDeciding} />
        </div>
      )}

      {piece.comments.some((c) => c.suggestion) && (
        <div className="mt-4">
          <Suggestions postId={piece.id} body={piece.body} comments={piece.comments} canApply={editable} />
        </div>
      )}

      {piece.options.length > 1 && (
        <div className="mt-4">
          <p className="eyebrow mb-1.5">AI options</p>
          <div className="grid gap-2 sm:grid-cols-3">
            {piece.options.map((o, i) => {
              const active = piece.selected_option === i;
              return (
                <button
                  key={i}
                  type="button"
                  disabled={!editable || busy}
                  onClick={() => !active && select.mutate(i)}
                  className={`rounded-2xl border-2 p-2.5 text-left text-xs transition disabled:cursor-default ${
                    active ? "border-fg bg-card shadow-pop-sm" : "border-line bg-card/60 hover:border-fg/50"
                  }`}
                  aria-pressed={active}
                >
                  <span className="mb-1 flex items-center gap-1 font-bold">
                    {active && <CheckCircle2 className="h-3.5 w-3.5" />} Option {i + 1}
                  </span>
                  <span className="line-clamp-3 text-muted">{o}</span>
                </button>
              );
            })}
          </div>
        </div>
      )}

      <div className="mt-4">
        {preview ? (
          <ChannelPreview channel={piece.channel} body={draft} brand={brand} image={imageSrc} />
        ) : (
          <Textarea
            aria-label={`${piece.channel} post text`}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            readOnly={!editable}
            rows={piece.channel === "blog" ? 9 : 6}
            className={editable ? "" : "opacity-80"}
          />
        )}
        <p className="mt-1 text-right text-[11px] text-muted">{draft.length} characters</p>
      </div>

      {piece.flags.length > 0 ? (
        <ul className="mt-1 space-y-1">
          {piece.flags.map((f) => (
            <li key={f.message} className="flex items-center gap-1.5 text-xs font-medium text-tang">
              <AlertTriangle className="h-3.5 w-3.5" /> {f.message}
            </li>
          ))}
        </ul>
      ) : (
        <p className="mt-1 flex items-center gap-1.5 text-xs font-medium text-lime-800 dark:text-lime">
          <CheckCircle2 className="h-3.5 w-3.5" /> Matches the brand kit
        </p>
      )}

      <div className="mt-4 border-t border-line pt-3">
        <PostVisual piece={piece} campaign={campaign} editable={editable} />
      </div>

      {editable && (
        <>
          <div className="mt-4 flex flex-wrap items-center gap-1.5">
            <Wand2 className="h-3.5 w-3.5 text-muted" />
            {REFINEMENTS.map((r) => (
              <Button key={r.kind} size="sm" variant="outline" disabled={busy} onClick={() => refine.mutate(r.kind)}>
                {r.label}
              </Button>
            ))}
          </div>
          <form
            className="mt-3 flex gap-2"
            onSubmit={(e) => {
              e.preventDefault();
              regen.mutate(feedback, { onSuccess: () => setFeedback("") });
            }}
          >
            <Input value={feedback} onChange={(e) => setFeedback(e.target.value)} placeholder="Feedback for a new set, e.g. lead with the price" aria-label="Regeneration feedback" />
            <Button type="submit" size="sm" variant="outline" loading={regen.isPending} disabled={busy} className="shrink-0">
              <RefreshCw className="h-3.5 w-3.5" /> regenerate
            </Button>
          </form>
          <div className="mt-4 flex flex-wrap justify-end gap-2">
            {dirty && (
              <Button size="sm" variant="outline" loading={save.isPending} disabled={busy} onClick={() => save.mutate(draft)}>
                <Save className="h-3.5 w-3.5" /> save as v{piece.current_version + 1}
              </Button>
            )}
            <Button size="sm" loading={submit.isPending} disabled={busy || dirty} onClick={() => submit.mutate(undefined)} title={dirty ? "Save your edit first" : undefined}>
              <Send className="h-3.5 w-3.5" /> {piece.status === "draft" ? "send for review" : "send back for review"}
            </Button>
          </div>
        </>
      )}
      <div className="mt-2">
        <ErrorNote message={error ? errMsg(error) : undefined} />
      </div>

      <div className="mt-4 space-y-3 border-t border-line pt-3">
        <VersionHistory key={piece.current_version} versions={piece.versions} reviewed={reviewed} />
      </div>
      <DecisionDialog post={deciding ? piece : null} kind={deciding} onClose={() => setDeciding(null)} />
    </motion.section>
  );
}

/** Reviewers' comments on the post, newest last, and a box to answer them (any member can comment). */
function CommentThread({ piece, campaignId }: { piece: PieceDetail; campaignId: string }) {
  const [text, setText] = useState("");
  const send = usePieceAction(campaignId, (body: string) => addComment(piece.id, body));
  const comments = piece.comments.filter((c) => !c.suggestion);
  if (comments.length === 0 && piece.status === "draft") return null;
  return (
    <div className="mt-3 rounded-2xl border-2 border-line p-3">
      <p className="flex items-center gap-1.5 text-xs font-semibold text-muted">
        <MessageSquare className="h-3.5 w-3.5" /> comments ({comments.length})
      </p>
      {comments.length > 0 && (
        <ul className="mt-1.5 space-y-1.5">
          {comments.map((c) => (
            <li key={c.id} className="glass-strong rounded-2xl p-2.5 text-xs">
              <span className="font-semibold">{handle(c.author)}</span> <span className="text-muted">on v{c.version}</span>
              <p className="mt-0.5 whitespace-pre-wrap">{c.body}</p>
            </li>
          ))}
        </ul>
      )}
      <form
        className="mt-2 flex gap-2"
        onSubmit={(e) => {
          e.preventDefault();
          if (text.trim()) send.mutate(text.trim(), { onSuccess: () => setText("") });
        }}
      >
        <Input value={text} onChange={(e) => setText(e.target.value)} placeholder="Reply to the reviewers" aria-label="Comment on this post" maxLength={2000} />
        <Button type="submit" size="sm" variant="outline" loading={send.isPending} disabled={!text.trim()} className="shrink-0">
          reply
        </Button>
      </form>
      <ErrorNote message={send.error ? errMsg(send.error) : undefined} />
    </div>
  );
}
