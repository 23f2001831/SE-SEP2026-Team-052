import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { Badge } from "../../components/ui/badge";
import { spring } from "../../lib/motion";
import { ago } from "../../lib/time";
import type { PublishedPost } from "./api";

/** The latest posts the scheduler published, newest first. */
export function RecentlyPublished({ posts }: { posts: PublishedPost[] }) {
  return (
    <div className="glass overflow-x-auto rounded-3xl p-5">
      <h2 className="font-display text-lg font-bold">latest published</h2>
      {posts.length === 0 ? (
        <p className="mt-3 text-sm text-muted">Nothing published yet. Scheduled posts show up here once their time comes.</p>
      ) : (
        <table className="mt-3 w-full text-sm">
          <thead>
            <tr className="text-left text-xs text-muted">
              <th className="py-2 font-semibold">post</th>
              <th className="py-2 font-semibold">channel</th>
              <th className="py-2 text-right font-semibold">published</th>
            </tr>
          </thead>
          <tbody>
            <AnimatePresence initial={false}>
              {posts.map((p, i) => (
                <motion.tr
                  key={p.piece_id}
                  layout
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  exit={{ opacity: 0 }}
                  transition={{ ...spring, delay: i * 0.04 }}
                  className="border-t border-line"
                >
                  <td className="max-w-[18rem] truncate py-2">
                    <Link to={`/campaigns/${p.campaign_id}`} className="font-semibold hover:text-grape dark:hover:text-grape-100">
                      {p.title}
                    </Link>
                  </td>
                  <td className="py-2"><Badge tone={p.channel} /></td>
                  <td className="py-2 text-right text-xs text-muted">
                    <time dateTime={p.published_at}>{ago(p.published_at)}</time>
                  </td>
                </motion.tr>
              ))}
            </AnimatePresence>
          </tbody>
        </table>
      )}
    </div>
  );
}
