import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { motion } from "motion/react";
import { ArrowRight, Crown, Eye, Lock, Mail, PenTool } from "lucide-react";
import { useAuth } from "../lib/auth-context";
import { errMsg } from "../lib/api";
import { Button } from "../components/ui/button";
import { Input } from "../components/ui/input";
import { ErrorNote } from "../components/ui/error";
import { AuthShell } from "../features/auth/AuthShell";

const ROLES = [
  { id: "creator", label: "Creator", hint: "draft & remix", icon: PenTool, cls: "bg-tang" },
  { id: "reviewer", label: "Reviewer", hint: "approve or bounce", icon: Eye, cls: "bg-sky" },
  { id: "admin", label: "Admin", hint: "run the show", icon: Crown, cls: "bg-grape" },
];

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
    <AuthShell title={<>join the <span className="grad-text">studio</span> ✨</>} subtitle="Pick your role — you can always make another account to test the other side.">
      <form onSubmit={submit} className="space-y-3">
        <div className="relative">
          <Mail className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input type="email" required placeholder="you@studio.com" value={email} onChange={(e) => setEmail(e.target.value)} className="pl-10" />
        </div>
        <div className="relative">
          <Lock className="absolute left-4 top-1/2 h-4 w-4 -translate-y-1/2 text-muted" />
          <Input type="password" required minLength={6} placeholder="Password (min 6 chars)" value={password} onChange={(e) => setPassword(e.target.value)} className="pl-10" />
        </div>
        <div className="grid grid-cols-3 gap-2" role="radiogroup" aria-label="Role">
          {ROLES.map(({ id, label, hint, icon: Icon, cls }) => {
            const active = role === id;
            return (
              <motion.button
                key={id}
                type="button"
                role="radio"
                aria-checked={active}
                whileTap={{ scale: 0.95 }}
                onClick={() => setRole(id)}
                className={`relative flex flex-col items-center gap-1 rounded-2xl border-2 p-3 text-xs transition-colors ${active ? "border-ink bg-white shadow-pop-sm" : "border-line bg-white/60 hover:border-grape/40"}`}
              >
                <motion.span animate={{ scale: active ? 1.12 : 1 }} className={`flex h-8 w-8 items-center justify-center rounded-xl text-white ${cls}`}>
                  <Icon className="h-4 w-4" />
                </motion.span>
                <span className="font-bold">{label}</span>
                <span className="text-[10px] text-muted">{hint}</span>
              </motion.button>
            );
          })}
        </div>
        <ErrorNote message={error} />
        <Button type="submit" loading={busy} size="lg" className="w-full">
          Create account <ArrowRight className="h-4 w-4" />
        </Button>
        <p className="text-center text-sm text-muted">
          Already in?{" "}
          <Link to="/login" className="font-bold text-grape hover:underline">
            Sign in
          </Link>
        </p>
      </form>
    </AuthShell>
  );
}
