import { Link } from "react-router-dom";
import { motion } from "motion/react";
import { ArrowUpRight, Lock } from "lucide-react";
import { TiltCard } from "../../components/motion/TiltCard";
import { Badge } from "../../components/ui/badge";
import { fadeUp, stagger } from "../../lib/motion";
import type { Campaign, Piece } from "../../lib/api";

/** Who is on a campaign, in one short line: "creator@… · reviewed by approver@… · +2 helping". */
function team(c: Campaign) {
  const helping = c.helpers?.length ?? 0;
  return [c.owner_email, c.approver_email && `reviewed by ${c.approver_email}`, helping && `+${helping} helping`].filter(Boolean).join(" · ");
}

/**
 * The campaign cards. Ones you're on open the studio; the rest sit under a haze, can't be clicked, and say who is
 * on them, since a Manager has to add you first.
 */
export function CampaignGrid({ campaigns, pieces }: { campaigns: Campaign[]; pieces: Piece[] }) {
  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {campaigns.map((c) => (
        <motion.div key={c.id} variants={fadeUp}>
          {c.assigned === false ? <ClosedCard c={c} /> : <OpenCard c={c} pieces={pieces.filter((p) => p.campaign_id === c.id)} />}
        </motion.div>
      ))}
    </motion.div>
  );
}

function OpenCard({ c, pieces }: { c: Campaign; pieces: Piece[] }) {
  return (
    <Link to={`/campaigns/${c.id}`} className="group block h-full rounded-3xl focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-grape/30">
      <TiltCard className="glass h-full rounded-3xl p-5">
        <div className="flex items-start justify-between gap-3">
          <h3 className="font-display text-xl font-bold">{c.title}</h3>
          <ArrowUpRight className="h-5 w-5 shrink-0 text-muted transition group-hover:-translate-y-0.5 group-hover:translate-x-0.5 group-hover:text-fg" />
        </div>
        {c.brief && <p className="mt-1 line-clamp-2 text-sm text-muted">{c.brief}</p>}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {c.channels.map((ch) => (
            <Badge key={ch} tone={ch} />
          ))}
        </div>
        {team(c) && <p className="mt-2 truncate text-[11px] text-muted">{team(c)}</p>}
        {pieces.length > 0 ? (
          <ul className="mt-4 space-y-2">
            {pieces.slice(0, 3).map((p) => (
              <li key={p.id} className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-2 text-sm">
                <span className="flex min-w-0 items-center gap-2">
                  <Badge tone={p.channel}>{""}</Badge>
                  <span className="truncate">{p.body_preview}</span>
                </span>
                <Badge tone={p.status} />
              </li>
            ))}
            {pieces.length > 3 && <li className="text-xs text-muted">+{pieces.length - 3} more</li>}
          </ul>
        ) : (
          <p className="mt-4 text-xs text-muted">No drafts yet. Open it to generate.</p>
        )}
      </TiltCard>
    </Link>
  );
}

function ClosedCard({ c }: { c: Campaign }) {
  return (
    <div
      aria-disabled="true"
      aria-label={`${c.title}: you aren't on this campaign`}
      title="You aren't on this campaign. A Manager can add you to it."
      className="relative h-full cursor-not-allowed select-none overflow-hidden rounded-3xl"
    >
      <div className="glass h-full rounded-3xl p-5 opacity-40 blur-[3px] grayscale" aria-hidden="true">
        <h3 className="font-display text-xl font-bold">{c.title}</h3>
        {c.brief && <p className="mt-1 line-clamp-2 text-sm text-muted">{c.brief}</p>}
        <div className="mt-3 flex flex-wrap gap-1.5">
          {c.channels.map((ch) => (
            <Badge key={ch} tone={ch} />
          ))}
        </div>
      </div>
      {/* The haze, with who it belongs to, kept sharp above the blurred card. */}
      <div className="absolute inset-0 flex flex-col items-center justify-center gap-1.5 bg-card/40 p-5 text-center backdrop-blur-[1px]">
        <span className="flex items-center gap-1.5 rounded-full border-2 border-fg/20 bg-card px-3 py-1 text-xs font-semibold">
          <Lock className="h-3.5 w-3.5" /> {c.title}
        </span>
        <span className="max-w-full truncate text-[11px] text-muted">{team(c) || "Not assigned yet"}</span>
        <span className="text-[11px] text-muted">Ask a Manager to add you</span>
      </div>
    </div>
  );
}
