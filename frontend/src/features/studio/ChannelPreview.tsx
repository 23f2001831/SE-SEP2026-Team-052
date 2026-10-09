import { Badge } from "../../components/ui/badge";

export function ChannelPreview({ channel, body, title }: { channel: string; body: string; title?: string }) {
  if (channel === "blog") {
    return (
      <article className="overflow-hidden rounded-lg border border-line bg-white">
        <div className="border-b border-line px-5 py-3 text-[11px] font-semibold uppercase tracking-[0.16em] text-muted">
          Blog · Article
        </div>
        <div className="px-5 py-4">
          <h4 className="font-display text-2xl leading-tight">{title || "Untitled story"}</h4>
          <p className="mt-1 text-xs text-muted">By Studio · 6 min read</p>
          <div className="prose-sm mt-3 whitespace-pre-wrap text-sm leading-relaxed text-ink">{body}</div>
        </div>
      </article>
    );
  }
  if (channel === "linkedin") {
    return (
      <div className="overflow-hidden rounded-lg border border-line bg-white">
        <div className="flex items-center gap-3 border-b border-line px-4 py-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-ink font-display text-sm text-paper">S</div>
          <div>
            <p className="text-sm font-semibold">Studio Page <span className="font-normal text-muted">· 1st</span></p>
            <p className="text-xs text-muted">B2B insights · 2h</p>
          </div>
        </div>
        <div className="whitespace-pre-wrap px-4 py-3 text-sm leading-relaxed">{body}</div>
        <div className="flex gap-4 border-t border-line px-4 py-2 text-xs text-muted">
          <span>Like</span><span>Comment</span><span>Repost</span><span>Send</span>
        </div>
      </div>
    );
  }
  if (channel === "facebook") {
    return (
      <div className="overflow-hidden rounded-lg border border-line bg-white">
        <div className="flex items-center gap-3 px-4 py-3">
          <div className="flex h-9 w-9 items-center justify-center rounded-full bg-accent text-sm font-bold text-white">S</div>
          <div>
            <p className="text-sm font-semibold">Studio</p>
            <p className="text-xs text-muted">Sponsored · 4h</p>
          </div>
        </div>
        <div className="whitespace-pre-wrap px-4 pb-3 text-sm leading-relaxed">{body}</div>
        <div className="flex justify-around border-t border-line py-2 text-xs font-medium text-muted">
          <span>Like</span><span>Comment</span><span>Share</span>
        </div>
      </div>
    );
  }
  return (
    <div className="mx-auto max-w-sm overflow-hidden rounded-lg border border-line bg-white">
      <div className="flex items-center gap-2 px-3 py-2">
        <div className="h-7 w-7 rounded-full bg-ember" />
        <p className="text-sm font-semibold">studio <span className="font-normal text-muted">· Original</span></p>
      </div>
      <div className="flex aspect-square items-center justify-center bg-paper px-6 text-center">
        <p className="whitespace-pre-wrap font-display text-lg italic leading-snug line-clamp-6">{body.slice(0, 220)}</p>
      </div>
      <div className="px-3 py-2 text-sm">
        <p className="font-semibold">128 likes</p>
        <p className="whitespace-pre-wrap text-[13px] leading-snug"><span className="font-semibold">studio </span>{body.slice(0, 300)}</p>
      </div>
    </div>
  );
}

export function ChannelBadge({ channel }: { channel: string }) {
  return <Badge tone={channel}>{channel}</Badge>;
}
