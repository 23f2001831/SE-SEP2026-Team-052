import { useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { useQuery } from "@tanstack/react-query";
import { Bell } from "lucide-react";
import { listNotifications } from "../lib/api";
import { parseDate } from "../lib/motion";
import { Badge } from "./ui/badge";

const SEEN_KEY = "studio.notif.seen";

function readSeen(): number {
  try {
    return Number(localStorage.getItem(SEEN_KEY) || 0);
  } catch {
    return 0;
  }
}

export function NotificationBell() {
  const { data = [] } = useQuery({ queryKey: ["notifications"], queryFn: listNotifications, refetchInterval: 20_000 });
  const [open, setOpen] = useState(false);
  const [seen, setSeen] = useState(readSeen);
  const ref = useRef<HTMLDivElement>(null);
  const unread = data.filter((n) => parseDate(n.created_at).getTime() > seen).length;

  useEffect(() => {
    if (!open) return;
    const fn = (e: MouseEvent) => ref.current && !ref.current.contains(e.target as Node) && setOpen(false);
    document.addEventListener("mousedown", fn);
    return () => document.removeEventListener("mousedown", fn);
  }, [open]);

  function toggle() {
    const next = !open;
    setOpen(next);
    if (next) {
      const now = Date.now();
      setSeen(now);
      try {
        localStorage.setItem(SEEN_KEY, String(now));
      } catch {
        /* ignore */
      }
    }
  }

  return (
    <div className="relative" ref={ref}>
      <motion.button
        whileHover={{ scale: 1.08 }}
        whileTap={{ scale: 0.9 }}
        onClick={toggle}
        className="relative rounded-full border-2 border-line bg-card p-2 text-muted hover:border-grape hover:text-grape"
        aria-label={`Notifications${unread ? ` (${unread} new)` : ""}`}
        aria-expanded={open}
      >
        <motion.span className="block" animate={unread ? { rotate: [0, -14, 12, -8, 0] } : {}} transition={{ duration: 0.6, repeat: unread ? Infinity : 0, repeatDelay: 4 }}>
          <Bell className="h-4 w-4" />
        </motion.span>
        <AnimatePresence>
          {unread > 0 && (
            <motion.span
              initial={{ scale: 0 }}
              animate={{ scale: 1 }}
              exit={{ scale: 0 }}
              className="absolute -right-1 -top-1 flex h-5 min-w-5 items-center justify-center rounded-full bg-bubble px-1 text-[10px] font-bold text-white"
            >
              {unread > 9 ? "9+" : unread}
            </motion.span>
          )}
        </AnimatePresence>
      </motion.button>
      <AnimatePresence>
        {open && (
          <motion.div
            initial={{ opacity: 0, y: -8, scale: 0.96 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -8, scale: 0.96 }}
            className="absolute right-0 z-50 mt-2 w-80 max-w-[calc(100vw-2rem)] overflow-hidden rounded-3xl border-2 border-fg bg-card shadow-pop"
          >
            <p className="eyebrow border-b-2 border-line px-4 py-3">Notifications</p>
            <div className="scroll-slim max-h-96 overflow-y-auto">
              {data.length === 0 && <p className="px-4 py-6 text-center text-sm text-muted">All quiet ✨</p>}
              {data.map((n) => (
                <Link
                  key={n.id}
                  to={n.kind === "in_review" ? "/review" : n.campaign_id ? `/campaigns/${n.campaign_id}/studio` : "/"}
                  onClick={() => setOpen(false)}
                  className="flex gap-3 border-b border-line px-4 py-3 text-sm hover:bg-haze"
                >
                  <Badge tone={n.kind}>{" "}</Badge>
                  <span className="min-w-0">
                    <span className="block leading-snug">{n.message}</span>
                    <span className="text-xs text-muted">{parseDate(n.created_at).toLocaleString()}</span>
                  </span>
                </Link>
              ))}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
