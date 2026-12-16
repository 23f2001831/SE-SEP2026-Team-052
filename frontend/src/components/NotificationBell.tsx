import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { AnimatePresence, motion } from "motion/react";
import { Bell, ChevronDown, Loader2 } from "lucide-react";
import { api } from "../lib/api";
import { usePaged } from "../lib/paging";
import { ago } from "../lib/time";

interface Notification {
  id: string;
  text: string;
  link: string;
  read: boolean;
  at: string;
}

/** Header bell: review requests, decisions and comments for the signed-in user. Hidden if the API has no notifications yet. */
export function NotificationBell() {
  const qc = useQueryClient();
  const nav = useNavigate();
  const [open, setOpen] = useState(false);
  const ref = useRef<HTMLDivElement>(null);
  const list = usePaged<Notification>(["notifications"], "/notifications", 20, { retry: false, refetchInterval: 30_000 });
  const markRead = useMutation({
    mutationFn: async () => (await api.post("/notifications/read")).data,
    onSuccess: () => qc.invalidateQueries({ queryKey: ["notifications"] }),
  });

  useEffect(() => {
    if (!open) return;
    const close = (e: MouseEvent) => !ref.current?.contains(e.target as Node) && setOpen(false);
    const esc = (e: KeyboardEvent) => e.key === "Escape" && setOpen(false);
    window.addEventListener("mousedown", close);
    window.addEventListener("keydown", esc);
    return () => {
      window.removeEventListener("mousedown", close);
      window.removeEventListener("keydown", esc);
    };
  }, [open]);

  if (list.isError && !list.data) return null;
  const items = list.items;
  const unread = items.filter((n) => !n.read).length;

  return (
    <div ref={ref} className="relative">
      <motion.button
        type="button"
        whileHover={{ scale: 1.08 }}
        whileTap={{ scale: 0.92 }}
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
        aria-label={unread ? `Notifications, ${unread} unread` : "Notifications"}
        className="relative rounded-full border-2 border-fg bg-card p-2 text-muted hover:text-fg"
      >
        <Bell className="h-4 w-4" />
        {unread > 0 && (
          <span className="absolute -right-1 -top-1 flex h-4 min-w-[1rem] items-center justify-center rounded-full bg-bubble px-1 text-[10px] font-bold text-ink">
            {unread}
          </span>
        )}
      </motion.button>
      <AnimatePresence>
        {open && (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: -6, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.97 }}
            transition={{ duration: 0.15 }}
            className="absolute right-0 top-full z-50 mt-2 w-80 rounded-3xl border-2 border-fg bg-card p-2 shadow-pop"
          >
            <div className="flex items-center justify-between px-2 pb-1 pt-1">
              <p className="text-sm font-semibold">Notifications</p>
              {unread > 0 && (
                <button type="button" onClick={() => markRead.mutate()} className="text-[11px] font-semibold text-muted hover:text-fg">
                  mark all read
                </button>
              )}
            </div>
            {items.length === 0 && <p className="px-2 py-3 text-xs text-muted">Nothing yet.</p>}
            <div className="scroll-slim max-h-96 overflow-y-auto">
              {items.map((n) => (
                <button
                  key={n.id}
                  role="menuitem"
                  type="button"
                  onClick={() => {
                    setOpen(false);
                    if (!n.read) markRead.mutate();
                    nav(n.link);
                  }}
                  className="flex w-full items-start gap-2 rounded-2xl px-2 py-2 text-left text-xs hover:bg-haze"
                >
                  <span className={`mt-1 h-2 w-2 shrink-0 rounded-full ${n.read ? "bg-transparent" : "bg-bubble"}`} aria-hidden />
                  <span className="flex-1">
                    <span className="block">{n.text}</span>
                    <span className="mt-0.5 block text-muted">{ago(n.at)}</span>
                  </span>
                </button>
              ))}
              {list.hasNextPage && (
                <button
                  type="button"
                  role="menuitem"
                  onClick={() => list.fetchNextPage()}
                  disabled={list.isFetchingNextPage}
                  className="flex w-full items-center justify-center gap-1.5 rounded-2xl px-2 py-2 text-[11px] font-semibold text-muted hover:bg-haze hover:text-fg"
                >
                  {list.isFetchingNextPage ? <Loader2 className="h-3 w-3 animate-spin" /> : <ChevronDown className="h-3 w-3" />} older
                </button>
              )}
            </div>
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
