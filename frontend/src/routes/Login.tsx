import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "motion/react";
import { ArrowRight, Crown, Eye, Lock, Mail, PenTool, ShieldCheck } from "lucide-react";
import { useAuth } from "../lib/auth-context";
import { errMsg } from "../lib/api";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorNote } from "../components/ui/error";
import { AuthShell } from "../features/auth/AuthShell";
import { DEMO_MODE } from "../demo/config";
import { GoogleButton } from "../features/auth/GoogleButton";

// Matches the demo users in src/demo/db.ts and backend/app/store.py. Shown in demo mode and dev builds.
const DEMO = [
  { email: "creator@demo.dev", role: "Creator", label: "creator", icon: PenTool, cls: "bg-tang text-ink" },
  { email: "approver@demo.dev", role: "Approver", label: "approver", icon: Eye, cls: "bg-sky text-ink" },
  { email: "manager@demo.dev", role: "Manager", label: "manager", icon: Crown, cls: "bg-grape text-white" },
  { email: "platform@demo.dev", role: "Platform Admin", label: "platform", icon: ShieldCheck, cls: "bg-ink text-white dark:bg-white dark:text-ink" },
];
const DEMO_PASSWORD = "123456";

export function Login() {
  const { login, loginWithGoogle } = useAuth();
  const nav = useNavigate();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function doLogin(e: string, p: string, googleCredential?: string) {
    setBusy(true);
    setError("");
    try {
      await (googleCredential ? loginWithGoogle(googleCredential) : login(e, p));
      nav("/dashboard", { replace: true });
    } catch (err) {
      setError(errMsg(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthShell
      title={<>Welcome <span className="grad-text">back</span></>}
      subtitle="Sign in to plan, review and schedule your campaigns."
    >
      <form
        onSubmit={(e) => {
          e.preventDefault();
          void doLogin(email, password);
        }}
        className="space-y-3"
      >
        <div className="relative">
          <Mail className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input type="email" required name="email" autoComplete="username" aria-label="Email" placeholder="you@studio.com" value={email} onChange={(e) => setEmail(e.target.value)} className="pl-10" />
        </div>
        <div className="relative">
          <Lock className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input type="password" required={!DEMO_MODE} name="password" autoComplete="current-password" aria-label="Password" placeholder={DEMO_MODE ? "Password (not needed in demo mode)" : "Password"} value={password} onChange={(e) => setPassword(e.target.value)} className="pl-10" />
        </div>
        <ErrorNote message={error} />
        <Button type="submit" loading={busy} size="lg" className="w-full">
          Sign in <ArrowRight className="h-4 w-4" />
        </Button>
        <GoogleButton onCredential={(credential) => void doLogin("", "", credential)} />
        <p className="text-center text-sm text-muted">
          New here?{" "}
          <Link to="/register" className="font-bold text-grape hover:underline dark:text-grape-100">
            Create an account
          </Link>
        </p>
      </form>

      {(DEMO_MODE || import.meta.env.DEV) && (
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.25 }}
          className="mt-8 rounded-3xl border-2 border-dashed border-grape/30 bg-card/70 dark:border-line p-4"
        >
          <p className="eyebrow mb-1">Quick demo login</p>
          {DEMO_MODE && <p className="mb-3 text-xs text-muted">Demo mode: no backend or password needed. Pick a role.</p>}
          <div className="grid grid-cols-2 gap-2">
            {DEMO.map(({ email: e, role, icon: Icon, cls }) => (
              <motion.button
                key={e}
                type="button"
                disabled={busy}
                whileHover={{ y: -3 }}
                whileTap={{ scale: 0.95 }}
                onClick={() => void doLogin(e, DEMO_PASSWORD)}
                className="flex flex-col items-center gap-1.5 rounded-2xl border-2 border-line bg-card p-3 text-xs font-bold hover:border-fg disabled:opacity-50"
              >
                <span className={`flex h-8 w-8 items-center justify-center rounded-xl border-2 border-fg ${cls}`}>
                  <Icon className="h-4 w-4" />
                </span>
                <span className="font-bold">{role}</span>
                <span className="text-[10px] text-muted">{e.split("@")[0]}</span>
              </motion.button>
            ))}
          </div>
        </motion.div>
      )}
    </AuthShell>
  );
}
