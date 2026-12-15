import { useState } from "react";
import { Heart, MessageCircle, Repeat2, Send, ThumbsUp } from "lucide-react";
import type { Channel } from "./api";
import { CHANNEL_RULES } from "./channelRules";
import { useImageSrc } from "./useImageSrc";

/** A rough mock of how the post will look on the channel. Not pixel-exact; it's there to judge length and line breaks. */
export function ChannelPreview({ channel, body, brand, imageUrl }: { channel: Channel; body: string; brand: string; imageUrl?: string | null }) {
  const [more, setMore] = useState(false);
  const imgSrc = useImageSrc(imageUrl);
  const name = brand || "Your brand";
  const initial = name[0]?.toUpperCase() ?? "B";
  if (channel === "blog") {
    const [first, ...rest] = body.split("\n");
    return (
      <article className="rounded-2xl border-2 border-line bg-card p-4">
        <p className="eyebrow">{name} blog</p>
        <h3 className="mt-1 font-display text-lg font-bold">{first.replace(/^#\s*/, "")}</h3>
        <div className="mt-2 space-y-2 text-sm text-fg/90">
          {rest
            .join("\n")
            .split(/\n{2,}/)
            .filter(Boolean)
            .map((para, i) =>
              para.startsWith("## ") ? (
                <h4 key={i} className="font-bold">
                  {para.slice(3)}
                </h4>
              ) : (
                <p key={i} className="whitespace-pre-wrap">
                  {/* A blog page renders Markdown bold, so the preview does too. */}
                  {para.split(/\*\*(.+?)\*\*/g).map((part, j) => (j % 2 ? <strong key={j}>{part}</strong> : part))}
                </p>
              )
            )}
        </div>
      </article>
    );
  }
  const header = (
    <div className="flex items-center gap-2">
      <span className="flex h-8 w-8 items-center justify-center rounded-full bg-fg text-xs font-bold text-card">{initial}</span>
      <div className="leading-tight">
        <p className="text-sm font-semibold">{name}</p>
        <p className="text-[11px] text-muted">{channel === "linkedin" ? "Company · now" : "Sponsored · now"}</p>
      </div>
    </div>
  );
  // Cut the post where the channel does, with its own "…see more", so the first lines can be judged.
  const { fold, foldLabel } = CHANNEL_RULES[channel];
  const folded = fold !== null && !more && body.length > fold;
  const shown = folded ? body.slice(0, fold).trimEnd() : body;
  const text = (
    <p className="mt-2 whitespace-pre-wrap text-sm">
      {shown.split(/(#\w+)/g).map((part, i) =>
        part.startsWith("#") ? (
          <span key={i} className="font-semibold text-sky-700 dark:text-sky">
            {part}
          </span>
        ) : (
          part
        )
      )}
      {folded && (
        <button type="button" onClick={() => setMore(true)} className="font-semibold text-muted hover:text-fg">
          {foldLabel}
        </button>
      )}
    </p>
  );
  if (channel === "instagram") {
    return (
      <article className="overflow-hidden rounded-2xl border-2 border-line bg-card">
        <div className="p-3">{header}</div>
        {imgSrc ? (
          <img src={imgSrc} alt="Instagram preview" className="aspect-square w-full bg-black/5 object-cover" />
        ) : (
          <div className="flex aspect-[4/3] items-center justify-center bg-gradient-to-br from-tang-50 via-bubble-50 to-sky-50 text-xs font-semibold text-muted">
            image goes here
          </div>
        )}
        <div className="p-3">
          <div className="flex gap-3 text-muted">
            <Heart className="h-4 w-4" /> <MessageCircle className="h-4 w-4" /> <Send className="h-4 w-4" />
          </div>
          {text}
        </div>
      </article>
    );
  }
  return (
    <article className="rounded-2xl border-2 border-line bg-card p-3">
      {header}
      {text}
      {imgSrc && (
        <img src={imgSrc} alt={`${channel} preview`} className="mt-3 max-h-56 w-full rounded-xl border border-line object-cover" />
      )}
      <div className="mt-3 flex gap-4 border-t border-line pt-2 text-xs font-semibold text-muted">
        <span className="flex items-center gap-1">
          <ThumbsUp className="h-3.5 w-3.5" /> Like
        </span>
        <span className="flex items-center gap-1">
          <MessageCircle className="h-3.5 w-3.5" /> Comment
        </span>
        <span className="flex items-center gap-1">
          <Repeat2 className="h-3.5 w-3.5" /> Share
        </span>
      </div>
    </article>
  );
}
