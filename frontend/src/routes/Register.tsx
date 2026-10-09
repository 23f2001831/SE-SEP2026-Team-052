import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth-context";
import { errMsg } from "../lib/api";
import { Ambient3D } from "../components/Ambient3D";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";

export function Register() {
  const { register } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [role, setRole] = useState("creator");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      await register(email, password, role);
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
        <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-muted">Membership — Contributors</p>
        <h1 className="font-display mt-3 text-5xl leading-[1.02]">Take a seat at the desk.</h1>
        <form onSubmit={submit} className="mt-8 max-w-sm space-y-3">
          <Input type="email" required placeholder="you@studio.com" value={email} onChange={(e) => setEmail(e.target.value)} />
          <Input type="password" required minLength={6} placeholder="Password (min 6 chars)" value={password} onChange={(e) => setPassword(e.target.value)} />
          <select value={role} onChange={(e) => setRole(e.target.value)} className="w-full rounded-md border border-line bg-white px-3 py-2 text-sm">
            <option value="creator">Creator</option>
            <option value="reviewer">Reviewer</option>
            <option value="admin">Admin</option>
          </select>
          {error && <p className="text-sm text-red-700">{error}</p>}
          <Button type="submit" disabled={busy} className="w-full">
            {busy ? "Creating…" : "Create account"}
          </Button>
          <p className="text-sm text-muted">
            Already have a seat? <Link to="/login" className="font-medium text-ink underline">Sign in</Link>
          </p>
        </form>
      </div>
      <div className="relative hidden overflow-hidden bg-ink md:block">
        <Ambient3D className="absolute inset-0 h-full w-full opacity-90" />
        <div className="absolute bottom-8 left-8 right-8 text-paper">
          <p className="font-display text-2xl italic">Creators draft. Reviewers rule. Admins keep the presses running.</p>
        </div>
      </div>
    </div>
  );
}
