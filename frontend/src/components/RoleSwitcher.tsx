import { useEffect, useRef, useState } from "react";
import { useLocation, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { Check, ChevronDown, Crown, Eye, PenTool, ShieldCheck, type LucideIcon } from "lucide-react";
import { useAuth } from "../lib/auth-context";
import { DEMO_ACCOUNTS } from "../demo/config";
import { PRACTICE } from "../demo/practice";
import { errMsg } from "../lib/api";

const ICON: Record<string, { icon: LucideIcon; cls: string }> = {
  creator: { icon: PenTool, cls: "bg-tang text-ink" },
  approver: { icon: Eye, cls: "bg-sky text-ink" },
  manager: { icon: Crown, cls: "bg-grape text-white" },
  platform_admin: { icon: ShieldCheck, cls: "bg-ink text-white dark:bg-white dark:text-ink" },
};

/** Demo mode only: "viewing as" menu that swaps the signed-in demo account. */
export function RoleSwitcher() {
  const { user, switchTo } = useAuth();
  const nav = useNavigate();
  const loc = useLocation();
  const [open, setOpen] = useState(false);
  const [error, setError] = useState("");
  const ref = useRef<HTMLDivElement>(null);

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

  const meta = ICON[user?.role || ""] ?? ICON.creator;
  const Icon = meta.icon;
  const label = DEMO_ACCOUNTS.find((a) => a.role === user?.role)?.label ?? user?.role;

  async function pick(email: string) {
    setError("");
    try {
      const u = await switchTo(email);
      setOpen(false);
      // The platform admin has no workspace pages; workspace roles have no console.
      if (u.is_platform_admin || !["/dashboard", "/campaigns", "/review", "/calendar", "/insights", "/team", "/admin"].some((p) => loc.pathname.startsWith(p))) nav("/dashboard");
    } catch (e) {
      setError(errMsg(e));
    }
  }

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        aria-haspopup="menu"
        aria-expanded={open}
        className="flex items-center gap-2 rounded-full border-2 border-fg bg-card py-1 pl-1 pr-2.5 text-sm font-semibold"
      >
        <span className={`flex h-6 w-6 items-center justify-center rounded-full border-2 border-fg ${meta.cls}`}>
          <Icon className="h-3.5 w-3.5" />
        </span>
        <span className="hidden flex-col items-start leading-tight sm:flex">
          <span className="text-[9px] font-bold uppercase tracking-[0.14em] text-muted">viewing as</span>
          <span>{label}</span>
        </span>
        <ChevronDown className="h-3.5 w-3.5 text-muted" />
      </button>
      <AnimatePresence>
        {open && (
          <motion.div
            role="menu"
            initial={{ opacity: 0, y: -6, scale: 0.97 }}
            animate={{ opacity: 1, y: 0, scale: 1 }}
            exit={{ opacity: 0, y: -6, scale: 0.97 }}
            transition={{ duration: 0.15 }}
            className="absolute right-0 top-full z-50 mt-2 w-64 rounded-3xl border-2 border-fg bg-card p-2 shadow-pop"
          >
            <p className="px-2 pb-1 pt-1 text-[11px] text-muted">Demo mode: switch roles to see what each one can do.</p>
            {/* Practice mode is about the workspace, so the platform console isn't offered there. */}
            {DEMO_ACCOUNTS.filter((a) => !PRACTICE || a.role !== "platform_admin").map((a) => {
              const m = ICON[a.role];
              const I = m.icon;
              const active = a.role === user?.role && user?.email === a.email;
              return (
                <button
                  key={a.email}
                  role="menuitem"
                  type="button"
                  onClick={() => void pick(a.email)}
                  className="flex w-full items-center gap-2.5 rounded-2xl px-2 py-2 text-left text-sm hover:bg-haze"
                >
                  <span className={`flex h-7 w-7 items-center justify-center rounded-xl border-2 border-fg ${m.cls}`}>
                    <I className="h-3.5 w-3.5" />
                  </span>
                  <span className="flex-1">
                    <span className="block font-semibold">{a.label}</span>
                    <span className="block text-[11px] text-muted">{a.email}</span>
                  </span>
                  {active && <Check className="h-4 w-4 text-fg" />}
                </button>
              );
            })}
            {error && <p className="px-2 pt-1 text-xs font-medium text-bubble-700">{error}</p>}
          </motion.div>
        )}
      </AnimatePresence>
    </div>
  );
}
