import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { ArrowRight, Lock, UserRound } from "lucide-react";
import { useAuth } from "../lib/auth-context";
import { acceptInvite, errMsg } from "../lib/api";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorNote } from "../components/ui/error";
import { AuthShell } from "../features/auth/AuthShell";

/**
 * Where an invite link lands (/join?token=...). A new person sets a password (and a name);
 * someone who already has an account types its password. Either way they land in the workspace.
 */
export function Join() {
  const [params] = useSearchParams();
  const token = params.get("token") ?? "";
  const { refresh } = useAuth();
  const nav = useNavigate();
  const [name, setName] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function join() {
    setBusy(true);
    setError("");
    try {
      await acceptInvite({ token, password, ...(name.trim() ? { name: name.trim() } : {}) });
      await refresh();
      nav("/dashboard", { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell title={<>Join your <span className="grad-text">team</span></>} subtitle="Set a password to accept the invite. Already have an account? Use its password.">
      {!token ? (
        <ErrorNote message="This link has no invite token. Ask a Manager to send the invite link again." />
      ) : (
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void join();
          }}
          className="space-y-3"
        >
          <div className="relative">
            <UserRound className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <Input name="name" autoComplete="name" aria-label="Your name (optional)" placeholder="Your name (optional)" value={name} onChange={(e) => setName(e.target.value)} className="pl-10" />
          </div>
          <div className="relative">
            <Lock className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
            <Input type="password" required name="password" autoComplete="new-password" aria-label="Password" placeholder="Password (at least 8 characters)" value={password} onChange={(e) => setPassword(e.target.value)} className="pl-10" />
          </div>
          <ErrorNote message={error || undefined} />
          <Button type="submit" variant="lime" loading={busy} className="w-full">
            join the workspace <ArrowRight className="h-4 w-4" />
          </Button>
        </form>
      )}
    </AuthShell>
  );
}
