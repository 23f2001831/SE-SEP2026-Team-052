import { useState } from "react";
import { Link, useParams, useSearchParams } from "react-router-dom";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, FileText, Megaphone, NotebookPen, PencilLine, Sparkles, Trash2 } from "lucide-react";
import { Layout } from "../components/Layout";
import { Button } from "../components/ui/button";
import { Empty } from "../components/ui/empty";
import { ErrorNote } from "../components/ui/error";
import { Skeleton } from "../components/ui/skeleton";
import { errMsg } from "../lib/api";
import { useAuth } from "../lib/auth-context";
import { campaignKey, generate, getCampaign, type CampaignDetail } from "../features/studio/api";
import type { ImageLook } from "../features/studio/ImageBox";
import { PieceEditor, type WorkMode } from "../features/studio/PieceEditor";
import { BriefPanel } from "../features/studio/BriefPanel";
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
  const [dialog, setDialog] = useState<"edit" | "delete" | "brief" | null>(null);
  const [mode, setMode] = useState<WorkMode>("text"); // kept when switching channels, so image work flows on
  const c = campaign.data;
  // Open the post asked for, else the first one still in play (dropped posts sit at the bottom of the rail).
  const active = c?.pieces.find((p) => String(p.id) === String(tab)) ?? c?.pieces.find((p) => p.status !== "rejected") ?? c?.pieces[0];
  const isManager = user?.role === "manager";

  const templates = c?.can_edit && c.pieces.some((p) => p.versions[p.versions.length - 1]?.note === "template");

  return (
    <Layout tight>
      {campaign.isLoading && <Skeleton className="h-40 w-full" />}
      {campaign.error && <ErrorNote message={errMsg(campaign.error)} />}
      {c && (
        // On a laptop or wider the studio fills the window below the top bar: the columns scroll on their own,
        // the page itself never does.
        <div className="flex flex-col gap-3 lg:h-[calc(100dvh-6rem)]">
          {/* One compact header: back, the campaign, its core message and the Manager's note, then the actions. */}
          <header className="flex shrink-0 flex-wrap items-center justify-between gap-3">
            <div className="flex min-w-0 items-center gap-2.5">
              <Link to="/dashboard" aria-label="All campaigns" title="All campaigns" className="rounded-full border-2 border-fg bg-card p-1.5 hover:bg-lime">
                <ArrowLeft className="h-4 w-4" />
              </Link>
              <div className="min-w-0">
                <h1 className="truncate font-display text-2xl font-bold leading-tight tracking-tight">{c.title}</h1>
                <p className="flex min-w-0 items-center gap-1.5 text-xs text-muted">
                  <span className="truncate">{c.core_message?.headline || c.brief}</span>
                  {c.notes && (
                    <button
                      type="button"
                      onClick={() => setDialog("brief")}
                      title={c.notes}
                      className="flex shrink-0 items-center gap-1 rounded-full bg-grape/10 px-2 py-0.5 font-semibold text-grape-700 hover:bg-grape/20 dark:text-grape-100"
                    >
                      <NotebookPen className="h-3 w-3" /> Manager's note
                    </button>
                  )}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <Button variant="outline" size="sm" onClick={() => setDialog("brief")} data-tour="brief">
                <FileText className="h-4 w-4" /> brief
              </Button>
              {/* The brief is the Manager's; the Creator drafts the posts. */}
              {c.can_edit && isManager && (
                <>
                  <Button variant="ghost" size="sm" onClick={() => setDialog("edit")}>
                    <PencilLine className="h-4 w-4" /> edit brief
                  </Button>
                  <Button variant="outline" size="sm" aria-label="Delete campaign" title="Delete campaign" onClick={() => setDialog("delete")}>
                    <Trash2 className="h-4 w-4" />
                  </Button>
                </>
              )}
              {c.can_edit && (
                <Button variant="lime" size="sm" loading={gen.isPending} onClick={() => gen.mutate()} data-tour="ai-write">
                  <Sparkles className="h-4 w-4" /> {c.core_message ? "regenerate with AI" : "write drafts with AI"}
                </Button>
              )}
            </div>
          </header>

          <ErrorNote message={gen.error ? errMsg(gen.error) : undefined} />
          {/* Never a silent fallback: if no AI model wrote the drafts, say so. */}
          {gen.data?.ai_notice && (
            <p className="shrink-0 rounded-2xl border border-tang/40 bg-tang-50 px-3 py-2 text-xs font-medium text-tang">{gen.data.ai_notice}</p>
          )}
          {/* Mounted only while open, so the form starts from the campaign's latest values each time. */}
          {dialog === "edit" && <EditBriefDialog campaign={c} open onClose={() => setDialog(null)} />}
          {dialog === "delete" && <DeleteCampaignDialog campaign={c} open onClose={() => setDialog(null)} />}
          <BriefPanel campaign={c} open={dialog === "brief"} onClose={() => setDialog(null)} />

          {c.pieces.length === 0 ? (
            <Empty icon={Megaphone} title="No drafts yet">
              {c.can_edit
                ? "Generate to get a core message, then a draft for each channel."
                : "The campaign's creator hasn't generated drafts yet."}
            </Empty>
          ) : (
            <div className="grid min-h-0 flex-1 grid-cols-1 gap-4 lg:grid-cols-[168px_minmax(0,1fr)] lg:grid-rows-[minmax(0,1fr)]">
              <div className="no-scrollbar min-h-0 space-y-3 lg:overflow-y-auto">
                <ChannelRail pieces={c.pieces} activeId={active?.id} onPick={setTab} />
                {/* A new campaign opens with template drafts from the brief; say so until the AI replaces them. */}
                {templates && (
                  <p className="rounded-2xl border border-dashed border-line px-3 py-2 text-[11px] leading-snug text-muted">
                    These drafts are templates from the brief. Edit them, or press <b>write drafts with AI</b>.
                  </p>
                )}
              </div>
              {active && <PieceEditor key={active.id} piece={active} campaign={c} campaignId={c.id} canEdit={c.can_edit} brand={c.brand_kit?.name ?? ""} look={lookOf(c)} mode={mode} onMode={setMode} />}
            </div>
          )}
          <CopilotDock campaign={c} />
        </div>
      )}
    </Layout>
  );
}

/** What the image box draws with: the brand's name, colours and logo, and the core message's words. */
function lookOf(c: CampaignDetail): ImageLook {
  return {
    brand: c.brand_kit?.name ?? "",
    palette: c.brand_kit?.palette ?? [],
    logoUrl: logoOf(c),
    headline: c.core_message?.headline || c.offer || c.title,
    sub: c.core_message?.key_points?.[0] ?? "",
    cta: c.cta || c.core_message?.cta || "",
    fonts: c.brand_kit?.fonts ?? [],
    headingFont: c.brand_kit?.heading_font || undefined,
    bodyFont: c.brand_kit?.body_font || undefined,
    fontFiles: c.brand_kit?.font_files ?? [],
  };
}

/** The campaign's chosen logo, or the kit's only logo when there's just one to choose from. */
function logoOf(c: CampaignDetail): string | null {
  const kit = c.brand_kit;
  const id = c.logo_id ?? (kit?.logos?.length === 1 ? kit.logos[0].id : null);
  return kit && id ? `/brand-kits/${kit.id}/logos/${id}` : null;
}
