import { Link } from "react-router-dom";
import { motion } from "motion/react";
import { Clock } from "lucide-react";
import { Badge } from "../../components/ui/badge";
import { fadeUp, stagger } from "../../lib/motion";
import { waited } from "../../lib/time";
import type { ReviewPost } from "../review/api";

const handle = (email: string) => "@" + email.split("@")[0];

/** Compact list of posts; `note` decides the right-hand detail for each row. */
export function QueueList({ posts, to, note }: { posts: ReviewPost[]; to: (p: ReviewPost) => string; note: (p: ReviewPost) => React.ReactNode }) {
  return (
    <motion.ol variants={stagger} initial="hidden" animate="show" className="space-y-2">
      {posts.map((p) => (
        <motion.li key={p.id} variants={fadeUp}>
          <Link to={to(p)} className="glass-strong flex items-center justify-between gap-3 rounded-2xl p-3 text-sm transition hover:-translate-y-0.5">
            <span className="min-w-0">
              <span className="flex items-center gap-1.5">
                <Badge tone={p.channel} />
                <span className="truncate font-semibold">{p.campaign_title}</span>
              </span>
              <span className="mt-1 block truncate text-muted">{p.body}</span>
            </span>
            <span className="shrink-0 text-right text-xs text-muted">{note(p)}</span>
          </Link>
        </motion.li>
      ))}
    </motion.ol>
  );
}

export function WaitingNote({ post }: { post: ReviewPost }) {
  const long = Date.now() - Date.parse(post.submitted_at) > 24 * 3600_000;
  return (
    <span className={`flex flex-col items-end gap-0.5 ${long ? "font-semibold text-tang" : ""}`}>
      <span className="flex items-center gap-1">
        <Clock className="h-3.5 w-3.5" /> waiting {waited(post.submitted_at)}
      </span>
      <span>{handle(post.author)}</span>
    </span>
  );
}
