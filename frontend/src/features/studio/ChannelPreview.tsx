import { motion } from "motion/react";
import { Bookmark, Globe2, Heart, MessageCircle, MoreHorizontal, Repeat2, Send, Share2, ThumbsUp } from "lucide-react";
import { Badge } from "../../components/ui/badge";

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

const shell = "overflow-hidden rounded-3xl border-2 border-line bg-white transition-shadow hover:shadow-soft";

export function ChannelPreview({ channel, body, title }: { channel: string; body: string; title?: string }) {
  const heading = body.match(/^# (.*)$/m)?.[1] || title || "Untitled story";
  if (channel === "blog") {
    return (
      <article className={shell}>
        <div className="h-28 bg-gradient-to-br from-tang via-bubble to-grape" />
        <div className="px-6 pb-6">
          <h4 className="-mt-7 inline-block rounded-2xl border-2 border-ink bg-white px-4 py-2 font-display text-2xl font-bold leading-tight shadow-pop-sm">{heading}</h4>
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
        <Actions items={[[ThumbsUp, "Like"], [MessageCircle, "Comment"], [Share2, "Share"]]} />
      </div>
    );
  }
  return (
    <div className={`mx-auto max-w-sm ${shell}`}>
      <div className="flex items-center gap-2 px-3 py-2.5">
        <div className="rounded-full bg-gradient-to-tr from-tang via-bubble to-grape p-[2px]">
          <div className="h-7 w-7 rounded-full border-2 border-white bg-lime" />
        </div>
        <p className="text-sm font-bold">vibe.studio</p>
        <MoreHorizontal className="ml-auto h-5 w-5" />
      </div>
      <div className="relative flex aspect-square items-center justify-center overflow-hidden bg-gradient-to-br from-grape via-bubble to-tang px-8 text-center">
        <motion.div
          className="absolute h-56 w-56 rounded-full bg-lime/30 blur-2xl"
          animate={{ scale: [1, 1.2, 1] }}
          transition={{ duration: 6, repeat: Infinity, ease: "easeInOut" }}
        />
        <p className="relative whitespace-pre-wrap font-display text-2xl font-bold leading-snug text-white line-clamp-6 drop-shadow">{body.split("\n")[0]}</p>
      </div>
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
        <span key={label} className="flex items-center gap-1.5 rounded-full px-2 py-1 hover:bg-haze hover:text-ink">
          <Icon className="h-4 w-4" /> {label}
        </span>
      ))}
    </div>
  );
}

export function ChannelBadge({ channel }: { channel: string }) {
  return <Badge tone={channel} />;
}
