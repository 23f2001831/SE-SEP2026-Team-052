import { useState } from "react";
import {
  Bookmark,
  Earth,
  Heart,
  MessageCircle,
  MoreHorizontal,
  Repeat2,
  Send,
  Share2,
  ThumbsUp,
} from "lucide-react";
import type { Channel } from "./api";
import { CHANNEL_RULES } from "./channelRules";
import { POST_SIZES } from "./imageArt";
import { feedRatio } from "./editor/sizes";
import { useImageSrc } from "./useImageSrc";

/**
 * How wide to draw a post so all of it (header, image, first lines, actions) fits in ``room`` of height,
 * like a feed sizes it to the screen. ``room`` is a CSS length, e.g. "100vh - 200px".
 */
export function fitWidth(channel: Channel, room: string): string {
  switch (channel) {
    case "instagram": // a square image plus about 240px of header, actions and a folded caption
      return `min(440px, calc(${room} - 240px))`;
    case "linkedin":
    case "facebook": // folded text above a wide image (1.91:1) plus about 300px of header, text and actions
      return `min(540px, calc((${room} - 300px) * 1.91))`;
    case "bluesky": // short text above a 16:9 image plus about 200px of header and actions
      return `min(520px, calc((${room} - 200px) * 16 / 9))`;
    default: // blog: a 16:9 header image plus about 260px of title, byline and opening lines
      return `min(520px, calc((${room} - 260px) * 16 / 9))`;
  }
}

/**
 * How the post will look in the feed: each network's own header, image crop, "…see more" fold and action row.
 * Not pixel-exact, but close enough to judge the first lines, the image and the length as a reader would.
 */
export function ChannelPreview({
  channel,
  body,
  brand,
  image,
  imageUrl,
  logo,
  color,
}: {
  channel: Channel;
  body: string;
  brand: string;
  image?: string; // the post's image as a URL an <img> can show
  imageUrl?: string | null; // fallback authenticated URL from PR #46
  logo?: string; // the brand kit's logo, used as the account picture
  color?: string; // the brand's first colour, for the account picture when there's no logo
}) {
  const [more, setMore] = useState(false);
  const imgSrc = useImageSrc(imageUrl);
  const resolvedImage = image ?? imgSrc ?? undefined;
  const name = brand || "Your brand";
  const handle = name.toLowerCase().replace(/[^a-z0-9]+/g, "");
  const [w, h] = POST_SIZES[channel];
  // The image in its own shape (a 4:5 portrait stays tall), within what the network's feed shows; until it
  // loads, the channel's usual shape.
  const [shape, setShape] = useState(w / h);
  const picture = resolvedImage ? (
    <img
      src={resolvedImage}
      alt="The post's image"
      className="block w-full object-cover"
      style={{ aspectRatio: shape }}
      onLoad={(e) => setShape(feedRatio(channel, e.currentTarget.naturalWidth, e.currentTarget.naturalHeight))}
    />
  ) : null;
  const avatar = (size: string, ring = false) => (
    <span className={`shrink-0 rounded-full ${ring ? "bg-gradient-to-tr from-tang via-bubble to-grape p-[2px]" : ""}`}>
      {logo ? (
        <img src={logo} alt="" className={`${size} rounded-full border border-line bg-white object-contain`} />
      ) : (
        <span
          className={`${size} flex items-center justify-center rounded-full text-xs font-bold text-white`}
          style={{ background: color || "#1f1b2e" }}
        >
          {name[0]?.toUpperCase() ?? "B"}
        </span>
      )}
    </span>
  );

  // The text, cut where the network cuts it, with hashtags and mentions in the network's link colour.
  const { fold, foldLabel } = CHANNEL_RULES[channel];
  const folded = fold !== null && !more && body.length > fold;
  const shown = folded ? body.slice(0, fold).trimEnd() : body;
  const linkColour = channel === "instagram" ? "text-[#00376B] dark:text-sky" : "text-[#0A66C2] dark:text-sky";
  const words = shown.split(/([#@][\w-]+)/g).map((part, i) =>
    /^[#@]\w/.test(part) ? (
      <span key={i} className={`font-semibold ${linkColour}`}>
        {part}
      </span>
    ) : (
      part
    )
  );
  // "…more" opens the whole text, the way the feed does; "less" folds it back so the preview fits again.
  const foldable = fold !== null && body.length > fold;
  const seeMore = foldable && (
    <button type="button" onClick={() => setMore(!more)} className="font-semibold text-muted hover:text-fg">
      {more ? " less" : foldLabel}
    </button>
  );

  if (channel === "blog") {
    const [first, ...rest] = body.split("\n");
    return (
      <article className="overflow-hidden rounded-2xl border border-line bg-card shadow-soft">
        {picture}
        <div className="p-5">
          <p className="eyebrow">{name} blog</p>
          <h3 className="mt-1 font-display text-xl font-bold leading-snug">{first.replace(/^#\s*/, "")}</h3>
          <p className="mt-1 flex items-center gap-2 text-[11px] text-muted">
            {avatar("h-5 w-5")} {name} · 4 min read
          </p>
          <div className="mt-3 space-y-2.5 text-sm leading-relaxed text-fg/90">
            {rest
              .join("\n")
              .split(/\n{2,}/)
              .filter(Boolean)
              .map((para, i) =>
                para.startsWith("## ") ? (
                  <h4 key={i} className="pt-1 font-display font-bold">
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
        </div>
      </article>
    );
  }

  if (channel === "instagram") {
    return (
      <article className="overflow-hidden rounded-2xl border border-line bg-card text-[13px] shadow-soft">
        <header className="flex items-center gap-2.5 px-3 py-2.5">
          {avatar("h-8 w-8", true)}
          <div className="min-w-0 flex-1 leading-tight">
            <p className="truncate font-semibold">{handle}</p>
            <p className="text-[11px] text-muted">Sponsored</p>
          </div>
          <MoreHorizontal className="h-4 w-4 text-muted" />
        </header>
        {picture ?? (
          <div className="flex aspect-square items-center justify-center bg-gradient-to-br from-tang-50 via-bubble-50 to-sky-50 text-xs font-semibold text-muted">
            no image yet
          </div>
        )}
        <div className="px-3 pb-3 pt-2.5">
          <div className="flex items-center gap-3.5">
            <Heart className="h-[22px] w-[22px]" /> <MessageCircle className="h-[22px] w-[22px]" /> <Send className="h-[22px] w-[22px]" />
            <Bookmark className="ml-auto h-[22px] w-[22px]" />
          </div>
          <p className="mt-2 font-semibold">1,248 likes</p>
          <p className="mt-1 whitespace-pre-wrap">
            <span className="font-semibold">{handle}</span> {words}
            {seeMore}
          </p>
          <p className="mt-1.5 text-muted">View all 36 comments</p>
          <p className="mt-1 text-[10px] uppercase tracking-wide text-muted">2 hours ago</p>
        </div>
      </article>
    );
  }

  if (channel === "bluesky") {
    return (
      <article className="flex gap-2.5 overflow-hidden rounded-2xl border border-line bg-card p-3 text-sm shadow-soft">
        {avatar("h-10 w-10")}
        <div className="min-w-0 flex-1">
          <p className="truncate leading-tight">
            <span className="font-semibold">{name}</span>{" "}
            <span className="text-muted">@{handle}.bsky.social · 2h</span>
          </p>
          <p className="mt-0.5 whitespace-pre-wrap leading-relaxed">{words}</p>
          {picture && <div className="mt-2 overflow-hidden rounded-xl border border-line">{picture}</div>}
          <div className="mt-2 flex max-w-xs justify-between text-xs text-muted">
            <span className="flex items-center gap-1"><MessageCircle className="h-4 w-4" /> 12</span>
            <span className="flex items-center gap-1"><Repeat2 className="h-4 w-4" /> 8</span>
            <span className="flex items-center gap-1"><Heart className="h-4 w-4" /> 96</span>
            <MoreHorizontal className="h-4 w-4" />
          </div>
        </div>
      </article>
    );
  }

  const linkedin = channel === "linkedin";
  return (
    <article className="overflow-hidden rounded-2xl border border-line bg-card text-sm shadow-soft">
      <header className="flex items-start gap-2.5 px-4 pt-3">
        {avatar("h-11 w-11")}
        <div className="min-w-0 flex-1 leading-tight">
          <p className="truncate font-semibold">{name}</p>
          <p className="text-[11px] text-muted">{linkedin ? "12,480 followers" : "Sponsored"}</p>
          <p className="flex items-center gap-1 text-[11px] text-muted">
            {linkedin ? "Promoted" : "2h"} · <Earth className="h-3 w-3" />
          </p>
        </div>
        <MoreHorizontal className="h-5 w-5 text-muted" />
      </header>
      <p className="whitespace-pre-wrap px-4 pt-2.5 leading-relaxed">
        {words}
        {seeMore}
      </p>
      {picture && <div className="mt-3">{picture}</div>}
      <div className="mx-4 flex items-center justify-between border-b border-line py-2 text-[11px] text-muted">
        <span className="flex items-center gap-1">
          <span className="flex -space-x-1">
            <span className="flex h-4 w-4 items-center justify-center rounded-full bg-[#1877F2] text-white">
              <ThumbsUp className="h-2.5 w-2.5" />
            </span>
            <span className="flex h-4 w-4 items-center justify-center rounded-full bg-bubble text-white">
              <Heart className="h-2.5 w-2.5" />
            </span>
          </span>
          {linkedin ? "214" : "86"}
        </span>
        <span>{linkedin ? "18 comments · 7 reposts" : "12 comments · 4 shares"}</span>
      </div>
      <div className={`grid px-2 py-1 text-xs font-semibold text-muted ${linkedin ? "grid-cols-4" : "grid-cols-3"}`}>
        {(linkedin
          ? [[ThumbsUp, "Like"], [MessageCircle, "Comment"], [Repeat2, "Repost"], [Send, "Send"]]
          : [[ThumbsUp, "Like"], [MessageCircle, "Comment"], [Share2, "Share"]]
        ).map(([Icon, label]) => {
          const I = Icon as typeof ThumbsUp;
          return (
            <span key={label as string} className="flex items-center justify-center gap-1.5 rounded-lg py-2">
              <I className="h-4 w-4" /> {label as string}
            </span>
          );
        })}
      </div>
    </article>
  );
}
