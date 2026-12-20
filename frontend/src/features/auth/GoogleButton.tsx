import { useEffect, useRef } from "react";
import { DEMO_MODE } from "../../demo/config";

/** The OAuth client id from Google Cloud (the same one the API has as GOOGLE_CLIENT_ID). Empty: no button. */
const CLIENT_ID = (import.meta.env.VITE_GOOGLE_CLIENT_ID as string | undefined) ?? "";
const SCRIPT = "https://accounts.google.com/gsi/client";

// The bits of Google Identity Services we use (the script defines window.google).
interface GoogleId {
  initialize(options: { client_id: string; callback: (answer: { credential: string }) => void }): void;
  renderButton(parent: HTMLElement, options: Record<string, unknown>): void;
}
declare global {
  interface Window {
    google?: { accounts: { id: GoogleId } };
  }
}

let loading: Promise<void> | null = null;
function loadScript(): Promise<void> {
  loading ??= new Promise((resolve, reject) => {
    const tag = document.createElement("script");
    tag.src = SCRIPT;
    tag.async = true;
    tag.onload = () => resolve();
    tag.onerror = () => reject(new Error("Couldn't load Google sign-in"));
    document.head.appendChild(tag);
  });
  return loading;
}

/**
 * Google's own "Sign in with Google" button. Google gives the page a signed ID token, which the API checks
 * with Google before signing in the account that has that email. Hidden in demo mode and when no client id is set.
 */
export function GoogleButton({ onCredential }: { onCredential: (credential: string) => void }) {
  const box = useRef<HTMLDivElement>(null);
  const callback = useRef(onCredential);
  callback.current = onCredential;

  useEffect(() => {
    if (!CLIENT_ID || DEMO_MODE) return;
    let gone = false;
    loadScript()
      .then(() => {
        const id = window.google?.accounts.id;
        if (gone || !id || !box.current) return;
        id.initialize({ client_id: CLIENT_ID, callback: (answer) => callback.current(answer.credential) });
        id.renderButton(box.current, { theme: "outline", size: "large", shape: "pill", text: "signin_with", width: 320 });
      })
      .catch(() => undefined); // no button if Google can't be reached; email sign-in still works
    return () => {
      gone = true;
    };
  }, []);

  if (!CLIENT_ID || DEMO_MODE) return null;
  return (
    <div className="space-y-3">
      <p className="flex items-center gap-3 text-[11px] font-bold uppercase tracking-wide text-muted">
        <span className="h-px flex-1 bg-line" /> or <span className="h-px flex-1 bg-line" />
      </p>
      <div ref={box} className="flex min-h-[44px] justify-center" />
    </div>
  );
}
