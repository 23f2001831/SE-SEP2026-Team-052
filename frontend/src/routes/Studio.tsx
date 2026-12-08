import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { motion } from "motion/react";
import { ArrowLeft, Gift, Megaphone, NotebookPen, Palette, PencilLine, Sparkles, Target, Trash2, UserRound, UserRoundCheck } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Badge } from "../components/ui/badge";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { campaignKey, generate, getCampaign } from "../features/studio/api";
import { PieceEditor } from "../features/studio/PieceEditor";
import { CopilotPanel } from "../features/studio/CopilotPanel";
import { DeleteCampaignDialog } from "../features/studio/DeleteCampaignDialog";
import { EditBriefDialog } from "../features/studio/EditBriefDialog";

export function Studio() {
  const { id = "" } = useParams();
  const [params] = useSearchParams();
  const { user } = useAuth();
  const qc = useQueryClient();
  const campaign = useQuery({ queryKey: campaignKey(id), queryFn: () => getCampaign(id) });
  const gen = useMutation({
    mutationFn: () => generate(id),
    onSuccess: (c) => {
      qc.setQueryData(campaignKey(id), c);
      qc.invalidateQueries({ queryKey: ["content"] });
    },
  });
  // A notification can open the studio on one post (?post=<id>).
  const [tab, setTab] = useState<string | null>(params.get("post"));
  const [dialog, setDialog] = useState<"edit" | "delete" | null>(null);
  const c = campaign.data;
  const active = c?.pieces.find((p) => String(p.id) === String(tab)) ?? c?.pieces[0];
  const isManager = user?.role === "manager";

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
              <div className="flex items-center gap-2">
                <Button variant="ghost" onClick={() => setDialog("edit")}>
                  <PencilLine className="h-4 w-4" /> edit brief
                </Button>
                {isManager && (
                  <Button variant="outline" aria-label="Delete campaign" title="Delete campaign" onClick={() => setDialog("delete")}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                )}
                <Button variant="lime" loading={gen.isPending} onClick={() => gen.mutate()}>
                  <Sparkles className="h-4 w-4" /> {c.core_message ? "regenerate drafts" : "generate drafts"}
                </Button>
              </div>
            )}
          </PageHeader>
          <ErrorNote message={gen.error ? errMsg(gen.error) : undefined} />
          {/* Mounted only while open, so the form starts from the campaign's latest values each time. */}
          {dialog === "edit" && <EditBriefDialog campaign={c} open onClose={() => setDialog(null)} />}
          {dialog === "delete" && <DeleteCampaignDialog campaign={c} open onClose={() => setDialog(null)} />}

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="min-w-0 space-y-6 lg:col-span-2">
              <section className="glass rounded-3xl p-5" aria-label="Brief">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <p className="eyebrow">Brief</p>
                  <span className="flex items-center gap-1 text-xs text-muted">
                    <UserRoundCheck className="h-3.5 w-3.5" /> drafted by {c.owner_email || "nobody yet"}
                  </span>
                </div>
                <p className="mt-1 text-sm">{c.brief}</p>
                {c.objectives && <p className="mt-2 text-sm text-muted">Goal: {c.objectives}</p>}
                <div className="mt-3 flex flex-wrap items-center gap-x-4 gap-y-1.5 text-xs text-muted">
                  <span className="flex items-center gap-1">
                    <UserRound className="h-3.5 w-3.5" /> {c.audience || "no audience set"}
                  </span>
                  <span className="flex items-center gap-1">
                    <Gift className="h-3.5 w-3.5" /> {c.offer || "no offer set"}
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
                {c.notes && (
                  <div className="mt-3 rounded-2xl border border-grape/30 bg-grape-50 px-3 py-2 text-sm">
                    <p className="flex items-center gap-1.5 text-xs font-semibold text-grape-700 dark:text-grape-100">
                      <NotebookPen className="h-3.5 w-3.5" /> Notes from the Manager
                    </p>
                    <p className="mt-0.5">{c.notes}</p>
                  </div>
                )}
                {c.can_edit && c.brief_check && !c.brief_check.ready && (
                  <p className="mt-3 rounded-2xl bg-tang-50 px-3 py-2 text-xs font-medium text-tang">
                    Before generating: {c.brief_check.messages.filter((m) => m.startsWith("Add ")).join(" ")}
                  </p>
                )}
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
                          {/* A plain pill: a shared-layout pill here got stuck when the page re-rendered after a role switch. */}
                          {on && <span className="absolute inset-0 rounded-full bg-card shadow-soft" />}
                          <span className="relative flex items-center gap-1.5">
                            <Badge tone={p.channel} />
                            <Badge tone={p.status} />
                          </span>
                        </button>
                      );
                    })}
                  </div>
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
