import { AnimatePresence, motion } from "motion/react";
import { Badge } from "../../components/ui/badge";
import { spring } from "../../lib/motion";
import type { TopPost } from "./api";

export function TopPosts({ posts }: { posts: TopPost[] }) {
  return (
    <div className="glass overflow-x-auto rounded-3xl p-5">
      <h2 className="font-display text-lg font-bold">top posts</h2>
      <table className="mt-3 w-full text-sm">
        <thead>
          <tr className="text-left text-xs text-muted">
            <th className="py-2 font-semibold">#</th>
            <th className="py-2 font-semibold">post</th>
            <th className="py-2 font-semibold">channel</th>
            <th className="py-2 font-semibold">status</th>
            <th className="py-2 text-right font-semibold">impr.</th>
            <th className="py-2 text-right font-semibold">ctr</th>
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
                <td className="py-2 font-bold">{i + 1}</td>
                <td className="max-w-[16rem] truncate py-2">{p.title}</td>
                <td className="py-2"><Badge tone={p.channel} /></td>
                <td className="py-2"><Badge tone={p.status} /></td>
                <td className="py-2 text-right tabular-nums">{p.impressions.toLocaleString()}</td>
                <td className="py-2 text-right tabular-nums">{((p.clicks / p.impressions) * 100).toFixed(1)}%</td>
              </motion.tr>
            ))}
          </AnimatePresence>
        </tbody>
      </table>
    </div>
  );
}
