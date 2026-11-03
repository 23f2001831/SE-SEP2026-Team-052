import { useRef, type ReactNode } from "react";
import { Link } from "react-router-dom";
import { motion, useMotionValue, useScroll, useSpring, useTransform, type MotionValue } from "motion/react";
import {
  ArrowRight,
  CalendarHeart,
  Facebook,
  FileText,
  Instagram,
  Linkedin,
  MessageCircleHeart,
  Sparkles,
  Users,
  Wand2,
  Zap,
  type LucideIcon,
} from "lucide-react";
import { Blobs } from "../components/Blobs";
import { Logo } from "../components/Logo";
import { ThemeToggle } from "../components/ThemeToggle";
import { Magnetic } from "../components/motion/Magnetic";
import { TiltCard } from "../components/motion/TiltCard";
import { useAuth } from "../lib/auth-context";
import { spring } from "../lib/motion";

const HEADLINE = ["draft", "once.", "post", "everywhere.", "no", "cap."];

const VIBES = ["✨ on-brand every time", "🔥 4 channels, 1 brief", "💅 review without the drama", "📅 calendar that slaps", "🧠 ai that gets the assignment", "🚀 ship it before lunch"];

const FEATURES: { icon: LucideIcon; title: string; body: string; cls: string }[] = [
  { icon: MessageCircleHeart, title: "chat the idea", body: "drop a messy brief. we turn it into a clean core message.", cls: "bg-bubble" },
  { icon: Wand2, title: "remix per channel", body: "native copy for blog, linkedin, insta and email. not copy-paste.", cls: "bg-grape" },
  { icon: Users, title: "review together", body: "your approver signs off with a reason, you fix it. zero email threads.", cls: "bg-sky" },
  { icon: CalendarHeart, title: "drop it on the calendar", body: "schedule around holidays, drops and trends your audience cares about.", cls: "bg-tang" },
];

const STEPS = [
  { n: "01", title: "spill the tea", body: "tell us what you're launching." },
  { n: "02", title: "pick your fave", body: "swipe through options per channel." },
  { n: "03", title: "get the green light", body: "approvals in one tap." },
];

const FLOATERS: { Icon: LucideIcon; label: string; cls: string; pos: string; depth: number }[] = [
  { Icon: FileText, label: "blog draft ready", cls: "bg-tang", pos: "left-[4%] top-[18%]", depth: 40 },
  { Icon: Linkedin, label: "+312 impressions", cls: "bg-sky", pos: "right-[6%] top-[12%]", depth: 70 },
  { Icon: Instagram, label: "carousel slay", cls: "bg-bubble", pos: "left-[10%] bottom-[8%]", depth: 90 },
  { Icon: Facebook, label: "signed off by approver", cls: "bg-grape", pos: "right-[10%] bottom-[14%]", depth: 55 },
];

export function Landing() {
  const { user } = useAuth();
  const cta = user ? { to: "/dashboard", label: "open the studio" } : { to: "/register", label: "start for free" };

  // Cursor-driven parallax for the hero floaters.
  const mx = useMotionValue(0);
  const my = useMotionValue(0);
  const sx = useSpring(mx, { stiffness: 80, damping: 20 });
  const sy = useSpring(my, { stiffness: 80, damping: 20 });

  const heroRef = useRef<HTMLElement>(null);
  const { scrollYProgress } = useScroll({ target: heroRef, offset: ["start start", "end start"] });
  const heroY = useTransform(scrollYProgress, [0, 1], [0, 160]);
  const heroFade = useTransform(scrollYProgress, [0, 0.8], [1, 0]);

  return (
    <div className="relative min-h-screen overflow-x-hidden">
      <div className="fixed inset-0 -z-10">
        <Blobs />
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_1px_1px,rgb(var(--fg)/0.07)_1px,transparent_0)] [background-size:22px_22px]" />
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
          <Link to={cta.to} className="rounded-full bg-ink px-4 py-1.5 text-sm font-bold text-lime">
            {cta.label}
          </Link>
        </div>
      </motion.header>

      <section
        ref={heroRef}
        onMouseMove={(e) => {
          const r = e.currentTarget.getBoundingClientRect();
          mx.set((e.clientX - r.left) / r.width - 0.5);
          my.set((e.clientY - r.top) / r.height - 0.5);
        }}
        className="relative mx-auto flex min-h-[88vh] max-w-6xl flex-col items-center justify-center px-4 text-center"
      >
        {FLOATERS.map((f) => (
          <Floater key={f.label} {...f} sx={sx} sy={sy} />
        ))}

        <motion.div style={{ y: heroY, opacity: heroFade }} className="relative">
          <motion.span
            initial={{ opacity: 0, scale: 0.8, rotate: -6 }}
            animate={{ opacity: 1, scale: 1, rotate: -3 }}
            transition={{ ...spring, delay: 0.1 }}
            className="glass-strong mb-6 inline-flex items-center gap-2 rounded-full px-4 py-1.5 text-xs font-bold"
          >
            <Sparkles className="h-3.5 w-3.5 text-grape" /> the content studio for your whole squad
          </motion.span>

          <h1 className="font-display text-6xl font-bold leading-[0.95] tracking-tight md:text-8xl">
            {HEADLINE.map((w, i) => (
              <motion.span
                key={i}
                initial={{ opacity: 0, y: 40, rotateX: -80, filter: "blur(8px)" }}
                animate={{ opacity: 1, y: 0, rotateX: 0, filter: "blur(0px)" }}
                transition={{ ...spring, delay: 0.2 + i * 0.08 }}
                className={`mr-[0.25em] inline-block ${i === 3 ? "grad-text" : ""} ${i >= 4 ? "text-grape" : ""}`}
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
            one brief in, four channel-native posts out. reviewed, approved and scheduled, all in one place. it's giving organised.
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
                <Zap className="h-4 w-4 text-tang" /> see the vibe
              </a>
            </Magnetic>
          </motion.div>
        </motion.div>
      </section>

      <Marquee />

      <section id="features" className="mx-auto max-w-6xl px-4 py-24">
        <Reveal>
          <p className="eyebrow">features</p>
          <h2 className="mt-2 font-display text-4xl font-bold md:text-5xl">
            everything you need, <span className="grad-text">nothing you don't</span>
          </h2>
        </Reveal>
        <div className="mt-10 grid gap-5 sm:grid-cols-2 lg:grid-cols-4">
          {FEATURES.map((f, i) => (
            <Reveal key={f.title} delay={i * 0.08}>
              <TiltCard className="glass h-full rounded-3xl p-6">
                <span className={`mb-4 flex h-12 w-12 items-center justify-center rounded-2xl text-white ${f.cls}`}>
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
          <h2 className="mt-2 font-display text-4xl font-bold md:text-5xl">three steps. that's it. fr.</h2>
        </Reveal>
        <div className="mt-10 space-y-4">
          {STEPS.map((s, i) => (
            <Reveal key={s.n} delay={i * 0.1} x={i % 2 ? 60 : -60}>
              <div className="glass flex items-center gap-6 rounded-3xl p-6">
                <span className="font-display text-5xl font-bold text-grape/60">{s.n}</span>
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
            <h2 className="relative font-display text-4xl font-bold md:text-6xl">ready to stop overthinking posts?</h2>
            <p className="relative mx-auto mt-4 max-w-md text-muted">your next campaign is one brief away. bring the squad.</p>
            <div className="relative mt-8 flex justify-center">
              <Magnetic>
                <Link to={cta.to} className="inline-flex items-center gap-2 rounded-full bg-ink px-7 py-3.5 font-bold text-lime">
                  {cta.label} <ArrowRight className="h-4 w-4" />
                </Link>
              </Magnetic>
            </div>
          </div>
        </Reveal>
      </section>

      <footer className="pb-10 text-center text-xs text-muted">made with 💜 and too much iced coffee · vibe.studio</footer>
    </div>
  );
}

function Floater({
  Icon,
  label,
  cls,
  pos,
  depth,
  sx,
  sy,
}: (typeof FLOATERS)[number] & { sx: MotionValue<number>; sy: MotionValue<number> }) {
  const x = useTransform(sx, (v) => v * depth);
  const y = useTransform(sy, (v) => v * depth);
  return (
    <motion.div style={{ x, y }} className={`absolute hidden lg:block ${pos}`}>
      <motion.div
        initial={{ opacity: 0, scale: 0.6 }}
        animate={{ opacity: 1, scale: 1, y: [0, -12, 0] }}
        transition={{ opacity: { delay: 0.6 }, scale: { ...spring, delay: 0.6 }, y: { duration: 4 + depth / 30, repeat: Infinity, ease: "easeInOut" } }}
        className="glass flex items-center gap-2 rounded-2xl py-2 pl-2 pr-4 text-sm font-bold"
      >
        <span className={`flex h-9 w-9 items-center justify-center rounded-xl text-white ${cls}`}>
          <Icon className="h-4 w-4" />
        </span>
        {label}
      </motion.div>
    </motion.div>
  );
}

function Marquee() {
  const items = [...VIBES, ...VIBES];
  return (
    <div className="relative -rotate-2 border-y-2 border-fg bg-lime py-3 text-ink">
      <div className="flex w-max animate-marquee gap-10 whitespace-nowrap font-display text-xl font-bold">
        {items.map((v, i) => (
          <span key={i}>{v}</span>
        ))}
      </div>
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
