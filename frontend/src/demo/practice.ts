/**
 * Practice mode: the real app, but every request is answered in the browser from the demo data (as
 * in demo mode), so nothing reaches the real server and nothing real can change.
 *
 * Entering it sets your real sign-in aside and reloads the page; leaving puts it back and reloads
 * again. The flag lives in sessionStorage, so it ends with the tab; if the tab was closed while
 * practising, the next start puts the real sign-in back by itself. Reloading while practising gives
 * a fresh copy of the sample data.
 */

const FLAG = "studio.practice"; // the role you're practising as
const DONE = "studio.practice.done"; // checklist steps you've done
const TOKENS = ["studio.access", "studio.refresh"];
const real = (key: string) => key.replace("studio.", "studio.real.");

export type PracticeRole = "creator" | "approver" | "manager";

export const PRACTICE_ROLE = sessionStorage.getItem(FLAG) as PracticeRole | null;
export const PRACTICE = PRACTICE_ROLE !== null;

// Not practising but a set-aside sign-in is still here (the tab closed mid-practice): put it back.
if (!PRACTICE && localStorage.getItem(real(TOKENS[0])) !== null) restoreRealSignIn();

function restoreRealSignIn() {
  for (const key of TOKENS) {
    const saved = localStorage.getItem(real(key));
    if (saved) localStorage.setItem(key, saved);
    else localStorage.removeItem(key);
    localStorage.removeItem(real(key));
  }
}

export function enterPractice(role: PracticeRole) {
  for (const key of TOKENS) {
    localStorage.setItem(real(key), localStorage.getItem(key) ?? "");
    localStorage.removeItem(key);
  }
  sessionStorage.setItem(FLAG, role);
  sessionStorage.removeItem(DONE);
  window.location.assign("/dashboard");
}

export function leavePractice() {
  sessionStorage.removeItem(FLAG);
  sessionStorage.removeItem(DONE);
  restoreRealSignIn();
  window.location.assign("/guide");
}

/* ---------- the checklist: each step ticks itself when its request succeeds ---------- */

export interface PracticeStep {
  id: string;
  label: string;
  hint: string; // who does it, and where
  matches: (method: string, path: string, body: unknown) => boolean;
}

export const PRACTICE_STEPS: PracticeStep[] = [
  {
    id: "campaign",
    label: "Start a campaign",
    hint: "As Manager: Home → new campaign",
    matches: (m, p) => m === "POST" && p === "/campaigns",
  },
  {
    id: "drafts",
    label: "Write drafts with AI",
    hint: "As Creator: open a campaign → write drafts with AI",
    matches: (m, p) => m === "POST" && (/^\/campaigns\/[^/]+\/generate$/.test(p) || /^\/pieces\/[^/]+\/ai-draft$/.test(p)),
  },
  {
    id: "image",
    label: "Make or edit an image",
    hint: "As Creator: a post → Image → generate, or open the editor and save",
    matches: (m, p) => m === "POST" && /^\/pieces\/[^/]+\/images(\/ai)?$/.test(p),
  },
  {
    id: "review",
    label: "Send a post for review",
    hint: "As Creator: a post → send for review",
    matches: (m, p) => m === "POST" && /^\/pieces\/[^/]+\/submit$/.test(p),
  },
  {
    id: "approve",
    label: "Approve a post",
    hint: "As Approver: Review → open a post → approve",
    matches: (m, p, body) => m === "POST" && /^\/review\/posts\/[^/]+\/decision$/.test(p) && (body as { action?: string })?.action === "approve",
  },
  {
    id: "schedule",
    label: "Schedule a post",
    hint: "As Manager: Calendar, or an approved post → schedule",
    matches: (m, p) => m === "POST" && (p === "/calendar/schedule" || p === "/calendar/publish-now"),
  },
];

let done: string[] = JSON.parse(sessionStorage.getItem(DONE) || "[]");
const listeners = new Set<() => void>();

export const practiceDone = () => done;

export function onPracticeChange(listener: () => void) {
  listeners.add(listener);
  return () => void listeners.delete(listener);
}

/** Called after each request the practice copy answered; returns the step it ticked, if any. */
export function recordPractice(method: string, path: string, body: unknown): PracticeStep | null {
  if (!PRACTICE) return null;
  const step = PRACTICE_STEPS.find((s) => !done.includes(s.id) && s.matches(method, path, body));
  if (!step) return null;
  done = [...done, step.id];
  sessionStorage.setItem(DONE, JSON.stringify(done));
  listeners.forEach((l) => l());
  return step;
}
