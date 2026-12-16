import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowRight, Crown, Lock, Mail, ShieldCheck } from "lucide-react";
import { useAuth } from "../lib/auth-context";
import { errMsg } from "../lib/api";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorNote } from "../components/ui/error";
import { AuthShell } from "../features/auth/AuthShell";

export function Register() {
  const { register } = useAuth();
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
      await register(email, password);
      nav("/dashboard", { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title={<>Join the <span className="grad-text">studio</span></>} subtitle="Create your account and start drafting in under a minute.">
      <form onSubmit={submit} className="space-y-3">
        <div className="relative">
          <Mail className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input type="email" required name="email" autoComplete="username" aria-label="Email" placeholder="you@studio.com" value={email} onChange={(e) => setEmail(e.target.value)} className="pl-10" />
        </div>
        <div className="relative">
          <Lock className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input type="password" required minLength={8} name="password" autoComplete="new-password" aria-label="Password" placeholder="Password (at least 8 characters)" value={password} onChange={(e) => setPassword(e.target.value)} className="pl-10" />
        </div>
        <div className="flex gap-3 rounded-2xl border-2 border-line bg-card p-3 text-xs text-muted">
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-xl bg-grape text-white"><Crown className="h-4 w-4" /></span>
          <p>
            Signing up creates your own workspace with you as its <b className="text-fg">Manager</b>. Joining a team? Ask its
            Manager for an invite from the <b className="text-fg">Team</b> page <ShieldCheck className="inline h-3.5 w-3.5" /> — nobody approves their own posts.
          </p>
        </div>
        <ErrorNote message={error} />
        <Button type="submit" loading={busy} size="lg" className="w-full">
          Create account <ArrowRight className="h-4 w-4" />
        </Button>
        <p className="text-center text-sm text-muted">
          Already in?{" "}
          <Link to="/login" className="font-bold text-grape hover:underline dark:text-grape-100">
            Sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
