import { Link } from "react-router-dom";
import { CalendarClock, ChevronRight, Gift, NotebookPen, Palette, PencilLine, Target, UserRound, UserRoundCheck } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { parseDate } from "../../lib/motion";
import type { CampaignDetail, PieceDetail } from "./api";

const WHEN: Intl.DateTimeFormatOptions = { weekday: "short", month: "short", day: "numeric", hour: "numeric", minute: "2-digit" };

/**
 * The studio's left column: the campaign's posts to pick from, what's coming up, and the brief at a glance.
 * Everything here is about the campaign; the post itself is edited in the middle column.
 */
export function CampaignRail({
  campaign: c,
  active,
  onPick,
  onEditBrief,
}: {
  campaign: CampaignDetail;
  active: PieceDetail | undefined;
  onPick: (id: string) => void;
  onEditBrief: () => void;
}) {
  const upcoming = c.pieces
    .filter((p) => p.scheduled_at && parseDate(p.scheduled_at).getTime() >= Date.now())
    .sort((a, b) => a.scheduled_at!.localeCompare(b.scheduled_at!));
  const waiting = c.pieces.filter((p) => ["in_review", "awaiting_signoff"].includes(p.status));

  return (
    <aside className="min-w-0 space-y-4 lg:sticky lg:top-24 lg:self-start" aria-label="Campaign">
      <section className="glass rounded-3xl p-4" aria-label="Posts">
        <p className="eyebrow mb-2">Posts</p>
        {c.pieces.length === 0 ? (
          <p className="text-xs text-muted">No posts yet. Generate drafts, or ask the copilot to write one.</p>
        ) : (
          <ul className="space-y-1.5">
            {c.pieces.map((p) => {
              const on = active?.id === p.id;
              return (
                <li key={p.id}>
                  <button
                    type="button"
                    onClick={() => onPick(p.id)}
                    aria-current={on ? "true" : undefined}
                    className={`flex w-full items-center gap-2 rounded-2xl border-2 px-2.5 py-2 text-left transition ${
                      on ? "border-fg bg-card shadow-pop-sm" : "border-transparent hover:border-line hover:bg-card/60"
                    }`}
                  >
                    <span className="flex min-w-0 flex-1 flex-col gap-1">
                      <span className="flex flex-wrap items-center gap-1">
                        <Badge tone={p.channel} />
                        <Badge tone={p.status} />
                      </span>
                      <span className="truncate text-xs text-muted">{p.body.replace(/^#\s*/, "").split("\n")[0]}</span>
                    </span>
                    <ChevronRight className={`h-4 w-4 shrink-0 ${on ? "" : "text-muted"}`} />
                  </button>
                </li>
              );
            })}
          </ul>
        )}
      </section>

      <section className="glass rounded-3xl p-4" aria-label="Coming up">
        <div className="mb-2 flex items-center justify-between">
          <p className="eyebrow">Coming up</p>
          <Link to="/calendar" className="text-[11px] font-semibold text-muted hover:text-fg">
            calendar →
          </Link>
        </div>
        {upcoming.length === 0 && waiting.length === 0 && <p className="text-xs text-muted">Nothing scheduled or in review yet.</p>}
        <ul className="space-y-1.5 text-xs">
          {upcoming.map((p) => (
            <li key={p.id} className="flex items-center gap-2">
              <CalendarClock className="h-3.5 w-3.5 shrink-0 text-grape" />
              <span className="min-w-0 flex-1 truncate">{parseDate(p.scheduled_at!).toLocaleString(undefined, WHEN)}</span>
              <Badge tone={p.channel} />
            </li>
          ))}
          {waiting.map((p) => (
            <li key={p.id} className="flex items-center gap-2 text-muted">
              <UserRoundCheck className="h-3.5 w-3.5 shrink-0" />
              <span className="min-w-0 flex-1 truncate">{p.status === "in_review" ? "waiting for review" : "waiting for sign-off"}</span>
              <Badge tone={p.channel} />
            </li>
          ))}
        </ul>
      </section>

      <section className="glass rounded-3xl p-4 text-xs" aria-label="Brief">
        <div className="mb-1.5 flex items-center justify-between">
          <p className="eyebrow">Brief</p>
          {c.can_edit && (
            <button type="button" onClick={onEditBrief} className="flex items-center gap-1 font-semibold text-muted hover:text-fg">
              <PencilLine className="h-3 w-3" /> edit
            </button>
          )}
        </div>
        <p className="text-sm">{c.brief}</p>
        {c.objectives && <p className="mt-1 text-muted">Goal: {c.objectives}</p>}
        <ul className="mt-2 space-y-1 text-muted">
          <li className="flex items-start gap-1.5"><UserRound className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {c.audience || "no audience set"}</li>
          <li className="flex items-start gap-1.5"><Gift className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {c.offer || "no offer set"}</li>
          <li className="flex items-start gap-1.5"><Target className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {c.cta || "no CTA set"}</li>
          <li className="flex items-start gap-1.5"><Palette className="mt-0.5 h-3.5 w-3.5 shrink-0" /> {c.brand_kit?.name ?? "no brand kit"}</li>
          <li className="flex items-start gap-1.5"><UserRoundCheck className="mt-0.5 h-3.5 w-3.5 shrink-0" /> drafted by {c.owner_email || "nobody yet"}</li>
        </ul>
        {c.notes && (
          <div className="mt-2 rounded-2xl border border-grape/30 bg-grape-50 px-2.5 py-1.5">
            <p className="flex items-center gap-1 font-semibold text-grape-700 dark:text-grape-100">
              <NotebookPen className="h-3 w-3" /> From the Manager
            </p>
            <p className="mt-0.5">{c.notes}</p>
          </div>
        )}
        {c.core_message && (
          <div className="mt-2 border-t border-line pt-2">
            <p className="font-semibold">Core message</p>
            <p className="mt-0.5">{c.core_message.headline}</p>
            <ul className="mt-1 list-disc space-y-0.5 pl-4 text-muted">
              {c.core_message.key_points.map((k) => (
                <li key={k}>{k}</li>
              ))}
            </ul>
          </div>
        )}
      </section>
    </aside>
  );
}
