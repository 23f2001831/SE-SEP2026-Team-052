import type { ReactNode } from "react";
import { Navigate } from "react-router-dom";
import { Loader2 } from "lucide-react";
import { useAuth } from "../lib/auth-context";

/**
 * Signed-in pages. The platform admin belongs to no workspace, so workspace pages send them to the
 * console; a workspace member who opens the console is sent home. (The API refuses both anyway.)
 */
export function RequireAuth({ children, platform = false }: { children: ReactNode; platform?: boolean }) {
  const { user, loading } = useAuth();
  if (loading)
    return (
      <div className="flex h-full items-center justify-center text-grape">
        <Loader2 className="h-8 w-8 animate-spin" />
      </div>
    );
  if (!user) return <Navigate to="/login" replace />;
  if (user.is_platform_admin && !platform) return <Navigate to="/platform/reports" replace />;
  if (!user.is_platform_admin && platform) return <Navigate to="/dashboard" replace />;
  return <>{children}</>;
}
