import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AnimatePresence, motion } from "motion/react";
import { useQuery } from "@tanstack/react-query";
import { ArrowUpRight, ChevronRight, Eye, Layers, Palette, Rocket, Sparkles, Trash2, Users, Zap } from "lucide-react";
import { Layout } from "../components/Layout";
import { Blobs } from "../components/Blobs";
import { Badge, channelIcon } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Dialog } from "../components/ui/dialog";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Input } from "../components/ui/input";
import { Skeleton } from "../components/ui/skeleton";
import { Textarea } from "../components/ui/textarea";
import { HealthBadge } from "../features/dashboard/HealthBadge";
import { useCampaigns, useCreateCampaign, useDeleteCampaign } from "../features/campaigns/campaign-hooks";
import { useAuth } from "../lib/auth-context";
import { errMsg, listBrandKits, listPostsToReview, listTeammates } from "../lib/api";
import { stagger } from "../lib/motion";

const CHANNELS = ["blog", "linkedin", "facebook", "instagram", "x", "email"];
const CARD_ACCENTS = ["bg-grape", "bg-bubble", "bg-tang", "bg-sky", "bg-lime"];

export function Dashboard() {
  const nav = useNavigate();
  const { user } = useAuth();
  const { data: campaigns, isLoading } = useCampaigns();
  const { data: kits } = useQuery({ queryKey: ["brandkits"], queryFn: listBrandKits });
  const { data: teammates } = useQuery({ queryKey: ["team-members"], queryFn: listTeammates });
  const { data: pendingReviews } = useQuery({ queryKey: ["team-posts-to-review"], queryFn: listPostsToReview });
  const create = useCreateCampaign();
  const del = useDeleteCampaign();
  const [open, setOpen] = useState<null | "quick" | "campaign">(null);
  const [title, setTitle] = useState("");
  const [brief, setBrief] = useState("");
  const [channels, setChannels] = useState<string[]>(["blog"]);
  const [kitId, setKitId] = useState("");
  const [error, setError] = useState("");

  function toggle(c: string) {
    setChannels((prev) => (prev.includes(c) ? prev.filter((x) => x !== c) : [...prev, c]));
  }

  async function submit(mode: "quick" | "campaign") {
    setError("");
    if (mode === "quick" && channels.length !== 1) return setError("Quick post uses exactly one channel.");
    if (channels.length === 0) return setError("Pick at least one channel.");
    try {
      const c = await create.mutateAsync({
        title: title || (mode === "quick" ? "Quick post" : "Untitled campaign"),
        brief: brief || undefined,
        channels,
        brand_kit_id: kitId || undefined,
      });
      setOpen(null);
      setTitle("");
      setBrief("");
      nav(`/campaigns/${c.id}/studio`);
    } catch (e) {
      setError(errMsg(e));
    }
  }

  const hour = new Date().getHours();
  const greet = hour < 12 ? "gm" : hour < 18 ? "good afternoon" : "good evening";
  const name = user?.email.split("@")[0];

  return (
    <Layout>
      <motion.section
        initial={{ opacity: 0, scale: 0.98 }}
        animate={{ opacity: 1, scale: 1 }}
        transition={{ duration: 0.45, ease: [0.22, 1, 0.36, 1] }}
        className="relative overflow-hidden rounded-[32px] border-2 border-fg bg-ink text-white shadow-pop"
      >
        <Blobs className="opacity-80" />
        <div className="relative px-6 py-10 md:px-10">
          <p className="inline-flex items-center gap-1.5 rounded-full bg-white/10 px-3 py-1 text-xs font-semibold backdrop-blur">
            <Sparkles className="h-3.5 w-3.5 text-lime" /> {greet}, {name}
          </p>
          <h1 className="mt-4 max-w-2xl font-display text-4xl font-bold leading-[1.05] tracking-tight md:text-5xl">
            what are we <span className="text-lime">shipping</span> today?
          </h1>
          <div className="mt-7 flex flex-wrap items-center gap-3">
            <Button variant="lime" size="lg" onClick={() => { setChannels(["linkedin"]); setOpen("quick"); }}>
              <Zap className="h-4 w-4" /> Quick post
            </Button>
            <Button
              size="lg"
              variant="ghost"
              className="border-2 border-white/30 !text-white hover:!bg-white/10"
              onClick={() => { setChannels(CHANNELS.slice(0, 4)); setOpen("campaign"); }}
            >
              <Layers className="h-4 w-4" /> Multi-channel campaign
            </Button>
            <HealthBadge />
          </div>
        </div>
      </motion.section>

      {/* Organisation & Review Pulse */}
      <section className="mt-8 grid grid-cols-1 gap-4 md:grid-cols-2">
        {/* Posts to Review Card */}
        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center justify-between">
              <span className="eyebrow flex items-center gap-1.5 !text-sky">
                <Eye className="h-3.5 w-3.5" /> Posts to review
              </span>
              <span className="rounded-full bg-sky-50 px-2 py-0.5 text-xs font-bold text-sky">
                {pendingReviews?.length || 0} pending
              </span>
            </div>
            {pendingReviews && pendingReviews.length > 0 ? (
              <div className="mt-3 space-y-2">
                {pendingReviews.slice(0, 2).map((p) => (
                  <div
                    key={p.id}
                    className="flex items-center justify-between rounded-2xl bg-haze p-2.5 text-xs"
                  >
                    <div className="min-w-0 pr-2">
                      <div className="flex items-center gap-1.5">
                        <Badge tone={p.channel} />
                        <span className="font-bold truncate">{p.campaign_title}</span>
                      </div>
                      <p className="mt-1 line-clamp-1 text-muted text-[11px]">
                        {p.body_snippet || "Draft submitted for sign-off"}
                      </p>
                    </div>
                    <Link to="/review">
                      <Button size="sm" variant="lime" className="shrink-0 text-[11px] py-1 px-2.5">
                        Review →
                      </Button>
                    </Link>
                  </div>
                ))}
              </div>
            ) : (
              <p className="mt-3 text-sm text-muted">All posts have been reviewed! Clean queue.</p>
            )}
          </div>
          <Link
            to="/review"
            className="mt-4 flex items-center gap-1 text-xs font-bold text-sky hover:underline"
          >
            Open review board <ChevronRight className="h-3.5 w-3.5" />
          </Link>
        </Card>

        {/* Teammates in Organisation Card */}
        <Card className="flex flex-col justify-between p-5">
          <div>
            <div className="flex items-center justify-between">
              <span className="eyebrow flex items-center gap-1.5 !text-grape">
                <Users className="h-3.5 w-3.5" /> Organisation teammates
              </span>
              <span className="rounded-full bg-grape-50 px-2 py-0.5 text-xs font-bold text-grape">
                {teammates?.length || 0} members
              </span>
            </div>
            <div className="mt-3 flex flex-wrap gap-2">
              {(teammates || []).slice(0, 6).map((m) => (
                <div
                  key={m.id}
                  className="flex items-center gap-1.5 rounded-full border-2 border-line bg-card px-2.5 py-1 text-xs"
                  title={`${m.email} (${m.role})`}
                >
                  <span className="flex h-5 w-5 items-center justify-center rounded-full bg-lime text-[10px] font-bold text-ink">
                    {m.email[0]?.toUpperCase()}
                  </span>
                  <span className="font-semibold text-fg max-w-[110px] truncate">
                    {m.email.split("@")[0]}
                  </span>
                  <span className="text-[10px] font-bold uppercase text-muted">· {m.role}</span>
                </div>
              ))}
            </div>
          </div>
          <Link
            to="/team"
            className="mt-4 flex items-center gap-1 text-xs font-bold text-grape hover:underline"
          >
            Manage crew & view team directory <ChevronRight className="h-3.5 w-3.5" />
          </Link>
        </Card>
      </section>

      <section className="mt-10">
        <div className="mb-4 flex items-baseline justify-between">
          <h2 className="font-display text-2xl font-bold">your campaigns</h2>
          <span className="rounded-full bg-card px-3 py-1 text-xs font-bold text-muted">{campaigns?.length || 0} total</span>
        </div>
        {isLoading && (
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
            {[0, 1, 2, 3].map((i) => <Skeleton key={i} className="h-40" />)}
          </div>
        )}
        <motion.div variants={stagger} initial="hidden" animate="show" className="grid grid-cols-1 gap-4 md:grid-cols-2">
          <AnimatePresence>
            {campaigns?.map((c, i) => (
              <Card key={c.id} hover layout exit={{ opacity: 0, scale: 0.9 }} className="group relative overflow-hidden p-5">
                <span className={`absolute right-0 top-0 h-24 w-24 -translate-y-1/2 translate-x-1/2 rounded-full opacity-20 transition-transform duration-500 group-hover:scale-150 ${CARD_ACCENTS[i % CARD_ACCENTS.length]}`} />
                <div className="relative flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <Link to={`/campaigns/${c.id}/studio`} className="font-display text-xl font-bold leading-snug hover:text-grape">
                      {c.title}
                    </Link>
                    {c.brief && <p className="mt-1 line-clamp-2 text-sm text-muted">{c.brief}</p>}
                    <div className="mt-3 flex flex-wrap gap-1.5">
                      {c.channels.map((ch) => <Badge key={ch} tone={ch} />)}
                    </div>
                  </div>
                  <motion.button
                    whileHover={{ scale: 1.15, rotate: -8 }}
                    whileTap={{ scale: 0.9 }}
                    className="rounded-full p-2 text-muted hover:bg-bubble-50 hover:text-bubble"
                    onClick={() => confirm(`Delete “${c.title}”?`) && del.mutate(c.id)}
                    title="Delete campaign"
                    aria-label={`Delete ${c.title}`}
                  >
                    <Trash2 className="h-4 w-4" />
                  </motion.button>
                </div>
                <Link
                  to={`/campaigns/${c.id}/studio`}
                  className="relative mt-4 inline-flex items-center gap-1 text-sm font-bold text-grape"
                >
                  Open studio
                  <ArrowUpRight className="h-4 w-4 transition-transform group-hover:-translate-y-0.5 group-hover:translate-x-0.5" />
                </Link>
              </Card>
            ))}
          </AnimatePresence>
        </motion.div>
        {campaigns?.length === 0 && (
          <Empty icon={Rocket} title="nothing here yet">
            Start a quick post or a multi-channel campaign above — it takes ten seconds.
          </Empty>
        )}
      </section>

      <Dialog
        open={open !== null}
        onClose={() => setOpen(null)}
        title={open === "quick" ? "Quick post" : "New campaign"}
        icon={open === "quick" ? <Zap className="h-5 w-5 text-grape" /> : <Layers className="h-5 w-5 text-grape" />}
      >
        <div className="space-y-4">
          <Input placeholder="Working title" value={title} onChange={(e) => setTitle(e.target.value)} autoFocus />
          <Textarea rows={3} placeholder="Brief — what's it about, who's it for?" value={brief} onChange={(e) => setBrief(e.target.value)} />
          <div>
            <p className="eyebrow mb-2">{open === "quick" ? "Channel (pick one)" : "Channels"}</p>
            <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
              {CHANNELS.map((c) => {
                const Icon = channelIcon(c);
                const on = channels.includes(c);
                return (
                  <motion.button
                    key={c}
                    whileTap={{ scale: 0.94 }}
                    onClick={() => (open === "quick" ? setChannels([c]) : toggle(c))}
                    aria-pressed={on}
                    className={`flex items-center justify-center gap-1.5 rounded-2xl border-2 px-3 py-2.5 text-xs font-bold capitalize transition-colors ${
                      on ? "border-fg bg-ink text-lime" : "border-line bg-card text-fg hover:border-grape/40"
                    }`}
                  >
                    <Icon className="h-4 w-4" /> {c}
                  </motion.button>
                );
              })}
            </div>
          </div>
          <div>
            <p className="eyebrow mb-2 flex items-center gap-1"><Palette className="h-3.5 w-3.5" /> Brand kit (optional)</p>
            <select value={kitId} onChange={(e) => setKitId(e.target.value)} className="field">
              <option value="">None</option>
              {kits?.map((k) => <option key={k.id} value={k.id}>{k.name}</option>)}
            </select>
          </div>
          <ErrorNote message={error} />
          <Button loading={create.isPending} size="lg" onClick={() => submit(open === "quick" ? "quick" : "campaign")} className="w-full">
            <Sparkles className="h-4 w-4" /> {open === "quick" ? "Create & open studio" : "Create campaign"}
          </Button>
        </div>
      </Dialog>
    </Layout>
  );
}
