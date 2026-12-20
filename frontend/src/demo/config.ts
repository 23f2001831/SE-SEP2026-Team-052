/**
 * Demo mode: off unless VITE_DEMO_MODE=true.
 *
 * By default the app talks to the real API (VITE_API_BASE, default
 * http://localhost:8000) and you sign in with a real account. With
 * VITE_DEMO_MODE=true it needs no backend and no sign-in: every API call is
 * answered in the browser from one shared mock data set (src/demo), and a
 * "viewing as" switcher in the header changes role instantly.
 *
 * Practice mode (demo/practice.ts) turns the same thing on at run time, inside the real app.
 */
import { PRACTICE, PRACTICE_ROLE } from "./practice";

/** The demo build (VITE_DEMO_MODE=true), as opposed to practice mode inside the real app. */
export const DEMO_BUILD = (import.meta.env.VITE_DEMO_MODE as string | undefined) === "true";
export const DEMO_MODE = DEMO_BUILD || PRACTICE;

export const DEMO_ACCOUNTS = [
  { email: "creator@demo.dev", role: "creator", label: "Creator" },
  { email: "approver@demo.dev", role: "approver", label: "Approver" },
  { email: "manager@demo.dev", role: "manager", label: "Manager" },
  { email: "platform@demo.dev", role: "platform_admin", label: "Platform Admin" },
] as const;

/** Who you are when you open the app in demo mode without picking a role: in practice mode, your own role. */
export const DEFAULT_DEMO_EMAIL = DEMO_ACCOUNTS.find((a) => a.role === PRACTICE_ROLE)?.email ?? "manager@demo.dev";
