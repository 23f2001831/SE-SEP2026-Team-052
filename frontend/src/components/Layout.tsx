import { useEffect } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import { motion } from "motion/react";
import { BarChart3, CalendarDays, CircleHelp, ClipboardCheck, LayoutGrid, LogOut, Palette, Plug, Settings2, Users, type LucideIcon } from "lucide-react";
import { roleLabel } from "../lib/roles";
import { useAuth } from "../lib/auth-context";
import { Blobs } from "./Blobs";
import { Logo } from "./Logo";
import { ThemeToggle } from "./ThemeToggle";
import { RoleSwitcher } from "./RoleSwitcher";
import { NotificationBell } from "./NotificationBell";
import { DEMO_MODE } from "../demo/config";
import { PLATFORM_SECTIONS } from "../features/platform/sections";
import { preloadPages } from "../routes/pages";
import { Welcome } from "../features/guide/Welcome";
import { PracticeBar } from "../features/guide/PracticeBar";

const NAV: { to: string; label: string; icon: LucideIcon; end?: boolean }[] = [
  { to: "/dashboard", label: "Home", icon: LayoutGrid, end: true },
  { to: "/review", label: "Review", icon: ClipboardCheck },
  { to: "/calendar", label: "Calendar", icon: CalendarDays },
  { to: "/insights", label: "Insights", icon: BarChart3 },
  { to: "/brand", label: "Brand", icon: Palette },
  { to: "/team", label: "Team", icon: Users },
  { to: "/integrations", label: "Integrations", icon: Plug },
  { to: "/admin", label: "Settings", icon: Settings2 },
];

/** The platform admin's navbar: one item per console section, styled like everyone else's. */
const PLATFORM_NAV = PLATFORM_SECTIONS.map((x) => ({ to: `/platform/${x.id}`, label: x.label, icon: x.icon, end: false }));

/** Every icon box in the app has the same border: black in light mode, white in dark mode. */
export const ICON_BOX = "border-2 border-fg";

const roleColor: Record<string, string> = {
  creator: "bg-tang text-ink",
  approver: "bg-sky text-ink",
  manager: "bg-grape text-white",
  platform_admin: "bg-ink text-white dark:bg-white dark:text-ink",
};

/** The signed-in page frame. `tight` trims the top gap, for working screens like the studio that fill the window. */
export function Layout({ children, tight = false }: { children: React.ReactNode; tight?: boolean }) {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  useEffect(preloadPages, []);
  return (
    <div className="relative min-h-full">
      <div className="fixed inset-0 -z-10 opacity-60">
        <Blobs />
      </div>
      <header className="glass sticky top-0 z-40 border-x-0 border-t-0">
        <PracticeBar />
        <div className="mx-auto flex max-w-6xl flex-wrap items-center justify-between gap-3 px-4 py-3 md:flex-nowrap">
          <Link to={user?.is_platform_admin ? "/platform/reports" : "/dashboard"} aria-label="Home">
            <Logo />
          </Link>
          <nav data-tour="nav" className="glass-strong order-last flex w-full items-center justify-between gap-1 rounded-full p-1 md:order-none md:w-auto md:justify-start">
            {(user?.is_platform_admin ? PLATFORM_NAV : NAV).map(({ to, label, icon: Icon, end }) => {
              return (
              // Names show from 1280px wide; narrower, the icons stand alone (with the name as their label), so the bar fits.
              <NavLink key={to} to={to} end={end} title={label} aria-label={label} className="relative rounded-full px-2.5 py-1.5 text-sm font-semibold">
                {({ isActive }) => (
                  <>
                    {isActive && (
                      <motion.span
                        layoutId="nav-pill"
                        className="absolute inset-0 rounded-full bg-ink dark:bg-white/[0.12]"
                        transition={{ type: "spring", stiffness: 500, damping: 35 }}
                      />
                    )}
                    <span className={`relative flex items-center gap-1.5 ${isActive ? "text-lime" : "text-muted hover:text-fg"}`}>
                      <Icon className="h-4 w-4" />
                      <span className="hidden whitespace-nowrap xl:inline">{label}</span>
                    </span>
                  </>
                )}
              </NavLink>
              );
            })}
          </nav>
          <div className="flex items-center gap-1.5 text-sm">
            <ThemeToggle />
            {/* The Guide: replay the tour any time. The platform admin has no workspace pages to tour. */}
            {!user?.is_platform_admin && (
              <Link
                to="/guide"
                data-tour="guide"
                title="Guide"
                aria-label="Guide"
                className={`rounded-full ${ICON_BOX} bg-card p-2 text-muted transition-colors hover:text-grape`}
              >
                <CircleHelp className="h-4 w-4" />
              </Link>
            )}
            <span data-tour="bell" className="inline-flex rounded-full">
              <NotificationBell />
            </span>
            {DEMO_MODE ? (
              <RoleSwitcher />
            ) : (
            <>
            <span className="hidden items-center gap-2 rounded-full border-2 border-fg bg-card py-1 pl-1 pr-3 xl:flex">
              <span className={`flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-bold uppercase ${ICON_BOX} ${roleColor[user?.role || ""] || "bg-muted text-white"}`}>
                {user?.email?.[0]}
              </span>
              <span className="max-w-[128px] truncate font-medium">{user?.email}</span>
              <span className="whitespace-nowrap text-xs font-bold uppercase text-muted">{roleLabel(user?.role)}</span>
            </span>
            <motion.button
              whileHover={{ scale: 1.08 }}
              whileTap={{ scale: 0.92 }}
              className={`rounded-full ${ICON_BOX} bg-card p-2 text-muted hover:text-bubble-700`}
              title="Sign out"
              aria-label="Sign out"
              onClick={() => {
                logout();
                nav("/login");
              }}
            >
              <LogOut className="h-4 w-4" />
            </motion.button>
            </>
            )}
          </div>
        </div>
      </header>
      <motion.main
        initial={{ opacity: 0, y: 12 }}
        animate={{ opacity: 1, y: 0 }}
        transition={{ duration: 0.3, ease: [0.22, 1, 0.36, 1] }}
        className={`mx-auto max-w-6xl px-4 ${tight ? "pb-4 pt-3" : "py-8"}`}
      >
        {children}
      </motion.main>
      <Welcome />
    </div>
  );
}

/**
 * A page's heading. The small line above the title names where you are (the workspace, or the
 * platform console), so it never repeats the navbar label; the title names the page.
 */
export function PageHeader({
  eyebrow,
  title,
  icon: Icon,
  children,
}: {
  eyebrow?: string;
  title: React.ReactNode;
  icon: LucideIcon;
  children?: React.ReactNode;
}) {
  const { user } = useAuth();
  const where = eyebrow ?? (user?.is_platform_admin ? "Platform console" : user?.workspace_name || "Your workspace");
  return (
    <div data-tour="page" className="mb-6 flex flex-wrap items-end justify-between gap-4">
      <div className="flex items-center gap-3">
        <motion.span
          initial={{ rotate: -20, scale: 0.6, opacity: 0 }}
          animate={{ rotate: 0, scale: 1, opacity: 1 }}
          transition={{ type: "spring", stiffness: 300, damping: 15 }}
          className="flex h-12 w-12 items-center justify-center rounded-2xl border-2 border-fg bg-lime shadow-pop-sm"
        >
          <Icon className="h-6 w-6 text-ink" />
        </motion.span>
        <div>
          <p className="eyebrow">{where}</p>
          <h1 className="font-display text-3xl font-bold tracking-tight">{title}</h1>
        </div>
      </div>
      {children}
    </div>
  );
}
