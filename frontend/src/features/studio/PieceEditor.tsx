import { useRef, useState } from "react";
import { motion } from "motion/react";
import { AlertTriangle, AtSign, Bold, CheckCircle2, Hash, Lock, MessageSquare, Save, Send, Smile, Sparkles, Wand2, XCircle } from "lucide-react";
import { bold, hasMarkdown, isBold, socialText, unbold } from "./boldText";
import { AiBox, useAiDraft } from "./AiBox";
import { Scorecard } from "../review/Scorecard";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { parseDate } from "../../lib/motion";
import { ChannelPreview } from "./ChannelPreview";
import { PostVisual } from "./PostVisual";
import { VersionHistory } from "./VersionHistory";
import { CHANNEL_RULES, QUICK_EMOJI, wordCount } from "./channelRules";
import { EDITABLE, editPiece, submitPiece, type CampaignDetail, type PieceDetail } from "./api";
import { PublishScheduler } from "../calendar/PublishScheduler";
import { usePieceAction } from "./usePieceAction";
import { useAuth } from "../../lib/auth-context";
import { canDecide, DecisionBar, type DecisionKind } from "../review/DecisionBar";
import { DecisionDialog } from "../review/DecisionDialog";
import { Suggestions } from "../review/Suggestions";
import { handle } from "../../lib/handle";

/** One post's workspace: the editor and a live preview side by side, the AI box, and one action bar. */
export function PieceEditor({ piece, campaign, campaignId, canEdit, brand }: { piece: PieceDetail; campaign: CampaignDetail; campaignId: string; canEdit: boolean; brand: string }) {
  if (piece.status === "rejected") return <DroppedPost piece={piece} brand={brand} />;
  return <PostWorkspace piece={piece} campaign={campaign} campaignId={campaignId} canEdit={canEdit} brand={brand} />;
}

function PostWorkspace({ piece, campaign, campaignId, canEdit, brand }: { piece: PieceDetail; campaign: CampaignDetail; campaignId: string; canEdit: boolean; brand: string }) {
  const { user } = useAuth();
  const editable = canEdit && EDITABLE.includes(piece.status);
  const decides = canDecide(piece, user);
  const rules = CHANNEL_RULES[piece.channel];
  const area = useRef<HTMLTextAreaElement>(null);
  const [deciding, setDeciding] = useState<DecisionKind | null>(null);
  const [draft, setDraft] = useState(piece.body);
  const [seen, setSeen] = useState(piece.current_version);
  const [view, setView] = useState<"write" | "preview">("write"); // small screens only; wide ones show both
  const [emoji, setEmoji] = useState(false);
  if (seen !== piece.current_version) {
    // A new version arrived (AI rewrite, option pick, a suggestion applied): show it in the editor.
    setSeen(piece.current_version);
    setDraft(piece.body);
  }

  const save = usePieceAction(campaignId, (body: string) => editPiece(piece.id, body));
  const submit = usePieceAction(campaignId, () => submitPiece(piece.id), "Sent for review");
  const ai = useAiDraft(piece.id, campaignId); // the writer-critic loop, also started by "apply the note with AI"
  const busy = save.isPending || submit.isPending || ai.isPending;
  const error = [save, submit].find((m) => m.error)?.error;
  const dirty = draft.trim() !== piece.body.trim();
  const lastDecision = piece.history[piece.history.length - 1];
  const sentBack = piece.status === "changes_requested" && lastDecision;
  const over = rules.limit !== null && draft.length > rules.limit;

  /** Put text where the cursor is, then keep typing after it. */
  /** Bold the selected words with bold letters (social networks don't render Markdown), or un-bold them. */
  function toggleBold() {
    const el = area.current;
    const start = el?.selectionStart ?? 0;
    const end = el?.selectionEnd ?? 0;
    if (start === end) return; // nothing selected
    const picked = draft.slice(start, end);
    const next = isBold(picked) ? unbold(picked) : bold(picked);
    setDraft(draft.slice(0, start) + next + draft.slice(end));
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(start, start + next.length);
    });
  }

  function insert(text: string) {
    const el = area.current;
    const start = el?.selectionStart ?? draft.length;
    const end = el?.selectionEnd ?? draft.length;
    setDraft(draft.slice(0, start) + text + draft.slice(end));
    requestAnimationFrame(() => {
      el?.focus();
      el?.setSelectionRange(start + text.length, start + text.length);
    });
  }

  return (
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="glass min-w-0 rounded-3xl p-5" aria-label={`${piece.channel} post`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex flex-wrap items-center gap-1.5">
          <Badge tone={piece.channel} />
          <Badge tone={piece.status} />
          <span className="text-[11px] font-bold text-muted">v{piece.current_version}</span>
        </div>
        <div role="tablist" aria-label="view" className="glass inline-flex gap-1 rounded-full p-1 xl:hidden">
          {(["write", "preview"] as const).map((v) => (
            <button
              key={v}
              role="tab"
              aria-selected={view === v}
              onClick={() => setView(v)}
              className={`rounded-full px-3 py-1 text-xs font-semibold ${view === v ? "bg-card shadow-soft" : "text-muted"}`}
            >
              {v === "write" ? "write" : `preview as ${rules.label}`}
            </button>
          ))}
        </div>
      </div>

      {sentBack && (
        <div className="mt-3 flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-tang/40 bg-tang-50 p-3 text-sm">
          <div className="min-w-0">
            <p className="font-semibold text-tang-700">Sent back by {handle(lastDecision.by)} on v{lastDecision.version}</p>
            <p className="mt-0.5">“{lastDecision.reason}”</p>
            <p className="mt-1 text-xs text-muted">Change it and send it again; it goes back to {handle(lastDecision.by)}.</p>
          </div>
          {editable && (
            <Button size="sm" variant="outline" disabled={busy || dirty} loading={ai.isPending} onClick={() => ai.mutate(lastDecision.reason)}>
              <Sparkles className="h-3.5 w-3.5" /> apply the note with AI
            </Button>
          )}
        </div>
      )}

      <div className="mt-4 grid gap-5 xl:grid-cols-[minmax(0,1fr)_minmax(0,340px)]">
        <div className={`min-w-0 ${view === "preview" ? "hidden xl:block" : ""}`}>
          <div className={`overflow-hidden rounded-2xl border-2 bg-card ${editable ? "border-fg" : "border-line"}`}>
            {editable && (
              <div className="relative flex items-center gap-1 border-b border-line px-2 py-1.5">
                {piece.channel !== "blog" && (
                  <ToolButton label="Bold the selected words" onClick={toggleBold}><Bold className="h-4 w-4" /></ToolButton>
                )}
                <ToolButton label="Add an emoji" onClick={() => setEmoji((e) => !e)}><Smile className="h-4 w-4" /></ToolButton>
                <ToolButton label="Add a hashtag" onClick={() => insert(" #")}><Hash className="h-4 w-4" /></ToolButton>
                <ToolButton label="Add a mention" onClick={() => insert(" @")}><AtSign className="h-4 w-4" /></ToolButton>
                {emoji && (
                  <div className="absolute left-2 top-full z-20 mt-1 flex gap-0.5 rounded-2xl border-2 border-fg bg-card p-1.5 shadow-pop-sm">
                    {QUICK_EMOJI.map((e) => (
                      <button key={e} type="button" className="rounded-lg px-1.5 py-0.5 text-lg hover:bg-haze" onClick={() => { insert(e); setEmoji(false); }}>
                        {e}
                      </button>
                    ))}
                  </div>
                )}
                <span className="ml-auto text-[11px] text-muted">{rules.label} post</span>
              </div>
            )}
            <textarea
              ref={area}
              aria-label={`${piece.channel} post text`}
              value={draft}
              onChange={(e) => setDraft(e.target.value)}
              readOnly={!editable || ai.isPending}
              rows={piece.channel === "blog" ? 16 : 12}
              className={`block w-full resize-y bg-transparent px-4 py-3 text-[15px] leading-relaxed outline-none ${editable ? "" : "text-fg/80"}`}
            />
            <div className="flex flex-wrap items-center justify-between gap-2 border-t border-line px-3 py-1.5 text-[11px] text-muted">
              <span>
                {rules.fold !== null && draft.length > rules.fold
                  ? `${rules.label} shows the first ${rules.fold} characters, then “${rules.foldLabel}”`
                  : rules.fold !== null
                    ? `All of it shows before “${rules.foldLabel}”`
                    : ""}
              </span>
              <span className={over ? "font-bold text-bubble-700" : ""}>
                {wordCount(draft)} words · {draft.length}
                {rules.limit !== null && ` / ${rules.limit}`} characters
              </span>
            </div>
          </div>

          {/* A social post still carrying Markdown would show its asterisks; offer the one-click fix. */}
          {editable && piece.channel !== "blog" && hasMarkdown(draft) && (
            <p className="mt-2 flex flex-wrap items-center gap-2 rounded-xl border border-tang/40 bg-tang-50 px-2.5 py-1.5 text-[11px] text-tang-700">
              <AlertTriangle className="h-3.5 w-3.5" /> {rules.label} doesn't show **bold** or * bullets; they'd appear as asterisks.
              <button type="button" className="font-semibold underline" onClick={() => setDraft(socialText(draft))}>
                turn them into real bold and • bullets
              </button>
            </p>
          )}
          {piece.flags.length > 0 ? (
            <ul className="mt-2 space-y-1">
              {piece.flags.map((f) => (
                <li key={f.message} className="flex items-center gap-1.5 text-xs font-medium text-tang-700">
                  <AlertTriangle className="h-3.5 w-3.5" /> {f.message}
                </li>
              ))}
            </ul>
          ) : (
            <p className="mt-2 flex items-center gap-1.5 text-xs font-medium text-lime-800">
              <CheckCircle2 className="h-3.5 w-3.5" /> Matches the brand kit
            </p>
          )}

          {editable && (
            <AiBox
              piece={piece}
              campaignId={campaignId}
              ai={ai}
              disabled={dirty || save.isPending || submit.isPending}
              disabledReason={dirty ? "Save your edit first, so the AI works from it." : undefined}
            />
          )}
          <PostVisual piece={piece} campaign={campaign} editable={editable} />
          <PublishScheduler
            pieceId={piece.id}
            campaignId={campaignId}
            channel={piece.channel}
            status={piece.status}
            scheduledAt={piece.scheduled_at}
            publishTargets={piece.publish_targets}
          />
          {!editable && piece.scorecard && (
            <div className="mt-4">
              <Scorecard card={piece.scorecard} title={`AI critic on v${piece.current_version}`} showFix={false} />
            </div>
          )}

          {piece.comments.some((c) => c.suggestion) && (
            <div className="mt-4">
              <Suggestions postId={piece.id} body={piece.body} comments={piece.comments} canApply={editable} />
            </div>
          )}
        </div>

        <div className={`min-w-0 ${view === "write" ? "hidden xl:block" : ""}`}>
          <div className="xl:sticky xl:top-24">
            <p className="eyebrow mb-1.5 hidden xl:block">Preview as {rules.label}</p>
            <ChannelPreview channel={piece.channel} body={draft} brand={brand} imageUrl={piece.image_url} />
          </div>
        </div>
      </div>

      <ErrorNote message={error ? errMsg(error) : undefined} />

      {/* One action bar: what this person can do with the post right now. */}
      <div className="sticky bottom-4 z-10 mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm">
        {decides ? (
          <>
            <p className="eyebrow">{piece.status === "awaiting_signoff" ? "Your sign-off" : "Your review"}</p>
            <DecisionBar role={user?.role ?? ""} label={`${piece.campaign_title} ${piece.channel} post`} onDecide={setDeciding} />
          </>
        ) : editable ? (
          <>
            <p className="text-xs text-muted">{dirty ? "Unsaved changes" : over ? `Too long for ${rules.label}` : "Saved"}</p>
            <div className="flex flex-wrap gap-2">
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
        ) : (
          <p className="flex items-center gap-1.5 text-xs text-muted">
            <Lock className="h-3.5 w-3.5" /> {lockedNote(piece)}
          </p>
        )}
      </div>

      <details className="mt-4 border-t border-line pt-3">
        <summary className="cursor-pointer text-xs font-semibold text-muted hover:text-fg">
          history and comments ({piece.versions.length} versions, {piece.comments.filter((c) => !c.suggestion).length} comments)
        </summary>
        <div className="mt-3 space-y-3">
          <VersionHistory key={piece.current_version} versions={piece.versions} reviewed={piece.history.map((h) => h.version)} />
          {piece.comments.some((c) => !c.suggestion) && (
            <div>
              <p className="flex items-center gap-1.5 text-xs font-semibold text-muted">
                <MessageSquare className="h-3.5 w-3.5" /> reviewer comments
              </p>
              <ul className="mt-1.5 space-y-1.5">
                {piece.comments.filter((c) => !c.suggestion).map((c) => (
                  <li key={c.id} className="glass-strong rounded-2xl p-2.5 text-xs">
                    <span className="font-semibold">{handle(c.author)}</span> <span className="text-muted">on v{c.version}</span>
                    <p className="mt-0.5">{c.body}</p>
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      </details>
      <DecisionDialog post={deciding ? piece : null} kind={deciding} onClose={() => setDeciding(null)} />
    </motion.section>
  );
}

/** Why the post can't be changed right now, for someone who can't act on it. */
function lockedNote(piece: PieceDetail): string {
  switch (piece.status) {
    case "in_review":
      return `Waiting for an Approver since ${parseDate(piece.submitted_at).toLocaleString()}. Locked while it's in review.`;
    case "awaiting_signoff":
      return "Approved by an Approver; waiting for a Manager's sign-off.";
    case "approved":
      return "Signed off. It's ready to schedule.";
    case "scheduled":
      return "Scheduled to publish.";
    case "published":
      return "Published.";
    default:
      return "Only the campaign's Creator or a Manager can edit this post.";
  }
}

function ToolButton({ label, onClick, children }: { label: string; onClick: () => void; children: React.ReactNode }) {
  return (
    <button type="button" aria-label={label} title={label} onClick={onClick} className="rounded-lg p-1.5 text-muted hover:bg-haze hover:text-fg">
      {children}
    </button>
  );
}

/**
 * A post the Manager dropped is frozen. A Manager can still read it; a Creator or Approver sees only that it was
 * dropped and why. Every button is there but switched off, so nobody wonders where they went.
 */
function DroppedPost({ piece, brand }: { piece: PieceDetail; brand: string }) {
  const { user } = useAuth();
  const isManager = user?.role === "manager";
  const drop = [...piece.history].reverse().find((h) => h.action === "reject");
  const off = "This post was dropped";
  return (
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="glass min-w-0 rounded-3xl p-5" aria-label={`${piece.channel} post, dropped`}>
      <div className="flex flex-wrap items-center gap-1.5">
        <Badge tone={piece.channel} />
        <Badge tone="rejected" />
      </div>
      <div className="mt-3 flex items-start gap-3 rounded-2xl border-2 border-bubble/50 bg-bubble-50 p-4">
        <XCircle className="mt-0.5 h-6 w-6 shrink-0 text-bubble-700" />
        <div className="min-w-0 text-sm">
          <p className="font-display text-lg font-bold text-bubble-700">This post was dropped</p>
          {drop && (
            <>
              <p className="mt-0.5">
                {handle(drop.by)} dropped it on v{drop.version}: “{drop.reason}”
              </p>
            </>
          )}
          <p className="mt-1 text-xs text-muted">
            It's final: it can't be edited, sent again or reviewed.
            {isManager ? " You can still read it below." : " Only a Manager can open it now."}
          </p>
        </div>
      </div>

      <div className="relative mt-4">
        {isManager ? (
          <div className="opacity-80">
            <ChannelPreview channel={piece.channel} body={piece.body} brand={brand} />
          </div>
        ) : (
          // A placeholder, not the post: the text isn't shown to anyone but a Manager.
          <div aria-hidden className="space-y-2 rounded-2xl border-2 border-line bg-card p-4">
            {[92, 80, 86, 60].map((w) => (
              <div key={w} className="h-3 rounded-full bg-haze" style={{ width: `${w}%` }} />
            ))}
            <div className="absolute inset-0 flex items-center justify-center">
              <span className="flex items-center gap-1.5 rounded-full border-2 border-fg bg-card px-3 py-1 text-xs font-semibold shadow-pop-sm">
                <Lock className="h-3.5 w-3.5" /> locked
              </span>
            </div>
          </div>
        )}
      </div>

      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 rounded-2xl border-2 border-line bg-card p-3">
        <p className="flex items-center gap-1.5 text-xs text-muted">
          <Lock className="h-3.5 w-3.5" /> Nothing more can happen to this post.
        </p>
        <div className="flex flex-wrap gap-2">
          <Button size="sm" variant="outline" disabled title={off}>
            <Wand2 className="h-3.5 w-3.5" /> write with AI
          </Button>
          <Button size="sm" variant="outline" disabled title={off}>
            <Save className="h-3.5 w-3.5" /> save
          </Button>
          <Button size="sm" disabled title={off}>
            <Send className="h-3.5 w-3.5" /> send for review
          </Button>
        </div>
      </div>
    </motion.section>
  );
}
