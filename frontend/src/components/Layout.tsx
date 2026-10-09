import { Link, NavLink, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth-context";

const link = ({ isActive }: { isActive: boolean }) =>
  `rounded-md px-3 py-1.5 text-sm font-medium ${isActive ? "bg-ink text-paper" : "text-ink hover:bg-black/5"}`;

export function Layout({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const nav = useNavigate();
  return (
    <div className="min-h-full">
      <header className="border-b border-line bg-paper">
        <div className="mx-auto flex max-w-6xl items-center justify-between px-4 py-3">
          <Link to="/" className="flex items-baseline gap-2">
            <span className="font-display text-2xl leading-none">Studio</span>
            <span className="text-[11px] font-semibold uppercase tracking-[0.18em] text-muted">
              Multi-channel
            </span>
          </Link>
          <nav className="flex items-center gap-1">
            <NavLink to="/" className={link}>Desk</NavLink>
            <NavLink to="/review" className={link}>Review</NavLink>
            <NavLink to="/calendar" className={link}>Calendar</NavLink>
            <NavLink to="/admin" className={link}>Admin</NavLink>
          </nav>
          <div className="flex items-center gap-3 text-sm">
            <span className="hidden text-muted sm:inline">
              {user?.email} · {user?.role}
            </span>
            <button
              className="rounded-md border border-line px-3 py-1.5 text-sm hover:border-ink"
              onClick={() => {
                logout();
                nav("/login");
              }}
            >
              Sign out
            </button>
          </div>
        </div>
      </header>
      <main className="mx-auto max-w-6xl px-4 py-6">{children}</main>
    </div>
  );
}
