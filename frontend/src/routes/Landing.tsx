import { useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion, useScroll, useTransform } from "motion/react";
import { ArrowRight, CalendarDays, ClipboardCheck, FileText, Wand2, type LucideIcon } from "lucide-react";
import { Blobs } from "../components/Blobs";
import { Logo } from "../components/Logo";
import { ThemeToggle } from "../components/ThemeToggle";
import { Magnetic } from "../components/motion/Magnetic";
import { TiltCard } from "../components/motion/TiltCard";
import { useAuth } from "../lib/auth-context";
import { spring } from "../lib/motion";

const HEADLINE = ["Draft", "once.", "Post", "everywhere."];

const FEATURES: { icon: LucideIcon; title: string; body: string; cls: string }[] = [
  { icon: FileText, title: "Start from a brief", body: "Describe the campaign once. The studio turns it into a core message.", cls: "bg-bubble text-ink" },
  { icon: Wand2, title: "Adapt per channel", body: "One post each for your blog, LinkedIn, Instagram and Facebook, written for that channel and checked against your brand kit.", cls: "bg-grape text-white" },
  { icon: ClipboardCheck, title: "Review with reasons", body: "Approvers approve, reject or ask for changes, always with a reason the creator can act on.", cls: "bg-sky text-ink" },
  { icon: CalendarDays, title: "Plan on a calendar", body: "Schedule approved posts around holidays, launches and team events.", cls: "bg-tang text-ink" },
];

const STEPS = [
  { n: "01", title: "Write the brief", body: "Say what you're launching, for whom, and what readers should do next." },
  { n: "02", title: "Pick and polish", body: "Choose an option per channel, then edit or refine it." },
  { n: "03", title: "Approve and schedule", body: "An Approver signs off, and the post goes on the calendar." },
];

export function Landing() {
  const { user } = useAuth();
  const cta = user ? { to: "/dashboard", label: "open the studio" } : { to: "/register", label: "start for free" };

  const heroRef = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] });
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 160]);
  const heroFade = useTransform(scrollYProgress, [0, 0.8], [1, 0]);

  return (
    <div className="relative min-h-screen overflow-x-hidden">
      <div className="fixed inset-0 -z-10">
        <Blobs />
      </div>

      <motion.header
        initial={{ y: -40, opacity: 0 }}
        animate={{ y: 0, opacity: 1 }}
        transition={spring}
        className="glass sticky top-4 z-50 mx-auto mt-4 flex max-w-5xl items-center justify-between rounded-full px-4 py-2"
      >
        <Logo />
        <nav className="hidden items-center gap-6 text-sm font-semibold text-muted md:flex">
          <a href="#features" className="hover:text-fg">features</a>
          <a href="#how" className="hover:text-fg">how it works</a>
        </nav>
        <div className="flex items-center gap-2">
          <ThemeToggle />
          {!user && (
            <Link to="/login" className="rounded-full px-3 py-1.5 text-sm font-bold hover:bg-white/30">
              log in
            </Link>
          )}
          <Link to={cta.to} className="rounded-full bg-ink px-4 py-1.5 text-sm font-bold text-lime dark:bg-fg dark:text-ink">
            {cta.label}
          </Link>
        </div>
      </motion.header>

      <section
        ref={heroRef}
        className="relative mx-auto flex min-h-[80vh] max-w-6xl flex-col items-center justify-center px-4 text-center"
      >

        <motion.div style={{ y: heroY, opacity: heroFade }} className="relative">
          <motion.p
            initial={{ opacity: 0, y: 8 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ ...spring, delay: 0.1 }}
            className="eyebrow mb-6"
          >
            Content studio for marketing teams
          </motion.p>

          <h1 className="font-display text-6xl font-bold leading-[0.95] tracking-tight md:text-8xl">
            {HEADLINE.map((w, i) => (
              <motion.span
                key={i}
                initial={{ opacity: 0, y: 40, rotateX: -80, filter: "blur(8px)" }}
                animate={{ opacity: 1, y: 0, rotateX: 0, filter: "blur(0px)" }}
                transition={{ ...spring, delay: 0.2 + i * 0.08 }}
                className={`mr-[0.25em] inline-block ${i === 3 ? "grad-text" : ""}`}
              >
                {w}
              </motion.span>
            ))}
          </h1>

          <motion.p
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 0.8 }}
            className="mx-auto mt-6 max-w-xl text-lg text-muted"
          >
            One brief in, posts for every channel out. Reviewed, approved and scheduled in one place.
          </motion.p>

          <motion.div
            initial={{ opacity: 0, y: 16 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ delay: 1 }}
            className="mt-8 flex flex-wrap justify-center gap-3"
          >
            <Magnetic>
              <Link
                to={cta.to}
                className="group inline-flex items-center gap-2 rounded-full border-2 border-fg bg-lime px-6 py-3 font-bold text-ink shadow-pop"
              >
                {cta.label}
                <ArrowRight className="h-4 w-4 transition group-hover:translate-x-1" />
              </Link>
            </Magnetic>
            <Magnetic>
              <a href="#how" className="glass inline-flex items-center gap-2 rounded-full px-6 py-3 font-bold">
                how it works
              </a>
            </Magnetic>
          </motion.div>
        </motion.div>
      </section>

      <section id="features" className="mx-auto max-w-6xl px-4 py-24">
        <Reveal>
          <p className="eyebrow">features</p>
          <h2 className="mt-2 font-display text-4xl font-bold md:text-5xl">
            Everything a campaign needs, <span className="grad-text">in one place</span>
          </h2>
        </Reveal>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((f, i) => (
            <Reveal key={f.title} delay={i * 0.08}>
              <TiltCard className="glass h-full rounded-3xl p-6">
                <span className={`mb-4 flex h-12 w-12 items-center justify-center rounded-2xl ${f.cls}`}>
                  <f.icon className="h-6 w-6" />
                </span>
                <h3 className="font-display text-xl font-bold">{f.title}</h3>
                <p className="mt-2 text-sm text-muted">{f.body}</p>
              </TiltCard>
            </Reveal>
          ))}
        </div>
      </section>

      <section id="how" className="mx-auto max-w-5xl px-4 pb-24">
        <Reveal>
          <p className="eyebrow">how it works</p>
          <h2 className="mt-2 font-display text-4xl font-bold md:text-5xl">From brief to post in three steps</h2>
        </Reveal>
        <div className="mt-10 space-y-4">
          {STEPS.map((s, i) => (
            <Reveal key={s.n} delay={i * 0.1} x={i % 2 ? 60 : -60}>
              <div className="glass flex items-center gap-6 rounded-3xl p-6">
                <span className="font-display text-5xl font-bold text-grape">{s.n}</span>
                <div>
                  <h3 className="font-display text-2xl font-bold">{s.title}</h3>
                  <p className="text-muted">{s.body}</p>
                </div>
              </div>
            </Reveal>
          ))}
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-4 pb-24">
        <Reveal>
          <div className="glass-strong relative overflow-hidden rounded-[36px] p-10 text-center md:p-16">
            <Blobs className="opacity-60" />
            <h2 className="relative font-display text-4xl font-bold md:text-6xl">Ready to plan your next campaign?</h2>
            <p className="relative mx-auto mt-4 max-w-md text-muted">Start with one brief and bring your team along.</p>
            <div className="relative mt-8 flex justify-center">
              <Magnetic>
                <Link to={cta.to} className="inline-flex items-center gap-2 rounded-full bg-ink px-7 py-3.5 font-bold text-lime dark:bg-fg dark:text-ink">
                  {cta.label} <ArrowRight className="h-4 w-4" />
                </Link>
              </Magnetic>
            </div>
          </div>
        </Reveal>
      </section>

      <footer className="pb-10 text-center text-xs text-muted">vibe.studio · IITM Software Engineering, Team 052</footer>
    </div>
  );
}

function Reveal({ children, delay = 0, x = 0 }: { children: ReactNode; delay?: number; x?: number }) {
  return (
    <motion.div
      initial={{ opacity: 0, y: x ? 0 : 40, x, filter: "blur(6px)" }}
      whileInView={{ opacity: 1, y: 0, x: 0, filter: "blur(0px)" }}
      viewport={{ once: true, margin: "-80px" }}
      transition={{ ...spring, delay }}
    >
      {children}
    </motion.div>
  );
}
