import { useState } from "react";
import { motion } from "motion/react";
import { CircleHelp, Compass, FlaskConical, Images } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { useAuth } from "../lib/auth-context";
import { roleLabel } from "../lib/roles";
import { fadeUp, stagger } from "../lib/motion";
import { tourFor } from "../features/guide/tours";
import { useGuide } from "../features/guide/Tour";
import { DEMO_BUILD } from "../demo/config";
import { enterPractice, PRACTICE, PRACTICE_STEPS, type PracticeRole } from "../demo/practice";
import { PICTURE_GUIDES, shotUrl, type PictureGuide } from "../features/guide/pictureGuides";
import { PictureGuideViewer } from "../features/guide/PictureGuideViewer";

const ROLES: PracticeRole[] = ["creator", "approver", "manager"];

/** The Guide: replay the tour for your role, or read its stops here as a list. */
export function Guide() {
  const { user } = useAuth();
  const guide = useGuide();
  const stops = tourFor(user?.role);
  const [open, setOpen] = useState<PictureGuide | null>(null);
  // Your own role's guides first; the rest are there for the curious.
  const guides = [...PICTURE_GUIDES].sort((a, b) => Number(b.role === user?.role) - Number(a.role === user?.role));

  return (
    <Layout>
      <PageHeader title="Guide" icon={CircleHelp} />
      <motion.div variants={stagger} initial="hidden" animate="show" className="grid gap-4 lg:grid-cols-[minmax(0,1fr)_320px]">
        <motion.section variants={fadeUp} className="glass rounded-3xl p-5">
          <p className="eyebrow">The {roleLabel(user?.role)} tour</p>
          <h2 className="mt-1 font-display text-xl font-bold">What the tour shows you</h2>
          <ol className="mt-4 space-y-3">
            {stops.map((s, i) => (
              <li key={`${s.target}-${i}`} className="flex gap-3">
                <span className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full border-2 border-fg bg-lime text-xs font-bold text-ink">
                  {i + 1}
                </span>
                <div>
                  <p className="font-semibold leading-tight">{s.title}</p>
                  <p className="mt-0.5 text-sm text-muted">{s.body}</p>
                </div>
              </li>
            ))}
          </ol>
        </motion.section>

        <div className="flex flex-col gap-4">
          <motion.aside variants={fadeUp} className="h-fit rounded-3xl border-2 border-fg bg-card p-5 shadow-pop">
            <Compass className="h-8 w-8 text-grape" />
            <h2 className="mt-2 font-display text-lg font-bold">Take the tour</h2>
            <p className="mt-1 text-sm text-muted">
              {stops.length} short stops. We light up each thing on its real page and explain it. Nothing is changed while you look around.
            </p>
            <Button variant="lime" className="mt-4 w-full" onClick={guide.start}>
              <Compass className="h-4 w-4" /> start the tour
            </Button>
            <p className="mt-3 text-xs text-muted">Use the arrow keys to move, or Escape to stop.</p>
          </motion.aside>
          {/* The demo build is practice already; inside practice mode, the bar at the top has the way out. */}
          {!DEMO_BUILD && !PRACTICE && <PracticeCard own={user?.role} />}
        </div>
      </motion.div>

      <section className="mt-8" aria-labelledby="picture-guides">
        <h2 id="picture-guides" className="flex items-center gap-2 font-display text-xl font-bold">
          <Images className="h-5 w-5 text-grape" /> Picture guides
        </h2>
        <p className="mt-1 text-sm text-muted">Step by step, with screenshots. Arrows show exactly where to click.</p>
        <motion.ul variants={stagger} initial="hidden" animate="show" className="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {guides.map((g) => (
            <motion.li key={g.id} variants={fadeUp}>
              <button
                type="button"
                onClick={() => setOpen(g)}
                className="group w-full overflow-hidden rounded-3xl border-2 border-fg bg-card text-left shadow-pop-sm transition-transform hover:-translate-y-0.5"
              >
                <div className="relative overflow-hidden border-b-2 border-fg" style={{ aspectRatio: "1280 / 800" }}>
                  <img src={shotUrl(g.steps[0].shot)} alt="" loading="lazy" className="h-full w-full transition-transform duration-300 group-hover:scale-105" />
                  <span className="absolute right-2 top-2 rounded-full bg-ink px-2 py-0.5 text-[11px] font-bold text-lime">{g.steps.length} steps</span>
                </div>
                <div className="p-4">
                  <p className="eyebrow">
                    {roleLabel(g.role)}
                    {g.role === user?.role && " · for you"}
                  </p>
                  <p className="mt-0.5 font-display font-bold leading-tight">{g.title}</p>
                  <p className="mt-1 text-sm text-muted">{g.summary}</p>
                </div>
              </button>
            </motion.li>
          ))}
        </motion.ul>
      </section>
      <PictureGuideViewer guide={open} onClose={() => setOpen(null)} />
    </Layout>
  );
}

/** Practice mode: try every step on sample data, as any role, without touching anything real. */
function PracticeCard({ own }: { own?: string }) {
  const [role, setRole] = useState<PracticeRole>(ROLES.includes(own as PracticeRole) ? (own as PracticeRole) : "creator");
  return (
    <motion.aside variants={fadeUp} className="h-fit rounded-3xl border-2 border-fg bg-card p-5 shadow-pop">
      <FlaskConical className="h-8 w-8 text-grape" />
      <h2 className="mt-2 font-display text-lg font-bold">Practise hands-on</h2>
      <p className="mt-1 text-sm text-muted">
        A copy of the app full of sample campaigns. Try the {PRACTICE_STEPS.length}-step checklist, from brief to scheduled post.
        Your real work isn't touched, and you can switch roles as you go.
      </p>
      <p className="eyebrow mt-4">Start as</p>
      <div role="radiogroup" aria-label="Start practising as" className="mt-1.5 grid grid-cols-3 gap-1.5">
        {ROLES.map((r) => (
          <button
            key={r}
            type="button"
            role="radio"
            aria-checked={role === r}
            onClick={() => setRole(r)}
            className={`rounded-full border-2 px-2 py-1 text-xs font-bold transition-colors ${role === r ? "border-fg bg-ink text-lime dark:bg-white/[0.12]" : "border-line text-muted hover:text-fg"}`}
          >
            {roleLabel(r)}
          </button>
        ))}
      </div>
      <Button variant="primary" className="mt-4 w-full" onClick={() => enterPractice(role)}>
        <FlaskConical className="h-4 w-4" /> start practising
      </Button>
    </motion.aside>
  );
}
