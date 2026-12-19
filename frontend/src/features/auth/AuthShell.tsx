import type { ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion } from "motion/react";
import { Facebook, FileText, Instagram, Linkedin } from "lucide-react";
import { Blobs } from "../../components/Blobs";
import { Logo } from "../../components/Logo";
import { ThemeToggle } from "../../components/ThemeToggle";

const floaters = [
  { Icon: FileText, cls: "left-[12%] top-[18%] bg-tang text-ink", d: 0 },
  { Icon: Linkedin, cls: "right-[14%] top-[26%] bg-sky text-ink", d: 0.6 },
  { Icon: Facebook, cls: "left-[20%] bottom-[22%] bg-grape text-white", d: 1.2 },
  { Icon: Instagram, cls: "right-[20%] bottom-[16%] bg-bubble text-ink", d: 1.8 },
];

export function AuthShell({ title, subtitle, children }: { title: ReactNode; subtitle: string; children: ReactNode }) {
  return (
    <div className="grid min-h-screen grid-cols-1 md:grid-cols-2">
      {/* The logo bar is part of the column, so a form taller than the window scrolls instead of sliding under it. */}
      <div className="relative flex flex-col px-6 py-6 md:px-16">
        <div className="flex items-center justify-between">
          <Link to="/" aria-label="Vibe Studio home page" className="rounded-xl focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-grape/30">
            <Logo />
          </Link>
          <ThemeToggle />
        </div>
        <div className="flex flex-1 flex-col justify-center py-10">
          <motion.div initial={{ opacity: 0, y: 20 }} animate={{ opacity: 1, y: 0 }} transition={{ duration: 0.5, ease: [0.22, 1, 0.36, 1] }}>
            <h1 className="font-display text-5xl font-bold leading-[1.02] tracking-tight">{title}</h1>
            <p className="mt-4 max-w-md text-[15px] leading-relaxed text-muted">{subtitle}</p>
            <div className="mt-8 max-w-sm">{children}</div>
          </motion.div>
        </div>
      </div>
      <div className="relative hidden overflow-hidden bg-ink md:block">
        <Blobs />
        {floaters.map(({ Icon, cls, d }) => (
          <motion.div
            key={cls}
            className={`absolute flex h-16 w-16 items-center justify-center rounded-2xl border-2 border-white/80 shadow-xl ${cls}`}
            initial={{ opacity: 0, scale: 0.5 }}
            animate={{ opacity: 1, scale: 1, y: [0, -14, 0], rotate: [0, 6, -4, 0] }}
            transition={{ opacity: { delay: d * 0.3 }, scale: { delay: d * 0.3, type: "spring" }, y: { duration: 5, repeat: Infinity, delay: d, ease: "easeInOut" }, rotate: { duration: 7, repeat: Infinity, delay: d } }}
          >
            <Icon className="h-7 w-7" />
          </motion.div>
        ))}
        <div className="absolute inset-0 flex items-center justify-center">
          <motion.div
            initial={{ opacity: 0, scale: 0.9 }}
            animate={{ opacity: 1, scale: 1 }}
            transition={{ delay: 0.3, type: "spring" }}
            className="mx-10 max-w-sm rounded-[28px] border-2 border-white/20 bg-white/10 p-6 text-white backdrop-blur-xl"
          >
            <p className="font-display text-3xl font-bold leading-tight">
              One brief.<br />
              <span className="text-lime">Every channel.</span>
            </p>
            <p className="mt-3 text-sm text-white/70">Turn a brief into posts for each channel, review them as a team, then schedule them on the calendar.</p>
          </motion.div>
        </div>
      </div>
    </div>
  );
}
