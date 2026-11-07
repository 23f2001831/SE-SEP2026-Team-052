import { Link } from "react-router-dom";
import { motion } from "motion/react";
import { ArrowUpRight } from "lucide-react";
import { TiltCard } from "../../components/motion/TiltCard";
import { Badge } from "../../components/ui/badge";
import { fadeUp, stagger } from "../../lib/motion";
import type { Campaign, Piece } from "../../lib/api";

export function CampaignGrid({ campaigns, pieces }: { campaigns: Campaign[]; pieces: Piece[] }) {
  return (
    <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-1 gap-4 md:grid-cols-2">
      {campaigns.map((c) => {
        const own = pieces.filter((p) => p.campaign_id === c.id);
        return (
          <motion.div key={c.id} variants={fadeUp}>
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
                {own.length > 0 ? (
                  <ul className="mt-4 space-y-2">
                    {own.slice(0, 3).map((p) => (
                      <li key={p.id} className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-2 text-sm">
                        <span className="flex min-w-0 items-center gap-2">
                          <Badge tone={p.channel}>{""}</Badge>
                          <span className="truncate">{p.body_preview}</span>
                        </span>
                        <Badge tone={p.status} />
                      </li>
                    ))}
                    {own.length > 3 && <li className="text-xs text-muted">+{own.length - 3} more</li>}
                  </ul>
                ) : (
                  <p className="mt-4 text-xs text-muted">No drafts yet. Open it to generate.</p>
                )}
              </TiltCard>
            </Link>
          </motion.div>
        );
      })}
    </motion.div>
  );
}
