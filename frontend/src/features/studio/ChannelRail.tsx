import { Lock } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import type { PieceDetail } from "./api";

/** The campaign's posts, one row each. Dropped posts sit at the bottom, locked. */
export function ChannelRail({ pieces, activeId, onPick }: { pieces: PieceDetail[]; activeId?: string; onPick: (id: string) => void }) {
  const ordered = [...pieces.filter((p) => p.status !== "rejected"), ...pieces.filter((p) => p.status === "rejected")];
  return (
    <nav aria-label="Posts" className="glass self-start rounded-3xl p-2 lg:sticky lg:top-24">
      <p className="eyebrow px-2 pb-1.5 pt-1">Posts</p>
      <div role="tablist" aria-label="channel" aria-orientation="vertical" className="flex gap-1 overflow-x-auto lg:flex-col">
        {ordered.map((p) => {
          const on = String(activeId) === String(p.id);
          const dropped = p.status === "rejected";
          return (
            <button
              key={p.id}
              role="tab"
              aria-selected={on}
              onClick={() => onPick(p.id)}
              className={`shrink-0 rounded-2xl px-3 py-2 text-left transition ${on ? "bg-card shadow-soft" : "hover:bg-card/60"} ${dropped ? "opacity-70" : ""}`}
            >
              <span className="flex items-center justify-between gap-2">
                <Badge tone={p.channel} />
                {dropped ? <Lock className="h-3.5 w-3.5 text-bubble-700" aria-label="locked" /> : <span className="text-[11px] font-bold text-muted">v{p.current_version}</span>}
              </span>
              <span className="mt-1 block">
                <Badge tone={p.status} />
              </span>
            </button>
          );
        })}
      </div>
    </nav>
  );
}
