import { Bookmark, Globe2, Heart, MessageCircle, MoreHorizontal, Repeat2, Send, Share2, ThumbsUp } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import type { Visual } from "../../lib/api";
import { VisualCard } from "./VisualCard";

/** Tiny markdown-ish renderer: "# " title, "## " heading, "- " bullets. */
function Rich({ body }: { body: string }) {
  const lines = body.split("\n");
  return (
    <div className="space-y-2 text-sm leading-relaxed">
      {lines.map((l, i) => {
        if (l.startsWith("# ")) return null;
        if (l.startsWith("## ")) return <h5 key={i} className="pt-2 font-display text-base font-bold">{l.slice(3)}</h5>;
        if (l.startsWith("- ")) return <p key={i} className="flex gap-2 pl-1"><span className="mt-2 h-1.5 w-1.5 shrink-0 rounded-full bg-tang" />{l.slice(2)}</p>;
        if (!l.trim()) return null;
        return <p key={i}>{l}</p>;
      })}
    </div>
  );
}

const shell = "overflow-hidden rounded-3xl border-2 border-line bg-card transition-shadow hover:shadow-soft";

export function ChannelPreview({ channel, body, title, visual }: { channel: string; body: string; title?: string; visual?: Partial<Visual> | null }) {
  const v = visual ?? { gradient: 0, text: body.split("\n").find((l) => l.trim())?.replace(/^#+\s*/, "") || "" };
  const heading = body.match(/^# (.*)$/m)?.[1] || title || "Untitled story";
  if (channel === "blog") {
    return (
      <article className={shell}>
        <VisualCard visual={v} aspect="aspect-[3/1]" size="text-xl" />
        <div className="px-6 pb-6">
          <h4 className="-mt-7 inline-block rounded-2xl border-2 border-fg bg-card px-4 py-2 font-display text-2xl font-bold leading-tight shadow-pop-sm">{heading}</h4>
          <p className="mt-3 text-xs font-semibold text-muted">by vibe.studio · 4 min read</p>
          <div className="mt-3"><Rich body={body} /></div>
        </div>
      </article>
    );
  }
  if (channel === "linkedin") {
    return (
      <div className={shell}>
        <div className="flex items-center gap-3 px-4 py-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-full bg-gradient-to-br from-sky to-grape font-display text-sm font-bold text-white">vs</div>
          <div className="flex-1">
            <p className="text-sm font-bold">vibe.studio <span className="font-normal text-muted">· 1st</span></p>
            <p className="flex items-center gap-1 text-xs text-muted">Content that slaps · 2h · <Globe2 className="h-3 w-3" /></p>
          </div>
          <MoreHorizontal className="h-5 w-5 text-muted" />
        </div>
        <div className="whitespace-pre-wrap px-4 pb-3 text-sm leading-relaxed">{body}</div>
        <VisualCard visual={v} aspect="aspect-[1.91/1]" size="text-xl" />
        <Actions items={[[ThumbsUp, "Like"], [MessageCircle, "Comment"], [Repeat2, "Repost"], [Send, "Send"]]} />
      </div>
    );
  }
  if (channel === "facebook") {
    return (
      <div className={shell}>
        <div className="flex items-center gap-3 px-4 py-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-full bg-grape font-display text-sm font-bold text-lime">vs</div>
          <div>
            <p className="text-sm font-bold">vibe.studio</p>
            <p className="text-xs text-muted">Sponsored · 4h</p>
          </div>
        </div>
        <div className="whitespace-pre-wrap px-4 pb-3 text-sm leading-relaxed">{body}</div>
        <VisualCard visual={v} aspect="aspect-[1.91/1]" size="text-xl" />
        <Actions items={[[ThumbsUp, "Like"], [MessageCircle, "Comment"], [Share2, "Share"]]} />
      </div>
    );
  }
  if (channel === "x") {
    const len = body.length;
    return (
      <div className={`${shell} p-4`}>
        <div className="flex gap-3">
          <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-ink font-display text-sm font-bold text-lime">vs</div>
          <div className="min-w-0 flex-1">
            <p className="text-sm"><b>vibe.studio</b> <span className="text-muted">@vibestudio · 1m</span></p>
            <p className="mt-1 whitespace-pre-wrap text-[15px] leading-snug">{body}</p>
            <div className="mt-3 overflow-hidden rounded-2xl border-2 border-line">
              <VisualCard visual={v} aspect="aspect-[16/9]" size="text-xl" />
            </div>
            <div className="mt-2 flex items-center justify-between text-xs text-muted">
              <span className="flex gap-5"><MessageCircle className="h-4 w-4" /><Repeat2 className="h-4 w-4" /><Heart className="h-4 w-4" /><Share2 className="h-4 w-4" /></span>
              <span className={len > 280 ? "font-bold text-bubble" : ""}>{len}/280</span>
            </div>
          </div>
        </div>
      </div>
    );
  }
  if (channel === "email") {
    const lines = body.split("\n");
    const subjIdx = lines.findIndex((l) => /^subject:/i.test(l.trim()));
    const subject = subjIdx >= 0 ? lines[subjIdx].replace(/^subject:\s*/i, "") : title || "Newsletter";
    const rest = subjIdx >= 0 ? lines.filter((_, i) => i !== subjIdx).join("\n").trim() : body;
    return (
      <div className={shell}>
        <div className="space-y-1 border-b-2 border-line px-5 py-3 text-xs">
          <p><span className="text-muted">From</span> <b>vibe.studio</b> &lt;hello@vibe.studio&gt;</p>
          <p className="text-sm"><span className="text-xs text-muted">Subject</span> <b>{subject}</b></p>
        </div>
        <VisualCard visual={v} aspect="aspect-[3/1]" size="text-xl" />
        <div className="whitespace-pre-wrap px-5 py-4 text-sm leading-relaxed">{rest}</div>
      </div>
    );
  }
  return (
    <div className={`mx-auto max-w-sm ${shell}`}>
      <div className="flex items-center gap-2 px-3 py-2.5">
        <div className="rounded-full bg-gradient-to-tr from-tang via-bubble to-grape p-[2px]">
          <div className="h-7 w-7 rounded-full border-2 border-card bg-lime" />
        </div>
        <p className="text-sm font-bold">vibe.studio</p>
        <MoreHorizontal className="ml-auto h-5 w-5" />
      </div>
      <VisualCard visual={v} />
      <div className="flex items-center gap-4 px-3 pt-2.5">
        <Heart className="h-6 w-6" /><MessageCircle className="h-6 w-6" /><Send className="h-6 w-6" /><Bookmark className="ml-auto h-6 w-6" />
      </div>
      <div className="px-3 pb-3 pt-1 text-sm">
        <p className="font-bold">1,284 likes</p>
        <p className="whitespace-pre-wrap text-[13px] leading-snug"><span className="font-bold">vibe.studio </span>{body.slice(0, 300)}</p>
      </div>
    </div>
  );
}

function Actions({ items }: { items: [typeof ThumbsUp, string][] }) {
  return (
    <div className="flex justify-around border-t-2 border-line py-2 text-xs font-semibold text-muted">
      {items.map(([Icon, label]) => (
        <span key={label} className="flex items-center gap-1.5 rounded-full px-2 py-1 hover:bg-haze hover:text-fg">
          <Icon className="h-4 w-4" /> {label}
        </span>
      ))}
    </div>
  );
}

export function ChannelBadge({ channel }: { channel: string }) {
  return <Badge tone={channel} />;
}
