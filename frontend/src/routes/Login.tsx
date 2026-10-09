import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth-context";
import { errMsg } from "../lib/api";
import { Ambient3D } from "../components/Ambient3D";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";

export function Login() {
  const { login } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      nav("/", { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="grid min-h-screen grid-cols-1 md:grid-cols-2">
      <div className="flex flex-col justify-center px-8 py-12 md:px-16">
        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">Issue No. 01 — The Desk</p>
        <h1 className="font-display mt-3 text-5xl leading-[1.02]">The newsroom for every channel.</h1>
        <p className="mt-4 max-w-md text-[15px] leading-relaxed text-muted">
          Draft once, adapt everywhere. Chat the brief, generate per-channel copy, review
          side-by-side, and schedule — all against one brand kit.
        </p>
        <form onSubmit={submit} className="mt-8 max-w-sm space-y-3">
          <Input type="email" required placeholder="you@studio.com" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Input type="password" required placeholder="Password" value={password} onChange={(e) => setPassword(e.target.value)} />
          {error && <p className="text-sm text-red-700">{error}</p>}
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? "Signing in…" : "Sign in"}
          </Button>
          <p className="text-sm text-muted">
            New to the desk? <Link to="/register" className="font-medium text-ink underline">Create an account</Link>
          </p>
        </form>
      </div>
      <div className="relative hidden overflow-hidden bg-ink md:block">
        <Ambient3D className="absolute inset-0 h-full w-full opacity-90" />
        <div className="absolute bottom-8 left-8 right-8 text-paper">
          <p className="font-display text-2xl italic">“One core message, four native voices.”</p>
          <p className="mt-2 text-xs uppercase tracking-[0.2em] text-paper/60">Blog · LinkedIn · Facebook · Instagram</p>
        </div>
      </div>
    </div>
  );
}
