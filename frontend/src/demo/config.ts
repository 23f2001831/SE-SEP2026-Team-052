/**
 * Demo mode: on unless VITE_DEMO_MODE=false.
 *
 * In demo mode the app needs no backend and no sign-in. Every API call is
 * answered in the browser from one shared mock data set (src/demo), and a
 * "viewing as" switcher in the header changes role instantly.
 */
export const DEMO_MODE = (import.meta.env.VITE_DEMO_MODE as string | undefined) !== "false";

export const DEMO_ACCOUNTS = [
  { email: "creator@demo.dev", role: "creator", label: "Creator" },
  { email: "approver@demo.dev", role: "approver", label: "Approver" },
  { email: "manager@demo.dev", role: "manager", label: "Manager" },
  { email: "platform@demo.dev", role: "platform_admin", label: "Platform Admin" },
] as const;

/** Who you are when you open the app in demo mode without picking a role. */
export const DEFAULT_DEMO_EMAIL = "manager@demo.dev";
