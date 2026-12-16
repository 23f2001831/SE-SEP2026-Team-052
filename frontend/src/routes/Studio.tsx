import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, Megaphone, PencilLine, Sparkles, Trash2 } from "lucide-react";
import { Layout, PageHeader } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { campaignKey, generate, getCampaign, type CampaignDetail } from "../features/studio/api";
import type { ImageLook } from "../features/studio/ImageBox";
import { PieceEditor } from "../features/studio/PieceEditor";
import { BriefStrip } from "../features/studio/BriefStrip";
import { ChannelRail } from "../features/studio/ChannelRail";
import { CopilotDock } from "../features/studio/CopilotDock";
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
  // Open the post asked for, else the first one still in play (dropped posts sit at the bottom of the rail).
  const active = c?.pieces.find((p) => String(p.id) === String(tab)) ?? c?.pieces.find((p) => p.status !== "rejected") ?? c?.pieces[0];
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
                {/* The brief is the Manager's; the Creator drafts the posts. */}
                {isManager && (
                  <Button variant="ghost" onClick={() => setDialog("edit")}>
                    <PencilLine className="h-4 w-4" /> edit brief
                  </Button>
                )}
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
          {/* Never a silent fallback: if no AI model wrote the drafts, say so. */}
          {gen.data?.ai_notice && (
            <p className="mb-4 rounded-2xl border border-tang/40 bg-tang-50 px-3 py-2 text-xs font-medium text-tang">{gen.data.ai_notice}</p>
          )}
          {/* Mounted only while open, so the form starts from the campaign's latest values each time. */}
          {dialog === "edit" && <EditBriefDialog campaign={c} open onClose={() => setDialog(null)} />}
          {dialog === "delete" && <DeleteCampaignDialog campaign={c} open onClose={() => setDialog(null)} />}

          <BriefStrip campaign={c} />

          {c.pieces.length === 0 ? (
            <Empty icon={Megaphone} title="No drafts yet">
              {c.can_edit
                ? "Generate to get a core message, then a draft for each channel."
                : "The campaign's creator hasn't generated drafts yet."}
            </Empty>
          ) : (
            <div className="grid grid-cols-1 gap-6 lg:grid-cols-[200px_minmax(0,1fr)]">
              <ChannelRail pieces={c.pieces} activeId={active?.id} onPick={setTab} />
              {active && <PieceEditor key={active.id} piece={active} campaign={c} campaignId={c.id} canEdit={c.can_edit} brand={c.brand_kit?.name ?? ""} look={lookOf(c)} />}
            </div>
          )}
          <CopilotDock campaign={c} />
        </>
      )}
    </Layout>
  );
}

/** What the image box draws with: the brand's name, colours and logo, and the core message's words. */
function lookOf(c: CampaignDetail): ImageLook {
  return {
    brand: c.brand_kit?.name ?? "",
    palette: c.brand_kit?.palette ?? [],
    logoUrl: c.brand_kit && c.logo_id ? `/brand-kits/${c.brand_kit.id}/logos/${c.logo_id}` : null,
    headline: c.core_message?.headline || c.offer || c.title,
    sub: c.core_message?.key_points?.[0] ?? "",
    cta: c.cta || c.core_message?.cta || "",
  };
}
