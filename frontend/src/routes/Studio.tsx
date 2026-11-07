import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LayoutGroup, motion } from "motion/react";
import { ArrowLeft, Megaphone, Palette, Sparkles, Target, UserRound } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { errMsg } from "../lib/api";
import { spring } from "../lib/motion";
import { generate, getCampaign } from "../features/studio/api";
import { PieceEditor } from "../features/studio/PieceEditor";
import { CopilotPanel } from "../features/studio/CopilotPanel";

export function Studio() {
  const { id = "" } = useParams();
  const qc = useQueryClient();
  const campaign = useQuery({ queryKey: ["campaign", id], queryFn: () => getCampaign(id) });
  const gen = useMutation({
    mutationFn: () => generate(id),
    onSuccess: (c) => {
      qc.setQueryData(["campaign", id], c);
      qc.invalidateQueries({ queryKey: ["content"] });
    },
  });
  const [tab, setTab] = useState<string | null>(null);
  const c = campaign.data;
  const active = c?.pieces.find((p) => p.id === tab) ?? c?.pieces[0];

  return (
    <Layout>
      <Link to="/dashboard" className="mb-3 inline-flex items-center gap-1 text-xs font-semibold text-muted hover:text-fg">
        <ArrowLeft className="h-3.5 w-3.5" /> all campaigns
      </Link>
      {campaign.isLoading && <Skeleton className="h-40 w-full" />}
      {campaign.error && <ErrorNote message={errMsg(campaign.error)} />}
      {c && (
        <>
          <PageHeader eyebrow="Campaign studio" title={c.title} icon={Sparkles}>
            {c.can_edit && (
              <Button variant="lime" loading={gen.isPending} onClick={() => gen.mutate()}>
                <Sparkles className="h-4 w-4" /> {c.core_message ? "regenerate drafts" : "generate drafts"}
              </Button>
            )}
          </PageHeader>
          <ErrorNote message={gen.error ? errMsg(gen.error) : undefined} />

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="min-w-0 space-y-6 lg:col-span-2">
              <section className="glass rounded-3xl p-5" aria-label="Brief">
                <p className="eyebrow">Brief</p>
                <p className="mt-1 text-sm">{c.brief}</p>
                {c.objectives && <p className="mt-2 text-sm text-muted">Goal: {c.objectives}</p>}
                <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted">
                  <span className="flex items-center gap-1">
                    <UserRound className="h-3.5 w-3.5" /> {c.audience || "no audience set"}
                  </span>
                  <span className="flex items-center gap-1">
                    <Target className="h-3.5 w-3.5" /> {c.cta || "no CTA set"}
                  </span>
                  <span className="flex items-center gap-1">
                    <Palette className="h-3.5 w-3.5" /> {c.brand_kit?.name ?? "no brand kit"}
                  </span>
                  <span className="flex gap-1">
                    {c.channels.map((ch) => (
                      <Badge key={ch} tone={ch} />
                    ))}
                  </span>
                </div>
              </section>

              {c.core_message ? (
                <motion.section initial={{ opacity: 0, y: 10 }} animate={{ opacity: 1, y: 0 }} className="rounded-3xl border-2 border-fg bg-card p-5 shadow-pop-sm" aria-label="Core message">
                  <p className="eyebrow">Core message · stage 1</p>
                  <h2 className="mt-1 font-display text-xl font-bold">{c.core_message.headline}</h2>
                  <ul className="mt-2 list-disc space-y-0.5 pl-5 text-sm">
                    {c.core_message.key_points.map((k) => (
                      <li key={k}>{k}</li>
                    ))}
                  </ul>
                  <p className="mt-2 text-xs text-muted">
                    For {c.core_message.audience} · closes on “{c.core_message.cta}”
                  </p>
                </motion.section>
              ) : (
                <Empty icon={Megaphone} title="No drafts yet">
                  {c.can_edit
                    ? "Generate to get a core message, then three options for each channel."
                    : "The campaign's creator hasn't generated drafts yet."}
                </Empty>
              )}

              {c.pieces.length > 0 && (
                <div>
                  <p className="eyebrow mb-2">Channel drafts · stage 2</p>
                  <LayoutGroup>
                    <div role="tablist" aria-label="channel" className="glass mb-4 inline-flex flex-wrap gap-1 rounded-full p-1">
                      {c.pieces.map((p) => {
                        const on = active?.id === p.id;
                        return (
                          <button
                            key={p.id}
                            role="tab"
                            aria-selected={on}
                            onClick={() => setTab(p.id)}
                            className="relative rounded-full px-3 py-1.5 text-xs font-semibold"
                          >
                            {on && <motion.span layoutId="studio-tab" transition={spring} className="absolute inset-0 rounded-full bg-card shadow-soft" />}
                            <span className="relative flex items-center gap-1.5">
                              <Badge tone={p.channel} />
                              <Badge tone={p.status} />
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </LayoutGroup>
                  {active && <PieceEditor key={active.id} piece={active} campaignId={c.id} canEdit={c.can_edit} brand={c.brand_kit?.name ?? ""} />}
                </div>
              )}
            </div>
            <CopilotPanel campaign={c} />
          </div>
        </>
      )}
    </Layout>
  );
}
