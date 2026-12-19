import { useRef, useState } from "react";
import { motion } from "motion/react";
import { AlertTriangle, AtSign, Bold, CheckCircle2, Hash, ImageIcon, Lock, MessageSquare, Save, Send, Smile, Sparkles, Type, Wand2, XCircle } from "lucide-react";
import { bold, hasMarkdown, isBold, socialText, unbold } from "./boldText";
import { AiBox, useAiDraft } from "./AiBox";
import { ImageBox, type ImageLook } from "./ImageBox";
import { useImageUrl, useLogoUrl } from "./useImageUrl";
import { PostView } from "../review/PostView";
import { Dialog } from "../../components/ui/dialog";
import { Badge } from "../../components/ui/badge";
import { Button } from "../../components/ui/button";
import { ErrorNote } from "../../components/ui/error";
import { errMsg } from "../../lib/api";
import { ChannelPreview, fitWidth } from "./ChannelPreview";
import { VersionHistory } from "./VersionHistory";
import { CHANNEL_RULES, QUICK_EMOJI, wordCount } from "./channelRules";
import { EDITABLE, editPiece, submitPiece, type CampaignDetail, type PieceDetail } from "./api";
import { PublishScheduler } from "../calendar/PublishScheduler";
import { usePieceAction } from "./usePieceAction";
import { useAuth } from "../../lib/auth-context";
import { Suggestions } from "../review/Suggestions";
import { handle } from "../../lib/handle";

/** Which half of a post the middle of the studio shows: its words or its picture. */
export type WorkMode = "text" | "image";

/** One post's workspace: the text or the image in the middle, the live preview and the send button beside it. */
export function PieceEditor({
  piece,
  campaignId,
  canEdit,
  look,
  mode,
  onMode,
}: {
  piece: PieceDetail;
  campaign?: CampaignDetail;
  campaignId: string;
  canEdit: boolean;
  brand?: string;
  look: ImageLook;
  mode: WorkMode;
  onMode: (mode: WorkMode) => void;
}) {
  if (piece.status === "rejected") return <DroppedPost piece={piece} brand={look.brand} />;
  // Someone who can't change the post right now (an Approver, or the Creator while it's in review) reads it
  // the same way as on its own page: the post in the middle, the critic and history beside it.
  if (!(canEdit && EDITABLE.includes(piece.status)))
    return (
      <section className="glass no-scrollbar min-w-0 space-y-4 rounded-3xl p-5 lg:h-full lg:overflow-y-auto">
        <PostView postId={piece.id} />
        <PublishScheduler
          pieceId={piece.id}
          campaignId={campaignId}
          channel={piece.channel}
          status={piece.status}
          scheduledAt={piece.scheduled_at}
          publishTargets={piece.publish_targets}
        />
      </section>
    );
  return <PostWorkspace piece={piece} campaignId={campaignId} look={look} mode={mode} onMode={onMode} />;
}

/** The Creator's workspace for a post they can still change. */
function PostWorkspace({ piece, campaignId, look, mode, onMode }: {
  piece: PieceDetail;
  campaignId: string;
  look: ImageLook;
  mode: WorkMode;
  onMode: (mode: WorkMode) => void;
}) {
  const brand = look.brand;
  const imageUrl = useImageUrl(piece.image);
  const logo = useLogoUrl(look.logoUrl);
  const rules = CHANNEL_RULES[piece.channel];
  const area = useRef<HTMLTextAreaElement>(null);
  const [confirming, setConfirming] = useState(false); // the final-look check before sending
  const [draft, setDraft] = useState(piece.body);
  const [seen, setSeen] = useState(piece.current_version);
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
    <motion.section
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      // On a wide screen each column scrolls by itself; a bit narrower, the preview sits under the editor.
      className="no-scrollbar grid min-h-0 min-w-0 items-start gap-5 lg:h-full lg:overflow-y-auto xl:grid-cols-[minmax(0,1fr)_340px] xl:grid-rows-[minmax(0,1fr)] xl:items-stretch xl:overflow-visible"
      aria-label={`${piece.channel} post`}
    >
      {/* The middle: the post's words or its picture, one at a time, so nothing needs scrolling back and forth. */}
      <div className="glass no-scrollbar min-w-0 rounded-3xl p-5 xl:overflow-y-auto">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-1.5">
            <Badge tone={piece.channel} />
            <Badge tone={piece.status} />
            <span className="text-[11px] font-bold text-muted">v{piece.current_version}</span>
          </div>
          <ModeSwitch mode={mode} onMode={onMode} hasImage={!!piece.image} />
        </div>

        {sentBack && (
          <div className="mt-3 flex flex-wrap items-start justify-between gap-3 rounded-2xl border border-tang/40 bg-tang-50 p-3 text-sm">
            <div className="min-w-0">
              <p className="font-semibold text-tang-700">Sent back by {handle(lastDecision.by)} on v{lastDecision.version}</p>
              <p className="mt-0.5">“{lastDecision.reason}”</p>
              <p className="mt-1 text-xs text-muted">Change it and send it again; it goes back to {handle(lastDecision.by)}.</p>
            </div>
            <Button size="sm" variant="outline" disabled={busy || dirty} loading={ai.isPending} onClick={() => ai.mutate(lastDecision.reason)}>
              <Sparkles className="h-3.5 w-3.5" /> apply the note with AI
            </Button>
          </div>
        )}

        {mode === "text" ? (
          <div className="mt-4">
            <div className="overflow-hidden rounded-2xl border-2 border-fg bg-card">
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
              <textarea
                ref={area}
                aria-label={`${piece.channel} post text`}
                value={draft}
                onChange={(e) => setDraft(e.target.value)}
                readOnly={ai.isPending}
                rows={piece.channel === "blog" ? 14 : 9}
                className="block w-full resize-y bg-transparent px-4 py-3 text-[15px] leading-relaxed outline-none"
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
            {piece.channel !== "blog" && hasMarkdown(draft) && (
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

            <AiBox
              piece={piece}
              campaignId={campaignId}
              ai={ai}
              disabled={dirty || save.isPending || submit.isPending}
              disabledReason={dirty ? "Save your edit first, so the AI works from it." : undefined}
            />

            {piece.comments.some((c) => c.suggestion) && (
              <div className="mt-4">
                <Suggestions postId={piece.id} body={piece.body} comments={piece.comments} canApply />
              </div>
            )}
          </div>
        ) : (
          <ImageBox piece={piece} campaignId={campaignId} look={look} />
        )}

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
      </div>

      {/* The right: what to do with the post, then how it will look. It stays put while the middle scrolls. */}
      <aside className="no-scrollbar min-w-0 space-y-3 xl:overflow-y-auto">
        <ErrorNote message={error ? errMsg(error) : undefined} />
        <div className="flex flex-wrap items-center justify-between gap-2 rounded-2xl border-2 border-fg bg-card p-3 shadow-pop-sm">
          <p className="text-xs text-muted">{dirty ? "Unsaved changes" : over ? `Too long for ${rules.label}` : "Saved"}</p>
          <div className="flex flex-wrap gap-2">
            {dirty && (
              <Button size="sm" variant="outline" loading={save.isPending} disabled={busy} onClick={() => save.mutate(draft)}>
                <Save className="h-3.5 w-3.5" /> save as v{piece.current_version + 1}
              </Button>
            )}
            {/* Always on: it opens the final look first, and saves an unsaved edit as part of sending. */}
            <Button size="sm" disabled={busy} onClick={() => setConfirming(true)} data-tour="send-review">
              <Send className="h-3.5 w-3.5" /> {piece.status === "draft" ? "send for review" : "send back for review"}
            </Button>
          </div>
        </div>
        <p className="eyebrow">Preview as {rules.label}</p>
        <div className="mx-auto max-w-full" style={{ width: fitWidth(piece.channel, "100dvh - 290px") }}>
          <ChannelPreview channel={piece.channel} body={draft} brand={brand} image={imageUrl} imageUrl={piece.image_url} logo={logo} color={look.palette[0]} />
        </div>
        <PublishScheduler
          pieceId={piece.id}
          campaignId={campaignId}
          channel={piece.channel}
          status={piece.status}
          scheduledAt={piece.scheduled_at}
          publishTargets={piece.publish_targets}
        />
      </aside>
      <SendDialog
        open={confirming}
        onClose={() => setConfirming(false)}
        piece={piece}
        draft={draft}
        dirty={dirty}
        preview={<ChannelPreview channel={piece.channel} body={draft} brand={brand} image={imageUrl} logo={logo} color={look.palette[0]} />}
        sending={save.isPending || submit.isPending}
        onSend={async () => {
          if (dirty) await save.mutateAsync(draft);
          await submit.mutateAsync(undefined);
          setConfirming(false);
        }}
      />
    </motion.section>
  );
}

/**
 * The last look before a post goes to review: the post exactly as the network will show it, and what's worth
 * checking. An unsaved edit is saved as the next version as part of sending, so the button is never stuck.
 */
function SendDialog({
  open,
  onClose,
  piece,
  draft,
  dirty,
  preview,
  sending,
  onSend,
}: {
  open: boolean;
  onClose: () => void;
  piece: PieceDetail;
  draft: string;
  dirty: boolean;
  preview: React.ReactNode;
  sending: boolean;
  onSend: () => Promise<void>;
}) {
  const rules = CHANNEL_RULES[piece.channel];
  const over = rules.limit !== null && draft.length > rules.limit;
  const [error, setError] = useState<unknown>(null);
  const checks: { ok: boolean; text: string }[] = [
    { ok: !over, text: over ? `${draft.length} characters; ${rules.label} allows ${rules.limit}` : `${wordCount(draft)} words, fits ${rules.label}` },
    { ok: !!piece.image || piece.channel === "blog", text: piece.image ? "Has an image" : piece.channel === "blog" ? "No header image (optional for a blog)" : "No image yet" },
    { ok: dirty || piece.flags.length === 0, text: dirty ? "The brand check runs again on the new version" : piece.flags.length ? piece.flags.map((f) => f.message).join("; ") : "Matches the brand kit" },
  ];
  return (
    <Dialog open={open} onClose={onClose} title={`Send this ${rules.label} post for review?`} icon={<Send className="h-5 w-5" />} wide>
      <p className="mb-4 text-sm text-muted">This is how it will look on {rules.label}. Once sent, it's locked until a reviewer decides.</p>
      <div className="grid items-start gap-6 md:grid-cols-[auto_minmax(240px,1fr)]">
        {/* Sized so the whole post fits in the window, the way a feed fits it to the screen */}
        <div className="mx-auto max-w-full" style={{ width: fitWidth(piece.channel, "90vh - 130px") }}>
          {preview}
        </div>
        <div className="flex flex-col gap-4">
          <ul className="space-y-2 text-sm">
            {checks.map((c) => (
              <li key={c.text} className={`flex items-start gap-2 font-medium ${c.ok ? "text-lime-800 dark:text-lime" : "text-tang"}`}>
                {c.ok ? <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" /> : <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />} {c.text}
              </li>
            ))}
            {dirty && (
              <li className="flex items-start gap-2 font-medium text-sky-700 dark:text-sky">
                <Save className="mt-0.5 h-4 w-4 shrink-0" /> Your unsaved edit is saved as v{piece.current_version + 1} first
              </li>
            )}
          </ul>
          <ErrorNote message={error ? errMsg(error) : undefined} />
          <div className="flex flex-wrap gap-2">
            <Button
              variant="lime"
              loading={sending}
              onClick={() => {
                setError(null);
                onSend().catch(setError);
              }}
            >
              <Send className="h-4 w-4" /> send for review
            </Button>
            <Button variant="ghost" onClick={onClose} disabled={sending}>
              keep editing
            </Button>
          </div>
        </div>
      </div>
    </Dialog>
  );
}

/** The small Text | Image switch: the middle shows the post's words or its picture. */
function ModeSwitch({ mode, onMode, hasImage }: { mode: WorkMode; onMode: (mode: WorkMode) => void; hasImage: boolean }) {
  const modes: { id: WorkMode; label: string; icon: typeof Type }[] = [
    { id: "text", label: "Text", icon: Type },
    { id: "image", label: "Image", icon: ImageIcon },
  ];
  return (
    <div role="tablist" aria-label="Work on" data-tour="work-on" className="inline-flex rounded-full border-2 border-fg bg-card p-0.5">
      {modes.map(({ id, label, icon: Icon }) => (
        <button
          key={id}
          role="tab"
          aria-selected={mode === id}
          onClick={() => onMode(id)}
          className={`flex items-center gap-1.5 rounded-full px-3 py-1 text-xs font-semibold transition ${mode === id ? "bg-fg text-card" : "text-muted hover:text-fg"}`}
        >
          <Icon className="h-3.5 w-3.5" /> {label}
          {id === "image" && !hasImage && <span className="h-1.5 w-1.5 rounded-full bg-tang" aria-label="no image yet" />}
        </button>
      ))}
    </div>
  );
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
    <motion.section initial={{ opacity: 0, y: 8 }} animate={{ opacity: 1, y: 0 }} className="glass no-scrollbar min-w-0 rounded-3xl p-5 lg:h-full lg:overflow-y-auto" aria-label={`${piece.channel} post, dropped`}>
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
