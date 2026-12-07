import { Activity, Building2, FileClock, Gauge, Users, type LucideIcon } from "lucide-react";

/** The console's sections; each is its own page and navbar item (/platform/<id>). */
export const PLATFORM_SECTIONS: { id: string; label: string; title: string; icon: LucideIcon }[] = [
  { id: "reports", label: "Reports", title: "Reports", icon: Gauge },
  { id: "users", label: "Users", title: "Users", icon: Users },
  { id: "workspaces", label: "Workspaces", title: "Workspaces", icon: Building2 },
  { id: "audit", label: "Audit log", title: "Audit log", icon: FileClock },
  { id: "health", label: "Health", title: "System health", icon: Activity },
];
