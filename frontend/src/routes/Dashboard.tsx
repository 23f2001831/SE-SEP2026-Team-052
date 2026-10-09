import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { Layout } from "../components/Layout";
import { Ambient3D } from "../components/Ambient3D";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Card } from "../components/ui/card";
import { Dialog } from "../components/ui/dialog";
import { Input } from "../components/ui/input";
import { Textarea } from "../components/ui/textarea";
import { HealthBadge } from "../features/dashboard/HealthBadge";
import { useCampaigns, useCreateCampaign, useDeleteCampaign } from "../features/campaigns/campaign-hooks";
import { errMsg, listBrandKits } from "../lib/api";
import { useQuery } from "@tanstack/react-query";

const CHANNELS = ["blog", "linkedin", "facebook", "instagram"];

export function Dashboard() {
  const nav = useNavigate();
  const { data: campaigns, isLoading } = useCampaigns();
  const { data: kits } = useQuery({ queryKey: ["brandkits"], queryFn: listBrandKits });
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
    if (mode === "quick" && channels.length !== 1) {
      setError("Quick post uses exactly one channel.");
      return;
    }
    if (channels.length === 0) {
      setError("Pick at least one channel.");
      return;
    }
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

  return (
    <Layout>
      <section className="relative overflow-hidden rounded-lg border border-line bg-ink text-paper">
        <Ambient3D className="pointer-events-none absolute -right-10 -top-10 h-64 w-64 opacity-60" />
        <div className="relative px-6 py-8">
          <p className="text-[11px] font-semibold uppercase tracking-[0.22em] text-paper/60">Morning edition</p>
          <h1 className="font-display mt-2 max-w-xl text-4xl leading-tight">What are we publishing today?</h1>
          <div className="mt-5 flex flex-wrap items-center gap-3">
            <Button
              onClick={() => {
                setChannels(["linkedin"]);
                setOpen("quick");
              }}
            >
              Quick post — single channel
            </Button>
            <Button variant="ghost" className="border border-paper/30 text-paper hover:bg-paper/10" onClick={() => { setChannels(["blog", "linkedin", "facebook", "instagram"]); setOpen("campaign"); }}>
              New campaign — multi-channel
            </Button>
            <HealthBadge />
          </div>
        </div>
      </section>

      <section className="mt-6">
        <div className="mb-3 flex items-baseline justify-between">
          <h2 className="font-display text-2xl">Campaigns</h2>
          <span className="text-sm text-muted">{campaigns?.length || 0} on the desk</span>
        </div>
        {isLoading && <p className="text-sm text-muted">Loading campaigns…</p>}
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2">
          {campaigns?.map((c) => (
            <Card key={c.id} className="p-4">
              <div className="flex items-start justify-between gap-3">
                <div>
                  <Link to={`/campaigns/${c.id}/studio`} className="font-display text-xl leading-snug hover:underline">
                    {c.title}
                  </Link>
                  {c.brief && <p className="mt-1 line-clamp-2 text-sm text-muted">{c.brief}</p>}
                  <div className="mt-2 flex flex-wrap gap-1.5">
                    {c.channels.map((ch) => (
                      <Badge key={ch} tone={ch}>{ch}</Badge>
                    ))}
                  </div>
                </div>
                <button
                  className="rounded px-2 py-1 text-xs text-muted hover:bg-black/5 hover:text-red-700"
                  onClick={() => del.mutate(c.id)}
                  title="Delete campaign"
                >
                  Delete
                </button>
              </div>
              <div className="mt-3">
                <Link to={`/campaigns/${c.id}/studio`} className="text-sm font-medium text-accent hover:underline">
                  Open studio →
                </Link>
              </div>
            </Card>
          ))}
        </div>
        {campaigns?.length === 0 && (
          <p className="rounded-lg border border-dashed border-line bg-white p-6 text-center text-sm text-muted">
            No campaigns yet. Start a quick post or a multi-channel campaign above.
          </p>
        )}
      </section>

      <Dialog open={open !== null} onClose={() => setOpen(null)} title={open === "quick" ? "Quick post" : "New campaign"}>
        <div className="space-y-3">
          <Input placeholder="Headline / working title" value={title} onChange={(e) => setTitle(e.target.value)} />
          <Textarea rows={3} placeholder="Brief — what is this about, who is it for?" value={brief} onChange={(e) => setBrief(e.target.value)} />
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">
              {open === "quick" ? "Channel (pick one)" : "Channels"}
            </p>
            <div className="flex flex-wrap gap-2">
              {CHANNELS.map((c) => (
                <button
                  key={c}
                  onClick={() => (open === "quick" ? setChannels([c]) : toggle(c))}
                  className={`rounded-full border px-3 py-1 text-xs font-semibold uppercase tracking-wide ${
                    channels.includes(c) ? "border-ink bg-ink text-paper" : "border-line bg-white text-ink"
                  }`}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>
          <div>
            <p className="mb-1 text-xs font-semibold uppercase tracking-wide text-muted">Brand kit (optional)</p>
            <select value={kitId} onChange={(e) => setKitId(e.target.value)} className="w-full rounded-md border border-line bg-white px-3 py-2 text-sm">
              <option value="">None</option>
              {kits?.map((k) => (
                <option key={k.id} value={k.id}>{k.name}</option>
              ))}
            </select>
          </div>
          {error && <p className="text-sm text-red-700">{error}</p>}
          <Button disabled={create.isPending} onClick={() => submit(open === "quick" ? "quick" : "campaign")} className="w-full">
            {create.isPending ? "Creating…" : open === "quick" ? "Create & open studio" : "Create campaign"}
          </Button>
        </div>
      </Dialog>
    </Layout>
  );
}
